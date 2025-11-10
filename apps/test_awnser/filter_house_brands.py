#!/usr/bin/env python3
"""
Filter house brands from product match dataset.

This script removes records with retailer-exclusive house brands from the test answer
dataset to improve accuracy of cross-retailer brand matching analysis.

House brands (private label brands) cannot be used for cross-retailer matching because:
1. Each retailer has different product lines under these brand names
2. Same brand name doesn't indicate product equivalence across retailers
3. Including them creates false "same-brand" matches

Usage:
    # Default: filter test_awnser.json → test_awnser_filtered.json
    python3 filter_house_brands.py

    # Custom input/output
    python3 filter_house_brands.py --input data.json --output filtered.json

    # Dry run (show what would be filtered)
    python3 filter_house_brands.py --dry-run

    # Custom report directory
    python3 filter_house_brands.py --report-dir reports/
"""

import json
import logging
import argparse
import sys
from pathlib import Path
from typing import List, Dict, Any, Set, Tuple
from collections import defaultdict

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Define house brands to exclude (case-insensitive)
HOUSE_BRANDS = {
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
    'ZAGIO'
}


def normalize_brand_for_matching(brand: Any) -> str:
    """
    Normalize brand value for case-insensitive matching.

    Args:
        brand: Brand value (may be string, None, or other types)

    Returns:
        Normalized brand string (uppercase, stripped) or empty string
    """
    if brand is None or brand == "":
        return ""
    return str(brand).strip().upper()


def filter_house_brands(
    records: List[Dict[str, Any]],
    excluded_brands: Set[str]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Filter out records with house brands.

    Args:
        records: List of product records to filter
        excluded_brands: Set of house brand names to exclude (uppercase)

    Returns:
        Tuple of (filtered_records, excluded_records, statistics)
    """
    logger.info(f"Filtering records with {len(excluded_brands)} house brands")

    filtered_records = []
    excluded_records = []

    # Statistics tracking
    exclusions_by_brand = defaultdict(int)
    exclusions_by_retailer = defaultdict(int)
    total_records = len(records)

    for record in records:
        brand = record.get('brand', '')
        normalized_brand = normalize_brand_for_matching(brand)

        if normalized_brand in excluded_brands:
            # Record is excluded - track it
            retailer = record.get('retailer', 'Unknown')
            exclusions_by_brand[normalized_brand] += 1
            exclusions_by_retailer[retailer] += 1

            # Add exclusion metadata
            excluded_record = record.copy()
            excluded_record['exclusion_reason'] = 'house_brand'
            excluded_record['excluded_brand'] = normalized_brand
            excluded_records.append(excluded_record)
        else:
            # Record passes filter
            filtered_records.append(record)

    # Calculate statistics
    filtered_count = len(filtered_records)
    excluded_count = len(excluded_records)

    statistics = {
        'total_records': total_records,
        'filtered_out_count': excluded_count,
        'filtered_out_percentage': (excluded_count / total_records * 100) if total_records > 0 else 0,
        'retained_count': filtered_count,
        'retained_percentage': (filtered_count / total_records * 100) if total_records > 0 else 0,
        'exclusions_by_brand': dict(exclusions_by_brand),
        'exclusions_by_retailer': dict(exclusions_by_retailer),
        'house_brands_excluded': sorted(list(excluded_brands))
    }

    logger.info(f"Filtered out: {excluded_count:,} records ({statistics['filtered_out_percentage']:.1f}%)")
    logger.info(f"Retained: {filtered_count:,} records ({statistics['retained_percentage']:.1f}%)")

    return filtered_records, excluded_records, statistics


def generate_filter_report(
    statistics: Dict[str, Any],
    excluded_records: List[Dict[str, Any]],
    report_path: Path
) -> None:
    """
    Generate detailed filtering report with statistics and sample exclusions.

    Args:
        statistics: Dictionary containing filtering statistics
        excluded_records: List of excluded records
        report_path: Path to save the report
    """
    logger.info("Generating filtering report")

    # Add sample excluded records (first 10)
    sample_size = min(10, len(excluded_records))
    sample_excluded = excluded_records[:sample_size]

    # Create report
    report = {
        'summary': {
            'total_records': statistics['total_records'],
            'filtered_out': {
                'count': statistics['filtered_out_count'],
                'percentage': statistics['filtered_out_percentage']
            },
            'retained': {
                'count': statistics['retained_count'],
                'percentage': statistics['retained_percentage']
            }
        },
        'exclusions_by_brand': statistics['exclusions_by_brand'],
        'exclusions_by_retailer': statistics['exclusions_by_retailer'],
        'house_brands_excluded': statistics['house_brands_excluded'],
        'sample_excluded_records': sample_excluded
    }

    # Ensure report directory exists
    report_path.parent.mkdir(parents=True, exist_ok=True)

    # Save report
    with open(report_path, 'w', encoding='utf-8') as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    file_size = report_path.stat().st_size / 1024  # KB
    logger.info(f"Report saved to {report_path} ({file_size:.1f} KB)")

    # Print summary to console
    print("\n" + "="*70)
    print("HOUSE BRAND FILTERING REPORT")
    print("="*70)
    print(f"Total records:              {statistics['total_records']:,}")
    print(f"Filtered out:               {statistics['filtered_out_count']:,} ({statistics['filtered_out_percentage']:.1f}%)")
    print(f"Retained:                   {statistics['retained_count']:,} ({statistics['retained_percentage']:.1f}%)")
    print("\nExclusions by house brand:")
    for brand, count in sorted(statistics['exclusions_by_brand'].items(), key=lambda x: x[1], reverse=True):
        print(f"  {brand:30s}: {count:,} records")
    print("\nExclusions by retailer:")
    for retailer, count in sorted(statistics['exclusions_by_retailer'].items(), key=lambda x: x[1], reverse=True):
        print(f"  {retailer:20s}: {count:,} records")
    print("="*70 + "\n")


def save_filtered_dataset(
    filtered_records: List[Dict[str, Any]],
    output_path: Path
) -> None:
    """
    Save filtered dataset to JSON file.

    Args:
        filtered_records: List of filtered product records
        output_path: Path to output file
    """
    logger.info(f"Saving {len(filtered_records):,} filtered records to {output_path}")

    # Ensure parent directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    # Save with UTF-8 encoding and proper formatting
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(filtered_records, f, indent=2, ensure_ascii=False)

    # Report file size
    file_size = output_path.stat().st_size / (1024 * 1024)  # MB
    logger.info(f"Filtered dataset saved: {output_path} ({file_size:.2f} MB)")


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
        raise FileNotFoundError(f"Input file not found: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    logger.info(f"Loaded {len(data):,} records")
    return data


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description='Filter house brands from product match dataset',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Default filtering
  python3 filter_house_brands.py

  # Custom input/output files
  python3 filter_house_brands.py --input data.json --output filtered.json

  # Dry run (preview filtering without saving)
  python3 filter_house_brands.py --dry-run

  # Custom report directory
  python3 filter_house_brands.py --report-dir reports/

House brands excluded:
  BAGGAGIO, CALINA, FONTE, GIANT KINGKONG, GIANT KINGKONG PRO, GIANTTECH,
  KARTEN, KASSA, KASSA HOME, KASSA HOTEL, LIAO, LUZINO, MONET, MURANO,
  SANDI, TSS/GIANT KINGKONG, ZAGIO
        """
    )

    parser.add_argument(
        '--input',
        type=str,
        default='test_awnser.json',
        help='Input file path (default: test_awnser.json)'
    )

    parser.add_argument(
        '--output',
        type=str,
        default='test_awnser_filtered.json',
        help='Output file path (default: test_awnser_filtered.json)'
    )

    parser.add_argument(
        '--report-dir',
        type=str,
        default='save',
        help='Directory for reports (default: save/)'
    )

    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Show what would be filtered without saving files'
    )

    return parser.parse_args()


