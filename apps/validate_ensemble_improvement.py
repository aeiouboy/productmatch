#!/usr/bin/env python3
"""
Validation script to prove ensemble similarity improves recall.

This script compares:
- Baseline: Fuzzy-only matching (traditional approach)
- Ensemble: Multi-algorithm ensemble scoring

Expected: Recall improvement from 35% → 55%+ (minimum +20pp)

Usage:
    python3 apps/validate_ensemble_improvement.py --max-products 20 --verbose
    python3 apps/validate_ensemble_improvement.py --max-products 50
    python3 apps/validate_ensemble_improvement.py --all
"""

import os
import sys
import json
import argparse
from pathlib import Path
from typing import Dict, List, Tuple
from datetime import datetime

# Add apps directory to path
sys.path.insert(0, os.path.dirname(__file__))

from rapidfuzz import fuzz
from ensemble_similarity import compute_multi_similarity
from text_normalizer import normalize_product_name
from matching_config import get_ensemble_weights, get_ensemble_config

# Constants
GROUND_TRUTH_FILE = "apps/product_master/ground_truth_master.json"
OUTPUT_FILE = "apps/output/ensemble_validation_results.json"


def load_ground_truth(max_products: int = None) -> List[Dict]:
    """
    Load ground truth data for validation.

    Args:
        max_products: Maximum number of products to load (None = all)

    Returns:
        List of ground truth entries with source product and expected matches
    """
    if not os.path.exists(GROUND_TRUTH_FILE):
        raise FileNotFoundError(f"Ground truth file not found: {GROUND_TRUTH_FILE}")

    with open(GROUND_TRUTH_FILE, 'r', encoding='utf-8') as f:
        data = json.load(f)

    # Filter to only entries with matches
    entries_with_matches = [
        entry for entry in data
        if entry.get('matches') and len(entry['matches']) > 0
    ]

    if max_products:
        entries_with_matches = entries_with_matches[:max_products]

    return entries_with_matches


def normalize_text(text: str) -> str:
    """
    Normalize text for matching using text_normalizer.

    Args:
        text: Input text to normalize

    Returns:
        Normalized text
    """
    if not text:
        return ""
    return normalize_product_name(text)


def calculate_fuzzy_similarity(name1: str, name2: str) -> float:
    """
    Calculate traditional fuzzy similarity score.

    Args:
        name1: First product name
        name2: Second product name

    Returns:
        Similarity score (0-100)
    """
    norm1 = normalize_text(name1)
    norm2 = normalize_text(name2)

    if not norm1 or not norm2:
        return 0.0

    return fuzz.token_sort_ratio(norm1, norm2)


def calculate_ensemble_similarity(name1: str, name2: str) -> float:
    """
    Calculate ensemble similarity score.

    Args:
        name1: First product name
        name2: Second product name

    Returns:
        Similarity score (0-100)
    """
    norm1 = normalize_text(name1)
    norm2 = normalize_text(name2)

    if not norm1 or not norm2:
        return 0.0

    try:
        weights = get_ensemble_weights()
        return compute_multi_similarity(norm1, norm2, weights=weights)
    except Exception as e:
        print(f"Warning: Ensemble failed, falling back to fuzzy: {e}")
        return fuzz.token_sort_ratio(norm1, norm2)


def find_matches(
    source_product: Dict,
    candidate_products: List[Dict],
    threshold: float,
    use_ensemble: bool
) -> List[Dict]:
    """
    Find matches for a source product using either fuzzy or ensemble scoring.

    Args:
        source_product: Source product to match
        candidate_products: List of candidate products
        threshold: Minimum similarity threshold
        use_ensemble: Use ensemble (True) or fuzzy (False)

    Returns:
        List of matched products with scores
    """
    source_name = source_product.get('name', '')
    matches = []

    for candidate in candidate_products:
        candidate_name = candidate.get('name', '')

        if use_ensemble:
            score = calculate_ensemble_similarity(source_name, candidate_name)
        else:
            score = calculate_fuzzy_similarity(source_name, candidate_name)

        if score >= threshold:
            matches.append({
                'product_key': candidate.get('product_key'),
                'name': candidate_name,
                'score': score
            })

    # Sort by score descending
    matches.sort(key=lambda x: x['score'], reverse=True)
    return matches


