#!/usr/bin/env python3
"""
Create ground truth master mapping file by filtering ground_truth_cleaned.json
to only include products that exist in product master files.

This script:
1. Loads Thai Watsadu and HomePro product master files
2. Loads ground_truth_cleaned.json
3. Maps products by normalized URL
4. Creates ground_truth_master.json with hash-based product_key values
5. Generates coverage statistics

Output structure:
{
  "thaiwatsadu_url": "...",
  "thaiwatsadu_hash_key": "...",
  "thaiwatsadu_name": "...",
  "has_homepro_match": true/false,
  "homepro_url": "...",
  "homepro_hash_key": "...",
  "homepro_name": "...",
  "match_verified": true,
  "source": "ground_truth_cleaned"
}
"""

import json
import re
from collections import defaultdict
from urllib.parse import urlparse, parse_qs
from typing import Dict, List, Any, Optional


def normalize_url(url: str) -> str:
    """
    Normalize URL for matching by:
    - Removing query parameters (everything after ?)
    - Removing URL fragments (everything after #)
    - Removing trailing slashes
    - Converting to lowercase

    Args:
        url: Raw URL string

    Returns:
        Normalized URL string

    Examples:
        >>> normalize_url("https://example.com/product/123?ref=abc")
        'https://example.com/product/123'
        >>> normalize_url("https://example.com/product/123/")
        'https://example.com/product/123'
        >>> normalize_url("https://Example.com/Product/123#section")
        'https://example.com/product/123'
    """
    if not url:
        return ""

    # Remove fragments (after #)
    url = url.split('#')[0]

    # Remove query parameters (after ?)
    url = url.split('?')[0]

    # Remove trailing slashes
    url = url.rstrip('/')

    # Convert to lowercase for case-insensitive matching
    url = url.lower()

    return url


def load_product_master(file_path: str, retailer_name: str) -> Dict[str, Dict[str, Any]]:
    """
    Load product master file and create URL -> product mapping.

    Args:
        file_path: Path to product master JSON file
        retailer_name: Name of retailer for logging

    Returns:
        Dictionary mapping normalized URLs to product objects
    """
    print(f"\nLoading {retailer_name} products from: {file_path}")

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            products = json.load(f)

        # Create URL -> product mapping with normalized URLs
        url_map = {}
        for product in products:
            url = product.get('url', '')
            if url:
                normalized_url = normalize_url(url)
                url_map[normalized_url] = product

        print(f"✓ Loaded {len(products)} products, mapped {len(url_map)} unique URLs")
        return url_map

    except FileNotFoundError:
        print(f"✗ Error: File not found: {file_path}")
        raise
    except json.JSONDecodeError as e:
        print(f"✗ Error: Invalid JSON in {file_path}: {e}")
        raise


def load_ground_truth(file_path: str) -> tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    """
    Load ground truth file and group by product_key.

    Args:
        file_path: Path to ground_truth_cleaned.json

    Returns:
        Tuple of (all entries, entries grouped by product_key)
    """
    print(f"\nLoading ground truth from: {file_path}")

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            entries = json.load(f)

        # Group entries by product_key (product name)
        by_product_key = defaultdict(list)
        for entry in entries:
            product_key = entry.get('product_key', '')
            if product_key:
                by_product_key[product_key].append(entry)

        print(f"✓ Loaded {len(entries)} entries, {len(by_product_key)} unique products")
        return entries, by_product_key

    except FileNotFoundError:
        print(f"✗ Error: File not found: {file_path}")
        raise
    except json.JSONDecodeError as e:
        print(f"✗ Error: Invalid JSON in {file_path}: {e}")
        raise


