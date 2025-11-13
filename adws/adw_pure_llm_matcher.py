#!/usr/bin/env python3
"""
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "rich>=13.0.0",
#   "python-dotenv>=1.0.0",
#   "rapidfuzz>=3.0.0",
#   "pydantic>=2.0.0",
#   "anthropic>=0.25.0",
# ]
# ///

ADW: Pure LLM Product Matcher (Local Files Only - Three-Mode Workflow)

This script performs product matching using pure LLM-based validation without:
- Fuzzy matching pre-filtering
- Vector search/Supabase queries
- External LLM API calls (Gemini/OpenRouter)

**Three-Mode Workflow:**

1. **--auto Mode (Fully Automated - RECOMMENDED):**
   - Automatically processes all batches end-to-end using Claude Code
   - No manual intervention required
   - Calls Claude Code programmatically for each batch validation
   - Extracts JSON validation from Claude's response
   - Continues to next batch automatically
   - Saves all outputs to agents/{adw_id}/ for observability
   - Resume-safe: Can restart from last checkpoint if interrupted

2. **--prepare Mode (Manual Batch Prompt Output):**
   - Loads products and prepares batches
   - Outputs ONE batch prompt with clear START/END markers
   - Prints validation request message with expected JSON format
   - Exits cleanly and waits for Claude's response in the conversation
   - Saves batch state to checkpoint for resume

3. **--process Mode (Manual Validation Processing):**
   - Accepts validation JSON via `--validation-json` argument
   - Loads checkpoint and validates against expected batch
   - Processes validation and saves results
   - Automatically transitions to prepare next batch if more batches remain
   - Outputs next batch prompt OR final summary if complete

**Benefits:**
- **Auto mode**: Zero manual intervention, fully automated processing
- **Manual modes**: Eliminates stdin input complexity (no Ctrl+D, no paste errors)
- Better error handling (validate JSON before processing)
- Clearer separation of concerns (auto vs prepare vs process)
- Checkpoint-based resume (safe against interruptions)
- Full observability via agents/{adw_id}/ outputs

Configuration:
- BATCH_SIZE: Products to validate at once (default: 10)
- MAX_PRODUCTS: Total products to process (default: 1000)
- MAX_COMPETITOR_PRODUCTS: Max products per retailer (default: None = all)
- CANDIDATES_PER_PRODUCT: Candidates shown per product (default: 20)
- USE_BRAND_FILTERING: Enable brand/category/price filtering (default: True)
- USE_GROUND_TRUTH: Only process products in ground truth (default: True)

Example Usage:
    # RECOMMENDED: Fully automated mode (no manual intervention)
    uv run adws/adw_pure_llm_matcher.py --auto

    # Auto mode with specific retailers
    uv run adws/adw_pure_llm_matcher.py --auto --retailers HomePro DoHome

    # Auto mode with competitor product limit (1000 products per retailer)
    uv run adws/adw_pure_llm_matcher.py --auto --retailers HomePro --competitor-limit 1000

    # Auto mode starting from specific batch (resume)
    uv run adws/adw_pure_llm_matcher.py --auto --batch-num 5

    # Manual mode workflow:
    # Step 1: Prepare first batch
    uv run adws/adw_pure_llm_matcher.py --prepare

    # Step 2: (Claude validates and provides JSON)

    # Step 3: Process validation and auto-prepare next batch
    uv run adws/adw_pure_llm_matcher.py --process --validation-json '{
      "batch_results": [...]
    }'

    # Repeat step 3 until all batches complete

    # Compare results with ground truth
    python3 apps/test_script/compare_matches.py \\
        --input apps/output/pure_llm_matches.json \\
        --retailers HomePro \\
        --verbose

Output Format:
    Compatible with hybrid_llm format:
    [
        {
            "thaiwatsadu_product": {...full product object...},
            "matches": [
                {
                    "product_key": "xyz789",
                    "name": "...",
                    "retailer": "HomePro",
                    "url": "...",
                    "hybrid_score": 85.0,
                    "confidence_score": 85.0,
                    "claude_reasoning": "...",
                    "claude_validated": true
                }
            ]
        }
    ]

Checkpoint Format:
    {
        "processed_indices": [0, 1, 2],
        "results": [...],
        "current_batch_num": 0,
        "current_batch_data": [...],
        "total_batches": 10,
        "mode": "prepare",
        "retailers": ["HomePro", "DoHome"]
    }
"""

import argparse
import json
import sys
import os
import random
import re
import time
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rapidfuzz import fuzz
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import multi-stage matching modules
sys.path.insert(0, str(Path(__file__).parent.parent))
from apps.matching.multi_stage_matcher import (
    get_candidates_multi_stage,
    get_stage_statistics,
)

# Import agent module for Claude Code execution
from adws.adw_modules.agent import (
    prompt_claude_code,
    AgentPromptRequest,
    generate_short_id,
)

console = Console()

# Configuration
BATCH_SIZE = 10  # Products to validate at once
MAX_PRODUCTS = 1000  # Total products to process
MAX_COMPETITOR_PRODUCTS = None  # Max competitor products per retailer (None = all)
CANDIDATES_PER_PRODUCT = 20  # Candidates shown per product
OUTPUT_FILE = "apps/output/pure_llm_matches.json"
CHECKPOINT_FILE = "apps/output/.pure_llm_matcher_checkpoint.json"
USE_BRAND_FILTERING = True  # Set to False for pure random candidate selection
USE_MULTI_STAGE = True  # Enable multi-stage progressive relaxation
USE_GROUND_TRUTH = True  # Only process products in ground truth
PRICE_TOLERANCE = 0.3  # ±30% price range for candidate filtering (legacy, overridden by multi-stage)

# Global caches for product lookups
thai_products_cache = {}  # product_key -> product dict
competitor_products_cache = {}  # product_key -> product dict

# Project root
PROJECT_ROOT = Path(__file__).parent.parent


