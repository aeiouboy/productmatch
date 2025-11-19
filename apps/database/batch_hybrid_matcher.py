#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Batch Hybrid Matcher Script

This script orchestrates batch processing of all Thai Watsadu products (5,179 products)
through the HybridMatcher to enable full workflow execution. It:

1. Loads all Thai Watsadu product keys from the product master file
2. Calls HybridMatcher.batch_find_matches() with all product keys
3. Transforms batch results from Dict[product_key, matches] to array format
4. Enriches output with full Thai Watsadu product objects
5. Saves results to output file matching expected JSON structure for downstream validation

The output format matches the structure used by compare_matches.py:
[
  {
    "thaiwatsadu_product": { /* full product object */ },
    "matches": [
      {
        "retailer": "HomePro",
        "product": { /* matched product object */ },
        "similarity_score": 85.5,
        "confidence": "high",
        "field_scores": { /* individual field scores */ },
        "vector_similarity": 0.87,
        "fuzzy_score": 82.3,
        "hybrid_score": 85.5,
        "llm_score": null,
        "llm_validated": false
      }
    ]
  }
]

Usage:
    # Hybrid mode (vector + fuzzy, no LLM)
    python3 apps/database/batch_hybrid_matcher.py --mode hybrid --verbose

    # Hybrid-LLM mode (vector + fuzzy + LLM validation)
    python3 apps/database/batch_hybrid_matcher.py --mode hybrid-llm --use-llm --verbose

    # Test with limited products
    python3 apps/database/batch_hybrid_matcher.py --max-products 10 --verbose

    # Custom output file
    python3 apps/database/batch_hybrid_matcher.py --output custom_matches.json
