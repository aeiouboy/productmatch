#!/usr/bin/env python3
"""
Filter Thai Watsadu products to only include those in ground truth test set.

This creates a subset of thaiwatsadu_products.json containing only products
that have HomePro matches in the ground truth, so we can measure actual
precision/recall metrics.
"""

import json
from collections import defaultdict

# Load ground truth
with open('apps/test_awnser/test_awnser.json') as f:
    gt = json.load(f)

# Group by product name to find products with HomePro matches
by_name = defaultdict(list)
for item in gt:
    by_name[item.get('product_key', '')].append(item)

# Find Thai Watsadu URLs that have HomePro matches
tw_urls_with_homepro = set()
for product_key, items in by_name.items():
    has_tw = any(i.get('retailer') == 'ThaiWatsadu' for i in items)
    has_homepro = any(i.get('retailer') == 'HomePro' for i in items)
    if has_tw and has_homepro:
        tw_items = [i for i in items if i.get('retailer') == 'ThaiWatsadu']
        for tw_item in tw_items:
            url = tw_item.get('url')
            if url:
                tw_urls_with_homepro.add(url)

print(f"Found {len(tw_urls_with_homepro)} Thai Watsadu URLs with HomePro matches")

# Load all Thai Watsadu products
with open('apps/product_master/thaiwatsadu_products.json') as f:
    all_tw_products = json.load(f)

# Filter to only ground truth products
ground_truth_products = []
for product in all_tw_products:
    if product.get('url') in tw_urls_with_homepro:
        ground_truth_products.append(product)

print(f"Matched {len(ground_truth_products)} products from product master")

# Save filtered list
output_file = 'apps/product_master/thaiwatsadu_ground_truth.json'
with open(output_file, 'w', encoding='utf-8') as f:
    json.dump(ground_truth_products, f, indent=2, ensure_ascii=False)

print(f"✓ Saved to {output_file}")
print(f"\nRun E2E matcher with:")
print(f"  python3 -c 'import json; gt=json.load(open(\"{output_file}\")); print(len(gt))' # Check count")
print(f"  # Then modify E2E script to load this file instead")
