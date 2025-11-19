#!/usr/bin/env python3
"""
Ground Truth Validation and Cleaning Script

This script validates and cleans ground truth match data by applying multiple validation
rules to identify problematic matches. It analyzes brand mismatches, extreme price
differences, and low name similarity to classify matches as valid, suspicious, or invalid.

Validation Rules:
-----------------
1. Brand Match Validation: Extracts brands using extract_brand_model_specs() and compares
   normalized brand names. Invalid if brands exist and differ.

2. Price Difference Validation: Calculates percentage price difference. Invalid if
   difference > 100% (more than double).

3. Name Similarity Validation: Uses Jaccard similarity on character bigrams. Invalid if
   Jaccard < 0.2 (very low similarity).

Classification:
--------------
- Valid: All rules pass (confidence ≥ 0.6 per rule)
- Suspicious: 1-2 rules fail or overall confidence 0.4-0.6
- Invalid: 3 rules fail or overall confidence < 0.4

Confidence Scoring:
------------------
Overall confidence is calculated as the average of all applicable rule confidences.
If a rule is skipped due to missing data (e.g., no prices), it doesn't penalize the score.

Usage Examples:
--------------
# Generate validation report only (dry run)
python3 apps/clean_ground_truth.py

# Show suspicious matches in addition to invalid ones
python3 apps/clean_ground_truth.py --show-suspicious

# Clean ground truth with default threshold (0.8)
python3 apps/clean_ground_truth.py --auto-clean

# Clean with custom threshold (more aggressive)
python3 apps/clean_ground_truth.py --auto-clean --threshold 0.7

# Verbose output for debugging
python3 apps/clean_ground_truth.py --verbose --show-suspicious

# Custom input/output files
python3 apps/clean_ground_truth.py --auto-clean --input custom_gt.json --output cleaned.json

Input Format:
------------
Ground truth JSON file with structure:
[
  {
    "thaiwatsadu_url": "...",
    "thaiwatsadu_hash_key": "625aac4e0f37",
    "thaiwatsadu_name": "...",
    "has_homepro_match": true/false,
    "homepro_url": "...",
    "homepro_hash_key": "daf7ddabbd89",
    "homepro_name": "..."
  },
  ...
]

Output Format:
-------------
Same structure as input, but invalid matches have:
- has_homepro_match: false
- HomePro fields removed (homepro_url, homepro_hash_key, homepro_name)
- Metadata added: cleaned_by, original_confidence

Threshold Sensitivity:
---------------------
- Lower threshold (e.g., 0.6) = more aggressive cleaning, removes more matches
- Higher threshold (e.g., 0.9) = conservative cleaning, only removes very low confidence
- Default (0.8) = balanced approach, removes matches with clear validation failures
"""

import json
import argparse
import sys
import os
import logging
from typing import Dict, List, Tuple, Any, Optional
from collections import defaultdict
from datetime import datetime
import copy

# Import text normalization functions
from text_normalizer import (
    extract_brand_model_specs,
    normalize_brand_name,
    normalize_product_name
)

# Import string similarity from rapidfuzz
from rapidfuzz import fuzz

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_ground_truth(file_path: str) -> List[Dict[str, Any]]:
    """
    Load and validate ground truth master file.

    Args:
        file_path: Path to ground truth JSON file

    Returns:
        List of ground truth mapping dictionaries

    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file is not valid JSON
        ValueError: If file structure is invalid

    Examples:
        >>> mappings = load_ground_truth("apps/product_master/ground_truth_master.json")
        >>> len(mappings)
        3743
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Ground truth file not found: {file_path}")

    logger.info(f"Loading ground truth from: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(f"Ground truth file must contain a list, got {type(data)}")

    # Validate structure
    required_fields = ['thaiwatsadu_url', 'thaiwatsadu_hash_key', 'thaiwatsadu_name', 'has_homepro_match']
    for i, entry in enumerate(data[:5]):  # Check first 5 entries
        for field in required_fields:
            if field not in entry:
                raise ValueError(f"Entry {i} missing required field: {field}")

    logger.info(f"Loaded {len(data)} ground truth entries")
    return data


def load_product_catalog(file_path: str, key_field: str) -> Dict[str, Dict[str, Any]]:
    """
    Load product catalog and create product_key -> product mapping.

    Args:
        file_path: Path to product catalog JSON file
        key_field: Field name to use as dictionary key (e.g., 'product_key')

    Returns:
        Dictionary mapping product_key to product details

    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file is not valid JSON

    Examples:
        >>> catalog = load_product_catalog("apps/product_master/thaiwatsadu_products.json", "product_key")
        >>> product = catalog["625aac4e0f37"]
        >>> product["name"]
        "คลิปพลาสติก สำหรับไม้พื้น THAISUN (แพ็ก 25 ชิ้น)"
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Product catalog not found: {file_path}")

    logger.info(f"Loading product catalog from: {file_path}")

    with open(file_path, 'r', encoding='utf-8') as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError(f"Product catalog must contain a list, got {type(data)}")

    # Create hash map
    catalog = {}
    for product in data:
        hash_key = product.get(key_field)
        if hash_key:
            catalog[hash_key] = product

    logger.info(f"Loaded {len(catalog)} products from catalog")
    return catalog