"""

import json
import sys
import os
import logging
import argparse
import multiprocessing
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from concurrent.futures import ProcessPoolExecutor, as_completed

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

# Set project root for file paths
project_root = Path(__file__).parent.parent.parent

from .hybrid_matcher import HybridMatcher
from matching_config import MINIMUM_CONFIDENCE_THRESHOLD
from .database_config import DatabaseConfig
from matching_state import StateManager, MatchingState
from database.incremental_tracker import (
    detect_changed_products,
    update_product_hashes,
    calculate_product_hash
)
from database.progress_reporter import ProgressReporter

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_thaiwatsadu_products() -> Tuple[List[str], Dict[str, Dict[str, Any]]]:
    """
    Load Thai Watsadu products from product master file.

    Returns:
        Tuple of (product_keys_list, products_dict) where:
        - product_keys_list: List of all product keys
        - products_dict: Dictionary mapping product_key to full product object

    Raises:
        FileNotFoundError: If product master file doesn't exist
        json.JSONDecodeError: If file contains invalid JSON
    """
    products_file = project_root / "apps" / "product_master" / "thaiwatsadu_products.json"

    if not products_file.exists():
        raise FileNotFoundError(f"Product master file not found: {products_file}")

    logger.info(f"Loading Thai Watsadu products from {products_file}")

    try:
        with open(products_file, 'r', encoding='utf-8') as f:
            products = json.load(f)
    except json.JSONDecodeError as e:
        raise json.JSONDecodeError(f"Invalid JSON in product master file: {e}", e.doc, e.pos)

    # Build lookup dictionary
    products_dict = {}
    product_keys = []

    for product in products:
        product_key = product.get('product_key')
        if product_key:
            products_dict[product_key] = product
            product_keys.append(product_key)

    logger.info(f"Loaded {len(product_keys)} Thai Watsadu products")

    return product_keys, products_dict


def _process_single_product_hybrid(args: Tuple) -> Optional[Tuple[str, List[Dict[str, Any]]]]:
    """
    Worker function for parallel processing of a single product.

    This function is called by ProcessPoolExecutor workers to enable parallel
    batch matching. It must be a module-level function (not nested) to support
    pickling for multiprocessing.

    Args:
        args: Tuple of (product_key, config_dict, tw_product_dict)
            - product_key: Product key to process
            - config_dict: Configuration dictionary for HybridMatcher
            - tw_product_dict: Full Thai Watsadu product object

    Returns:
        Tuple of (product_key, matches) or None if no matches found

    Note:
        Imports HybridMatcher inside worker to avoid pickling issues.
        Each worker creates its own matcher instance to avoid shared state.
    """
    product_key, config_dict, tw_product_dict = args

    try:
        # Import inside worker to avoid pickling issues
        from database.hybrid_matcher import HybridMatcher

        # Create matcher instance with config
        matcher = HybridMatcher(
            enable_llm=config_dict.get('enable_llm', False)
        )

        # Find matches for single product
        matches = matcher.find_matches(
            product_key=product_key,
            limit=config_dict.get('limit_per_product', 5),
            min_confidence=config_dict.get('min_confidence', 0.5),
            use_llm=config_dict.get('enable_llm', False)
        )

        # Return None if no matches
        if not matches:
            return None

        return (product_key, matches)

    except Exception as e:
        # Log error but don't fail entire batch
        logger.error(f"Error processing product {product_key}: {e}")
        return None


def transform_batch_results(
    batch_results: Dict[str, List[Dict[str, Any]]],
    tw_products_dict: Dict[str, Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Transform batch results from Dict[product_key, matches] to expected array format.

    Args:
        batch_results: Dictionary mapping product_key to list of matches
        tw_products_dict: Dictionary mapping product_key to full product object

    Returns:
        List of objects with 'thaiwatsadu_product' and 'matches' fields

    The transformation:
    1. Gets full Thai Watsadu product object for each product_key
    2. Ensures each match has retailer and product fields at top level
    3. Maps hybrid_score to similarity_score for compatibility
    4. Determines confidence level based on hybrid_score
    5. Preserves all hybrid-specific score fields for observability
    """
    transformed = []

    for product_key, matches in batch_results.items():
        # Get full Thai Watsadu product object
        tw_product = tw_products_dict.get(product_key)

        if not tw_product:
            logger.warning(f"Product key {product_key} not found in products dictionary, skipping")
            continue

        # Transform each match to ensure compatibility
        transformed_matches = []
        for match in matches:
            # Ensure match has required top-level fields
            transformed_match = match.copy()

            # Map hybrid_score to similarity_score if present
            if 'hybrid_score' in match and 'similarity_score' not in match:
                transformed_match['similarity_score'] = match['hybrid_score']

            # Determine confidence level based on score
            score = transformed_match.get('similarity_score', 0)
            if score >= 70:
                confidence = 'high'
            elif score >= 50:
                confidence = 'medium'
            else:
                confidence = 'low'

            if 'confidence' not in transformed_match:
                transformed_match['confidence'] = confidence

            # Ensure retailer and product fields exist at top level
            # (HybridMatcher should already provide these, but double-check)
            if 'retailer' not in transformed_match:
                logger.warning(f"Match for {product_key} missing 'retailer' field")

            if 'product' not in transformed_match:
                logger.warning(f"Match for {product_key} missing 'product' field")

            transformed_matches.append(transformed_match)

        # Create output object
        result_obj = {
            'thaiwatsadu_product': tw_product,
            'matches': transformed_matches
        }

        transformed.append(result_obj)

    logger.info(f"Transformed {len(transformed)} products with matches")

    return transformed