def main():
    """Main execution function."""
    try:
        # Parse arguments
        args = parse_arguments()

        # Resolve file paths
        script_dir = Path(__file__).parent
        input_path = script_dir / args.input
        output_path = script_dir / args.output
        report_dir = script_dir / args.report_dir
        report_path = report_dir / 'house_brand_filter_report.json'

        logger.info(f"Input file: {input_path}")
        logger.info(f"Output file: {output_path}")
        logger.info(f"Report directory: {report_dir}")
        logger.info(f"Dry run: {args.dry_run}")

        # Load input data
        records = load_json_file(input_path)

        # Filter house brands
        filtered_records, excluded_records, statistics = filter_house_brands(
            records,
            HOUSE_BRANDS
        )

        # Generate report
        generate_filter_report(statistics, excluded_records, report_path)

        if args.dry_run:
            logger.info("DRY RUN - No files were modified")
            logger.info(f"Would create: {output_path} ({len(filtered_records):,} records)")
            logger.info(f"Would exclude: {len(excluded_records):,} records")
        else:
            # Save filtered dataset
            save_filtered_dataset(filtered_records, output_path)

            # Verify integrity
            logger.info("Verifying record count integrity...")
            original_count = len(records)
            filtered_count = len(filtered_records)
            excluded_count = len(excluded_records)
            total_check = filtered_count + excluded_count

            if total_check == original_count:
                logger.info(f"✓ Integrity check passed: {filtered_count:,} + {excluded_count:,} = {original_count:,}")
            else:
                logger.error(f"✗ Integrity check failed! {filtered_count:,} + {excluded_count:,} = {total_check:,} (expected {original_count:,})")
                sys.exit(1)

            logger.info("✓ Filtering complete!")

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
