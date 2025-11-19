# Chore: Fix Product Selection Bias in E2E Auto Matcher

## Metadata
adw_id: `14368b36`
prompt: `Fix product selection bias in adws/adw_e2e_auto_matcher.py Phase 1 (around lines 1434-1470). Current code pre-filters products to only those in ground_truth_master.json before selecting test samples, which creates selection bias. Change the logic to: 1) Load ALL products from thaiwatsadu_products.json without filtering (all 3846 products), 2) Randomly select max_products (e.g. 20) from the full set, 3) Load ground_truth_master.json separately and use it ONLY for validation (checking if found matches are correct), not for selection, 4) In the evaluation phase, for each product check IF it exists in ground truth THEN validate the match, ELSE report 'no ground truth available' but still show the match result. This tests real-world performance on random products instead of cherry-picked ones with known answers. Update console output to show: 'Selected 20 random products from thaiwatsadu_products.json', 'Ground truth available for X/20 products'. Test with 20 products and verify it now selects from all 3846 instead of just the 3746 in ground truth.`

## Chore Description

The current E2E auto matcher in `adws/adw_e2e_auto_matcher.py` has a critical selection bias flaw in Phase 1 (Product Loading). It pre-filters products to only include those present in `ground_truth_master.json` before selecting test samples, which means the system only tests on products with known answers. This creates an artificially optimistic evaluation that doesn't represent real-world performance.

**Current Flawed Logic (lines 1434-1470):**
1. Load ground truth master (3919 entries)
2. Load all Thai Watsadu products (3846 products)
3. **FILTER** Thai Watsadu to only products in ground truth (creates bias!)
4. Select max_products from the filtered set (cherry-picked samples)

**Target Logic:**
1. Load ALL Thai Watsadu products (3846 products) - no filtering
2. Randomly select max_products from the complete set (unbiased sampling)
3. Load ground truth separately as reference data only
4. During evaluation: validate matches against ground truth IF available, otherwise report "no ground truth"
5. Display statistics: "Ground truth available for X/Y products"

This change will test real-world performance on random products instead of cherry-picked ones with known answers.

## Relevant Files

- **adws/adw_e2e_auto_matcher.py** (lines 1404-1471): Contains the biased product loading logic in Phase 1 that needs fixing
- **apps/product_master/thaiwatsadu_products.json**: Source file with all 3846 Thai Watsadu products (should NOT be filtered)
- **apps/product_master/ground_truth_master.json**: Reference data with 3919 validation entries (should ONLY be used for validation, not selection)

## Step by Step Tasks

### 1. Refactor Phase 1 Product Loading Logic

- Remove the product filtering logic at lines 1434-1441 that filters `tw_all_products` to only those in `tw_hash_keys`
- Change `all_products = [p for p in tw_all_products if p.get('product_key') in tw_hash_keys]` to `all_products = tw_all_products` (no filtering)
- Update console message from "Filtered to X products matching ground_truth_master.json" to "Loaded X products from thaiwatsadu_products.json (no filtering)"
- Keep ground truth loading separate and only use it for validation lookups

### 2. Fix Random Selection Logic to Use Unfiltered Products

- Modify lines 1456-1469 (random selection logic) to use the complete unfiltered product set
- Remove the logic that prioritizes products with ground truth (`with_gt` and `without_gt` separation)
- Use simple random selection: `random.sample(all_products, max_products)` if max_products is specified
- Ensure the selection is truly random from all 3846 products, not biased toward ground truth

### 3. Update Console Output Messages

- Change "Selected X products: Y with ground truth, Z without" to "Selected X random products from thaiwatsadu_products.json"
- Add new message: "Ground truth available for Y/X products (Z.Z% coverage)"
- Update the final loading message to clarify the new separation: "Loaded X Thai Watsadu products for testing (ground truth used only for validation when available)"
- Add message when ground truth is missing for a product: "[yellow]⚠ No ground truth available for this product - showing match result without validation[/yellow]"

### 4. Ensure Ground Truth is Used Only for Validation

- Verify that `ground_truth_products` set is only accessed during validation phases, not during product selection
- Confirm that the evaluation logic (Phase 6, lines 1905+) checks IF a product exists in ground truth BEFORE attempting validation
- Add conditional validation logic: if product in ground truth → validate match, else → report "no ground truth available"
- Keep all matching logic (Phase 2-5) unchanged - it should work regardless of ground truth availability

### 5. Add Import for Random Module

- Add `import random` at the top of the file (around line 65-80 with other imports)
- Ensure random.seed() is set for reproducibility if needed (optional, can use timestamp-based seed)

### 6. Test the Changes

- Run with 20 products: `./adws/adw_e2e_auto_matcher.py --max-products 20 --dry-run`
- Verify console output shows "Selected 20 random products from thaiwatsadu_products.json"
- Verify it shows "Ground truth available for X/20 products" where X ≤ 20
- Check that product selection includes products NOT in ground truth (proves unbiased sampling)
- Confirm the total pool is 3846, not 3746 (by checking the initial load message)

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Check syntax
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# 2. Test with dry-run to verify selection is unbiased
./adws/adw_e2e_auto_matcher.py --max-products 20 --dry-run

# Expected output:
# - "Loaded 3846 total products from thaiwatsadu_products.json" (not 3746!)
# - "Selected 20 random products from thaiwatsadu_products.json"
# - "Ground truth available for X/20 products" (where X < 20 proves some products lack ground truth)

# 3. Run actual test with 20 products
./adws/adw_e2e_auto_matcher.py --max-products 20

# 4. Verify random selection produces different samples each run
./adws/adw_e2e_auto_matcher.py --max-products 10 --dry-run
./adws/adw_e2e_auto_matcher.py --max-products 10 --dry-run
# Compare output - should show different products selected

# 5. Check that evaluation handles missing ground truth gracefully
# (Verify in logs that products without ground truth still show match results)
```

## Notes

- **Critical Fix**: This addresses a fundamental flaw in evaluation methodology. Current approach artificially inflates performance metrics by testing only on products with known answers.
- **Real-World Testing**: After fix, the system will test on truly random products, giving honest performance metrics.
- **Ground Truth Coverage**: With 3919 ground truth entries for 3846 products, not all products have ground truth (some products may have been removed/updated). The evaluation should gracefully handle missing ground truth.
- **No Impact on Matching Logic**: This change only affects product selection and evaluation - the actual matching algorithms (Phase 2-5) remain unchanged.
- **Reproducibility**: Consider adding random seed based on workflow_id for reproducible test runs.
- **Performance Expectation**: After fix, recall/precision metrics may decrease slightly as they now reflect true performance on random data, not cherry-picked samples.