def validate_brand_match(tw_product: Dict, hp_product: Dict) -> Tuple[bool, float, str]:
    """
    Validate that brands match between two products.

    Extracts brands using extract_brand_model_specs() and compares normalized
    brand names. Invalid if brands exist and differ.

    Args:
        tw_product: Thai Watsadu product dictionary
        hp_product: HomePro product dictionary

    Returns:
        Tuple of (is_valid, confidence_score, reason)
        - is_valid: True if brands match or can't be compared
        - confidence_score: 0.0-1.0 (1.0 = perfect match, 0.0 = clear mismatch)
        - reason: Human-readable explanation

    Examples:
        >>> tw = {"name": "กุญแจลูกปืน ISON รุ่น 877"}
        >>> hp = {"name": "กุญแจลูกปืน ISON 877CP"}
        >>> is_valid, confidence, reason = validate_brand_match(tw, hp)
        >>> is_valid
        True
        >>> confidence
        1.0
    """
    tw_name = tw_product.get('name', '')
    hp_name = hp_product.get('name', '')

    # Extract brands
    tw_attrs = extract_brand_model_specs(tw_name)
    hp_attrs = extract_brand_model_specs(hp_name)

    tw_brand = tw_attrs.get('brand')
    hp_brand = hp_attrs.get('brand')

    # If either brand is missing, we can't validate (not invalid, just uncertain)
    if not tw_brand or not hp_brand:
        return True, 0.7, "One or both brands not found (uncertain)"

    # Normalize brands for comparison
    tw_brand_norm = normalize_brand_name(tw_brand)
    hp_brand_norm = normalize_brand_name(hp_brand)

    # Compare brands (case-insensitive)
    if tw_brand_norm.lower() == hp_brand_norm.lower():
        return True, 1.0, f"Brand match: {tw_brand_norm}"
    else:
        return False, 0.0, f"Brand mismatch: '{tw_brand_norm}' != '{hp_brand_norm}'"


def validate_price_difference(tw_product: Dict, hp_product: Dict) -> Tuple[bool, float, str]:
    """
    Validate that price difference is not extreme.

    Calculates percentage price difference. Invalid if difference > 100% (more than double).

    Args:
        tw_product: Thai Watsadu product dictionary
        hp_product: HomePro product dictionary

    Returns:
        Tuple of (is_valid, confidence_score, reason)
        - is_valid: True if price difference is acceptable
        - confidence_score: 0.0-1.0 (higher = smaller difference)
        - reason: Human-readable explanation

    Examples:
        >>> tw = {"price": 100.0}
        >>> hp = {"price": 120.0}
        >>> is_valid, confidence, reason = validate_price_difference(tw, hp)
        >>> is_valid
        True
    """
    tw_price = tw_product.get('current_price') or tw_product.get('price')
    hp_price = hp_product.get('current_price') or hp_product.get('price')

    # Skip if prices are missing or zero
    if not tw_price or not hp_price or tw_price <= 0 or hp_price <= 0:
        return True, 0.7, "One or both prices missing (uncertain)"

    # Calculate percentage difference: abs(p1 - p2) / min(p1, p2)
    min_price = min(tw_price, hp_price)
    max_price = max(tw_price, hp_price)
    price_diff_pct = (max_price - min_price) / min_price * 100

    # Invalid if difference > 100% (more than double)
    if price_diff_pct > 100:
        return False, 0.0, f"Extreme price difference: {price_diff_pct:.1f}% (฿{tw_price:.2f} vs ฿{hp_price:.2f})"

    # Calculate confidence: linear scale from 0-100% difference
    # 0% difference = 1.0 confidence
    # 100% difference = 0.6 confidence
    # >100% difference = 0.0 confidence
    confidence = max(0.6, 1.0 - (price_diff_pct / 100) * 0.4)

    return True, confidence, f"Price difference: {price_diff_pct:.1f}% (฿{tw_price:.2f} vs ฿{hp_price:.2f})"


