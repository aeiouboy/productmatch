#!/usr/bin/env python3
"""
ADW: Rule-Based Auto-Validator

Automatically validates obvious matches using predefined rules,
leaving only uncertain cases for manual review.
"""

import json
import re
from pathlib import Path
from difflib import SequenceMatcher

def normalize_brand(brand):
    """Normalize brand names for comparison."""
    if not brand:
        return ""
    brand = brand.upper().strip()
    # Handle common variations
    brand = brand.replace("-", " ").replace("_", " ")
    brand = re.sub(r'\s+', ' ', brand)
    return brand

def brands_match(brand1, brand2):
    """Check if two brands are the same (accounting for variations)."""
    b1 = normalize_brand(brand1)
    b2 = normalize_brand(brand2)

    if b1 == b2:
        return True

    # Known equivalents
    equivalents = [
        ("BARCO", "BARGO"),
        ("ECO DOOR", "ECO-DOOR", "ECODOOR"),
        ("MASTERWOOD", "PARAZZO"),  # Same manufacturer
    ]

    for group in equivalents:
        if b1 in group and b2 in group:
            return True

    # High similarity
    if SequenceMatcher(None, b1, b2).ratio() > 0.9:
        return True

    return False

def normalize_model(model):
    """Normalize model names."""
    if not model:
        return ""
    model = model.upper().strip()
    model = model.replace("-", "").replace("_", "").replace(" ", "")
    return model

def models_match(model1, model2):
    """Check if models match."""
    m1 = normalize_model(model1)
    m2 = normalize_model(model2)

    if not m1 or not m2:
        return None  # Uncertain if no model

    return m1 == m2

def parse_dimensions(dim_str):
    """Parse dimension string to extract width and height."""
    if not dim_str:
        return None

    # Extract numbers
    numbers = re.findall(r'\d+', dim_str)
    if len(numbers) >= 2:
        return (int(numbers[0]), int(numbers[1]))
    return None

def dimensions_match(dim1, dim2):
    """Check if dimensions match."""
    d1 = parse_dimensions(dim1)
    d2 = parse_dimensions(dim2)

    if not d1 or not d2:
        return None  # Uncertain

    return d1 == d2

def price_compatible(price1, price2, tolerance=0.30):
    """Check if prices are within tolerance."""
    if not price1 or not price2:
        return None

    ratio = abs(price1 - price2) / max(price1, price2)
    return ratio <= tolerance

def auto_validate(product, candidate):
    """
    Auto-validate a product-candidate pair.

    Returns:
        (is_match: bool|None, confidence: float, reasoning: str)
        None means uncertain - needs manual review
    """

    # Rule 1: Brand + Model + Dimensions must all match
    brand_ok = brands_match(product.get('brand'), candidate.get('brand'))
    model_ok = models_match(product.get('model'), candidate.get('model'))
    dim_ok = dimensions_match(product.get('dimensions'), candidate.get('dimensions'))
    price_ok = price_compatible(product.get('current_price'), candidate.get('current_price'))

    # HIGH CONFIDENCE MATCH
    if brand_ok and model_ok and dim_ok and price_ok:
        return (True, 0.95, f"Exact match: same brand, model, dimensions, and compatible price")

    # HIGH CONFIDENCE NON-MATCH: Different dimensions
    if brand_ok and model_ok == True and dim_ok == False:
        return (False, 0.90, f"Different dimensions despite same brand/model")

    # HIGH CONFIDENCE NON-MATCH: Different models
    if brand_ok and model_ok == False:
        return (False, 0.85, f"Different models (same brand)")

    # HIGH CONFIDENCE NON-MATCH: Different brands (not in known equivalents)
    if brand_ok == False and model_ok == False:
        return (False, 0.80, f"Different brands and models")

    # UNCERTAIN CASES - need manual review
    # - Missing model numbers
    # - Missing dimensions
    # - Price mismatch but other fields match
    # - Brand equivalents but different models

    return (None, 0.0, "Uncertain - needs manual review")

def main():
    print("═══════════════════════════════════════════════════")
    print("  ADW: Rule-Based Auto-Validator")
    print("═══════════════════════════════════════════════════\n")

    # Load batches
    print("[1/4] Loading validation batches...")
    with open('apps/output/validation_batches.json', 'r', encoding='utf-8') as f:
        all_batches = json.load(f)

    batches_with_candidates = [b for b in all_batches if b.get('candidates')]
    print(f"✓ Found {len(batches_with_candidates)} products with candidates\n")

    # Load checkpoint (skip already validated)
    checkpoint_file = Path('apps/output/.manual_validation_checkpoint.json')
    previous_results = []
    if checkpoint_file.exists():
        with open(checkpoint_file, 'r', encoding='utf-8') as f:
            checkpoint = json.load(f)
        previous_results = checkpoint.get('batch_results', [])
        validated_keys = {p['product_key'] for p in previous_results}
        print(f"[2/4] Found checkpoint with {len(validated_keys)} already validated products\n")
    else:
        validated_keys = set()
        print(f"[2/4] No checkpoint found, starting fresh\n")

    # Filter unprocessed
    unprocessed = [
        b for b in batches_with_candidates
        if b['product']['product_key'] not in validated_keys
    ]

    print(f"[3/4] Auto-validating {len(unprocessed)} products...")

    auto_validated = []
    manual_review_needed = []

    for batch in unprocessed:
        product = batch['product']
        candidates = batch.get('candidates', [])

        product_key = product['product_key']
        validated_matches = []
        needs_review = []

        for candidate in candidates:
            is_match, confidence, reasoning = auto_validate(product, candidate)

            if is_match is not None:
                # Confident decision
                validated_matches.append({
                    'candidate_key': candidate['product_key'],
                    'is_match': is_match,
                    'confidence': confidence,
                    'reasoning': reasoning
                })
            else:
                # Needs manual review
                needs_review.append(candidate)

        if needs_review:
            manual_review_needed.append({
                'product': product,
                'candidates': needs_review
            })

        if validated_matches or not needs_review:
            auto_validated.append({
                'product_key': product_key,
                'validated_matches': validated_matches
            })

    print(f"✓ Auto-validated: {len(auto_validated)} products")
    print(f"✓ Needs manual review: {len(manual_review_needed)} products\n")

    # Save results
    print("[4/4] Saving results...")

    # Merge previous results with new results
    all_validated = previous_results + auto_validated

    # Save auto-validated (merged)
    auto_file = Path('apps/output/.auto_validated.json')
    with open(auto_file, 'w', encoding='utf-8') as f:
        json.dump({'batch_results': all_validated}, f, ensure_ascii=False, indent=2)
    print(f"✓ Auto-validated saved to: {auto_file} ({len(all_validated)} total products)")

    # Save manual review queue
    review_file = Path('apps/output/.manual_review_queue.json')
    with open(review_file, 'w', encoding='utf-8') as f:
        json.dump(manual_review_needed, f, ensure_ascii=False, indent=2)
    print(f"✓ Manual review queue saved to: {review_file}\n")

    print("═══════════════════════════════════════════════════")
    print("Summary:")
    print(f"  Total products: {len(batches_with_candidates)}")
    print(f"  Already validated: {len(validated_keys)}")
    print(f"  Auto-validated now: {len(auto_validated)}")
    print(f"  Total auto-validated: {len(all_validated)}")
    print(f"  Needs manual review: {len(manual_review_needed)}")
    print(f"  Completion: {(len(all_validated) / len(batches_with_candidates) * 100):.1f}%")
    print("═══════════════════════════════════════════════════\n")

if __name__ == "__main__":
    main()
