#!/usr/bin/env python3
"""
Script: filter_test_answer_retailers.py
Purpose: Filter test answer dataset to include only entries from 6 core retailers
Usage: python3 scripts/filter_test_answer_retailers.py
Dependencies: Python 3.x, json module
Author: Claude (ADW d1e30598)
Date: 2025-11-09
"""

import json
import sys
from pathlib import Path
from collections import Counter
from datetime import datetime

# ============================================================================
# CONFIGURATION
# ============================================================================

# Project root
SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parent

# Input and output paths
INPUT_FILE = PROJECT_ROOT / "apps" / "test_awnser" / "test_awnser_filtered.json"
OUTPUT_FILE = PROJECT_ROOT / "apps" / "test_awnser" / "test_awnser_core_retailers.json"

# Allowed retailers (case-sensitive)
ALLOWED_RETAILERS = [
    'ThaiWatsadu',
    'HomePro',
    'GlobalHouse',
    'DoHome',
    'Boonthavorn',
    'MegaHome'
]

# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def log_info(message):
    """Print info message with timestamp"""
    print(f"[INFO] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {message}")

def log_error(message):
    """Print error message with timestamp"""
    print(f"[ERROR] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {message}", file=sys.stderr)

def log_warn(message):
    """Print warning message with timestamp"""
    print(f"[WARN] {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - {message}", file=sys.stderr)

# ============================================================================
# VALIDATION
# ============================================================================

def validate_input_file():
    """Validate that the input file exists and is readable"""
    if not INPUT_FILE.exists():
        log_error(f"Input file not found: {INPUT_FILE}")
        return False

    if not INPUT_FILE.is_file():
        log_error(f"Input path is not a file: {INPUT_FILE}")
        return False

    log_info(f"Input file validated: {INPUT_FILE}")
    return True

# ============================================================================
# MAIN LOGIC
# ============================================================================

def load_data():
    """Load JSON data from input file with UTF-8 encoding"""
    log_info(f"Loading data from {INPUT_FILE.name}...")

    try:
        with open(INPUT_FILE, 'r', encoding='utf-8') as f:
            data = json.load(f)

        log_info(f"Successfully loaded {len(data)} entries")
        return data

    except json.JSONDecodeError as e:
        log_error(f"Invalid JSON in input file: {e}")
        return None
    except Exception as e:
        log_error(f"Error loading input file: {e}")
        return None

def analyze_retailers(data):
    """Analyze retailer distribution in the dataset"""
    log_info("Analyzing retailer distribution...")

    retailer_counts = Counter()
    for entry in data:
        retailer = entry.get('retailer', 'Unknown')
        retailer_counts[retailer] += 1

    log_info(f"Found {len(retailer_counts)} unique retailers:")
    for retailer, count in sorted(retailer_counts.items(), key=lambda x: x[1], reverse=True):
        status = "✓ KEEP" if retailer in ALLOWED_RETAILERS else "✗ REMOVE"
        log_info(f"  {status:10} {retailer:20} {count:6,} entries")

    return retailer_counts

def filter_data(data):
    """Filter data to include only allowed retailers"""
    log_info(f"Filtering data for {len(ALLOWED_RETAILERS)} allowed retailers...")

    filtered_data = []
    excluded_count = 0

    for entry in data:
        retailer = entry.get('retailer')

        if retailer in ALLOWED_RETAILERS:
            filtered_data.append(entry)
        else:
            excluded_count += 1

    log_info(f"Filtered: {len(filtered_data)} entries kept, {excluded_count} entries excluded")
    return filtered_data

def save_data(data):
    """Save filtered data to output file with UTF-8 encoding"""
    log_info(f"Saving filtered data to {OUTPUT_FILE.name}...")

    try:
        # Ensure output directory exists
        OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

        # Write with UTF-8 encoding and proper formatting
        with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

        log_info(f"Successfully saved {len(data)} entries to {OUTPUT_FILE}")
        return True

    except Exception as e:
        log_error(f"Error saving output file: {e}")
        return False

