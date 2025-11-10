#!/usr/bin/env python3
"""
Split product matches by brand type.

This script processes product match data and separates records into two categories:
1. Same-brand matches: Products with the same product_key that share the same brand
2. Cross-brand matches: Products with the same product_key but different brands

The script reads from test_awnser.json (or optionally test_awnser_filtered.json)
and outputs to:
- save/answer_samebrand.json
- save/answer_crossbrand.json

For filtered dataset (excluding house brands):
    python3 split_brand_matches.py --input-file test_awnser_filtered.json
"""

import json
import logging
import sys
import argparse
from pathlib import Path
from collections import defaultdict
from typing import List, Dict, Any

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_json_file(file_path: Path) -> List[Dict[str, Any]]:
    """
    Load JSON file with UTF-8 encoding.

    Args:
        file_path: Path to the JSON file

    Returns:
        List of product records

    Raises:
        FileNotFoundError: If the file doesn't exist
        json.JSONDecodeError: If the file contains invalid JSON
    """
    logger.info(f"Loading data from {file_path}")

    if not file_path.exists():
        raise FileNotFoundError(f"Source file not found: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    logger.info(f"Loaded {len(data)} records")
    return data


def load_all_master_data() -> Dict[str, List[Dict[str, Any]]]:
    """
    Load all retailer master data catalogs.

    Returns:
        Dictionary mapping retailer names to their product lists

    Raises:
        FileNotFoundError: If master data files don't exist
        json.JSONDecodeError: If files contain invalid JSON
    """
    logger.info("Loading master data from all retailers")

    # Get path to product_master directory
    script_dir = Path(__file__).parent
    master_dir = script_dir.parent / "product_master"

    # Define master data files with normalized retailer names
    master_files = {
        "ThaiWatsadu": "thaiwatsadu_products.json",
        "HomePro": "homepro_products.json",
        "DoHome": "dohome_products.json",
        "Boonthavorn": "boonthavorn_products.json",
        "GlobalHouse": "globalhouse_products.json",
        "MegaHome": "megahome_products.json"
    }

    master_data = {}

    for retailer, filename in master_files.items():
        file_path = master_dir / filename

        if not file_path.exists():
            logger.warning(f"Master data file not found: {file_path}")
            master_data[retailer] = []
            continue

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                products = json.load(f)
                master_data[retailer] = products
                logger.info(f"Loaded {len(products)} products from {retailer}")
        except Exception as e:
            logger.error(f"Error loading {retailer} master data: {e}")
            master_data[retailer] = []

    total_products = sum(len(products) for products in master_data.values())
    logger.info(f"Total master data loaded: {total_products} products from {len(master_data)} retailers")

    return master_data


def build_retailer_brand_map(master_data: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Dict[str, bool]]:
    """
    Build a mapping of retailers to their available brands.

    Args:
        master_data: Dictionary mapping retailer names to product lists

    Returns:
        Nested dictionary: {retailer: {brand: True}} for fast lookup
    """
    logger.info("Building retailer-brand mapping")

    brand_map = {}

    for retailer, products in master_data.items():
        brands = set()

        for product in products:
            brand = product.get('brand')
            if brand and str(brand).strip():
                # Normalize brand: case-insensitive, strip whitespace
                normalized_brand = str(brand).strip().lower()
                brands.add(normalized_brand)

        # Convert set to dict for fast lookup
        brand_map[retailer] = {brand: True for brand in brands}
        logger.info(f"{retailer}: {len(brands)} unique brands")

    return brand_map


def normalize_brand(brand: Any) -> str:
    """
    Normalize brand value to handle edge cases.

    Args:
        brand: Brand value (may be string, None, or other types)

    Returns:
        Normalized brand string (empty string for missing/null values)
    """
    if brand is None or brand == "":
        return ""
    return str(brand).strip()


def verify_brand_for_retailer(brand: str, retailer: str, brand_map: Dict[str, Dict[str, bool]]) -> bool:
    """
    Verify if a brand exists in a retailer's master data catalog.

    Args:
        brand: Brand name to verify
        retailer: Retailer name
        brand_map: Retailer-brand mapping

    Returns:
        True if brand is verified in retailer's catalog, False otherwise
    """
    # Handle empty or None brands
    if not brand or brand == "":
        return False

    # Handle retailer not in map
    if retailer not in brand_map:
        return False

    # Normalize brand for case-insensitive matching
    normalized_brand = brand.strip().lower()

    # Check if brand exists in retailer's catalog
    return normalized_brand in brand_map[retailer]


def group_by_product_key(records: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
    """
    Group records by product_key.

    Args:
        records: List of product records

    Returns:
        Dictionary mapping product_key to list of records
    """
    logger.info("Grouping records by product_key")

    grouped = defaultdict(list)
    for record in records:
        product_key = record.get('product_key', '')
        if not product_key:
            logger.warning(f"Record missing product_key: {record.get('url', 'unknown')}")
            continue
        grouped[product_key].append(record)

    logger.info(f"Found {len(grouped)} unique product keys")
    return grouped


def split_by_brand_type(
    grouped_records: Dict[str, List[Dict[str, Any]]],
    brand_map: Dict[str, Dict[str, bool]]
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Split grouped records into same-brand and cross-brand categories with brand verification.

    Args:
        grouped_records: Dictionary mapping product_key to list of records
        brand_map: Retailer-brand mapping for verification

    Returns:
        Tuple of (same_brand_records, cross_brand_records, verification_stats)
    """
    logger.info("Categorizing records by brand type with verification")

    same_brand_records = []
    cross_brand_records = []
    unverified_brands = []

    same_brand_products = 0
    cross_brand_products = 0
    verified_count = 0
    unverified_count = 0
    verification_failures = defaultdict(int)

    for product_key, records in grouped_records.items():
        # Extract all unique brands for this product_key
        brands = set()
        for record in records:
            brand = normalize_brand(record.get('brand'))
            brands.add(brand)

        # Remove empty string if there are other brands present
        if len(brands) > 1 and "" in brands:
            brands.discard("")

        # Categorize based on number of unique brands
        if len(brands) <= 1:
            # Same brand (or all missing brand info)
            # Now verify if the brand exists in each retailer's master data
            brand = list(brands)[0] if brands else ""

            if brand == "":
                # No brand info - mark as unverified
                for record in records:
                    record['brand_verified'] = False
                    record['verification_status'] = 'unverified'
                same_brand_records.extend(records)
                same_brand_products += 1
                unverified_count += len(records)
            else:
                # Verify brand for each retailer
                all_verified = True
                for record in records:
                    retailer = record.get('retailer', '')
                    is_verified = verify_brand_for_retailer(brand, retailer, brand_map)
                    record['brand_verified'] = is_verified

                    if not is_verified:
                        all_verified = False
                        verification_failures[retailer] += 1
                        unverified_brands.append({
                            'product_key': product_key,
                            'brand': brand,
                            'retailer': retailer,
                            'url': record.get('url', '')
                        })

                if all_verified:
                    for record in records:
                        record['verification_status'] = 'verified'
                    verified_count += len(records)
                else:
                    for record in records:
                        record['verification_status'] = 'unverified'
                    unverified_count += len(records)

                same_brand_records.extend(records)
                same_brand_products += 1
        else:
            # Multiple different brands - mark as cross-brand
            for record in records:
                record['brand_verified'] = False
                record['verification_status'] = 'cross-brand'
            cross_brand_records.extend(records)
            cross_brand_products += 1

    logger.info(f"Same-brand products: {same_brand_products} ({len(same_brand_records)} records)")
    logger.info(f"  - Verified: {verified_count} records")
    logger.info(f"  - Unverified: {unverified_count} records")
    logger.info(f"Cross-brand products: {cross_brand_products} ({len(cross_brand_records)} records)")

    # Build verification statistics
    verification_stats = {
        'total_records': len(same_brand_records) + len(cross_brand_records),
        'same_brand_products': same_brand_products,
        'cross_brand_products': cross_brand_products,
        'verified_count': verified_count,
        'unverified_count': unverified_count,
        'cross_brand_count': len(cross_brand_records),
        'verification_failures_by_retailer': dict(verification_failures),
        'unverified_brands': unverified_brands
    }

    return same_brand_records, cross_brand_records, verification_stats


def save_json_file(data: List[Dict[str, Any]], file_path: Path) -> None:
    """
    Save data to JSON file with UTF-8 encoding and proper formatting.

    Args:
        data: List of records to save
        file_path: Path to output file
    """
    logger.info(f"Saving {len(data)} records to {file_path}")

    # Ensure parent directory exists
    file_path.parent.mkdir(parents=True, exist_ok=True)

    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    # Get file size for reporting
    file_size = file_path.stat().st_size
    size_mb = file_size / (1024 * 1024)
    logger.info(f"Saved to {file_path} ({size_mb:.2f} MB)")


def validate_split(original_count: int, same_brand_count: int, cross_brand_count: int) -> bool:
    """
    Validate that the split maintains record count integrity.

    Args:
        original_count: Number of records in source file
        same_brand_count: Number of same-brand records
        cross_brand_count: Number of cross-brand records

    Returns:
        True if validation passes, False otherwise
    """
    total = same_brand_count + cross_brand_count

    if total != original_count:
        logger.error(f"Record count mismatch! Original: {original_count}, Split total: {total}")
        logger.error(f"Difference: {abs(total - original_count)} records")
        return False

    logger.info(f"✓ Validation passed: {total} total records")
    return True


def save_verification_report(verification_stats: Dict[str, Any], output_dir: Path) -> None:
    """
    Save detailed brand verification report.

    Args:
        verification_stats: Dictionary containing verification statistics
        output_dir: Directory to save the report
    """
    logger.info("Saving brand verification report")

    report_file = output_dir / "brand_verification_report.json"
    unverified_file = output_dir / "unverified_brands.json"

    # Save main verification report
    with open(report_file, 'w', encoding='utf-8') as f:
        json.dump(verification_stats, f, indent=2, ensure_ascii=False)

    logger.info(f"Verification report saved to {report_file}")

    # Save unverified brands list
    unverified_brands = verification_stats.get('unverified_brands', [])
    with open(unverified_file, 'w', encoding='utf-8') as f:
        json.dump(unverified_brands, f, indent=2, ensure_ascii=False)

    logger.info(f"Unverified brands list saved to {unverified_file} ({len(unverified_brands)} records)")


def print_summary(
    same_brand_records: List[Dict[str, Any]],
    cross_brand_records: List[Dict[str, Any]],
    verification_stats: Dict[str, Any]
) -> None:
    """
    Print summary statistics about the split with brand verification details.

    Args:
        same_brand_records: List of same-brand records
        cross_brand_records: List of cross-brand records
        verification_stats: Dictionary containing verification statistics
    """
    total = len(same_brand_records) + len(cross_brand_records)
    verified = verification_stats.get('verified_count', 0)
    unverified = verification_stats.get('unverified_count', 0)

    print("\n" + "="*70)
    print("SUMMARY - BRAND VERIFICATION RESULTS")
    print("="*70)
    print(f"Total records:              {total:,}")
    print(f"Same-brand matches:         {len(same_brand_records):,} records")
    print(f"  - Verified:               {verified:,} ({verified/total*100:.1f}%)")
    print(f"  - Unverified:             {unverified:,} ({unverified/total*100:.1f}%)")
    print(f"Cross-brand matches:        {len(cross_brand_records):,} records ({len(cross_brand_records)/total*100:.1f}%)")
    print("="*70)

    # Verification failures by retailer
    failures = verification_stats.get('verification_failures_by_retailer', {})
    if failures:
        print("\nBrand verification failures by retailer:")
        for retailer, count in sorted(failures.items(), key=lambda x: x[1], reverse=True):
            print(f"  {retailer:20s}: {count:,} failures")

    # Top unverified brands
    unverified_brands = verification_stats.get('unverified_brands', [])
    if unverified_brands:
        # Count frequency of each brand
        from collections import Counter
        brand_counts = Counter(item['brand'] for item in unverified_brands)
        top_brands = brand_counts.most_common(5)

        print("\nTop 5 unverified brands:")
        for brand, count in top_brands:
            print(f"  {brand:30s}: {count:,} occurrences")

    # Sample same-brand products
    if same_brand_records:
        print("\nSample verified same-brand match:")
        # Find a verified sample
        verified_sample = next((r for r in same_brand_records if r.get('brand_verified')), same_brand_records[0])
        print(f"  Product: {verified_sample.get('product_key', 'N/A')}")
        print(f"  Brand: {verified_sample.get('brand', 'N/A')}")
        print(f"  Retailer: {verified_sample.get('retailer', 'N/A')}")
        print(f"  Verified: {verified_sample.get('brand_verified', False)}")
        print(f"  Status: {verified_sample.get('verification_status', 'N/A')}")

    # Sample cross-brand products
    if cross_brand_records:
        print("\nSample cross-brand match:")
        sample = cross_brand_records[0]
        print(f"  Product: {sample.get('product_key', 'N/A')}")
        print(f"  Brand: {sample.get('brand', 'N/A')}")
        print(f"  Retailer: {sample.get('retailer', 'N/A')}")
        print(f"  Status: {sample.get('verification_status', 'N/A')}")

    print()


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description='Split product matches by brand type with brand verification',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Use original dataset (default)
  python3 split_brand_matches.py

  # Use filtered dataset (house brands excluded)
  python3 split_brand_matches.py --input-file test_awnser_filtered.json

The filtered dataset excludes retailer house brands like KASSA, GIANT KINGKONG,
etc. to improve accuracy of cross-retailer brand matching analysis.
        """
    )

    parser.add_argument(
        '--input-file',
        type=str,
        default='test_awnser.json',
        help='Input file name (default: test_awnser.json). Use test_awnser_filtered.json for dataset without house brands.'
    )

    return parser.parse_args()


def main():
    """Main execution function."""
    try:
        # Parse arguments
        args = parse_arguments()

        # Define file paths
        script_dir = Path(__file__).parent
        source_file = script_dir / args.input_file
        output_dir = script_dir / "save"
        same_brand_file = output_dir / "answer_samebrand.json"
        cross_brand_file = output_dir / "answer_crossbrand.json"

        logger.info(f"Processing input file: {args.input_file}")

        # Load source data
        records = load_json_file(source_file)
        original_count = len(records)

        # Load master data and build brand mapping
        master_data = load_all_master_data()
        brand_map = build_retailer_brand_map(master_data)

        # Group by product_key
        grouped = group_by_product_key(records)

        # Split by brand type with verification
        same_brand_records, cross_brand_records, verification_stats = split_by_brand_type(grouped, brand_map)

        # Validate split
        if not validate_split(original_count, len(same_brand_records), len(cross_brand_records)):
            logger.error("Validation failed! Aborting save.")
            sys.exit(1)

        # Save output files
        save_json_file(same_brand_records, same_brand_file)
        save_json_file(cross_brand_records, cross_brand_file)

        # Save verification report
        save_verification_report(verification_stats, output_dir)

        # Print summary
        print_summary(same_brand_records, cross_brand_records, verification_stats)

        logger.info("✓ Processing complete!")

    except FileNotFoundError as e:
        logger.error(f"File error: {e}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        logger.error(f"JSON parsing error: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