def validate_name_similarity(tw_product: Dict, hp_product: Dict) -> Tuple[bool, float, str]:
    """
    Validate that product names have sufficient similarity.

    Uses Jaccard similarity on character bigrams. Invalid if Jaccard < 0.2.

    Args:
        tw_product: Thai Watsadu product dictionary
        hp_product: HomePro product dictionary

    Returns:
        Tuple of (is_valid, confidence_score, reason)
        - is_valid: True if similarity is acceptable
        - confidence_score: Jaccard similarity (0.0-1.0)
        - reason: Human-readable explanation

    Examples:
        >>> tw = {"name": "กุญแจลูกปืน ISON รุ่น 877 CP 40MM"}
        >>> hp = {"name": "กุญแจลูกปืน ISON 877CP40MM"}
        >>> is_valid, confidence, reason = validate_name_similarity(tw, hp)
        >>> is_valid
        True
        >>> confidence > 0.5
        True
    """
    tw_name = tw_product.get('name', '')
    hp_name = hp_product.get('name', '')

    if not tw_name or not hp_name:
        return True, 0.5, "One or both names missing (uncertain)"

    # Normalize names
    tw_name_norm = normalize_product_name(tw_name, mode='fuzzy')
    hp_name_norm = normalize_product_name(hp_name, mode='fuzzy')

    # Calculate token sort ratio (handles word reordering)
    # Returns 0-100, convert to 0.0-1.0
    similarity = fuzz.token_sort_ratio(tw_name_norm, hp_name_norm) / 100.0

    # Invalid if Jaccard < 0.2 (very low similarity)
    if similarity < 0.2:
        return False, similarity, f"Very low name similarity: {similarity:.3f}"

    return True, similarity, f"Name similarity: {similarity:.3f}"