def load_products_from_json(file_path: str) -> List[Dict]:
    """
    Load products from local JSON file.

    Args:
        file_path: Path to JSON file

    Returns:
        List of product dictionaries

    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file is not valid JSON
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"Product file not found: {file_path}")

    with open(path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Handle both list and dict formats
    if isinstance(data, list):
        return data
    elif isinstance(data, dict) and 'products' in data:
        return data['products']
    else:
        console.print(f"[yellow]Warning: Unexpected JSON format in {file_path}[/yellow]")
        return []


def load_thai_products(limit: int = 100, start_index: int = 0) -> List[Dict]:
    """
    Load Thai Watsadu products from local JSON file.

    Supports ground truth filtering to only process products with known matches.

    Args:
        limit: Maximum number of products to load
        start_index: Starting index for product selection (for pagination)

    Returns:
        List of Thai Watsadu product dictionaries
    """
    global thai_products_cache

    console.print("[cyan]Loading Thai Watsadu products from local JSON...[/cyan]")

    # Load all Thai products
    thai_file = PROJECT_ROOT / "apps/product_master/thaiwatsadu_products_filtered.json"
    all_products = load_products_from_json(str(thai_file))

    console.print(f"[cyan]Loaded {len(all_products)} total Thai Watsadu products[/cyan]")

    # Cache all products for lookup
    for product in all_products:
        thai_products_cache[product['product_key']] = product

    # Filter by ground truth if enabled
    if USE_GROUND_TRUTH:
        gt_file = PROJECT_ROOT / "apps/test_awnser/ground_truth_cleaned.json"
        if not gt_file.exists():
            console.print("[yellow]Warning: Ground truth file not found, using all products[/yellow]")
            # Apply start_index and limit
            end_index = min(start_index + limit, len(all_products))
            return all_products[start_index:end_index]

        # Load ground truth
        with open(gt_file, 'r', encoding='utf-8') as f:
            ground_truth = json.load(f)

        # Extract Thai Watsadu URLs from ground truth
        tw_urls = set()
        for item in ground_truth:
            if item.get('retailer') == 'ThaiWatsadu':
                url = item.get('url', '')
                if url:
                    tw_urls.add(url)

        console.print(f"[cyan]Found {len(tw_urls)} Thai Watsadu products in ground truth[/cyan]")

        # Filter products by ground truth URLs
        filtered_products = [p for p in all_products if p.get('url', '') in tw_urls]
        console.print(f"[cyan]Ground truth filtered: {len(filtered_products)} products[/cyan]")

        # Apply start_index and limit to filtered products
        end_index = min(start_index + limit, len(filtered_products))
        final_products = filtered_products[start_index:end_index]

        console.print(f"[green]✓ Selected {len(final_products)} products (index {start_index} to {end_index-1})[/green]\n")

        return final_products
    else:
        console.print(f"[green]✓ Using all products (ground truth filtering disabled)[/green]")
        # Apply start_index and limit
        end_index = min(start_index + limit, len(all_products))
        return all_products[start_index:end_index]


def load_competitor_products(retailers: Optional[List[str]] = None, limit: Optional[int] = None) -> Dict[str, List[Dict]]:
    """
    Load competitor products from local JSON files.

    Args:
        retailers: Optional list of retailer names to filter (e.g., ['HomePro', 'DoHome'])
                  If None, loads all retailers
        limit: Optional maximum number of products to load per retailer
              If None, loads all products

    Returns:
        Dictionary mapping retailer name to list of products
    """
    global competitor_products_cache

    console.print("[cyan]Loading competitor products from local JSON...[/cyan]")

    # Map retailer names to file names
    retailer_files = {
        'HomePro': 'homepro_products_filtered.json',
        'DoHome': 'dohome_products.json',
        'Boonthavorn': 'boonthavorn_products.json',
        'GlobalHouse': 'globalhouse_products.json',
        'MegaHome': 'megahome_products.json',
    }

    # Filter by specified retailers if provided
    if retailers:
        retailer_files = {k: v for k, v in retailer_files.items() if k in retailers}

    competitor_data = {}
    total_products = 0
    total_available = 0

    for retailer, filename in retailer_files.items():
        file_path = PROJECT_ROOT / "apps/product_master" / filename
        try:
            all_products = load_products_from_json(str(file_path))
            total_available += len(all_products)

            # Apply limit if specified
            if limit is not None:
                products = all_products[:limit]
                console.print(f"  ✓ {retailer}: {len(products)} products (limited from {len(all_products)})")
            else:
                products = all_products
                console.print(f"  ✓ {retailer}: {len(products)} products")

            competitor_data[retailer] = products
            total_products += len(products)

            # Cache products for lookup
            for product in products:
                competitor_products_cache[product['product_key']] = product

        except FileNotFoundError:
            console.print(f"  [yellow]⚠ {retailer}: File not found ({filename})[/yellow]")
        except Exception as e:
            console.print(f"  [red]✗ {retailer}: Error loading ({e})[/red]")

    if limit is not None:
        console.print(f"[green]✓ Loaded {total_products} competitor products from {len(competitor_data)} retailers (limited from {total_available} available)[/green]\n")
    else:
        console.print(f"[green]✓ Loaded {total_products} total competitor products from {len(competitor_data)} retailers[/green]\n")

    return competitor_data


def get_candidates_by_brand(
    thai_product: Dict,
    competitor_products: Dict[str, List[Dict]],
    limit: int = 50
) -> List[Dict]:
    """
    Filter candidates by brand, category, and price (no fuzzy/vector scoring).

    This provides basic pre-filtering without using fuzzy matching scores or vector embeddings.

    Args:
        thai_product: Thai Watsadu product dict
        competitor_products: Dict mapping retailer to product list
        limit: Maximum number of candidates to return

    Returns:
        List of candidate product dicts with retailer field added
    """
    candidates = []

    thai_brand = thai_product.get('brand', '').lower().strip()
    thai_category = thai_product.get('category', '').lower().strip()
    thai_price = thai_product.get('current_price', 0)

    # Price range (±30% tolerance)
    min_price = thai_price * (1 - PRICE_TOLERANCE)
    max_price = thai_price * (1 + PRICE_TOLERANCE)

    for retailer, products in competitor_products.items():
        for product in products:
            # Filter by brand (exact or fuzzy match)
            prod_brand = product.get('brand', '').lower().strip()
            if not prod_brand or not thai_brand:
                continue  # Skip if no brand info

            # Simple brand matching (allow for variations like "ECO DOOR" vs "ECO-DOOR")
            brand_similarity = fuzz.ratio(thai_brand, prod_brand)
            if brand_similarity < 70:  # 70% similarity threshold
                continue

            # Filter by category (exact match only)
            prod_category = product.get('category', '').lower().strip()
            if prod_category and thai_category and prod_category != thai_category:
                continue

            # Filter by price range
            prod_price = product.get('current_price', 0)
            if prod_price > 0 and thai_price > 0:
                if prod_price < min_price or prod_price > max_price:
                    continue

            # Add retailer field for display
            product_copy = product.copy()
            product_copy['retailer'] = retailer
            candidates.append(product_copy)

            if len(candidates) >= limit:
                break

        if len(candidates) >= limit:
            break

    return candidates[:limit]


def get_all_candidates(
    thai_product: Dict,
    competitor_products: Dict[str, List[Dict]],
    limit: int = 100
) -> List[Dict]:
    """
    Return random sample of competitor products (no filtering).

    Use this for "pure LLM" mode with no pre-filtering heuristics.

    Args:
        thai_product: Thai Watsadu product dict (unused, for API consistency)
        competitor_products: Dict mapping retailer to product list
        limit: Maximum number of candidates to return

    Returns:
        List of random candidate product dicts with retailer field added
    """
    all_products = []

    # Collect all competitor products
    for retailer, products in competitor_products.items():
        for product in products:
            product_copy = product.copy()
            product_copy['retailer'] = retailer
            all_products.append(product_copy)

    # Random sample
    if len(all_products) > limit:
        candidates = random.sample(all_products, limit)
    else:
        candidates = all_products

    return candidates


def format_batch_for_claude(batch_data: List[Dict], retailers: Optional[List[str]] = None) -> str:
    """
    Format products in markdown for Claude validation.

    Args:
        batch_data: List of dicts with keys: index, thai_product, candidates
        retailers: Optional list of selected retailers (None = all retailers)

    Returns:
        Formatted markdown string
    """
    output = "# Product Matching Validation Batch\n\n"

    # Configuration summary header
    output += "## Configuration\n\n"
    output += f"- **Matching Mode:** Multi-stage progressive matching\n"
    output += f"- **Stage 1 (Strict):** Exact brand (100%) + product type match + model similarity\n"
    output += f"- **Stage 2 (Moderate):** High brand (85%+) + product type match + partial model\n"
    output += f"- **Stage 3 (Relaxed):** Fuzzy brand (75%+) + product type match\n"
    output += f"- **Stage 4 (Fallback):** Loose brand (60%+) only\n"
    output += f"- **No Emergency Stage:** Empty results if all stages fail\n"

    # Show selected retailers or all
    if retailers:
        output += f"- **Retailers Searched:** {', '.join(retailers)}\n"
    else:
        output += f"- **Retailers Searched:** HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome (All)\n"
    output += f"- **Candidates per Product:** Up to {CANDIDATES_PER_PRODUCT}\n"
    output += "\n---\n\n"

    output += "**Task:** Validate if these products are truly the same product, not just similar.\n\n"
    output += "**Important:** This is pure LLM matching with NO fuzzy/vector scores. YOU must decide based on:\n"
    output += "- Same brand (accounting for naming variations)\n"
    output += "- Same model/SKU (not just similar products from same brand)\n"
    output += "- Compatible specifications (size, type, features)\n"
    output += "- Thai naming conventions (unit variations, color variants, etc.)\n"
    output += "- Visual similarity (compare product images if available)\n\n"
    output += "For each candidate, determine:\n"
    output += "1. **Is it a valid match?** (yes/no) - Same product, not just similar\n"
    output += "2. **Confidence level** (0.0-1.0) - How certain are you?\n"
    output += "3. **Brief reasoning** - Key factors in your decision (include URL/model/dimensions)\n\n"
    output += "---\n\n"

    for i, item in enumerate(batch_data, 1):
        thai_prod = item['thai_product']
        candidates = item['candidates']

        output += f"## Product {i}: {thai_prod['name']}\n\n"
        output += f"**Key:** `{thai_prod['product_key']}`\n"
        output += f"**Brand:** {thai_prod.get('brand', 'N/A')}\n"
        output += f"**Category:** {thai_prod.get('category', 'N/A')}\n"
        output += f"**Price:** ฿{thai_prod.get('current_price', 'N/A')}\n"
        output += f"**Retailer:** {thai_prod.get('retailer', 'Thai Watsadu')}\n"
        output += f"**Model:** {thai_prod.get('model', 'N/A')}\n"
        output += f"**Dimensions:** {thai_prod.get('dimensions', 'N/A')}\n"
        output += f"**Material:** {thai_prod.get('material', 'N/A')}\n"
        output += f"**Color:** {thai_prod.get('color', 'N/A')}\n"

        # URL
        product_url = thai_prod.get('product_url', thai_prod.get('url', 'N/A'))
        output += f"**URL:** {product_url}\n"

        # Description snippet
        description = thai_prod.get('description', '')
        if description:
            desc_snippet = description[:100] + '...' if len(description) > 100 else description
            output += f"**Description:** {desc_snippet}\n"

        output += f"\n**Candidate Matches ({len(candidates)} total):**\n"
        output += f"*Candidates selected using multi-stage progressive matching (see Configuration above)*\n\n"

        if not candidates:
            output += "*No candidates found*\n\n"
        else:
            for j, cand in enumerate(candidates, 1):
                output += f"### Candidate {j}\n"
                output += f"- **Name:** {cand.get('name', 'N/A')}\n"
                output += f"- **Key:** `{cand.get('product_key', 'N/A')}`\n"
                output += f"- **Brand:** {cand.get('brand', 'N/A')}\n"
                output += f"- **Price:** ฿{cand.get('current_price', 'N/A')}\n"
                output += f"- **Retailer:** {cand.get('retailer', 'N/A')}\n"
                output += f"- **Model:** {cand.get('model', 'N/A')}\n"
                output += f"- **Dimensions:** {cand.get('dimensions', 'N/A')}\n"
                output += f"- **Material:** {cand.get('material', 'N/A')}\n"
                output += f"- **Color:** {cand.get('color', 'N/A')}\n"

                # Matching metadata (if available)
                matching_stage = cand.get('_matching_stage', 'Unknown')
                brand_score = cand.get('_brand_score', 0)
                model_score = cand.get('_model_score', 0)
                output += f"- **Matching Stage:** {matching_stage}\n"
                output += f"- **Brand Score:** {brand_score}%"
                if brand_score == 100:
                    output += " (exact match)\n"
                else:
                    output += f"\n"
                if model_score > 0:
                    output += f"- **Model Match:** {model_score}%"
                    if model_score == 100:
                        output += " (exact)\n"
                    else:
                        output += " (partial)\n"

                # URL
                cand_url = cand.get('product_url', cand.get('url', 'N/A'))
                output += f"- **URL:** {cand_url}\n"

                # Description snippet
                cand_description = cand.get('description', '')
                if cand_description:
                    cand_desc_snippet = cand_description[:100] + '...' if len(cand_description) > 100 else cand_description
                    output += f"- **Description:** {cand_desc_snippet}\n"

                output += "\n"

        output += "---\n\n"

    # Add explicit JSON response format instructions
    output += "\n## Response Format\n\n"
    output += "**IMPORTANT:** Respond with ONLY a valid JSON object in the following format:\n\n"
    output += "```json\n"
    output += "{\n"
    output += "  \"batch_results\": [\n"
    output += "    {\n"
    output += "      \"product_index\": 0,\n"
    output += "      \"product_key\": \"abc123\",\n"
    output += "      \"product_name\": \"Product name\",\n"
    output += "      \"product_url\": \"https://example.com/product\",\n"
    output += "      \"validated_matches\": [\n"
    output += "        {\n"
    output += "          \"candidate_key\": \"xyz789\",\n"
    output += "          \"candidate_name\": \"Candidate product name\",\n"
    output += "          \"candidate_url\": \"https://example.com/candidate\",\n"
    output += "          \"retailer\": \"HomePro\",\n"
    output += "          \"is_match\": true,\n"
    output += "          \"confidence\": 0.85,\n"
    output += "          \"reasoning\": \"Same brand/model/dimensions. Use URL/retailer/model fields to verify.\"\n"
    output += "        }\n"
    output += "      ]\n"
    output += "    }\n"
    output += "  ]\n"
    output += "}\n"
    output += "```\n\n"
    output += "**Notes:**\n"
    output += "- Use the URL, retailer, model, dimensions, material, and description fields in your validation reasoning\n"
    output += "- Only include matches where `is_match: true` (omit non-matches)\n"
    output += "- Confidence should be between 0.0 (uncertain) and 1.0 (very certain)\n"
    output += "- The response must be valid JSON only - no additional text or explanations\n"

    return output


def load_checkpoint() -> Dict:
    """
    Load progress checkpoint.

    Returns:
        Dict with keys: processed_indices, results, current_batch_num,
                       current_batch_data, total_batches, mode, retailers
    """
    checkpoint_path = Path(CHECKPOINT_FILE)
    if checkpoint_path.exists():
        with open(checkpoint_path, 'r', encoding='utf-8') as f:
            checkpoint = json.load(f)
            # Ensure new fields exist (backward compatibility)
            if 'current_batch_num' not in checkpoint:
                checkpoint['current_batch_num'] = 0
            if 'current_batch_data' not in checkpoint:
                checkpoint['current_batch_data'] = []
            if 'total_batches' not in checkpoint:
                checkpoint['total_batches'] = 0
            if 'mode' not in checkpoint:
                checkpoint['mode'] = 'prepare'
            if 'retailers' not in checkpoint:
                checkpoint['retailers'] = None
            return checkpoint
    return {
        'processed_indices': [],
        'results': [],
        'current_batch_num': 0,
        'current_batch_data': [],
        'total_batches': 0,
        'mode': 'prepare',
        'retailers': None
    }


def save_checkpoint(checkpoint_data: Dict):
    """
    Save progress checkpoint.

    Args:
        checkpoint_data: Dict with keys: processed_indices, results,
                        current_batch_num, current_batch_data, total_batches, mode
    """
    checkpoint_path = Path(CHECKPOINT_FILE)
    checkpoint_path.parent.mkdir(exist_ok=True)
    with open(checkpoint_path, 'w', encoding='utf-8') as f:
        json.dump(checkpoint_data, f, ensure_ascii=False, indent=2)


def get_product_by_key(product_key: str) -> Optional[Dict]:
    """
    Search product cache (Thai + competitors) by product_key.

    Args:
        product_key: Product key to search for

    Returns:
        Product dict or None if not found
    """
    # Check Thai products cache
    if product_key in thai_products_cache:
        return thai_products_cache[product_key]

    # Check competitor products cache
    if product_key in competitor_products_cache:
        return competitor_products_cache[product_key]

    return None


def prepare_batch(
    batch_num: int,
    thai_products: List[Dict],
    competitor_products: Dict[str, List[Dict]],
    checkpoint: Dict,
    retailers: Optional[List[str]] = None
) -> Tuple[List[Dict], Dict]:
    """
    Prepare a batch for validation.

    Args:
        batch_num: Batch number (0-indexed)
        thai_products: List of all Thai products
        competitor_products: Dict mapping retailer to product list
        checkpoint: Current checkpoint data
        retailers: Optional list of selected retailers

    Returns:
        Tuple of (batch_data, stage_stats)
    """
    processed_indices = set(checkpoint['processed_indices'])

    # Filter out already processed products
    products_to_process = [
        (i, p) for i, p in enumerate(thai_products)
        if i not in processed_indices
    ]

    # Calculate batch range
    start_idx = batch_num * BATCH_SIZE
    end_idx = min(start_idx + BATCH_SIZE, len(products_to_process))

    if start_idx >= len(products_to_process):
        raise ValueError(f"Batch {batch_num} is out of range (only {len(products_to_process)} products to process)")

    batch = products_to_process[start_idx:end_idx]

    # Prepare batch data with candidates
    batch_data = []
    stage_stats = {'total_products': 0, 'stages_used': {}}

    for prod_idx, thai_prod in batch:
        # Get candidates based on filtering mode
        if USE_MULTI_STAGE and USE_BRAND_FILTERING:
            # Use multi-stage progressive relaxation
            candidates, final_stage, stage_metrics = get_candidates_multi_stage(
                thai_prod,
                competitor_products,
                min_candidates=5,
                max_candidates=CANDIDATES_PER_PRODUCT,
                enable_logging=False
            )
            stage_stats['total_products'] += 1
            stage_stats['stages_used'][final_stage] = stage_stats['stages_used'].get(final_stage, 0) + 1
        elif USE_BRAND_FILTERING:
            # Use legacy single-stage filtering
            candidates = get_candidates_by_brand(
                thai_prod,
                competitor_products,
                limit=CANDIDATES_PER_PRODUCT
            )
        else:
            # Random sampling fallback
            candidates = get_all_candidates(
                thai_prod,
                competitor_products,
                limit=CANDIDATES_PER_PRODUCT
            )

        batch_data.append({
            'index': prod_idx,
            'thai_product': thai_prod,
            'candidates': candidates
        })

    return batch_data, stage_stats


def output_batch_prompt(
    batch_data: List[Dict],
    batch_num: int,
    total_batches: int,
    retailers: Optional[List[str]] = None
) -> str:
    """
    Output batch prompt with clear START/END markers.

    Args:
        batch_data: Batch data with candidates
        batch_num: Current batch number (0-indexed)
        total_batches: Total number of batches
        retailers: Optional list of selected retailers

    Returns:
        Formatted prompt string
    """
    # Save prompt to file
    prompt_dir = PROJECT_ROOT / "apps/output/.claude_prompts"
    prompt_dir.mkdir(parents=True, exist_ok=True)
    prompt_file = prompt_dir / f"pure_llm_batch_{batch_num+1:03d}.md"

    # Format batch
    batch_prompt = format_batch_for_claude(batch_data, retailers=retailers)

    # Save to file
    with open(prompt_file, 'w', encoding='utf-8') as f:
        f.write(batch_prompt)

    # Build output with markers
    output = "\n"
    output += "╔══════════════════════════════════════════════════════════════════╗\n"
    output += f"║  BATCH PROMPT START - Batch {batch_num + 1}/{total_batches}{' ' * (38 - len(str(batch_num + 1)) - len(str(total_batches)))}║\n"
    output += "╚══════════════════════════════════════════════════════════════════╝\n\n"
    output += batch_prompt
    output += "\n"
    output += "╔══════════════════════════════════════════════════════════════════╗\n"
    output += f"║  BATCH PROMPT END - Batch {batch_num + 1}/{total_batches}{' ' * (40 - len(str(batch_num + 1)) - len(str(total_batches)))}║\n"
    output += "╚══════════════════════════════════════════════════════════════════╝\n"

    console.print(output)
    console.print(f"[cyan]Batch prompt saved to: {prompt_file}[/cyan]\n")

    return output


def print_validation_instructions(batch_num: int, total_batches: int):
    """
    Print validation instructions for Claude.

    Args:
        batch_num: Current batch number (0-indexed)
        total_batches: Total number of batches
    """
    console.print(f"[bold yellow]Please validate the batch above and provide your response as JSON.[/bold yellow]\n")
    console.print(f"[yellow]Expected JSON format:[/yellow]")
    console.print("""
{
  "batch_results": [
    {
      "product_index": 0,
      "product_key": "abc123",
      "product_name": "Product name",
      "product_url": "https://example.com/product",
      "validated_matches": [
        {
          "candidate_key": "xyz789",
          "candidate_name": "Candidate product name",
          "candidate_url": "https://example.com/candidate",
          "retailer": "HomePro",
          "is_match": true,
          "confidence": 0.85,
          "reasoning": "Same brand/model/dimensions. Use URL/retailer/model fields to verify."
        }
      ]
    }
  ]
}
    """)

    console.print(f"[bold cyan]Next Step:[/bold cyan]")
    console.print(f"[cyan]Run the following command with your validation JSON:[/cyan]\n")
    console.print(f"[bold]uv run adws/adw_pure_llm_matcher.py --process --validation-json '<your-json>'[/bold]\n")
    console.print(f"[dim]Note: Replace <your-json> with the actual JSON validation response[/dim]")


def parse_validation_json(json_string: str) -> Dict:
    """
    Parse validation JSON string.

    Handles both raw JSON and markdown code blocks.

    Args:
        json_string: JSON string (possibly with markdown code blocks)

    Returns:
        Parsed validation dict

    Raises:
        ValueError: If JSON is invalid or missing required keys
    """
    # Try to parse as direct JSON first
    try:
        validation = json.loads(json_string)
        if 'batch_results' in validation:
            return validation
    except json.JSONDecodeError:
        pass

    # Try to extract JSON from markdown code blocks
    json_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
    matches = re.findall(json_pattern, json_string, re.DOTALL)
    if matches:
        try:
            validation = json.loads(matches[0])
            if 'batch_results' in validation:
                return validation
        except json.JSONDecodeError:
            pass

    # Try to extract JSON without code blocks
    json_pattern = r'\{[^{]*"batch_results"[^}]*\[.*?\]\s*\}'
    matches = re.findall(json_pattern, json_string, re.DOTALL)
    if matches:
        try:
            validation = json.loads(matches[0])
            if 'batch_results' in validation:
                return validation
        except json.JSONDecodeError:
            pass

    raise ValueError("Invalid JSON: Could not parse validation response. Ensure JSON contains 'batch_results' key.")


def call_claude_for_validation(batch_prompt: str, batch_num: int, adw_id: str) -> Dict:
    """
    Call Claude Code to validate a batch and return JSON validation.

    Args:
        batch_prompt: Formatted batch prompt for Claude
        batch_num: Batch number (for output naming)
        adw_id: ADW execution ID

    Returns:
        Parsed validation dict

    Raises:
        ValueError: If Claude fails or returns invalid JSON
    """
    console.print(f"[cyan]Calling Claude Code for batch {batch_num + 1} validation...[/cyan]")

    # Create output file path
    agent_name = f"validator_batch_{batch_num+1:03d}"
    output_dir = PROJECT_ROOT / "agents" / adw_id / agent_name
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / "cc_raw_output.jsonl"

    # Create agent request
    request = AgentPromptRequest(
        prompt=batch_prompt,
        adw_id=adw_id,
        agent_name=agent_name,
        model="sonnet",
        dangerously_skip_permissions=False,
        output_file=str(output_file),
        working_dir=str(PROJECT_ROOT)
    )

    # Execute Claude Code
    response = prompt_claude_code(request)

    if not response.success:
        raise ValueError(f"Claude Code execution failed: {response.output}")

    console.print(f"[green]✓ Claude completed validation[/green]")
    console.print(f"[dim]Session ID: {response.session_id}[/dim]\n")

    # Parse JSON from Claude's response
    try:
        validation_data = parse_validation_json(response.output)
        console.print(f"[green]✓ Validation JSON extracted successfully[/green]")
        return validation_data
    except ValueError as e:
        # Save raw output for debugging
        debug_file = output_dir / "raw_output_debug.txt"
        with open(debug_file, 'w') as f:
            f.write(response.output)
        console.print(f"[red]✗ Failed to extract JSON from Claude response[/red]")
        console.print(f"[dim]Raw output saved to: {debug_file}[/dim]")
        raise ValueError(f"Failed to parse validation JSON: {e}")


def process_validation(
    validation_data: Dict,
    batch_data: List[Dict],
    checkpoint: Dict
) -> Dict:
    """
    Process validation and update checkpoint.

    Args:
        validation_data: Parsed validation dict
        batch_data: Expected batch data
        checkpoint: Current checkpoint

    Returns:
        Updated checkpoint

    Raises:
        ValueError: If validation doesn't match expected batch
    """
    batch_results = validation_data.get('batch_results', [])

    # Extract expected product keys from batch
    expected_keys = {item['thai_product']['product_key'] for item in batch_data}

    # Validate product keys match
    validated_keys = {result.get('product_key') for result in batch_results}

    # Allow subset (not all products may have matches)
    if not validated_keys.issubset(expected_keys):
        unexpected = validated_keys - expected_keys
        raise ValueError(f"Validation contains unexpected product keys: {unexpected}")

    # Update checkpoint
    processed_indices = set(checkpoint['processed_indices'])
    all_results = checkpoint['results']

    for result in batch_results:
        all_results.append(result)
        processed_indices.add(result.get('product_index', -1))

    checkpoint['processed_indices'] = list(processed_indices)
    checkpoint['results'] = all_results

    return checkpoint


def save_results(batch_results_list: List[Dict]):
    """
    Save validation results to JSON in hybrid_llm format.

    Transforms Claude validation format to hybrid_llm format for compatibility
    with existing comparison scripts.

    Args:
        batch_results_list: List of batch result objects from Claude validation
    """
    output_path = Path(OUTPUT_FILE)
    output_path.parent.mkdir(exist_ok=True)

    # Transform to hybrid_llm format
    hybrid_format = []

    for batch_result in batch_results_list:
        product_key = batch_result.get('product_key')
        validated_matches = batch_result.get('validated_matches', [])

        # Get Thai Watsadu product details
        tw_product = get_product_by_key(product_key)
        if not tw_product:
            console.print(f"[yellow]Warning: Thai product not found: {product_key}[/yellow]")
            continue

        # Build matches array (only include validated matches)
        matches = []
        for match in validated_matches:
            # Only include if is_match is True
            if not match.get('is_match', False):
                continue

            candidate_key = match.get('candidate_key')
            candidate = get_product_by_key(candidate_key)

            if not candidate:
                console.print(f"[yellow]Warning: Candidate not found: {candidate_key}[/yellow]")
                continue

            # Convert confidence (0.0-1.0) to hybrid_score (0-100)
            confidence = match.get('confidence', 0.0)
            hybrid_score = confidence * 100.0

            # Build match object with all required fields
            match_obj = {
                'product_key': candidate.get('product_key'),
                'name': candidate.get('name'),
                'brand': candidate.get('brand', ''),
                'retailer': candidate.get('retailer'),
                'url': candidate.get('url', candidate.get('product_url', '')),
                'current_price': candidate.get('current_price'),
                'original_price': candidate.get('original_price'),
                'model': candidate.get('model', ''),
                'category': candidate.get('category', ''),
                'description': candidate.get('description', ''),
                'dimensions': candidate.get('dimensions', ''),
                'material': candidate.get('material', ''),
                'color': candidate.get('color', ''),
                'images': candidate.get('images', []),
                'sku': candidate.get('sku', ''),
                'hybrid_score': hybrid_score,
                'confidence_score': hybrid_score,
                'similarity_score': hybrid_score,
                'claude_reasoning': match.get('reasoning', ''),
                'claude_validated': True,
            }

            matches.append(match_obj)

        # Add to hybrid format output
        hybrid_format.append({
            'thaiwatsadu_product': tw_product,
            'matches': matches
        })

    # Save to file
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(hybrid_format, f, ensure_ascii=False, indent=2)

    console.print(f"\n[green]✓ Results saved to: {output_path} (hybrid_llm format)[/green]")
    console.print(f"[green]  Format: Compatible with compare_matches.py[/green]")
    console.print(f"[green]  Products: {len(hybrid_format)}[/green]")
    console.print(f"[green]  Total matches: {sum(len(p['matches']) for p in hybrid_format)}[/green]")


def run_prepare_mode(args, checkpoint: Dict):
    """
    Run prepare mode: output batch prompt and exit.

    Args:
        args: Parsed command-line arguments
        checkpoint: Current checkpoint data
    """
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]")
    console.print("[bold cyan]  ADW: Pure LLM Matcher - PREPARE MODE[/bold cyan]")
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]\n")

    # Load products
    product_limit = args.max_products if args.max_products is not None else MAX_PRODUCTS
    thai_products = load_thai_products(limit=product_limit, start_index=args.start_index)
    competitor_products = load_competitor_products(
        retailers=args.retailers,
        limit=args.competitor_limit
    )

    # Calculate total batches
    processed_indices = set(checkpoint['processed_indices'])
    products_to_process = [
        (i, p) for i, p in enumerate(thai_products)
        if i not in processed_indices
    ]
    total_batches = (len(products_to_process) + BATCH_SIZE - 1) // BATCH_SIZE

    # Determine which batch to prepare
    if args.batch_num is not None:
        batch_num = args.batch_num
    else:
        batch_num = checkpoint.get('current_batch_num', 0)

    # Validate batch number
    if batch_num >= total_batches:
        console.print(f"[yellow]All batches already processed! ({total_batches}/{total_batches})[/yellow]")
        console.print(f"[yellow]Run without --batch-num to generate final results.[/yellow]\n")
        save_results(checkpoint['results'])
        return

    console.print(f"[cyan]Preparing batch {batch_num + 1}/{total_batches}...[/cyan]\n")

    # Prepare batch
    try:
        batch_data, stage_stats = prepare_batch(
            batch_num,
            thai_products,
            competitor_products,
            checkpoint,
            retailers=args.retailers
        )
    except ValueError as e:
        console.print(f"[red]✗ Error: {e}[/red]")
        sys.exit(1)

    # Display stage statistics if multi-stage is enabled
    if USE_MULTI_STAGE and USE_BRAND_FILTERING and stage_stats['total_products'] > 0:
        console.print("[cyan]Multi-stage matching statistics for this batch:[/cyan]")
        for stage, count in sorted(stage_stats['stages_used'].items()):
            percentage = (count / stage_stats['total_products']) * 100
            console.print(f"  • {stage}: {count}/{stage_stats['total_products']} products ({percentage:.1f}%)")
        console.print()

    # Output batch prompt
    output_batch_prompt(batch_data, batch_num, total_batches, retailers=args.retailers)

    # Print validation instructions
    print_validation_instructions(batch_num, total_batches)

    # Save checkpoint
    checkpoint['current_batch_num'] = batch_num
    checkpoint['current_batch_data'] = batch_data
    checkpoint['total_batches'] = total_batches
    checkpoint['mode'] = 'prepare'
    checkpoint['retailers'] = args.retailers
    save_checkpoint(checkpoint)

    console.print(f"[green]✓ Batch {batch_num + 1} prepared. Checkpoint saved.[/green]\n")


def run_process_mode(args, checkpoint: Dict):
    """
    Run process mode: process validation and prepare next batch.

    Args:
        args: Parsed command-line arguments
        checkpoint: Current checkpoint data
    """
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]")
    console.print("[bold cyan]  ADW: Pure LLM Matcher - PROCESS MODE[/bold cyan]")
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]\n")

    # Validate checkpoint exists and is in prepare mode
    if checkpoint['mode'] != 'prepare':
        console.print(f"[red]✗ Error: Checkpoint is in '{checkpoint['mode']}' mode, expected 'prepare'[/red]")
        console.print(f"[red]  Run with --prepare first to generate a batch.[/red]")
        sys.exit(1)

    if not checkpoint.get('current_batch_data'):
        console.print(f"[red]✗ Error: No batch data found in checkpoint[/red]")
        console.print(f"[red]  Run with --prepare first to generate a batch.[/red]")
        sys.exit(1)

    # Parse validation JSON
    console.print("[cyan]Parsing validation JSON...[/cyan]")
    try:
        validation_data = parse_validation_json(args.validation_json)
        console.print("[green]✓ Validation JSON parsed successfully[/green]\n")
    except ValueError as e:
        console.print(f"[red]✗ Error parsing validation JSON: {e}[/red]")
        sys.exit(1)
    except json.JSONDecodeError as e:
        console.print(f"[red]✗ Invalid JSON syntax: {e}[/red]")
        sys.exit(1)

    # Process validation
    console.print("[cyan]Processing validation...[/cyan]")
    try:
        checkpoint = process_validation(
            validation_data,
            checkpoint['current_batch_data'],
            checkpoint
        )
        console.print("[green]✓ Validation processed successfully[/green]\n")
    except ValueError as e:
        console.print(f"[red]✗ Error processing validation: {e}[/red]")
        sys.exit(1)

    # Save checkpoint
    batch_num = checkpoint['current_batch_num']
    total_batches = checkpoint['total_batches']
    save_checkpoint(checkpoint)

    console.print(f"[green]✓ Batch {batch_num + 1}/{total_batches} completed[/green]")
    console.print(f"[green]  Progress: {len(checkpoint['processed_indices'])} products processed[/green]\n")

    # Check if more batches remain
    next_batch_num = batch_num + 1

    if next_batch_num >= total_batches:
        # All batches complete
        console.print("[bold green]═══════════════════════════════════════════════════[/bold green]")
        console.print("[bold green]  ✓ All Batches Complete![/bold green]")
        console.print("[bold green]═══════════════════════════════════════════════════[/bold green]\n")

        # Save final results
        save_results(checkpoint['results'])

        # Update checkpoint mode
        checkpoint['mode'] = 'complete'
        save_checkpoint(checkpoint)

        # Display summary
        table = Table(title="Summary")
        table.add_column("Metric", style="cyan")
        table.add_column("Value", style="green")

        table.add_row("Total Batches", str(total_batches))
        table.add_row("Products Processed", str(len(checkpoint['processed_indices'])))
        table.add_row("Results Saved", str(len(checkpoint['results'])))
        table.add_row("Output File", OUTPUT_FILE)

        console.print(table)
    else:
        # Automatically prepare next batch
        console.print(f"[cyan]Automatically preparing next batch ({next_batch_num + 1}/{total_batches})...[/cyan]\n")

        # Get retailers from checkpoint (preserves original --retailers flag)
        retailers = checkpoint.get('retailers', args.retailers)

        # Load products
        product_limit = args.max_products if args.max_products is not None else MAX_PRODUCTS
        thai_products = load_thai_products(limit=product_limit, start_index=args.start_index)
        competitor_products = load_competitor_products(
            retailers=retailers,
            limit=args.competitor_limit
        )

        # Prepare next batch
        try:
            batch_data, stage_stats = prepare_batch(
                next_batch_num,
                thai_products,
                competitor_products,
                checkpoint,
                retailers=retailers
            )
        except ValueError as e:
            console.print(f"[red]✗ Error: {e}[/red]")
            sys.exit(1)

        # Display stage statistics if multi-stage is enabled
        if USE_MULTI_STAGE and USE_BRAND_FILTERING and stage_stats['total_products'] > 0:
            console.print("[cyan]Multi-stage matching statistics for this batch:[/cyan]")
            for stage, count in sorted(stage_stats['stages_used'].items()):
                percentage = (count / stage_stats['total_products']) * 100
                console.print(f"  • {stage}: {count}/{stage_stats['total_products']} products ({percentage:.1f}%)")
            console.print()

        # Output batch prompt
        output_batch_prompt(batch_data, next_batch_num, total_batches, retailers=retailers)

        # Print validation instructions
        print_validation_instructions(next_batch_num, total_batches)

        # Save checkpoint
        checkpoint['current_batch_num'] = next_batch_num
        checkpoint['current_batch_data'] = batch_data
        checkpoint['mode'] = 'prepare'
        checkpoint['retailers'] = retailers
        save_checkpoint(checkpoint)

        console.print(f"[green]✓ Batch {next_batch_num + 1} prepared. Checkpoint saved.[/green]\n")


def run_auto_mode(args, checkpoint: Dict):
    """
    Run automated mode: process all batches end-to-end without manual intervention.

    Args:
        args: Parsed command-line arguments
        checkpoint: Current checkpoint data
    """
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]")
    console.print("[bold cyan]  ADW: Pure LLM Matcher - AUTO MODE[/bold cyan]")
    console.print("[bold cyan]═══════════════════════════════════════════════════[/bold cyan]\n")

    # Generate ADW ID for this run
    adw_id = generate_short_id()
    console.print(f"[dim]ADW ID: {adw_id}[/dim]\n")

    # Load products
    console.print("[cyan]Loading products...[/cyan]")
    product_limit = args.max_products if args.max_products is not None else MAX_PRODUCTS
    thai_products = load_thai_products(limit=product_limit, start_index=args.start_index)
    competitor_products = load_competitor_products(
        retailers=args.retailers,
        limit=args.competitor_limit
    )

    # Calculate total batches
    processed_indices = set(checkpoint['processed_indices'])
    products_to_process = [
        (i, p) for i, p in enumerate(thai_products)
        if i not in processed_indices
    ]
    total_batches = (len(products_to_process) + BATCH_SIZE - 1) // BATCH_SIZE

    console.print(f"[green]✓ Loaded products successfully[/green]")
    console.print(f"[cyan]Total batches to process: {total_batches}[/cyan]\n")

    # Update checkpoint with retailers
    checkpoint['retailers'] = args.retailers
    checkpoint['total_batches'] = total_batches

    # Process all batches
    batch_num = args.batch_num if args.batch_num is not None else checkpoint.get('current_batch_num', 0)

    while batch_num < total_batches:
        console.print(f"[bold yellow]Processing batch {batch_num + 1}/{total_batches}...[/bold yellow]\n")

        # Prepare batch
        try:
            batch_data, stage_stats = prepare_batch(
                batch_num,
                thai_products,
                competitor_products,
                checkpoint,
                retailers=args.retailers
            )
        except ValueError as e:
            console.print(f"[red]✗ Error preparing batch: {e}[/red]")
            sys.exit(1)

        # Display stage statistics if multi-stage is enabled
        if USE_MULTI_STAGE and USE_BRAND_FILTERING and stage_stats['total_products'] > 0:
            console.print("[cyan]Multi-stage matching statistics:[/cyan]")
            for stage, count in sorted(stage_stats['stages_used'].items()):
                percentage = (count / stage_stats['total_products']) * 100
                console.print(f"  • {stage}: {count}/{stage_stats['total_products']} products ({percentage:.1f}%)")
            console.print()

        # Format batch prompt
        batch_prompt = format_batch_for_claude(batch_data, retailers=args.retailers)

        # Save prompt to file (for reference)
        prompt_dir = PROJECT_ROOT / "apps/output/.claude_prompts"
        prompt_dir.mkdir(parents=True, exist_ok=True)
        prompt_file = prompt_dir / f"pure_llm_batch_{batch_num+1:03d}.md"
        with open(prompt_file, 'w', encoding='utf-8') as f:
            f.write(batch_prompt)
        console.print(f"[dim]Prompt saved to: {prompt_file}[/dim]\n")

        # Call Claude Code for validation
        try:
            validation_data = call_claude_for_validation(batch_prompt, batch_num, adw_id)
        except ValueError as e:
            console.print(f"[red]✗ Claude validation failed: {e}[/red]")
            console.print(f"[yellow]Saving checkpoint and exiting...[/yellow]")
            checkpoint['current_batch_num'] = batch_num
            checkpoint['current_batch_data'] = batch_data
            checkpoint['mode'] = 'auto_error'
            save_checkpoint(checkpoint)
            sys.exit(1)

        # Process validation
        console.print("[cyan]Processing validation results...[/cyan]")
        try:
            checkpoint = process_validation(
                validation_data,
                batch_data,
                checkpoint
            )
            console.print("[green]✓ Validation processed successfully[/green]\n")
        except ValueError as e:
            console.print(f"[red]✗ Error processing validation: {e}[/red]")
            sys.exit(1)

        # Save checkpoint
        checkpoint['current_batch_num'] = batch_num
        checkpoint['current_batch_data'] = batch_data
        checkpoint['mode'] = 'auto'
        save_checkpoint(checkpoint)

        console.print(f"[green]✓ Batch {batch_num + 1}/{total_batches} completed[/green]")
        console.print(f"[green]  Progress: {len(checkpoint['processed_indices'])} products processed[/green]\n")

        # Move to next batch
        batch_num += 1

        # Small delay between batches to avoid rate limiting
        if batch_num < total_batches:
            console.print("[dim]Waiting 2s before next batch...[/dim]\n")
            time.sleep(2)

    # All batches complete
    console.print("[bold green]═══════════════════════════════════════════════════[/bold green]")
    console.print("[bold green]  ✓ All Batches Complete![/bold green]")
    console.print("[bold green]═══════════════════════════════════════════════════[/bold green]\n")

    # Save final results
    save_results(checkpoint['results'])

    # Update checkpoint mode
    checkpoint['mode'] = 'complete'
    save_checkpoint(checkpoint)

    # Display summary
    table = Table(title="Auto Mode Summary")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("ADW ID", adw_id)
    table.add_row("Total Batches", str(total_batches))
    table.add_row("Products Processed", str(len(checkpoint['processed_indices'])))
    table.add_row("Results Saved", str(len(checkpoint['results'])))
    table.add_row("Output File", OUTPUT_FILE)

    console.print(table)
    console.print(f"\n[cyan]Agent outputs saved to: agents/{adw_id}/[/cyan]")


def main():
    """Main workflow for pure LLM product matching with two-mode operation."""
    # Parse command-line arguments
    parser = argparse.ArgumentParser(
        description='Pure LLM Product Matcher - Three-Mode Workflow (Auto/Prepare/Process)',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog='''
Examples:
  # RECOMMENDED: Fully automated mode (no manual intervention)
  uv run adws/adw_pure_llm_matcher.py --auto

  # Auto mode with specific retailers
  uv run adws/adw_pure_llm_matcher.py --auto --retailers HomePro DoHome

  # Limit to 1000 HomePro products
  uv run adws/adw_pure_llm_matcher.py --auto --retailers HomePro --competitor-limit 1000

  # Auto mode starting from specific batch (resume)
  uv run adws/adw_pure_llm_matcher.py --auto --batch-num 5

  # Manual mode workflow:
  # Step 1: Prepare first batch
  uv run adws/adw_pure_llm_matcher.py --prepare

  # Step 2: (Claude validates and provides JSON)

  # Step 3: Process validation and auto-prepare next batch
  uv run adws/adw_pure_llm_matcher.py --process --validation-json '{"batch_results":[...]}'

  # Resume from specific batch
  uv run adws/adw_pure_llm_matcher.py --prepare --batch-num 5
        '''
    )

    # Mode selection (mutually exclusive)
    mode_group = parser.add_mutually_exclusive_group()
    mode_group.add_argument(
        '--auto',
        action='store_true',
        help='Auto mode: Automatically process all batches using Claude Code (no manual intervention)'
    )
    mode_group.add_argument(
        '--prepare',
        action='store_true',
        help='Prepare mode: Output batch prompt and exit'
    )
    mode_group.add_argument(
        '--process',
        action='store_true',
        help='Process mode: Process validation JSON and continue'
    )

    # Process mode arguments
    parser.add_argument(
        '--validation-json',
        type=str,
        help='Validation JSON string (required for --process mode)'
    )

    # Prepare mode arguments
    parser.add_argument(
        '--batch-num',
        type=int,
        default=None,
        help='Specific batch number to prepare (0-indexed, optional, default: resume from checkpoint)'
    )

    # Common arguments
    parser.add_argument(
        '--retailers',
        nargs='*',
        default=None,
        help='Filter to specific retailers (e.g., --retailers HomePro DoHome). Available: HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome'
    )
    parser.add_argument(
        '--competitor-limit',
        type=int,
        default=None,
        help='Limit number of products loaded per retailer (e.g., --competitor-limit 1000). Default: load all products'
    )
    parser.add_argument(
        '--max-products',
        type=int,
        default=None,
        help='Maximum number of Thai Watsadu products to process (default: use MAX_PRODUCTS constant = 1000)'
    )
    parser.add_argument(
        '--start-index',
        type=int,
        default=0,
        help='Starting index for product selection (for pagination/batching, default: 0)'
    )

    args = parser.parse_args()

    # Validate process mode requirements
    if args.process and not args.validation_json:
        parser.error("--process mode requires --validation-json argument")

    # Validate and filter retailers
    known_retailers = ['HomePro', 'DoHome', 'Boonthavorn', 'GlobalHouse', 'MegaHome']

    if args.retailers is not None:
        # Validate each retailer
        valid_retailers = []
        invalid_retailers = []

        for retailer in args.retailers:
            if retailer in known_retailers:
                valid_retailers.append(retailer)
            else:
                invalid_retailers.append(retailer)

        # Warn about invalid retailers
        if invalid_retailers:
            console.print(f"[yellow]⚠ Warning: Unknown retailers will be ignored: {', '.join(invalid_retailers)}[/yellow]")
            console.print(f"[yellow]  Available retailers: {', '.join(known_retailers)}[/yellow]\n")

        # Check if we have any valid retailers
        if not valid_retailers:
            console.print("[red]✗ Error: No valid retailers specified.[/red]")
            console.print(f"[red]  Available retailers: {', '.join(known_retailers)}[/red]")
            sys.exit(1)

        args.retailers = valid_retailers

    # Load checkpoint
    checkpoint = load_checkpoint()

    # Route to appropriate mode
    if args.auto:
        run_auto_mode(args, checkpoint)
    elif args.process:
        run_process_mode(args, checkpoint)
    else:
        # Default to prepare mode (--prepare flag or no flag)
        run_prepare_mode(args, checkpoint)


if __name__ == "__main__":
    main()
