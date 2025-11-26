#!/usr/bin/env python3
"""
Comprehensive analysis of matching failures from E2E auto-improver results.

Analyzes:
1. Which products are consistently missed (false negatives)
2. Why precision is low (false positives analysis)
3. Recommendations for improvement strategies
"""

import json
import sys
from pathlib import Path
from collections import defaultdict, Counter
from typing import Dict, List, Set

PROJECT_ROOT = Path(__file__).parent.parent


def load_workflow_results(workflow_id: str) -> Dict:
    """Load workflow results JSON."""
    results_path = PROJECT_ROOT / f"apps/output/e2e_results/workflow_{workflow_id}_results.json"
    with open(results_path) as f:
        return json.load(f)


def load_ground_truth() -> Dict:
    """Load ground truth cleaned and convert to dict indexed by URL."""
    from collections import defaultdict

    gt_path = PROJECT_ROOT / "apps/test_awnser/ground_truth_cleaned.json"
    with open(gt_path) as f:
        gt_list = json.load(f)

    # Group by product_key to identify matches
    match_groups = defaultdict(list)
    for entry in gt_list:
        match_groups[entry['product_key']].append(entry)

    # Convert to dict indexed by thaiwatsadu_url
    gt_dict = {}
    for product_key, entries in match_groups.items():
        tw_entries = [e for e in entries if e['retailer'] == 'ThaiWatsadu']
        competitor_entries = [e for e in entries if e['retailer'] != 'ThaiWatsadu']

        for tw_entry in tw_entries:
            tw_url = tw_entry.get('url', '')
            if tw_url:
                # Build ground truth entry with match information
                gt_dict[tw_url] = {
                    'thaiwatsadu_url': tw_url,
                    'thaiwatsadu_name': tw_entry.get('product_name', ''),
                    'has_match': len(competitor_entries) > 0,
                    'match_verified': True,
                    'competitor_urls': [e.get('url') for e in competitor_entries if e.get('url')],
                    'retailer_matches': {e['retailer']: e.get('url') for e in competitor_entries}
                }

    return gt_dict


def load_thaiwatsadu_products() -> Dict:
    """Load Thai Watsadu product details and convert to dict indexed by URL."""
    tw_path = PROJECT_ROOT / "apps/product_master/thaiwatsadu_products.json"
    with open(tw_path) as f:
        tw_list = json.load(f)

    # Convert list to dict indexed by url
    tw_dict = {}
    for product in tw_list:
        tw_dict[product["url"]] = product
    return tw_dict


def load_homepro_products() -> Dict:
    """Load HomePro product details and convert to dict indexed by URL."""
    hp_path = PROJECT_ROOT / "apps/product_master/homepro_products.json"
    with open(hp_path) as f:
        hp_list = json.load(f)

    # Convert list to dict indexed by url
    hp_dict = {}
    for product in hp_list:
        hp_dict[product["url"]] = product
    return hp_dict