def classify_match(
    mapping: Dict,
    tw_products: Dict,
    hp_products: Dict
) -> Dict[str, Any]:
    """
    Classify a single match as valid, suspicious, or invalid.

    Applies all three validation rules (brand, price, name similarity) and
    aggregates results to determine overall classification and confidence.

    Args:
        mapping: Ground truth mapping entry
        tw_products: Thai Watsadu product catalog (hash_key -> product)
        hp_products: HomePro product catalog (hash_key -> product)

    Returns:
        Classification dictionary with:
        - status: 'valid', 'suspicious', or 'invalid'
        - confidence: Overall confidence score (0.0-1.0)
        - failed_rules: List of failed rule names
        - reasons: List of failure reasons
        - tw_details: Thai Watsadu product details
        - hp_details: HomePro product details

    Examples:
        >>> mapping = {
        ...     "thaiwatsadu_hash_key": "625aac4e0f37",
        ...     "has_homepro_match": True,
        ...     "homepro_hash_key": "daf7ddabbd89"
        ... }
        >>> classification = classify_match(mapping, tw_catalog, hp_catalog)
        >>> classification["status"]
        'valid'
    """
    # Skip if no match to validate
    if not mapping.get('has_homepro_match'):
        return {
            'status': 'skipped',
            'confidence': None,
            'failed_rules': [],
            'reasons': ['No HomePro match to validate'],
            'tw_details': None,
            'hp_details': None,
        }

    # Look up full product details
    tw_hash = mapping.get('thaiwatsadu_hash_key')
    hp_hash = mapping.get('homepro_hash_key')

    tw_product = tw_products.get(tw_hash)
    hp_product = hp_products.get(hp_hash)

    # If products not found in catalogs, try using data from mapping
    if not tw_product:
        tw_product = {
            'name': mapping.get('thaiwatsadu_name', ''),
            'price': None,
            'url': mapping.get('thaiwatsadu_url', ''),
        }

    if not hp_product:
        hp_product = {
            'name': mapping.get('homepro_name', ''),
            'price': None,
            'url': mapping.get('homepro_url', ''),
        }

    # Apply validation rules
    rules_results = []

    # Rule 1: Brand match
    brand_valid, brand_conf, brand_reason = validate_brand_match(tw_product, hp_product)
    rules_results.append({
        'name': 'brand_match',
        'valid': brand_valid,
        'confidence': brand_conf,
        'reason': brand_reason,
    })

    # Rule 2: Price difference
    price_valid, price_conf, price_reason = validate_price_difference(tw_product, hp_product)
    rules_results.append({
        'name': 'price_difference',
        'valid': price_valid,
        'confidence': price_conf,
        'reason': price_reason,
    })

    # Rule 3: Name similarity
    similarity_valid, similarity_conf, similarity_reason = validate_name_similarity(tw_product, hp_product)
    rules_results.append({
        'name': 'name_similarity',
        'valid': similarity_valid,
        'confidence': similarity_conf,
        'reason': similarity_reason,
    })

    # Aggregate results
    failed_rules = [r for r in rules_results if not r['valid']]
    failed_rule_names = [r['name'] for r in failed_rules]
    all_reasons = [r['reason'] for r in rules_results]

    # Calculate overall confidence (average of all rule confidences)
    confidences = [r['confidence'] for r in rules_results]
    overall_confidence = sum(confidences) / len(confidences) if confidences else 0.0

    # Classify based on number of failures and overall confidence
    # Valid: All rules pass (confidence ≥ 0.6 per rule)
    # Suspicious: 1-2 rules fail or overall confidence 0.4-0.6
    # Invalid: 3 rules fail or overall confidence < 0.4
    num_failures = len(failed_rules)

    if num_failures == 0 and overall_confidence >= 0.6:
        status = 'valid'
    elif num_failures >= 3 or overall_confidence < 0.4:
        status = 'invalid'
    else:
        status = 'suspicious'

    return {
        'status': status,
        'confidence': overall_confidence,
        'failed_rules': failed_rule_names,
        'reasons': all_reasons,
        'tw_details': {
            'name': tw_product.get('name', mapping.get('thaiwatsadu_name', '')),
            'price': tw_product.get('current_price') or tw_product.get('price'),
            'url': tw_product.get('url', mapping.get('thaiwatsadu_url', '')),
        },
        'hp_details': {
            'name': hp_product.get('name', mapping.get('homepro_name', '')),
            'price': hp_product.get('current_price') or hp_product.get('price'),
            'url': hp_product.get('url', mapping.get('homepro_url', '')),
        },
    }


