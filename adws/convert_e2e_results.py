#!/usr/bin/env python3
"""
Convert E2E Auto Matcher results to adw_show_progress.py compatible format.

This script parses the validation results from adw_e2e_auto_matcher.py and
restructures them into the format expected by adw_show_progress.py.
"""

import json
import re
from pathlib import Path

def parse_validation_json(text):
    """Extract validation JSON from Claude's response."""
    validations = {}

    # Pattern to find product_X_candidate_Y validations
    pattern = r'"product_(\d+)_candidate_(\d+)":\s*\{([^}]+)\}'
    matches = re.findall(pattern, text, re.DOTALL)

    for product_idx, candidate_idx, json_content in matches:
        # Parse is_match
        is_match_match = re.search(r'"is_match":\s*(true|false)', json_content)
        # Parse confidence
        confidence_match = re.search(r'"confidence":\s*([\d.]+)', json_content)
        # Parse reasoning
        reasoning_match = re.search(r'"reasoning":\s*"([^"]*)"', json_content)

        key = f"product_{product_idx}_candidate_{candidate_idx}"
        validations[key] = {
            'is_match': is_match_match.group(1) == 'true' if is_match_match else False,
            'confidence': float(confidence_match.group(1)) if confidence_match else 0.0,
            'reasoning': reasoning_match.group(1) if reasoning_match else ''
        }

    return validations

def convert_results():
    """Convert E2E results to show_progress compatible format."""

    # Load E2E validation results
    e2e_file = Path("apps/output/.auto_validated.json")
    if not e2e_file.exists():
        print("Error: apps/output/.auto_validated.json not found")
        print("Run adw_e2e_auto_matcher.py first!")
        return

    with open(e2e_file) as f:
        e2e_data = json.load(f)

    # Parse each batch result
    batch_results = []

    for batch in e2e_data.get('batch_results', []):
        claude_response = batch.get('claude_response', '')
        products = batch.get('products', [])

        # Parse Claude's validations
        validations = parse_validation_json(claude_response)

        # Map validations back to product/candidate keys
        for product_idx, product_data in enumerate(products, 1):
            product = product_data.get('product', {})
            product_key = product.get('product_key', '')

            needs_review = product_data.get('needs_review', [])
            validated_matches = []

            for candidate_idx, candidate_data in enumerate(needs_review, 1):
                validation_key = f"product_{product_idx}_candidate_{candidate_idx}"
                validation = validations.get(validation_key, {})

                candidate = candidate_data.get('candidate', candidate_data)
                candidate_key = candidate.get('product_key', '')

                if validation:
                    validated_matches.append({
                        'candidate_key': candidate_key,
                        'is_match': validation.get('is_match', False),
                        'confidence': validation.get('confidence', 0.0),
                        'reasoning': validation.get('reasoning', '')
                    })

            if product_key:
                batch_results.append({
                    'product_key': product_key,
                    'validated_matches': validated_matches
                })

    # Create output in show_progress format
    output = {
        'processed_indices': list(range(len(batch_results))),
        'batch_results': batch_results
    }

    # Save converted results
    output_file = Path("apps/output/.auto_validated.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"✓ Converted {len(batch_results)} product validation results")
    print(f"✓ Saved to {output_file}")
    print(f"\nRun: uv run adws/adw_show_progress.py")

if __name__ == "__main__":
    convert_results()