def calculate_recall(
    predicted_keys: List[str],
    expected_keys: List[str]
) -> float:
    """
    Calculate recall metric.

    Recall = True Positives / (True Positives + False Negatives)
         = Matches Found / Total Expected Matches

    Args:
        predicted_keys: List of predicted product keys
        expected_keys: List of expected product keys

    Returns:
        Recall percentage (0-100)
    """
    if not expected_keys:
        return 0.0

    true_positives = len(set(predicted_keys) & set(expected_keys))
    total_expected = len(expected_keys)

    return (true_positives / total_expected) * 100


def run_validation(
    max_products: int = None,
    threshold: float = 30.0,
    verbose: bool = False
) -> Dict:
    """
    Run validation comparing fuzzy vs ensemble matching.

    Args:
        max_products: Maximum products to test (None = all)
        threshold: Minimum similarity threshold
        verbose: Print detailed progress

    Returns:
        Validation results dictionary
    """
    print(f"\n{'='*80}")
    print("ENSEMBLE SIMILARITY VALIDATION")
    print(f"{'='*80}\n")

    # Load ground truth
    print(f"Loading ground truth data (max_products={max_products})...")
    ground_truth = load_ground_truth(max_products)
    print(f"Loaded {len(ground_truth)} products with ground truth matches\n")

    # Load all candidate products (competitors)
    print("Loading candidate products...")
    all_candidates = []
    retailers = ['HomePro', 'DoHome', 'Boonthavorn', 'GlobalHouse', 'MegaHome']
    for retailer in retailers:
        file_path = f"apps/product_master/{retailer.lower()}_products.json"
        if os.path.exists(file_path):
            with open(file_path, 'r', encoding='utf-8') as f:
                products = json.load(f)
                all_candidates.extend(products)
    print(f"Loaded {len(all_candidates)} candidate products\n")

    # Run fuzzy matching
    print(f"Running FUZZY matching (threshold={threshold})...")
    fuzzy_results = []
    fuzzy_total_expected = 0
    fuzzy_total_found = 0

    for i, entry in enumerate(ground_truth):
        source = entry['source_product']
        expected_keys = [m.get('product_key') for m in entry.get('matches', [])]

        matches = find_matches(source, all_candidates, threshold, use_ensemble=False)
        predicted_keys = [m['product_key'] for m in matches]

        recall = calculate_recall(predicted_keys, expected_keys)
        fuzzy_total_expected += len(expected_keys)
        fuzzy_total_found += len(set(predicted_keys) & set(expected_keys))

        fuzzy_results.append({
            'product_key': source.get('product_key'),
            'expected_matches': len(expected_keys),
            'found_matches': len(set(predicted_keys) & set(expected_keys)),
            'recall': recall
        })

        if verbose:
            print(f"  [{i+1}/{len(ground_truth)}] {source.get('name', '')[:60]:60s} | "
                  f"Expected: {len(expected_keys):2d} | Found: {len(set(predicted_keys) & set(expected_keys)):2d} | "
                  f"Recall: {recall:5.1f}%")

    fuzzy_overall_recall = (fuzzy_total_found / fuzzy_total_expected * 100) if fuzzy_total_expected > 0 else 0
    print(f"Fuzzy Overall Recall: {fuzzy_overall_recall:.2f}% ({fuzzy_total_found}/{fuzzy_total_expected})\n")

    # Run ensemble matching
    print(f"Running ENSEMBLE matching (threshold={threshold})...")
    ensemble_results = []
    ensemble_total_expected = 0
    ensemble_total_found = 0

    for i, entry in enumerate(ground_truth):
        source = entry['source_product']
        expected_keys = [m.get('product_key') for m in entry.get('matches', [])]

        matches = find_matches(source, all_candidates, threshold, use_ensemble=True)
        predicted_keys = [m['product_key'] for m in matches]

        recall = calculate_recall(predicted_keys, expected_keys)
        ensemble_total_expected += len(expected_keys)
        ensemble_total_found += len(set(predicted_keys) & set(expected_keys))

        ensemble_results.append({
            'product_key': source.get('product_key'),
            'expected_matches': len(expected_keys),
            'found_matches': len(set(predicted_keys) & set(expected_keys)),
            'recall': recall
        })

        if verbose:
            print(f"  [{i+1}/{len(ground_truth)}] {source.get('name', '')[:60]:60s} | "
                  f"Expected: {len(expected_keys):2d} | Found: {len(set(predicted_keys) & set(expected_keys)):2d} | "
                  f"Recall: {recall:5.1f}%")

    ensemble_overall_recall = (ensemble_total_found / ensemble_total_expected * 100) if ensemble_total_expected > 0 else 0
    print(f"Ensemble Overall Recall: {ensemble_overall_recall:.2f}% ({ensemble_total_found}/{ensemble_total_expected})\n")

    # Calculate improvement
    improvement_pp = ensemble_overall_recall - fuzzy_overall_recall
    improvement_pct = ((ensemble_overall_recall / fuzzy_overall_recall) - 1) * 100 if fuzzy_overall_recall > 0 else 0

    # Summary
    print(f"{'='*80}")
    print("RESULTS SUMMARY")
    print(f"{'='*80}\n")
    print(f"Products tested:        {len(ground_truth)}")
    print(f"Total expected matches: {fuzzy_total_expected}\n")
    print(f"Fuzzy Recall:           {fuzzy_overall_recall:5.2f}%")
    print(f"Ensemble Recall:        {ensemble_overall_recall:5.2f}%")
    print(f"Improvement:            +{improvement_pp:5.2f}pp ({improvement_pct:+.1f}%)\n")

    if improvement_pp >= 20:
        print("✓ TARGET MET: Recall improved by 20pp or more!")
    elif improvement_pp >= 15:
        print("⚠ MINIMUM MET: Recall improved by 15pp (target is 20pp)")
    else:
        print(f"✗ TARGET NOT MET: Need +20pp improvement, got +{improvement_pp:.2f}pp")

    print(f"\n{'='*80}\n")

    # Prepare results
    results = {
        'metadata': {
            'timestamp': datetime.now().isoformat(),
            'products_tested': len(ground_truth),
            'threshold': threshold,
            'total_expected_matches': fuzzy_total_expected,
        },
        'fuzzy': {
            'total_found': fuzzy_total_found,
            'recall_percent': round(fuzzy_overall_recall, 2),
            'per_product_results': fuzzy_results
        },
        'ensemble': {
            'total_found': ensemble_total_found,
            'recall_percent': round(ensemble_overall_recall, 2),
            'per_product_results': ensemble_results,
            'configuration': get_ensemble_config()
        },
        'comparison': {
            'improvement_percentage_points': round(improvement_pp, 2),
            'improvement_percent': round(improvement_pct, 1),
            'target_met': improvement_pp >= 20,
            'minimum_met': improvement_pp >= 15
        }
    }

    # Save results
    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    print(f"Results saved to: {OUTPUT_FILE}")

    return results


def main():
    parser = argparse.ArgumentParser(
        description="Validate ensemble similarity improvement over fuzzy matching"
    )
    parser.add_argument(
        '--max-products',
        type=int,
        default=20,
        help='Maximum number of products to test (default: 20)'
    )
    parser.add_argument(
        '--all',
        action='store_true',
        help='Test all products (overrides --max-products)'
    )
    parser.add_argument(
        '--threshold',
        type=float,
        default=30.0,
        help='Similarity threshold (default: 30.0)'
    )
    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Print detailed progress for each product'
    )

    args = parser.parse_args()

    max_products = None if args.all else args.max_products

    try:
        run_validation(
            max_products=max_products,
            threshold=args.threshold,
            verbose=args.verbose
        )
    except Exception as e:
        print(f"\nError: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
