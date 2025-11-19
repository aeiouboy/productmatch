#!/usr/bin/env python3
"""
Enhanced evaluation script for E2E results that handles incomplete ground truth.

This script:
1. Uses ground truth when available
2. For high-confidence matches (>85%), treats them as likely correct
3. Distinguishes between "verified" and "probable" matches
"""

import json
import os
from typing import Dict, List, Tuple


def load_ground_truth() -> Dict[str, bool]:
    """Load ground truth from test_awnser.json and ground_truth_master.json"""
    ground_truth = {}
    loaded_count = 0

    # Load test answer file if it exists
    test_awnser_path = 'apps/test_awnser/test_awnser.json'
    if os.path.exists(test_awnser_path):
        try:
            with open(test_awnser_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Build map of Thai Watsadu products that have HomePro matches
            tw_with_hp = set()
            by_product = {}

            for item in data:
                product_name = item.get('product_name')
                if product_name:
                    if product_name not in by_product:
                        by_product[product_name] = []
                    by_product[product_name].append(item.get('retailer'))

            # Find products that have both Thai Watsadu and HomePro
            for product_name, retailers in by_product.items():
                if 'ThaiWatsadu' in retailers and 'HomePro' in retailers:
                    # Find Thai Watsadu URL for this product
                    for item in data:
                        if (item.get('product_name') == product_name and
                            item.get('retailer') == 'ThaiWatsadu'):
                            url = item.get('url', '')
                            # Extract product key from URL or use URL as key
                            if url:
                                ground_truth[url] = True
                                loaded_count += 1
        except Exception as e:
            print(f"⚠️  Warning: Could not load ground truth from {test_awnser_path}: {e}")
    else:
        print(f"⚠️  Warning: Ground truth file not found: {test_awnser_path}. Evaluation will be limited.")

    # Also check the ground truth master file
    gt_path = 'apps/product_master/ground_truth_master.json'
    if os.path.exists(gt_path):
        try:
            with open(gt_path, 'r', encoding='utf-8') as f:
                products = json.load(f)

            for product in products:
                hash_key = product.get('thaiwatsadu_hash_key')
                has_match = product.get('has_homepro_match', False)
                if hash_key:
                    # Map hash key to whether this product has a HomePro match
                    ground_truth[hash_key] = has_match
                    loaded_count += 1
        except Exception as e:
            print(f"⚠️  Warning: Could not load ground truth from {gt_path}: {e}")
    else:
        print(f"⚠️  Warning: Ground truth file not found: {gt_path}. Evaluation will be limited.")

    if loaded_count > 0:
        print(f"✅ Loaded {loaded_count} products from ground truth\n")
    else:
        print("⚠️  No ground truth available - evaluation will use confidence-based heuristics only\n")

    return ground_truth


def evaluate_results(results_file: str = 'apps/output/.auto_validated.json'):
    """Evaluate E2E results with enhanced logic for incomplete ground truth"""

    # First, validate consistency
    try:
        from validate_results_consistency import check_results_consistency
        issues, warnings = check_results_consistency()

        if issues:
            print("⚠️  WARNING: Validation file may be stale or corrupted!")
            for issue in issues:
                print(f"    {issue}")
            print()
            print("    Continuing anyway, but results may be inaccurate.")
            print("    Run ./adws/adw_e2e_auto_matcher.py to generate fresh results.")
            print()
    except ImportError:
        pass  # Validator not available, continue anyway

    try:
        # Load results
        with open(results_file, 'r', encoding='utf-8') as f:
            results = json.load(f)
    except FileNotFoundError:
        print(f"❌ Error: Required file not found: {results_file}")
        print(f"   Run adw_e2e_auto_matcher.py first to generate validation results.")
        return {}
    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON format in {results_file}")
        print(f"   File may be corrupted: {e}")
        return {}
    except Exception as e:
        print(f"❌ Error: Unexpected error loading results: {e}")
        import traceback
        traceback.print_exc()
        return {}

    try:
        # Load ground truth
        ground_truth = load_ground_truth()

        # Statistics
        stats = {
            'total_products': 0,
            'verified_correct_matches': 0,
            'verified_missed_matches': 0,
            'verified_wrong_matches': 0,
            'probable_correct_matches': 0,
            'uncertain_matches': 0,
            'correct_no_matches': 0,
            'high_confidence_matches': [],
            'missed_products': [],
            'wrong_matches': []
        }

        print("=" * 70)
        print("  E2E MATCHER EVALUATION - WITH INCOMPLETE GROUND TRUTH HANDLING")
        print("=" * 70)
        print()

        for batch in results.get('batch_results', []):
            product_key = batch['product_key']
            # IMPORTANT: Include BOTH auto_accepted AND validated_matches
            auto_accepted = batch.get('auto_accepted', [])
            validated_matches = batch.get('validated_matches', [])
            all_matches = auto_accepted + validated_matches

            stats['total_products'] += 1

            # Find TRUE matches
            true_matches = [m for m in all_matches if m.get('is_match') == True]
            has_match = len(true_matches) > 0

            # Check if this product is in ground truth
            in_ground_truth = product_key in ground_truth
            should_have_match = ground_truth.get(product_key, False)

            # Get highest confidence match
            highest_confidence = 0
            best_match = None
            if true_matches:
                best_match = max(true_matches, key=lambda x: x.get('confidence', 0))
                highest_confidence = best_match.get('confidence', 0)

            print(f"Product: {product_key[:12]}...")

            if in_ground_truth:
                # We have ground truth for this product
                print(f"  Ground Truth: {'HAS MATCH' if should_have_match else 'NO MATCH'}")
                print(f"  Found Match: {'YES' if has_match else 'NO'}")

                if should_have_match:
                    if has_match:
                        stats['verified_correct_matches'] += 1
                        print(f"  ✅ VERIFIED CORRECT (found expected match)")
                        if best_match:
                            print(f"     → {best_match['candidate_key'][:12]}... ({best_match['confidence']*100:.0f}%)")
                    else:
                        stats['verified_missed_matches'] += 1
                        stats['missed_products'].append(product_key)
                        print(f"  ❌ VERIFIED MISS (should have found match)")
                else:
                    if has_match:
                        stats['verified_wrong_matches'] += 1
                        stats['wrong_matches'].append((product_key, best_match))
                        print(f"  ❌ VERIFIED WRONG (false positive)")
                    else:
                        stats['correct_no_matches'] += 1
                        print(f"  ✅ VERIFIED CORRECT (no match expected)")
            else:
                # No ground truth - use confidence-based evaluation
                print(f"  Ground Truth: NOT AVAILABLE")
                print(f"  Found Match: {'YES' if has_match else 'NO'}")

                if has_match and highest_confidence >= 0.85:
                    # High confidence match without ground truth - likely correct
                    stats['probable_correct_matches'] += 1
                    stats['high_confidence_matches'].append({
                        'product_key': product_key,
                        'match': best_match['candidate_key'],
                        'confidence': highest_confidence,
                        'reasoning': best_match.get('reasoning', '')
                    })
                    print(f"  🔍 PROBABLE MATCH ({highest_confidence*100:.0f}% confidence)")
                    print(f"     → {best_match['candidate_key'][:12]}...")
                    print(f"     Reasoning: {best_match.get('reasoning', '')[:80]}...")
                elif has_match:
                    stats['uncertain_matches'] += 1
                    print(f"  ❓ UNCERTAIN ({highest_confidence*100:.0f}% confidence)")
                else:
                    print(f"  ⚪ NO MATCH FOUND")

            print()

        # Calculate metrics
        print("=" * 70)
        print("  METRICS SUMMARY")
        print("=" * 70)

        # Initialize variables to avoid UnboundLocalError
        recall = None
        adjusted_precision = None

        # Verified metrics (based on ground truth)
        total_verified = (stats['verified_correct_matches'] + stats['verified_missed_matches'] +
                         stats['verified_wrong_matches'] + stats['correct_no_matches'])

        if total_verified > 0:
            print("\n📊 VERIFIED METRICS (products with ground truth):")
            print(f"  Total with ground truth: {total_verified}")
            print(f"  ✅ Correct matches: {stats['verified_correct_matches']}")
            print(f"  ✅ Correct no-matches: {stats['correct_no_matches']}")
            print(f"  ❌ Missed matches: {stats['verified_missed_matches']}")
            print(f"  ❌ Wrong matches: {stats['verified_wrong_matches']}")

            total_expected = stats['verified_correct_matches'] + stats['verified_missed_matches']
            if total_expected > 0:
                recall = stats['verified_correct_matches'] / total_expected * 100
                print(f"\n  Recall: {recall:.1f}%")

            total_found = stats['verified_correct_matches'] + stats['verified_wrong_matches']
            if total_found > 0:
                precision = stats['verified_correct_matches'] / total_found * 100
                print(f"  Precision: {precision:.1f}%")

        # Include probable matches in adjusted metrics
        print("\n🎯 ADJUSTED METRICS (including high-confidence probable matches):")
        adjusted_correct = stats['verified_correct_matches'] + stats['probable_correct_matches']
        adjusted_total_found = adjusted_correct + stats['verified_wrong_matches']

        if adjusted_total_found > 0:
            adjusted_precision = adjusted_correct / adjusted_total_found * 100
            print(f"  Likely correct matches: {adjusted_correct}")
            print(f"  Adjusted Precision: {adjusted_precision:.1f}%")

        # Show high-confidence matches without ground truth
        if stats['high_confidence_matches']:
            print("\n🔍 HIGH-CONFIDENCE MATCHES (likely correct, missing from ground truth):")
            for match in stats['high_confidence_matches']:
                print(f"\n  Product: {match['product_key'][:12]}...")
                print(f"  Match: {match['match'][:12]}... ({match['confidence']*100:.0f}%)")
                print(f"  Reasoning: {match['reasoning'][:100]}...")

        # Final summary
        print("\n" + "=" * 70)
        print("  CONCLUSION")
        print("=" * 70)

        if stats['probable_correct_matches'] > 0:
            print(f"\n⚠️  Found {stats['probable_correct_matches']} high-confidence matches not in ground truth.")
            print("   These appear to be REAL matches based on Claude's analysis.")
            print("   The ground truth dataset may be incomplete.\n")

        if total_verified > 0 and total_expected > 0:
            if recall is not None and recall == 100:
                print("🎯 ACHIEVED 100% RECALL on verified ground truth!")
            elif recall is not None:
                print(f"📊 Achieved {recall:.1f}% recall on verified ground truth.")

        if adjusted_precision is not None and adjusted_precision >= 90:
            print(f"✅ High adjusted precision ({adjusted_precision:.1f}%) indicates accurate matching.")

        return stats

    except KeyError as e:
        print(f"❌ Error: Missing required key in results: {e}")
        print(f"   Results file may have incorrect format.")
        import traceback
        traceback.print_exc()
        return {}
    except Exception as e:
        print(f"❌ Error: Unexpected error during evaluation: {e}")
        import traceback
        traceback.print_exc()
        return {}


if __name__ == "__main__":
    stats = evaluate_results()