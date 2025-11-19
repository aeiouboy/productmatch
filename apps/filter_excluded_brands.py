#!/usr/bin/env python3
"""
Filter out excluded brands from product catalogs and ground truth.

Removes products from specified brands that should not be included in matching.

Usage:
    python3 apps/filter_excluded_brands.py --dry-run
    python3 apps/filter_excluded_brands.py --apply
"""

import json
import sys
from pathlib import Path
from typing import List, Dict, Set

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from apps.text_normalizer import extract_brand_model_specs

# Brands to exclude (case-insensitive)
EXCLUDED_BRANDS = {
    'BAGGAGIO',
    'CALINA',
    'FONTE',
    'GIANT KINGKONG',
    'GIANT KINGKONG PRO',
    'GIANTTECH',
    'KARTEN',
    'KASSA',
    'KASSA HOME',
    'KASSA HOTEL',
    'LIAO',
    'LUZINO',
    'MONET',
    'MURANO',
    'SANDI',
    'TSS/GIANT KINGKONG',
    'ZAGIO',
}

# Normalize for comparison
EXCLUDED_BRANDS_NORMALIZED = {brand.upper().replace('/', ' ') for brand in EXCLUDED_BRANDS}


def is_excluded_brand(product_name: str) -> bool:
    """Check if product belongs to an excluded brand"""
    attrs = extract_brand_model_specs(product_name)
    brand = attrs.get('brand')

    if not brand:
        return False

    brand_normalized = brand.upper().replace('/', ' ')
    return brand_normalized in EXCLUDED_BRANDS_NORMALIZED


def filter_product_catalog(catalog_path: str, output_path: str, dry_run: bool = True) -> Dict:
    """Filter product catalog to remove excluded brands"""
    print(f"\nProcessing: {catalog_path}")

    with open(catalog_path, 'r', encoding='utf-8') as f:
        products = json.load(f)

    original_count = len(products)
    filtered_products = []
    excluded_products = []

    for product in products:
        name = product.get('name', '')
        catalog_brand = product.get('brand', '').upper() if product.get('brand') else None

        # Check both extracted brand from name AND catalog brand field
        if is_excluded_brand(name) or (catalog_brand and catalog_brand in EXCLUDED_BRANDS_NORMALIZED):
            excluded_products.append(product)
        else:
            filtered_products.append(product)

    excluded_count = len(excluded_products)
    remaining_count = len(filtered_products)

    print(f"  Original: {original_count} products")
    print(f"  Excluded: {excluded_count} products ({excluded_count/original_count*100:.1f}%)")
    print(f"  Remaining: {remaining_count} products ({remaining_count/original_count*100:.1f}%)")

    # Show sample excluded products
    if excluded_products:
        print(f"\n  Sample excluded products (first 5):")
        for product in excluded_products[:5]:
            brand = extract_brand_model_specs(product['name']).get('brand', 'N/A')
            print(f"    - {brand}: {product['name']}")

    if not dry_run:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(filtered_products, f, indent=2, ensure_ascii=False)
        print(f"  ✓ Saved to: {output_path}")

    return {
        'original_count': original_count,
        'excluded_count': excluded_count,
        'remaining_count': remaining_count,
    }


def filter_ground_truth(gt_path: str, output_path: str, tw_excluded: Set[str], hp_excluded: Set[str], dry_run: bool = True) -> Dict:
    """Filter ground truth to remove entries with excluded brands"""
    print(f"\nProcessing: {gt_path}")

    with open(gt_path, 'r', encoding='utf-8') as f:
        ground_truth = json.load(f)

    original_count = len(ground_truth)
    original_matches = sum(1 for entry in ground_truth if entry.get('has_homepro_match'))

    filtered_gt = []
    excluded_entries = []

    for entry in ground_truth:
        tw_key = entry.get('thaiwatsadu_hash_key')
        hp_key = entry.get('homepro_hash_key')

        # Exclude if either product is from excluded brand
        if tw_key in tw_excluded:
            excluded_entries.append(entry)
        elif entry.get('has_homepro_match') and hp_key in hp_excluded:
            excluded_entries.append(entry)
        else:
            filtered_gt.append(entry)

    excluded_count = len(excluded_entries)
    remaining_count = len(filtered_gt)
    remaining_matches = sum(1 for entry in filtered_gt if entry.get('has_homepro_match'))

    print(f"  Original: {original_count} entries ({original_matches} with matches)")
    print(f"  Excluded: {excluded_count} entries ({excluded_count/original_count*100:.1f}%)")
    print(f"  Remaining: {remaining_count} entries ({remaining_matches} with matches)")
    print(f"  Match rate: {remaining_matches}/{remaining_count} = {remaining_matches/remaining_count*100:.1f}%")

    if not dry_run:
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(filtered_gt, f, indent=2, ensure_ascii=False)
        print(f"  ✓ Saved to: {output_path}")

    return {
        'original_count': original_count,
        'excluded_count': excluded_count,
        'remaining_count': remaining_count,
        'original_matches': original_matches,
        'remaining_matches': remaining_matches,
    }