def build_mapping(
    ground_truth_by_key: Dict[str, List[Dict[str, Any]]],
    thaiwatsadu_map: Dict[str, Dict[str, Any]],
    homepro_map: Dict[str, Dict[str, Any]]
) -> List[Dict[str, Any]]:
    """
    Build ground truth master mapping by matching URLs.

    Args:
        ground_truth_by_key: Ground truth entries grouped by product_key
        thaiwatsadu_map: Thai Watsadu URL -> product mapping
        homepro_map: HomePro URL -> product mapping

    Returns:
        List of mapping objects
    """
    print("\nBuilding ground truth master mapping...")

    mappings = []
    seen_thaiwatsadu_urls = {}  # Track Thai Watsadu URLs to avoid duplicates
    stats = {
        'total_products': 0,
        'thaiwatsadu_found': 0,
        'thaiwatsadu_missing': 0,
        'homepro_matches_total': 0,
        'homepro_matches_found': 0,
        'homepro_matches_missing': 0,
        'no_match_products': 0,
        'duplicates_merged': 0
    }

    for product_key, entries in ground_truth_by_key.items():
        stats['total_products'] += 1

        # Find Thai Watsadu entry
        thaiwatsadu_entries = [e for e in entries if e.get('retailer') == 'ThaiWatsadu']
        homepro_entries = [e for e in entries if e.get('retailer') == 'HomePro']

        if not thaiwatsadu_entries:
            print(f"⚠ Warning: No Thai Watsadu entry for product: {product_key}")
            continue

        thaiwatsadu_entry = thaiwatsadu_entries[0]
        thaiwatsadu_url = thaiwatsadu_entry.get('url', '')
        normalized_tw_url = normalize_url(thaiwatsadu_url)

        # Look up Thai Watsadu product in master file
        thaiwatsadu_product = thaiwatsadu_map.get(normalized_tw_url)

        if not thaiwatsadu_product:
            stats['thaiwatsadu_missing'] += 1
            print(f"⚠ Warning: Thai Watsadu product not found in master: {thaiwatsadu_url}")
            continue

        stats['thaiwatsadu_found'] += 1

        # Check if we've already seen this Thai Watsadu URL
        if normalized_tw_url in seen_thaiwatsadu_urls:
            stats['duplicates_merged'] += 1
            # Update existing mapping with additional HomePro match if applicable
            existing_idx = seen_thaiwatsadu_urls[normalized_tw_url]
            existing_mapping = mappings[existing_idx]

            # If this product has a HomePro match and the existing one doesn't, update it
            if homepro_entries and not existing_mapping.get('has_homepro_match'):
                homepro_entry = homepro_entries[0]
                homepro_url = homepro_entry.get('url', '')
                normalized_hp_url = normalize_url(homepro_url)
                homepro_product = homepro_map.get(normalized_hp_url)

                if homepro_product:
                    existing_mapping['has_homepro_match'] = True
                    existing_mapping['homepro_url'] = homepro_product['url']
                    existing_mapping['homepro_hash_key'] = homepro_product['product_key']
                    existing_mapping['homepro_name'] = homepro_product['name']
                    stats['homepro_matches_found'] += 1

            continue

        # Record this Thai Watsadu URL
        seen_thaiwatsadu_urls[normalized_tw_url] = len(mappings)

        # Build mapping object
        mapping = {
            'thaiwatsadu_url': thaiwatsadu_product['url'],  # Use original URL from master
            'thaiwatsadu_hash_key': thaiwatsadu_product['product_key'],
            'thaiwatsadu_name': thaiwatsadu_product['name'],
            'has_homepro_match': len(homepro_entries) > 0,
            'match_verified': True,
            'source': 'ground_truth_cleaned'
        }

        # Check if product has HomePro match
        if homepro_entries:
            stats['homepro_matches_total'] += 1
            homepro_entry = homepro_entries[0]
            homepro_url = homepro_entry.get('url', '')
            normalized_hp_url = normalize_url(homepro_url)

            # Look up HomePro product in master file
            homepro_product = homepro_map.get(normalized_hp_url)

            if homepro_product:
                stats['homepro_matches_found'] += 1
                mapping['homepro_url'] = homepro_product['url']
                mapping['homepro_hash_key'] = homepro_product['product_key']
                mapping['homepro_name'] = homepro_product['name']
            else:
                stats['homepro_matches_missing'] += 1
                print(f"⚠ Warning: HomePro match not found in master: {homepro_url}")
                # Still add the mapping but mark as no match since we can't validate
                mapping['has_homepro_match'] = False
        else:
            stats['no_match_products'] += 1

        mappings.append(mapping)

    return mappings, stats