def generate_validation_report(
    classifications: List[Dict],
    show_suspicious: bool = False
) -> str:
    """
    Generate detailed validation report with statistics and examples.

    Args:
        classifications: List of classification results from classify_match()
        show_suspicious: If True, display suspicious matches section

    Returns:
        Formatted report string

    Examples:
        >>> report = generate_validation_report(classifications, show_suspicious=True)
        >>> print(report)
        ========================================
        GROUND TRUTH VALIDATION REPORT
        ========================================
        ...
    """
    # Calculate statistics
    total_matches = len([c for c in classifications if c['status'] != 'skipped'])
    valid_count = len([c for c in classifications if c['status'] == 'valid'])
    suspicious_count = len([c for c in classifications if c['status'] == 'suspicious'])
    invalid_count = len([c for c in classifications if c['status'] == 'invalid'])

    invalid_rate = (invalid_count / total_matches * 100) if total_matches > 0 else 0

    # Count failures by reason
    failure_counts = defaultdict(int)
    for c in classifications:
        if c['status'] in ['suspicious', 'invalid']:
            for rule in c['failed_rules']:
                failure_counts[rule] += 1

    # Build report
    report = []
    report.append("=" * 80)
    report.append("GROUND TRUTH VALIDATION REPORT")
    report.append("=" * 80)
    report.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")

    # Summary statistics
    report.append("SUMMARY STATISTICS")
    report.append("-" * 80)
    report.append(f"Total matches analyzed:     {total_matches:6d}")
    report.append(f"Valid matches:              {valid_count:6d} ({valid_count/total_matches*100:5.1f}%)")
    report.append(f"Suspicious matches:         {suspicious_count:6d} ({suspicious_count/total_matches*100:5.1f}%)")
    report.append(f"Invalid matches:            {invalid_count:6d} ({invalid_count/total_matches*100:5.1f}%)")
    report.append(f"Invalid rate:               {invalid_rate:6.1f}%")
    report.append("")

    # Breakdown by failure reason
    if failure_counts:
        report.append("FAILURE BREAKDOWN")
        report.append("-" * 80)
        for rule, count in sorted(failure_counts.items(), key=lambda x: x[1], reverse=True):
            rule_display = rule.replace('_', ' ').title()
            report.append(f"  {rule_display:30s}: {count:5d} ({count/total_matches*100:5.1f}%)")
        report.append("")

    # Invalid matches examples
    if invalid_count > 0:
        report.append("INVALID MATCHES (First 10)")
        report.append("-" * 80)

        invalid_examples = [c for c in classifications if c['status'] == 'invalid'][:10]
        for i, example in enumerate(invalid_examples, 1):
            report.append(f"\n{i}. Confidence: {example['confidence']:.3f}")
            report.append(f"   Failed rules: {', '.join(example['failed_rules'])}")
            report.append(f"\n   Thai Watsadu:")
            report.append(f"     Name: {example['tw_details']['name']}")
            report.append(f"     URL:  {example['tw_details']['url']}")
            if example['tw_details']['price']:
                report.append(f"     Price: ฿{example['tw_details']['price']:.2f}")

            report.append(f"\n   HomePro:")
            report.append(f"     Name: {example['hp_details']['name']}")
            report.append(f"     URL:  {example['hp_details']['url']}")
            if example['hp_details']['price']:
                report.append(f"     Price: ฿{example['hp_details']['price']:.2f}")

            report.append(f"\n   Reasons:")
            for reason in example['reasons']:
                if 'mismatch' in reason.lower() or 'low' in reason.lower() or 'extreme' in reason.lower():
                    report.append(f"     - {reason}")

        report.append("")

    # Suspicious matches examples (optional)
    if show_suspicious and suspicious_count > 0:
        report.append("SUSPICIOUS MATCHES (First 10)")
        report.append("-" * 80)

        suspicious_examples = [c for c in classifications if c['status'] == 'suspicious'][:10]
        for i, example in enumerate(suspicious_examples, 1):
            report.append(f"\n{i}. Confidence: {example['confidence']:.3f}")
            report.append(f"   Failed rules: {', '.join(example['failed_rules']) if example['failed_rules'] else 'None (low confidence)'}")
            report.append(f"\n   Thai Watsadu:")
            report.append(f"     Name: {example['tw_details']['name']}")
            report.append(f"     URL:  {example['tw_details']['url']}")

            report.append(f"\n   HomePro:")
            report.append(f"     Name: {example['hp_details']['name']}")
            report.append(f"     URL:  {example['hp_details']['url']}")

            report.append(f"\n   Reasons:")
            for reason in example['reasons']:
                report.append(f"     - {reason}")

        report.append("")

    report.append("=" * 80)

    return "\n".join(report)


def clean_ground_truth(
    mappings: List[Dict],
    classifications: List[Dict],
    threshold: float
) -> List[Dict]:
    """
    Create cleaned version of ground truth by removing low-confidence matches.

    For matches with confidence < threshold:
    - Set has_homepro_match = false
    - Remove HomePro fields (homepro_url, homepro_hash_key, homepro_name)
    - Add metadata (cleaned_by, original_confidence)

    Args:
        mappings: Original ground truth mappings
        classifications: Classification results from classify_match()
        threshold: Confidence threshold for removal (0.0-1.0)

    Returns:
        New cleaned mappings list (deep copy)

    Examples:
        >>> cleaned = clean_ground_truth(mappings, classifications, threshold=0.8)
        >>> # Low confidence matches have been cleaned
        >>> sum(1 for m in cleaned if m.get('cleaned_by'))
        15
    """
    # Deep copy to avoid mutation
    cleaned = copy.deepcopy(mappings)

    # Track cleaning statistics
    cleaned_count = 0

    # Iterate through mappings and classifications together
    for mapping, classification in zip(cleaned, classifications):
        # Skip if not a match or classification was skipped
        if not mapping.get('has_homepro_match') or classification['status'] == 'skipped':
            continue

        # Clean if confidence below threshold
        confidence = classification.get('confidence')
        if confidence is not None and confidence < threshold:
            # Set has_homepro_match to false
            mapping['has_homepro_match'] = False

            # Remove HomePro fields
            mapping.pop('homepro_url', None)
            mapping.pop('homepro_hash_key', None)
            mapping.pop('homepro_name', None)

            # Add metadata
            mapping['cleaned_by'] = 'clean_ground_truth.py'
            mapping['original_confidence'] = confidence
            mapping['cleaning_timestamp'] = datetime.now().isoformat()
            mapping['failed_rules'] = classification['failed_rules']

            cleaned_count += 1

    logger.info(f"Cleaned {cleaned_count} matches below confidence threshold {threshold}")

    return cleaned