def _run_batch_parallel(
    product_keys: List[str],
    tw_products_dict: Dict[str, Dict[str, Any]],
    config_dict: Dict[str, Any],
    state_manager: StateManager,
    processed_product_ids: set,
    checkpoint_interval: int,
    num_workers: int
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Run batch matching in parallel using ProcessPoolExecutor.

    Args:
        product_keys: List of product keys to process
        tw_products_dict: Dictionary of Thai Watsadu product objects
        config_dict: Configuration dictionary for workers
        state_manager: StateManager for checkpoints
        processed_product_ids: Set of already processed product IDs
        checkpoint_interval: Save checkpoint every N products
        num_workers: Number of parallel workers

    Returns:
        Dictionary mapping product_key to matches
    """
    logger.info(f"Starting parallel processing with {num_workers} workers...")

    results = {}
    completed_count = 0
    reporter = ProgressReporter(total_items=len(product_keys))

    # Prepare work items (filter out already processed)
    work_items = []
    for product_key in product_keys:
        if product_key not in processed_product_ids:
            tw_product = tw_products_dict.get(product_key)
            if tw_product:
                work_items.append((product_key, config_dict, tw_product))

    logger.info(f"Processing {len(work_items)} products ({len(processed_product_ids)} already completed)")

    try:
        with ProcessPoolExecutor(max_workers=num_workers) as executor:
            # Submit all tasks
            future_to_key = {
                executor.submit(_process_single_product_hybrid, item): item[0]
                for item in work_items
            }

            # Process results as they complete
            for future in as_completed(future_to_key):
                product_key = future_to_key[future]

                try:
                    result = future.result()
                    if result:
                        key, matches = result
                        results[key] = matches
                        processed_product_ids.add(key)

                    completed_count += 1
                    reporter.update(completed_count)

                    # Print progress every 10 products
                    if completed_count % 10 == 0:
                        reporter.print_progress()

                    # Save checkpoint periodically
                    if completed_count % checkpoint_interval == 0:
                        state = MatchingState(
                            mode='hybrid',
                            config=config_dict,
                            progress={
                                'products_processed': len(processed_product_ids),
                                'total_products': len(product_keys)
                            },
                            processed_product_ids=list(processed_product_ids),
                            results=[{'product_key': k, 'matches': v} for k, v in results.items()]
                        )
                        state_manager.save_state(state)
                        logger.debug(f"Checkpoint saved ({completed_count} products)")

                except Exception as e:
                    logger.error(f"Error processing product {product_key}: {e}")
                    continue

    except KeyboardInterrupt:
        logger.warning("\nInterrupted by user. Saving checkpoint...")
        reporter.clear_progress_line()

        # Save checkpoint before exiting
        state = MatchingState(
            mode='hybrid',
            config=config_dict,
            progress={
                'products_processed': len(processed_product_ids),
                'total_products': len(product_keys)
            },
            processed_product_ids=list(processed_product_ids),
            results=[{'product_key': k, 'matches': v} for k, v in results.items()]
        )
        state_manager.save_state(state)
        logger.info("Progress saved. Resume with --resume flag.")
        raise

    reporter.print_final_summary()
    return results


def _run_batch_sequential(
    product_keys: List[str],
    tw_products_dict: Dict[str, Dict[str, Any]],
    config_dict: Dict[str, Any],
    state_manager: StateManager,
    processed_product_ids: set,
    checkpoint_interval: int
) -> Dict[str, List[Dict[str, Any]]]:
    """
    Run batch matching sequentially (single-threaded).

    Args:
        product_keys: List of product keys to process
        tw_products_dict: Dictionary of Thai Watsadu product objects
        config_dict: Configuration dictionary
        state_manager: StateManager for checkpoints
        processed_product_ids: Set of already processed product IDs
        checkpoint_interval: Save checkpoint every N products

    Returns:
        Dictionary mapping product_key to matches
    """
    logger.info("Starting sequential processing...")

    results = {}
    completed_count = 0
    reporter = ProgressReporter(total_items=len(product_keys))

    # Initialize matcher once (reuse for all products)
    matcher = HybridMatcher(enable_llm=config_dict.get('enable_llm', False))

    try:
        for product_key in product_keys:
            # Skip already processed
            if product_key in processed_product_ids:
                continue

            try:
                # Find matches for this product
                matches = matcher.find_matches(
                    product_key=product_key,
                    limit=config_dict.get('limit_per_product', 5),
                    min_confidence=config_dict.get('min_confidence', 0.5),
                    use_llm=config_dict.get('enable_llm', False)
                )

                if matches:
                    results[product_key] = matches

                processed_product_ids.add(product_key)
                completed_count += 1
                reporter.update(completed_count)

                # Print progress every 10 products
                if completed_count % 10 == 0:
                    reporter.print_progress()

                # Save checkpoint periodically
                if completed_count % checkpoint_interval == 0:
                    state = MatchingState(
                        mode='hybrid',
                        config=config_dict,
                        progress={
                            'products_processed': len(processed_product_ids),
                            'total_products': len(product_keys)
                        },
                        processed_product_ids=list(processed_product_ids),
                        results=[{'product_key': k, 'matches': v} for k, v in results.items()]
                    )
                    state_manager.save_state(state)
                    logger.debug(f"Checkpoint saved ({completed_count} products)")

            except Exception as e:
                logger.error(f"Error processing product {product_key}: {e}")
                continue

    except KeyboardInterrupt:
        logger.warning("\nInterrupted by user. Saving checkpoint...")
        reporter.clear_progress_line()

        # Save checkpoint before exiting
        state = MatchingState(
            mode='hybrid',
            config=config_dict,
            progress={
                'products_processed': len(processed_product_ids),
                'total_products': len(product_keys)
            },
            processed_product_ids=list(processed_product_ids),
            results=[{'product_key': k, 'matches': v} for k, v in results.items()]
        )
        state_manager.save_state(state)
        logger.info("Progress saved. Resume with --resume flag.")
        raise

    reporter.print_final_summary()
    return results


def run_batch_matching(
    limit_per_product: int = 5,
    min_confidence: float = None,
    use_llm: bool = False,
    max_products: int = None,
    output_file: str = None,
    verbose: bool = False,
    parallel_workers: int = None,
    enable_resume: bool = True,
    force_resume: bool = False,
    enable_incremental: bool = True,
    checkpoint_interval: int = None,
    sequential: bool = False
) -> str:
    """
    Run batch hybrid matching for all Thai Watsadu products with advanced features.

    Features:
    - Parallel processing: Multi-worker processing using ProcessPoolExecutor
    - Checkpoint/Resume: Save progress periodically, resume from interruptions
    - Incremental processing: Only process changed/new products
    - Real-time progress: ETA, throughput metrics, progress bar

    Args:
        limit_per_product: Maximum number of matches to return per product
        min_confidence: Minimum confidence threshold (uses config default if None)
        use_llm: Enable LLM validation for uncertain matches
        max_products: Limit number of products to process (for testing)
        output_file: Path to save results
        verbose: Enable verbose logging
        parallel_workers: Number of parallel workers (None = CPU count, 0 = sequential)
        enable_resume: Enable checkpoint/resume functionality
        force_resume: Force resume from checkpoint (skip prompt)
        enable_incremental: Enable incremental processing (only changed products)
        checkpoint_interval: Save checkpoint every N products (None = use config)
        sequential: Force sequential processing (overrides parallel_workers)

    Returns:
        str: Path to output file

    Raises:
        Exception: If matching or file operations fail
        KeyboardInterrupt: If user interrupts (checkpoint saved automatically)
    """
    if verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Set defaults from config
    if checkpoint_interval is None:
        checkpoint_interval = DatabaseConfig.BATCH_CHECKPOINT_INTERVAL

    if parallel_workers is None and not sequential:
        parallel_workers = DatabaseConfig.BATCH_PARALLEL_WORKERS

    if min_confidence is None:
        min_confidence = MINIMUM_CONFIDENCE_THRESHOLD / 100.0

    # Load Thai Watsadu products
    logger.info("Loading Thai Watsadu products...")
    product_keys, tw_products_dict = load_thaiwatsadu_products()

    # Initialize state manager
    state_dir = project_root / "apps" / "output" / ".matching_state"
    state_manager = StateManager(state_dir=str(state_dir), mode='hybrid')

    # Check for existing state (resume capability)
    processed_product_ids = set()
    batch_results = {}

    if enable_resume and state_manager.has_state():
        if force_resume:
            should_resume = True
        else:
            state_info = state_manager.get_state_info()
            progress = state_info.get('progress', {})
            logger.info("=" * 80)
            logger.info("Found existing checkpoint:")
            logger.info(f"  Progress: {progress.get('products_processed', 0)}/{progress.get('total_products', 0)} products")
            logger.info(f"  Timestamp: {state_info.get('timestamp', 'unknown')}")
            logger.info("=" * 80)

            response = input("Resume from checkpoint? (y/n): ").strip().lower()
            should_resume = response == 'y'

        if should_resume:
            logger.info("Loading state from checkpoint...")
            state = state_manager.load_state()
            if state:
                processed_product_ids = set(state.processed_product_ids)
                # Rebuild batch_results from state
                for result_obj in state.results:
                    pk = result_obj.get('product_key')
                    matches = result_obj.get('matches', [])
                    if pk and matches:
                        batch_results[pk] = matches
                logger.info(f"Resumed: {len(processed_product_ids)} products already processed")

    # Incremental processing: detect changed products
    products_to_process = product_keys
    if enable_incremental and not processed_product_ids:  # Only on fresh run
        logger.info("Incremental mode: Detecting changed products...")
        hash_file = str(state_dir / "product_hashes_hybrid.json")

        # Build list of current products for change detection
        current_products = [tw_products_dict[pk] for pk in product_keys if pk in tw_products_dict]

        changed_keys = detect_changed_products(
            current_products=current_products,
            hash_file=hash_file,
            ttl_seconds=DatabaseConfig.BATCH_INCREMENTAL_TTL
        )

        if changed_keys:
            products_to_process = changed_keys
            unchanged_count = len(product_keys) - len(changed_keys)
            logger.info(f"Incremental mode: Processing {len(changed_keys)} changed products ({unchanged_count} unchanged)")

    # Limit products if specified (for testing)
    if max_products:
        products_to_process = products_to_process[:max_products]
        logger.info(f"Limited to first {max_products} products for testing")

    # Build config dictionary for workers
    config_dict = {
        'limit_per_product': limit_per_product,
        'min_confidence': min_confidence,
        'enable_llm': use_llm,
    }

    # Log processing parameters
    logger.info("=" * 80)
    logger.info("Batch Processing Parameters:")
    logger.info(f"  Total products: {len(products_to_process)}")
    logger.info(f"  Already processed: {len(processed_product_ids)}")
    logger.info(f"  Limit per product: {limit_per_product}")
    logger.info(f"  Minimum confidence: {min_confidence}")
    logger.info(f"  Use LLM: {use_llm}")
    logger.info(f"  Parallel workers: {parallel_workers if not sequential else 'sequential'}")
    logger.info(f"  Checkpoint interval: {checkpoint_interval}")
    logger.info(f"  Incremental mode: {enable_incremental}")
    logger.info(f"  Output file: {output_file}")
    logger.info("=" * 80)

    # Run batch matching (parallel or sequential)
    if sequential or parallel_workers == 0:
        new_results = _run_batch_sequential(
            product_keys=products_to_process,
            tw_products_dict=tw_products_dict,
            config_dict=config_dict,
            state_manager=state_manager,
            processed_product_ids=processed_product_ids,
            checkpoint_interval=checkpoint_interval
        )
    else:
        new_results = _run_batch_parallel(
            product_keys=products_to_process,
            tw_products_dict=tw_products_dict,
            config_dict=config_dict,
            state_manager=state_manager,
            processed_product_ids=processed_product_ids,
            checkpoint_interval=checkpoint_interval,
            num_workers=parallel_workers
        )

    # Merge new results with existing results (from resume)
    batch_results.update(new_results)

    # Transform results to expected format
    logger.info("Transforming batch results...")
    transformed_results = transform_batch_results(batch_results, tw_products_dict)

    # Calculate summary statistics
    total_matches = sum(len(r['matches']) for r in transformed_results)
    avg_matches = total_matches / len(transformed_results) if transformed_results else 0

    logger.info("=" * 80)
    logger.info("Batch Processing Summary:")
    logger.info(f"  Products processed: {len(transformed_results)}")
    logger.info(f"  Total matches: {total_matches}")
    logger.info(f"  Average matches per product: {avg_matches:.2f}")
    logger.info("=" * 80)

    # Update product hashes for incremental mode
    if enable_incremental:
        logger.info("Updating product hashes for incremental processing...")
        hash_file = str(state_dir / "product_hashes_hybrid.json")
        all_products = [tw_products_dict[pk] for pk in product_keys if pk in tw_products_dict]
        update_product_hashes(all_products, hash_file)

    # Clear checkpoint state on successful completion
    if enable_resume:
        logger.info("Clearing checkpoint state...")
        state_manager.clear_state()

    # Save results to output file
    logger.info(f"Saving results to {output_file}...")
    output_path = Path(output_file)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(transformed_results, f, ensure_ascii=False, indent=2)

    logger.info(f"Results saved successfully to {output_file}")

    return output_file


def main() -> int:
    """
    Main function for CLI usage.

    Returns:
        int: Exit code (0 for success, 1 for error)
    """
    parser = argparse.ArgumentParser(
        description='Batch hybrid matcher for Thai Watsadu products',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Hybrid mode (vector + fuzzy, no LLM)
  %(prog)s --mode hybrid --verbose

  # Hybrid-LLM mode (vector + fuzzy + LLM validation)
  %(prog)s --mode hybrid-llm --use-llm --verbose

  # Test with limited products
  %(prog)s --max-products 10 --verbose

  # Custom output file
  %(prog)s --output custom_matches.json
        """
    )

    parser.add_argument(
        '--limit-per-product',
        type=int,
        default=5,
        help='Maximum number of matches to return per product (default: 5)'
    )

    parser.add_argument(
        '--min-confidence',
        type=float,
        default=None,
        help='Minimum confidence threshold (0-1, default: from config)'
    )

    parser.add_argument(
        '--use-llm',
        action='store_true',
        help='Enable LLM validation for uncertain matches'
    )

    parser.add_argument(
        '--max-products',
        type=int,
        default=None,
        help='Limit number of products to process (for testing)'
    )

    parser.add_argument(
        '--output',
        type=str,
        default=None,
        help='Output file path (default: auto-determined based on mode)'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    parser.add_argument(
        '--mode',
        type=str,
        choices=['hybrid', 'hybrid-llm'],
        default='hybrid',
        help='Matching mode (determines output filename if --output not specified)'
    )

    # Parallel processing arguments
    parser.add_argument(
        '--workers',
        type=int,
        default=None,
        help='Number of parallel workers (default: from config, 0 = sequential)'
    )

    parser.add_argument(
        '--sequential',
        action='store_true',
        help='Force sequential processing (for debugging)'
    )

    # Checkpoint/Resume arguments
    parser.add_argument(
        '--resume',
        action='store_true',
        help='Resume from previous checkpoint if available'
    )

    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Start fresh, ignore checkpoints'
    )

    parser.add_argument(
        '--checkpoint-interval',
        type=int,
        default=None,
        help='Save checkpoint every N products (default: from config)'
    )

    # Incremental processing arguments
    parser.add_argument(
        '--incremental',
        action='store_true',
        default=True,
        help='Enable incremental processing (only changed products, default: enabled)'
    )

    parser.add_argument(
        '--no-incremental',
        action='store_true',
        help='Process all products (disable incremental)'
    )

    # State management arguments
    parser.add_argument(
        '--clear-state',
        action='store_true',
        help='Clear all saved state and exit'
    )

    args = parser.parse_args()

    # Handle --clear-state
    if args.clear_state:
        state_dir = project_root / "apps" / "output" / ".matching_state"
        state_manager = StateManager(state_dir=str(state_dir), mode='hybrid')
        deleted_count = state_manager.clear_state()
        print(f"Cleared {deleted_count} state file(s)")
        return 0

    # Validate mutually exclusive arguments
    if args.resume and args.no_resume:
        parser.error("--resume and --no-resume are mutually exclusive")

    if args.incremental and args.no_incremental:
        parser.error("--incremental and --no-incremental are mutually exclusive")

    # Determine output filename based on mode if not specified
    if args.output is None:
        output_dir = project_root / "apps" / "output"
        if args.mode == 'hybrid-llm':
            args.output = str(output_dir / "hybrid_llm_matches.json")
        else:
            args.output = str(output_dir / "hybrid_matches.json")

    # Set use_llm based on mode if not explicitly set
    if args.mode == 'hybrid-llm' and not args.use_llm:
        args.use_llm = True

    # Determine resume/incremental settings
    enable_resume = not args.no_resume
    force_resume = args.resume
    enable_incremental = not args.no_incremental

    try:
        output_file = run_batch_matching(
            limit_per_product=args.limit_per_product,
            min_confidence=args.min_confidence,
            use_llm=args.use_llm,
            max_products=args.max_products,
            output_file=args.output,
            verbose=args.verbose,
            parallel_workers=args.workers,
            enable_resume=enable_resume,
            force_resume=force_resume,
            enable_incremental=enable_incremental,
            checkpoint_interval=args.checkpoint_interval,
            sequential=args.sequential
        )

        print(f"\n{'=' * 80}")
        print(f"✓ Batch matching completed successfully!")
        print(f"  Output file: {output_file}")
        print(f"{'=' * 80}\n")

        return 0

    except Exception as e:
        logger.error(f"Batch matching failed: {e}", exc_info=True)
        print(f"\n{'=' * 80}")
        print(f"✗ Batch matching failed: {e}")
        print(f"{'=' * 80}\n")
        return 1


if __name__ == '__main__':
    sys.exit(main())