def validate_mapping(mappings: List[Dict[str, Any]]) -> bool:
    """
    Validate mapping objects for required fields and data quality.

    Args:
        mappings: List of mapping objects

    Returns:
        True if validation passes, False otherwise
    """
    print("\nValidating mapping objects...")

    errors = []
    hash_pattern = re.compile(r'^[a-f0-9]{12}$')
    seen_urls = set()

    for i, mapping in enumerate(mappings):
        # Check required fields
        required_fields = ['thaiwatsadu_url', 'thaiwatsadu_hash_key', 'thaiwatsadu_name',
                          'has_homepro_match', 'match_verified', 'source']

        for field in required_fields:
            if field not in mapping:
                errors.append(f"Entry {i}: Missing required field '{field}'")

        # Check hash key format
        tw_hash = mapping.get('thaiwatsadu_hash_key', '')
        if not hash_pattern.match(tw_hash):
            errors.append(f"Entry {i}: Invalid Thai Watsadu hash key format: {tw_hash}")

        # Check HomePro fields if has_match is True
        if mapping.get('has_homepro_match'):
            if 'homepro_url' not in mapping:
                errors.append(f"Entry {i}: has_homepro_match=True but missing homepro_url")
            if 'homepro_hash_key' not in mapping:
                errors.append(f"Entry {i}: has_homepro_match=True but missing homepro_hash_key")
            else:
                hp_hash = mapping.get('homepro_hash_key', '')
                if not hash_pattern.match(hp_hash):
                    errors.append(f"Entry {i}: Invalid HomePro hash key format: {hp_hash}")

        # Check for duplicate URLs
        tw_url = mapping.get('thaiwatsadu_url', '')
        if tw_url in seen_urls:
            errors.append(f"Entry {i}: Duplicate Thai Watsadu URL: {tw_url}")
        seen_urls.add(tw_url)

    if errors:
        print(f"✗ Validation failed with {len(errors)} errors:")
        for error in errors[:10]:  # Show first 10 errors
            print(f"  - {error}")
        if len(errors) > 10:
            print(f"  ... and {len(errors) - 10} more errors")
        return False

    print(f"✓ Validation passed for {len(mappings)} entries")
    return True


def print_statistics(stats: Dict[str, int], total_mappings: int):
    """
    Print coverage statistics in a formatted table.

    Args:
        stats: Statistics dictionary
        total_mappings: Total number of mappings created
    """
    print("\n" + "="*60)
    print("GROUND TRUTH MASTER MAPPING STATISTICS")
    print("="*60)

    print(f"\nThai Watsadu Products:")
    print(f"  Total in ground truth:     {stats['total_products']}")
    print(f"  Found in master file:      {stats['thaiwatsadu_found']} ({stats['thaiwatsadu_found']/stats['total_products']*100:.1f}%)")
    print(f"  Not found in master:       {stats['thaiwatsadu_missing']} ({stats['thaiwatsadu_missing']/stats['total_products']*100:.1f}%)")
    print(f"  Duplicates merged:         {stats['duplicates_merged']}")

    print(f"\nHomePro Matches:")
    print(f"  Total matches in GT:       {stats['homepro_matches_total']}")
    hp_pct = stats['homepro_matches_found']/stats['homepro_matches_total']*100 if stats['homepro_matches_total'] > 0 else 0
    print(f"  Found in master file:      {stats['homepro_matches_found']} ({hp_pct:.1f}%)")
    print(f"  Not found in master:       {stats['homepro_matches_missing']}")

    print(f"\nProduct Match Distribution:")
    print(f"  Products with matches:     {stats['homepro_matches_found']}")
    print(f"  Products without matches:  {stats['no_match_products']}")
    if stats['thaiwatsadu_found'] > 0:
        match_rate = stats['homepro_matches_found'] / total_mappings * 100
        print(f"  Match rate:                {match_rate:.1f}%")

    print(f"\nOutput:")
    print(f"  Total mappings created:    {total_mappings}")

    print("="*60)


def main():
    """Main execution function."""

    print("="*60)
    print("GROUND TRUTH MASTER MAPPING GENERATOR")
    print("="*60)

    # File paths
    thaiwatsadu_file = 'apps/product_master/thaiwatsadu_products.json'
    homepro_file = 'apps/product_master/homepro_products.json'
    ground_truth_file = 'apps/test_awnser/ground_truth_cleaned.json'
    output_file = 'apps/product_master/ground_truth_master.json'

    # Load product master files
    thaiwatsadu_map = load_product_master(thaiwatsadu_file, 'Thai Watsadu')
    homepro_map = load_product_master(homepro_file, 'HomePro')

    # Load ground truth
    ground_truth_entries, ground_truth_by_key = load_ground_truth(ground_truth_file)

    # Build mapping
    mappings, stats = build_mapping(ground_truth_by_key, thaiwatsadu_map, homepro_map)

    # Print statistics
    print_statistics(stats, len(mappings))

    # Validate mappings
    if not validate_mapping(mappings):
        print("\n✗ Validation failed. Aborting.")
        return 1

    # Save output file
    print(f"\nSaving output to: {output_file}")
    try:
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(mappings, f, indent=2, ensure_ascii=False)

        # Get file size
        import os
        file_size = os.path.getsize(output_file)
        file_size_kb = file_size / 1024

        print(f"✓ Saved {len(mappings)} mappings ({file_size_kb:.1f} KB)")

    except Exception as e:
        print(f"✗ Error saving output file: {e}")
        return 1

    print("\n" + "="*60)
    print("COMPLETED SUCCESSFULLY")
    print("="*60)

    return 0


if __name__ == '__main__':
    import sys
    sys.exit(main())
