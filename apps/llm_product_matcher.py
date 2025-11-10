#!/usr/bin/env python3
"""
LLM Product Matcher CLI

Command-line interface for running LLM-enhanced product matching.

Usage:
    python3 apps/llm_product_matcher.py [options]

Examples:
    # Run with default settings (hybrid mode)
    python3 apps/llm_product_matcher.py

    # Use LLM only (no fuzzy pre-filtering)
    python3 apps/llm_product_matcher.py --mode llm

    # Set custom cost limit
    python3 apps/llm_product_matcher.py --max-cost 5.0

    # Use specific Gemini model
    python3 apps/llm_product_matcher.py --model google/gemini-2.5-flash-lite

    # Enable verbose output
    python3 apps/llm_product_matcher.py --verbose

Author: Claude Code
Date: 2025-11-07
"""

import os
import sys
import json
import argparse
from typing import Optional
from datetime import datetime
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Import local modules
from llm_matcher import LLMMatcher
from product_matcher import ProductMatcher
import matching_config as config


def main():
    """Main entry point for LLM product matcher."""
    parser = argparse.ArgumentParser(
        description='LLM-Enhanced Product Matching for Thai Watsadu vs Competitors',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                                # Run with default settings (hybrid mode)
  %(prog)s --mode llm                     # Use LLM only (no fuzzy pre-filtering)
  %(prog)s --mode fuzzy                   # Use fuzzy only (no LLM, baseline)
  %(prog)s --max-cost 5.0                 # Set maximum cost to $5.00
  %(prog)s --model google/gemini-pro-1.5  # Use Gemini Pro instead of Flash
  %(prog)s --no-cache                     # Disable caching (for testing)
  %(prog)s --verbose                      # Show detailed progress
        """
    )

    # Matching mode
    parser.add_argument(
        '--mode', '-m',
        type=str,
        choices=['fuzzy', 'llm', 'hybrid'],
        default='hybrid',
        help='Matching mode: fuzzy (baseline), llm (LLM only), hybrid (default)'
    )

    # LLM configuration
    parser.add_argument(
        '--model',
        type=str,
        default=None,
        help=f'Gemini model to use (default: {config.LLM_CONFIG["model"]})'
    )

    parser.add_argument(
        '--max-cost',
        type=float,
        default=None,
        help=f'Maximum cost per run in USD (default: ${config.LLM_CONFIG["max_cost_per_run"]})'
    )

    parser.add_argument(
        '--threshold', '-t',
        type=float,
        default=None,
        help=f'Minimum confidence threshold (default: {config.MINIMUM_CONFIDENCE_THRESHOLD}%%)'
    )

    # Caching
    parser.add_argument(
        '--no-cache',
        action='store_true',
        help='Disable LLM response caching'
    )

    parser.add_argument(
        '--cache-dir',
        type=str,
        default=None,
        help=f'Cache directory (default: {config.LLM_CONFIG["cache_dir"]})'
    )

    parser.add_argument(
        '--clear-cache',
        action='store_true',
        help='Clear LLM cache before running'
    )

    # Output
    parser.add_argument(
        '--output-dir', '-o',
        type=str,
        default=None,
        help='Output directory (default: apps/output/)'
    )

    parser.add_argument(
        '--save-usage-log',
        action='store_true',
        help='Save detailed API usage log'
    )

    # Other options
    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose output'
    )

    parser.add_argument(
        '--retailers', '-r',
        nargs='+',
        choices=config.RETAILERS,
        default=None,
        help='Specific retailers to compare against (default: all)'
    )

    # Phase 2: Image matching
    parser.add_argument(
        '--use-images',
        action='store_true',
        help='Enable Phase 2 image-based validation using CLIP'
    )

    parser.add_argument(
        '--image-uncertainty-range',
        nargs=2,
        type=float,
        metavar=('MIN', 'MAX'),
        default=None,
        help='Confidence range where image validation is applied (default: 50.0 80.0)'
    )

    # Testing and debugging
    parser.add_argument(
        '--max-products',
        type=int,
        default=None,
        help='Maximum number of products to process (useful for testing)'
    )

    args = parser.parse_args()

    # Print header
    print("=" * 80)
    print("LLM-ENHANCED PRODUCT MATCHER (Gemini 2.5 Flash Lite)")
    print("=" * 80)
    print(f"Matching mode: {args.mode.upper()}")
    print(f"Model: {args.model or config.LLM_CONFIG['model']}")

    if args.mode in ['llm', 'hybrid']:
        print(f"Max cost: ${args.max_cost or config.LLM_CONFIG['max_cost_per_run']:.2f}")
        print(f"Caching: {'DISABLED' if args.no_cache else 'ENABLED'}")

    print(f"Confidence threshold: {args.threshold or config.MINIMUM_CONFIDENCE_THRESHOLD}%")
    print(f"Image validation: {'ENABLED (Phase 2)' if args.use_images else 'DISABLED'}")
    if args.use_images and args.image_uncertainty_range:
        print(f"Image uncertainty range: {args.image_uncertainty_range[0]:.0f}-{args.image_uncertainty_range[1]:.0f}%")
    print(f"Retailers: {', '.join(args.retailers or config.RETAILERS)}")
    if args.max_products:
        print(f"Max products: {args.max_products} (TESTING MODE)")
    print(f"Verbose mode: {'ON' if args.verbose else 'OFF'}")
    print("=" * 80)
    print()

    # Handle cache clearing
    if args.clear_cache:
        cache_dir = args.cache_dir or config.LLM_CONFIG['cache_dir']
        if os.path.exists(cache_dir):
            import shutil
            shutil.rmtree(cache_dir)
            print(f"✓ Cache cleared: {cache_dir}")
            Path(cache_dir).mkdir(parents=True, exist_ok=True)

    # Run matching based on mode
    if args.mode == 'fuzzy':
        # Fuzzy-only mode (baseline)
        print("Running FUZZY matching (baseline, no LLM)...")
        run_fuzzy_matching(args)

    elif args.mode in ['llm', 'hybrid']:
        # LLM or hybrid mode
        print(f"Running {args.mode.upper()} matching with Gemini 2.5 Flash Lite...")
        run_llm_matching(args)

    print("\nDone!")


def run_fuzzy_matching(args):
    """Run fuzzy-only matching (baseline)."""
    # Initialize fuzzy matcher
    matcher = ProductMatcher(
        confidence_threshold=args.threshold,
        retailers=args.retailers,
        verbose=args.verbose
    )

    # Load products
    print("\nLoading products...")
    if not matcher.load_products(max_products=args.max_products):
        print("Error: Failed to load product data")
        sys.exit(1)

    # Run matching
    print("\nStarting matching process...")
    matches = matcher.find_matches()

    # Generate reports
    print("\nGenerating reports...")
    report = matcher.generate_price_comparison_report(matches)
    summary = matcher.generate_summary_text(report)

    # Determine output paths
    output_dir = args.output_dir or 'apps/output'
    matches_file = os.path.join(output_dir, 'product_matches_fuzzy.json')
    report_file = os.path.join(output_dir, 'price_comparison_report_fuzzy.json')
    summary_file = os.path.join(output_dir, 'price_comparison_summary_fuzzy.txt')

    # Save results
    print("\nSaving results...")
    os.makedirs(output_dir, exist_ok=True)

    with open(matches_file, 'w', encoding='utf-8') as f:
        json.dump(matches, f, ensure_ascii=False, indent=2)

    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    with open(summary_file, 'w', encoding='utf-8') as f:
        f.write(summary)

    # Print summary
    print("\n" + summary)

    print(f"\nResults saved to:")
    print(f"  - Matches: {matches_file}")
    print(f"  - Report: {report_file}")
    print(f"  - Summary: {summary_file}")


def run_llm_matching(args):
    """Run LLM-enhanced matching."""
    # Initialize image matcher if requested (Phase 2)
    image_matcher = None
    if args.use_images:
        print("\nInitializing CLIP image matcher (Phase 2)...")
        try:
            from image_matcher import CLIPImageMatcher
            from matching_config import get_image_config

            # Get image config and optionally override uncertainty range
            image_config = get_image_config()
            if args.image_uncertainty_range:
                image_config['uncertainty_range'] = tuple(args.image_uncertainty_range)

            image_matcher = CLIPImageMatcher(config=image_config)
            print(f"✓ CLIP matcher initialized (uncertainty range: {image_config['uncertainty_range']})")

        except ImportError as e:
            print(f"ERROR: Failed to import image matcher dependencies: {e}")
            print("Please install required packages: pip install transformers torch torchvision pillow")
            sys.exit(1)
        except Exception as e:
            print(f"ERROR: Failed to initialize image matcher: {e}")
            sys.exit(1)

    # Initialize LLM matcher
    matcher = LLMMatcher(
        model=args.model or config.LLM_CONFIG['model'],
        confidence_threshold=args.threshold or config.MINIMUM_CONFIDENCE_THRESHOLD,
        fuzzy_prefilter_count=config.LLM_CONFIG['fuzzy_prefilter_count'] if args.mode == 'hybrid' else 0,
        use_llm_threshold=config.LLM_CONFIG['use_llm_threshold'] if args.mode == 'hybrid' else (0, 100),
        enable_cache=not args.no_cache,
        cache_dir=args.cache_dir,
        max_cost=args.max_cost or config.LLM_CONFIG['max_cost_per_run'],
        verbose=args.verbose,
        image_matcher=image_matcher
    )

    # Filter retailers if specified
    if args.retailers:
        matcher.fuzzy_matcher.retailers = args.retailers

    # Load products
    print("\nLoading products...")
    if not matcher.load_products(max_products=args.max_products):
        print("Error: Failed to load product data")
        sys.exit(1)

    # Run matching
    print(f"\nStarting {args.mode} matching process...")
    try:
        matches = matcher.find_matches()
    except RuntimeError as e:
        print(f"\nError: {e}")
        sys.exit(1)

    # Generate reports
    print("\nGenerating reports...")
    # Use fuzzy matcher's report generation
    report = generate_price_comparison_report_llm(matches, matcher)

    # Determine output paths
    output_dir = args.output_dir or 'apps/output'
    matches_file = os.path.join(output_dir, f'gemini_matches_{args.mode}.json')
    report_file = os.path.join(output_dir, f'gemini_report_{args.mode}.json')

    # Save results
    print("\nSaving results...")
    os.makedirs(output_dir, exist_ok=True)

    with open(matches_file, 'w', encoding='utf-8') as f:
        json.dump(matches, f, ensure_ascii=False, indent=2)

    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # Save usage log if requested
    if args.save_usage_log:
        usage_log_file = os.path.join(output_dir, f'llm_usage_log_{args.mode}.json')
        matcher.export_usage_log(usage_log_file)
        print(f"  - Usage log: {usage_log_file}")

    # Print statistics
    stats = matcher.get_statistics()
    print("\n" + "=" * 80)
    print("MATCHING STATISTICS")
    print("=" * 80)
    print(f"Products processed: {stats['matching_stats']['products_processed']}")
    print(f"Products with matches: {len(matches)}")
    print(f"Fuzzy-only matches: {stats['matching_stats']['fuzzy_only_matches']}")
    print(f"LLM-scored matches: {stats['matching_stats']['llm_scored_matches']}")
    print(f"LLM API calls: {stats['matching_stats']['llm_api_calls']}")
    print(f"Cache hits: {stats['matching_stats']['cache_hits']}")
    print(f"Cache misses: {stats['matching_stats']['cache_misses']}")

    # Show image validation statistics if enabled
    if image_matcher:
        print()
        print("IMAGE VALIDATION STATISTICS (Phase 2)")
        print(f"Image validations applied: {stats['matching_stats']['image_validations_applied']}")
        print(f"Scores upgraded: {stats['matching_stats']['image_validations_upgraded']}")
        print(f"Scores downgraded: {stats['matching_stats']['image_validations_downgraded']}")
        print(f"Validation failures: {stats['matching_stats']['image_validation_failures']}")

        # Get cache statistics
        cache_stats = image_matcher.get_cache_stats()
        print(f"Image cache hit rate: {cache_stats['hit_rate_percent']:.1f}%")
        print(f"Cached images: {cache_stats['total_cached']}")
        print(f"Cache size: {cache_stats['cache_size_mb']} MB")

    print()
    print(f"Total tokens: {stats['api_usage']['total_tokens']:,}")
    print(f"  - Input: {stats['api_usage']['total_input_tokens']:,}")
    print(f"  - Output: {stats['api_usage']['total_output_tokens']:,}")
    print()
    print(f"Total cost: ${stats['api_usage']['total_cost']:.4f}")
    print(f"Cost per product: ${stats['cost_per_product']:.6f}")
    print(f"Avg cost per request: ${stats['api_usage']['avg_cost_per_request']:.6f}")
    print("=" * 80)

    print(f"\nResults saved to:")
    print(f"  - Matches: {matches_file}")
    print(f"  - Report: {report_file}")


def generate_price_comparison_report_llm(matches, matcher):
    """Generate price comparison report for LLM matches."""
    report = {
        'generated_at': datetime.now().isoformat(),
        'matching_mode': 'llm',
        'total_products_analyzed': matcher.stats['products_processed'],
        'total_matches_found': len(matches),
        'statistics': matcher.get_statistics(),
        'matches_by_retailer': {},
        'matches_by_scoring_method': {
            'fuzzy': matcher.stats['fuzzy_only_matches'],
            'llm': matcher.stats['llm_scored_matches']
        }
    }

    # Count by retailer
    for match_result in matches:
        for match in match_result['matches']:
            retailer = match['retailer']
            if retailer not in report['matches_by_retailer']:
                report['matches_by_retailer'][retailer] = 0
            report['matches_by_retailer'][retailer] += 1

    return report


if __name__ == '__main__':
    main()