def validate_output(original_data, filtered_data):
    """Validate the filtered output"""
    log_info("Validating filtered data...")

    # Check retailer field exists and is valid
    invalid_entries = []
    retailer_counts = Counter()

    for i, entry in enumerate(filtered_data):
        retailer = entry.get('retailer')

        if not retailer:
            invalid_entries.append(i)
        elif retailer not in ALLOWED_RETAILERS:
            log_error(f"Entry {i} has disallowed retailer: {retailer}")
            return False
        else:
            retailer_counts[retailer] += 1

    if invalid_entries:
        log_error(f"Found {len(invalid_entries)} entries without retailer field")
        return False

    # Print final distribution
    log_info("Final retailer distribution:")
    for retailer in ALLOWED_RETAILERS:
        count = retailer_counts.get(retailer, 0)
        log_info(f"  {retailer:20} {count:6,} entries")

    # Verify expected count
    expected_count = 10903
    actual_count = len(filtered_data)
    if abs(actual_count - expected_count) > 100:  # Allow 100 entry tolerance
        log_warn(f"Entry count {actual_count} differs significantly from expected {expected_count}")
    else:
        log_info(f"Entry count {actual_count} matches expected ~{expected_count} ✓")

    # Verify UTF-8 encoding
    log_info("Verifying UTF-8 encoding and Thai text integrity...")
    thai_chars_found = False
    for entry in filtered_data[:100]:  # Sample first 100 entries
        product_name = entry.get('product_name', '')
        if any('\u0E00' <= char <= '\u0E7F' for char in product_name):
            thai_chars_found = True
            break

    if thai_chars_found:
        log_info("Thai characters detected - UTF-8 encoding verified ✓")
    else:
        log_warn("No Thai characters found in sample - check encoding")

    log_info("Validation complete ✓")
    return True

def generate_summary_report(original_data, filtered_data, original_retailer_counts):
    """Generate summary report of filtering operation"""
    log_info("=" * 70)
    log_info("FILTERING SUMMARY REPORT")
    log_info("=" * 70)

    filtered_retailer_counts = Counter()
    for entry in filtered_data:
        retailer = entry.get('retailer', 'Unknown')
        filtered_retailer_counts[retailer] += 1

    log_info(f"Original entries: {len(original_data):,}")
    log_info(f"Filtered entries: {len(filtered_data):,}")
    log_info(f"Excluded entries: {len(original_data) - len(filtered_data):,}")
    log_info(f"Retention rate: {len(filtered_data) / len(original_data) * 100:.1f}%")
    log_info("")

    log_info("EXCLUDED RETAILERS:")
    excluded_retailers = set(original_retailer_counts.keys()) - set(ALLOWED_RETAILERS)
    excluded_total = 0
    for retailer in sorted(excluded_retailers):
        count = original_retailer_counts[retailer]
        excluded_total += count
        log_info(f"  {retailer:20} {count:6,} entries")
    log_info(f"  {'TOTAL':20} {excluded_total:6,} entries")
    log_info("")

    log_info("INCLUDED RETAILERS:")
    for retailer in ALLOWED_RETAILERS:
        count = filtered_retailer_counts.get(retailer, 0)
        log_info(f"  {retailer:20} {count:6,} entries")
    log_info(f"  {'TOTAL':20} {len(filtered_data):6,} entries")
    log_info("=" * 70)

# ============================================================================
# MAIN FUNCTION
# ============================================================================

def main():
    """Main execution function"""
    log_info("Starting filter_test_answer_retailers.py")
    log_info(f"Allowed retailers: {', '.join(ALLOWED_RETAILERS)}")
    log_info("")

    # Validate input file
    if not validate_input_file():
        log_error("Input file validation failed")
        sys.exit(1)

    # Load data
    original_data = load_data()
    if original_data is None:
        log_error("Failed to load input data")
        sys.exit(1)

    # Analyze original data
    original_retailer_counts = analyze_retailers(original_data)
    log_info("")

    # Filter data
    filtered_data = filter_data(original_data)
    log_info("")

    # Validate filtered data
    if not validate_output(original_data, filtered_data):
        log_error("Output validation failed")
        sys.exit(1)
    log_info("")

    # Save filtered data
    if not save_data(filtered_data):
        log_error("Failed to save filtered data")
        sys.exit(1)
    log_info("")

    # Generate summary report
    generate_summary_report(original_data, filtered_data, original_retailer_counts)
    log_info("")

    log_info("Script completed successfully ✓")
    return 0

# ============================================================================
# EXECUTION
# ============================================================================

if __name__ == "__main__":
    sys.exit(main())