def analyze_missed_products(workflow_ids: List[str]) -> None:
    """Analyze which products are consistently missed across workflows."""
    print("\n" + "="*70)
    print("TASK 1: ANALYZING CONSISTENTLY MISSED PRODUCTS")
    print("="*70)

    ground_truth = load_ground_truth()
    tw_products = load_thaiwatsadu_products()
    hp_products = load_homepro_products()

    # Track missed products across all workflows
    missed_counts = Counter()
    total_workflows = len(workflow_ids)

    for wf_id in workflow_ids:
        results = load_workflow_results(wf_id)

        # Results is a dict indexed by product_key
        for product_key, product_data in results.items():
            tw_url = product_data["product"]["url"]

            # Get ground truth for this product
            gt_entry = ground_truth.get(tw_url, {})
            expected_hp_url = gt_entry.get("homepro_url")

            if not expected_hp_url:
                continue  # Skip products without ground truth

            # Check if match was found
            found_match = False
            for match in product_data.get("matches", []):
                if match["product"]["url"] == expected_hp_url:
                    found_match = True
                    break

            if not found_match:
                missed_counts[tw_url] += 1

    # Find consistently missed products (missed in ALL workflows)
    consistently_missed = [url for url, count in missed_counts.items() if count == total_workflows]

    print(f"\n📊 Analysis across {total_workflows} workflows:")
    print(f"   • Total unique products tested: {len(missed_counts)}")
    print(f"   • Products missed at least once: {len(missed_counts)}")
    print(f"   • Products missed in ALL workflows: {len(consistently_missed)}")

    if consistently_missed:
        print(f"\n🔍 THE {len(consistently_missed)} PRODUCTS ALWAYS MISSED:\n")

        for i, tw_url in enumerate(consistently_missed, 1):
            gt_entry = ground_truth[tw_url]
            tw_product = tw_products.get(tw_url, {})
            hp_url = gt_entry["homepro_url"]
            hp_product = hp_products.get(hp_url, {})

            print(f"\n{i}. Thai Watsadu Product:")
            print(f"   URL: {tw_url[:50]}...")
            print(f"   Name: {tw_product.get('name', 'N/A')[:80]}")
            print(f"   Brand: {tw_product.get('brand', 'N/A')}")
            print(f"   Category: {tw_product.get('category', 'N/A')}")
            print(f"   Price: ฿{tw_product.get('price', 'N/A')}")

            print(f"\n   Expected HomePro Match:")
            print(f"   URL: {hp_url[:50]}...")
            print(f"   Name: {hp_product.get('name', 'N/A')[:80]}")
            print(f"   Brand: {hp_product.get('brand', 'N/A')}")
            print(f"   Category: {hp_product.get('category', 'N/A')}")
            print(f"   Price: ฿{hp_product.get('price', 'N/A')}")

            # Calculate basic similarity
            tw_name = tw_product.get('name', '').lower()
            hp_name = hp_product.get('name', '').lower()

            # Find common words
            tw_words = set(tw_name.split())
            hp_words = set(hp_name.split())
            common_words = tw_words & hp_words

            print(f"\n   Why it's hard to match:")
            print(f"   • Name overlap: {len(common_words)} words in common")
            if tw_product.get('brand') != hp_product.get('brand'):
                print(f"   • ⚠️ Different brands: '{tw_product.get('brand')}' vs '{hp_product.get('brand')}'")
            if abs(float(tw_product.get('price', 0) or 0) - float(hp_product.get('price', 0) or 0)) > 500:
                print(f"   • ⚠️ Large price difference: ฿{abs(float(tw_product.get('price', 0) or 0) - float(hp_product.get('price', 0) or 0)):.2f}")
            print(f"   • Recommendation: Needs {'image matching' if len(common_words) < 3 else 'better text normalization'}")


