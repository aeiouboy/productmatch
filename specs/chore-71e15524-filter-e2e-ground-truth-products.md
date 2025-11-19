# Chore: Filter E2E Auto Matcher to Ground Truth Products Only

## Metadata
adw_id: `71e15524`
prompt: `Modify adws/adw_e2e_auto_matcher.py line 1433 to filter products: after loading all_products from JSON, add: all_products = [p for p in all_products if p.get('product_key') in ground_truth_products]. This ensures we only test products that have has_homepro_match=true in ground truth, for fair comparison with previous 35% recall baseline.`

## Chore Description
Modify the E2E auto matcher script to filter Thai Watsadu products to only those that have verified ground truth matches (has_homepro_match=true). This ensures:

1. **Fair baseline comparison**: Only test products where we know matches exist
2. **Accurate recall calculation**: Denominator is products with known matches, not all products
3. **Meaningful metrics**: 35% recall baseline is calculated against products with has_homepro_match=true

The change involves adding a list comprehension filter after loading all Thai Watsadu products from JSON, filtering by product_key against the ground_truth_products set.

## Relevant Files

- **adws/adw_e2e_auto_matcher.py** (lines 1420-1450) - Main file to modify. Contains the product loading logic that needs filtering
- **apps/product_master/ground_truth_master.json** - Ground truth data source containing has_homepro_match flags
- **apps/product_master/thaiwatsadu_products.json** - Full Thai Watsadu product catalog to be filtered

### Status: Already Implemented ✓

The requested modification has already been implemented at line 1436:
```python
all_products = [p for p in tw_all_products if p.get('product_key') in ground_truth_products]
```

## Step by Step Tasks

### 1. Verify Current Implementation
- [x] Check line 1436 in adw_e2e_auto_matcher.py
- [x] Confirm the filter logic matches specification: `p.get('product_key') in ground_truth_products`
- [x] Verify ground_truth_products set is built from entries with has_homepro_match=true (line 1422-1426)

### 2. Validate Logging and Metrics
- [x] Confirm logging shows total products loaded (line 1438)
- [x] Confirm logging shows filtered product count (line 1439)
- [x] Verify percentage calculation is accurate (line 1429)

### 3. Test the Implementation
- Run the E2E matcher with a small sample to verify:
  - Products are correctly filtered to only those in ground truth
  - Recall metrics are calculated against the correct denominator
  - No errors occur during filtering

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Test to ensure the code compiles
- `grep -n "all_products = \[p for p in" adws/adw_e2e_auto_matcher.py` - Verify filter line exists
- `./adws/adw_e2e_auto_matcher.py --max-products 10 --dry-run` - Test with dry run to verify loading logic
- `python3 -c "import json; gt = json.load(open('apps/product_master/ground_truth_master.json')); print(f'Total: {len(gt)}, With matches: {sum(1 for x in gt if x.get(\"has_homepro_match\"))}')"` - Verify ground truth data structure

## Notes

**Implementation Status**: This chore has already been completed. The code at line 1436 contains the exact filtering logic requested.

**Key Implementation Details**:
1. Ground truth products set is built from entries where `has_homepro_match=true` (lines 1422-1426)
2. Filter is applied after loading full Thai Watsadu catalog (line 1436)
3. Both pre-filter and post-filter counts are logged for transparency (lines 1438-1439)
4. The implementation handles missing files gracefully with try-except (lines 1441-1449)

**Impact on Metrics**:
- Previous baseline: Recall calculated against ALL Thai Watsadu products (~5,179)
- New baseline: Recall calculated against ONLY products with known matches (~1,800-2,000)
- This makes the 35% recall target more meaningful and comparable across runs