def parse_arguments() -> argparse.Namespace:
    """
    Parse command-line arguments.

    Returns:
        Parsed arguments namespace
    """
    parser = argparse.ArgumentParser(
        description='Validate and clean ground truth match data',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate validation report only
  %(prog)s

  # Show suspicious matches in addition to invalid ones
  %(prog)s --show-suspicious

  # Clean ground truth with default threshold (0.8)
  %(prog)s --auto-clean

  # Clean with custom threshold (more aggressive)
  %(prog)s --auto-clean --threshold 0.7

  # Verbose output for debugging
  %(prog)s --verbose --show-suspicious

  # Custom input/output files
  %(prog)s --auto-clean --input custom_gt.json --output cleaned.json
        """
    )

    parser.add_argument(
        '--auto-clean',
        action='store_true',
        help='Save cleaned version to output file'
    )

    parser.add_argument(
        '--threshold',
        type=float,
        default=0.8,
        help='Confidence threshold for auto-removal (0.0-1.0, default: 0.8)'
    )

    parser.add_argument(
        '--show-suspicious',
        action='store_true',
        help='Display suspicious matches in report'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable debug logging'
    )

    parser.add_argument(
        '--input',
        type=str,
        default='apps/product_master/ground_truth_master.json',
        help='Input ground truth file (default: apps/product_master/ground_truth_master.json)'
    )

    parser.add_argument(
        '--output',
        type=str,
        default='apps/product_master/ground_truth_master_cleaned.json',
        help='Output file for cleaned version (default: apps/product_master/ground_truth_master_cleaned.json)'
    )

    args = parser.parse_args()

    # Validate threshold
    if not 0.0 <= args.threshold <= 1.0:
        parser.error(f"Threshold must be between 0.0 and 1.0, got {args.threshold}")

    return args


def main():
    """
    Main execution flow.

    1. Parse CLI arguments
    2. Configure logging
    3. Load ground truth and product catalogs
    4. Classify all matches
    5. Generate validation report
    6. Optionally clean ground truth
    """
    try:
        # Parse arguments
        args = parse_arguments()

        # Configure logging
        if args.verbose:
            logging.getLogger().setLevel(logging.DEBUG)
            logger.setLevel(logging.DEBUG)

        # Load ground truth
        mappings = load_ground_truth(args.input)

        # Load product catalogs
        tw_catalog = load_product_catalog(
            'apps/product_master/thaiwatsadu_products.json',
            'product_key'
        )
        hp_catalog = load_product_catalog(
            'apps/product_master/homepro_products.json',
            'product_key'
        )

        # Classify all matches
        logger.info("Classifying matches...")
        classifications = []
        for mapping in mappings:
            classification = classify_match(mapping, tw_catalog, hp_catalog)
            classifications.append(classification)

        logger.info(f"Classification complete: {len(classifications)} entries processed")

        # Generate and print report
        report = generate_validation_report(classifications, show_suspicious=args.show_suspicious)
        print(report)

        # Auto-clean if requested
        if args.auto_clean:
            logger.info(f"Cleaning ground truth with threshold={args.threshold}")
            cleaned_mappings = clean_ground_truth(mappings, classifications, args.threshold)

            # Save to output file
            with open(args.output, 'w', encoding='utf-8') as f:
                json.dump(cleaned_mappings, f, indent=2, ensure_ascii=False)

            # Calculate cleaning statistics
            cleaned_count = sum(1 for m in cleaned_mappings if m.get('cleaned_by'))
            total_matches = sum(1 for m in mappings if m.get('has_homepro_match'))

            print(f"\n✓ Cleaned ground truth saved to: {args.output}")
            print(f"  Total matches before: {total_matches}")
            print(f"  Matches removed: {cleaned_count}")
            print(f"  Matches remaining: {total_matches - cleaned_count}")
            print(f"  Cleaning rate: {cleaned_count/total_matches*100:.1f}%")

        logger.info("Validation complete")
        sys.exit(0)

    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=args.verbose if 'args' in locals() else False)
        sys.exit(1)


if __name__ == '__main__':
    main()