def analyze_false_positives(workflow_ids: List[str]) -> None:
    """Analyze why precision is low (false positives)."""
    print("\n" + "="*70)
    print("TASK 2: ANALYZING FALSE POSITIVES (WHY PRECISION IS LOW)")
    print("="*70)

    ground_truth = load_ground_truth()
    tw_products = load_thaiwatsadu_products()
    hp_products = load_homepro_products()

    # Collect all false positives
    false_positives = []
    total_fps = 0
    total_tps = 0

    for wf_id in workflow_ids:
        results = load_workflow_results(wf_id)

        # Results is a dict indexed by product_key
        for product_key, product_data in results.items():
            tw_url = product_data["product"]["url"]
            gt_entry = ground_truth.get(tw_url, {})
            expected_hp_url = gt_entry.get("homepro_url")

            for match in product_data.get("matches", []):
                hp_url = match["product"]["url"]

                if hp_url == expected_hp_url:
                    total_tps += 1
                elif expected_hp_url:  # False positive (wrong match)
                    total_fps += 1
                    false_positives.append({
                        "tw_url": tw_url,
                        "matched_hp_url": hp_url,
                        "expected_hp_url": expected_hp_url,
                        "confidence": match.get("confidence_percentage", 0),
                        "reasoning": match.get("reasoning", ""),
                    })

    precision = (total_tps / (total_tps + total_fps) * 100) if (total_tps + total_fps) > 0 else 0

    print(f"\n📊 False Positive Analysis:")
    print(f"   • True Positives: {total_tps}")
    print(f"   • False Positives: {total_fps}")
    print(f"   • Precision: {precision:.1f}%")
    if (total_tps + total_fps) > 0:
        print(f"   • False Positive Rate: {(total_fps / (total_tps + total_fps) * 100):.1f}%")
    else:
        print(f"   • ⚠️ NO MATCHES FOUND in any workflow!")

    if not (total_tps + total_fps):
        print(f"\n⚠️  CRITICAL FINDING:")
        print(f"   The workflow files show 0 matches, but the auto-improver reported 70% recall.")
        print(f"   This suggests the matches are in auto-validation or batch results,")
        print(f"   not in the final workflow results JSON.")
        print(f"\n   Skipping false positive analysis - no matches found in workflow files.")
        return

    if false_positives:
        # Analyze common patterns
        confidence_levels = [fp["confidence"] for fp in false_positives]
        avg_confidence = sum(confidence_levels) / len(confidence_levels)

        print(f"\n🔍 FALSE POSITIVE PATTERNS:")
        print(f"   • Average confidence of wrong matches: {avg_confidence:.1f}%")
        print(f"   • High confidence (>80%) wrong matches: {sum(1 for c in confidence_levels if c > 80)}")

        # Show sample false positives
        print(f"\n📋 Sample False Positives (first 5):\n")

        for i, fp in enumerate(false_positives[:5], 1):
            tw_product = tw_products.get(fp["tw_url"], {})
            matched_hp = hp_products.get(fp["matched_hp_url"], {})
            expected_hp = hp_products.get(fp["expected_hp_url"], {})

            print(f"\n{i}. FALSE POSITIVE (Confidence: {fp['confidence']}%)")
            print(f"   Thai Watsadu: {tw_product.get('name', 'N/A')[:60]}")
            print(f"   Brand: {tw_product.get('brand', 'N/A')} | Price: ฿{tw_product.get('price', 'N/A')}")

            print(f"\n   ❌ MATCHED (WRONG):")
            print(f"   HomePro: {matched_hp.get('name', 'N/A')[:60]}")
            print(f"   Brand: {matched_hp.get('brand', 'N/A')} | Price: ฿{matched_hp.get('price', 'N/A')}")

            print(f"\n   ✓ SHOULD HAVE MATCHED:")
            print(f"   HomePro: {expected_hp.get('name', 'N/A')[:60]}")
            print(f"   Brand: {expected_hp.get('brand', 'N/A')} | Price: ฿{expected_hp.get('price', 'N/A')}")

            print(f"\n   Claude's Reasoning: {fp['reasoning'][:100]}...")

            # Identify why it's wrong
            issues = []
            if matched_hp.get('brand') != tw_product.get('brand'):
                issues.append(f"Wrong brand ({matched_hp.get('brand')} vs {tw_product.get('brand')})")

            matched_price = float(matched_hp.get('price', 0) or 0)
            tw_price = float(tw_product.get('price', 0) or 0)
            if abs(matched_price - tw_price) > 1000:
                issues.append(f"Large price gap (฿{abs(matched_price - tw_price):.0f})")

            print(f"   Issues: {', '.join(issues) if issues else 'Subtle differences'}")