def main():
    import argparse

    parser = argparse.ArgumentParser(description='Filter excluded brands from product catalogs and ground truth')
    parser.add_argument('--dry-run', action='store_true', help='Show what would be filtered without saving')
    parser.add_argument('--apply', action='store_true', help='Apply filtering and save results')

    args = parser.parse_args()

    if not args.dry_run and not args.apply:
        print("Please specify --dry-run or --apply")
        parser.print_help()
        return

    dry_run = args.dry_run

    print("=" * 80)
    print("FILTERING EXCLUDED BRANDS")
    print("=" * 80)
    print(f"\nExcluded brands ({len(EXCLUDED_BRANDS)}):")
    for brand in sorted(EXCLUDED_BRANDS):
        print(f"  - {brand}")

    if dry_run:
        print("\n⚠️  DRY RUN MODE - No files will be modified")
    else:
        print("\n✓ APPLY MODE - Files will be modified")

    # Filter Thai Watsadu products
    tw_stats = filter_product_catalog(
        'apps/product_master/thaiwatsadu_products.json',
        'apps/product_master/thaiwatsadu_products_filtered.json',
        dry_run=dry_run
    )

    # Filter HomePro products
    hp_stats = filter_product_catalog(
        'apps/product_master/homepro_products.json',
        'apps/product_master/homepro_products_filtered.json',
        dry_run=dry_run
    )

    # Build sets of excluded keys
    print("\nBuilding excluded product key sets...")
    tw_excluded_keys = set()
    hp_excluded_keys = set()

    with open('apps/product_master/thaiwatsadu_products.json', 'r', encoding='utf-8') as f:
        for product in json.load(f):
            if is_excluded_brand(product.get('name', '')):
                tw_excluded_keys.add(product.get('product_key'))

    with open('apps/product_master/homepro_products.json', 'r', encoding='utf-8') as f:
        for product in json.load(f):
            if is_excluded_brand(product.get('name', '')):
                hp_excluded_keys.add(product.get('product_key'))

    print(f"  Thai Watsadu excluded keys: {len(tw_excluded_keys)}")
    print(f"  HomePro excluded keys: {len(hp_excluded_keys)}")

    # Filter ground truth
    gt_stats = filter_ground_truth(
        'apps/product_master/ground_truth_master.json',
        'apps/product_master/ground_truth_master_filtered.json',
        tw_excluded_keys,
        hp_excluded_keys,
        dry_run=dry_run
    )

    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    print(f"\nThai Watsadu:")
    print(f"  {tw_stats['original_count']} → {tw_stats['remaining_count']} products ({tw_stats['excluded_count']} excluded)")

    print(f"\nHomePro:")
    print(f"  {hp_stats['original_count']} → {hp_stats['remaining_count']} products ({hp_stats['excluded_count']} excluded)")

    print(f"\nGround Truth:")
    print(f"  {gt_stats['original_count']} → {gt_stats['remaining_count']} entries ({gt_stats['excluded_count']} excluded)")
    print(f"  Matches: {gt_stats['original_matches']} → {gt_stats['remaining_matches']} ({gt_stats['original_matches']-gt_stats['remaining_matches']} removed)")

    if not dry_run:
        print("\n" + "=" * 80)
        print("FILES SAVED")
        print("=" * 80)
        print("\n✓ Filtered files saved:")
        print("  - apps/product_master/thaiwatsadu_products_filtered.json")
        print("  - apps/product_master/homepro_products_filtered.json")
        print("  - apps/product_master/ground_truth_master_filtered.json")
        print("\n⚠️  Original files are unchanged")
        print("   To use filtered files, rename them to replace originals")
    else:
        print("\n" + "=" * 80)
        print("To apply these changes, run:")
        print("  python3 apps/filter_excluded_brands.py --apply")
        print("=" * 80)


if __name__ == '__main__':
    main()