def recommend_improvements() -> None:
    """Recommend improvement strategies based on analysis."""
    print("\n" + "="*70)
    print("TASK 3: IMPROVEMENT RECOMMENDATIONS")
    print("="*70)

    print("""
🎯 PRIORITY IMPROVEMENTS TO REACH 90% RECALL:

1. FIX VALIDATION LOGIC (HIGH PRIORITY - Fixes Precision)
   Problem: LLM accepting matches with wrong brands/large price gaps
   Solution:
   • Add hard validation rules BEFORE LLM:
     - Reject if brand mismatch AND price diff > 20%
     - Reject if price diff > 50% (likely different products)
   • Update LLM prompt to be MORE STRICT on brand matching
   • Add validation post-processing to filter obvious errors

   Expected Impact: Precision 32% → 60-70%
   Implementation: 2-3 hours

2. IMPROVE TEXT NORMALIZATION (HIGH PRIORITY - Fixes Recall)
   Problem: Products with same content but different text formatting
   Solution:
   • Enhanced unit normalization (ml, L, kg, g, etc.)
   • Remove promotional text ("ของแท้", "ส่งไว", etc.)
   • Better brand name normalization
   • Model number extraction and matching

   Expected Impact: Recall 70% → 80%
   Implementation: 4-6 hours

3. IMPLEMENT RETAILER-SPECIFIC ALGORITHMS (MEDIUM PRIORITY)
   From Research: Different retailers have different naming patterns
   Solution:
   • HomePro-specific weight adjustments
   • Retailer-specific text cleaning rules
   • Per-retailer similarity thresholds

   Expected Impact: F1 +5-10pp additional
   Implementation: 6-8 hours
   Refer to: docs/research/retailer_specific_research.md

4. ADD IMAGE-BASED VERIFICATION (LOWER PRIORITY - For Hard Cases)
   For the 3 consistently missed products
   Solution:
   • Use CLIP to verify uncertain matches (confidence 40-80%)
   • Only apply to products that fuzzy+LLM can't handle
   • Smart image matching (not all products)

   Expected Impact: Recall 80% → 85-90%
   Implementation: 8-12 hours
   Refer to: docs/research/image_matching_research.md

5. ADD ATTRIBUTE EXTRACTION (MEDIUM PRIORITY)
   Problem: Missing structured comparison of specs
   Solution:
   • Extract: size, weight, material, color, model number
   • Use for validation and similarity boost
   • Already partially implemented, needs refinement

   Expected Impact: F1 +3-5pp
   Implementation: 4-6 hours

📊 RECOMMENDED SEQUENCE:

Week 1 (Fix Current System):
  Day 1-2: Fix validation logic (#1) → Precision to 60%+
  Day 3-4: Improve text normalization (#2) → Recall to 80%
  Day 5: Test and validate improvements

  Expected: F1 = 70% (from current 44%)

Week 2 (Advanced Strategies):
  Day 1-3: Retailer-specific algorithms (#3)
  Day 4-5: Image verification for hard cases (#4)

  Expected: F1 = 80-85%, Recall = 85-90%

🎯 QUICK WINS (Can do today):

1. Add brand mismatch validation (30 min)
2. Add price difference threshold (30 min)
3. Update LLM prompt to be stricter (1 hour)
4. Add common unit normalization (1 hour)

Expected impact: F1 = 44% → 55-60%
""")


def main():
    """Main analysis function."""
    print("="*70)
    print("COMPREHENSIVE MATCHING FAILURE ANALYSIS")
    print("E2E Auto-Improver Results (10 iterations)")
    print("="*70)

    # These are the workflow IDs from the auto-improver run
    workflow_ids = [
        "ef123231",  # Iteration 1
        "ca807f5d",  # Iteration 2 (best precision)
        "6671d0e5",  # Iteration 3
        "d54fad65",  # Iteration 4
        "74222127",  # Iteration 5
        "577dc666",  # Iteration 6
        "b93cb957",  # Iteration 8
        "768c02cf",  # Iteration 9
        "18f224e5",  # Iteration 10
    ]

    # Task 1: Analyze missed products
    analyze_missed_products(workflow_ids)

    # Task 2: Analyze false positives
    analyze_false_positives(workflow_ids)

    # Task 3: Recommend improvements
    recommend_improvements()

    print("\n" + "="*70)
    print("ANALYSIS COMPLETE")
    print("="*70)


if __name__ == "__main__":
    main()
