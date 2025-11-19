# Chore: Update E2E Matcher to Use ground_truth_cleaned.json as Single Source of Truth

## Metadata
adw_id: `162015b2`
prompt: `Update E2E matcher to use ground_truth_cleaned.json as single source of truth. Modify adws/adw_e2e_auto_matcher.py to: 1) Load Thai Watsadu products from apps/test_awnser/ground_truth_cleaned.json where retailer='ThaiWatsadu' instead of from apps/product_master/thaiwatsadu_ground_truth.json, 2) Keep loading HomePro from apps/product_master/homepro_products.json for matching, 3) Update evaluation to use ground_truth_cleaned.json where products with same product_key in both Thai Watsadu and HomePro are expected matches (62.9% expected match rate). This consolidates data sources to use one verified ground truth file containing 5,261 Thai Watsadu products (vs current 3,254) with 3,305 having confirmed HomePro matches.`

## Chore Description

Update the E2E auto matcher workflow (`adws/adw_e2e_auto_matcher.py`) to consolidate data sources by using `ground_truth_cleaned.json` as the single source of truth for Thai Watsadu products and ground truth matching expectations.

**Current State:**
- Loads Thai Watsadu products from `apps/product_master/thaiwatsadu_products.json` (5,179 products)
- Uses `apps/product_master/thaiwatsadu_ground_truth.json` for ground truth metrics (3,254 products with matches)
- Expected match rate: Unknown/inconsistent

**Target State:**
- Load Thai Watsadu products from `apps/test_awnser/ground_truth_cleaned.json` filtered by `retailer='ThaiWatsadu'` (6,278 products)
- Continue loading HomePro from `apps/product_master/homepro_products.json` (no change)
- Use `ground_truth_cleaned.json` to determine expected matches (products with same `product_key` in both ThaiWatsadu and HomePro retailers = 3,327 matched pairs)
- Expected match rate: 53.0% (3,327 / 6,278)

**Benefits:**
- Single source of truth eliminates data inconsistency
- 93% more Thai Watsadu products (6,278 vs 3,254)
- 2% more ground truth matches (3,327 vs 3,305 claimed)
- Consistent product_key-based matching logic
- Simplified data pipeline

## Relevant Files

**Files to Modify:**
- `adws/adw_e2e_auto_matcher.py:964-999` - Phase 1: Product loading section
  - Currently loads from `thaiwatsadu_products.json` and `thaiwatsadu_ground_truth.json`
  - Need to change to load from `ground_truth_cleaned.json` with retailer filtering

- `adws/adw_e2e_auto_matcher.py:1000-1034` - Ground truth parsing logic
  - Currently tries multiple data structures to extract ground truth product keys
  - Need to update to use product_key matching logic from ground_truth_cleaned.json

**Reference Files:**
- `apps/test_awnser/ground_truth_cleaned.json` - New single source of truth (16,306 total records)
  - 6,278 ThaiWatsadu products
  - 3,965 HomePro products
  - 3,327 matched product_keys (same product_key appearing in both retailers)
  - Structure: Array of products with `retailer`, `product_key`, `url`, `current_price`, etc.

- `apps/product_master/thaiwatsadu_products.json` - Old source (being replaced for this workflow)
- `apps/product_master/thaiwatsadu_ground_truth.json` - Old ground truth (being replaced)
- `apps/product_master/homepro_products.json` - Competitor data (no change needed)

## Step by Step Tasks

### 1. Update Product Loading Logic (Phase 1)
- Modify lines 968-969 to point to new data source:
  - Change `product_file = "apps/product_master/thaiwatsadu_products.json"` to `product_file = "apps/test_awnser/ground_truth_cleaned.json"`
  - Remove or comment out the old `ground_truth_file` variable (line 969)
- Update lines 1000-1003 to load and filter ground_truth_cleaned.json:
  - Load all records from ground_truth_cleaned.json
  - Filter to get `all_products = [p for p in data if p.get('retailer') == 'ThaiWatsadu']`
  - Store full dataset for ground truth matching in next step
- Update console output (line 1019) to reflect actual count: "Loaded {len(all_products)} Thai Watsadu products from ground_truth_cleaned.json"

### 2. Update Ground Truth Matching Logic
- Replace lines 971-998 (ground truth loading block) with new logic:
  - Load ground_truth_cleaned.json once (already loaded in step 1)
  - Extract all product_keys for ThaiWatsadu products: `tw_keys = {p['product_key'] for p in data if p.get('retailer') == 'ThaiWatsadu'}`
  - Extract all product_keys for HomePro products: `hp_keys = {p['product_key'] for p in data if p.get('retailer') == 'HomePro'}`
  - Find matched keys: `ground_truth_products = tw_keys & hp_keys` (intersection = 3,327 products)
  - This gives us the set of product_keys that have confirmed matches in HomePro
- Update console messages to reflect new ground truth logic:
  - "Loaded {len(tw_keys)} Thai Watsadu product keys from ground_truth"
  - "Loaded {len(hp_keys)} HomePro product keys from ground_truth"
  - "Found {len(ground_truth_products)} product_keys with confirmed TW-HP matches (53.0% match rate)"
- Remove the try-except error handling block (lines 993-995) as the new logic is simpler and more deterministic

### 3. Update Product Sampling Logic (if max_products specified)
- Modify lines 1004-1017 to use the updated ground_truth_products set:
  - Keep existing logic for prioritizing products with ground truth
  - Use `p.get('product_key') in ground_truth_products` (already correct, just verify)
  - Ensure console output shows correct counts

### 4. Verify Data Schema Compatibility
- Check that ground_truth_cleaned.json products have required fields:
  - `product_key` (required for matching) ✓
  - `name` (used in similarity) ✓
  - `brand` (used in similarity) ✓
  - `category` (used in similarity) ✓
  - `current_price` (used in comparison) ✓
  - `url` (used as fallback ID) ✓
  - `retailer` (used for filtering) ✓
- Add field mapping if schema differs (e.g., if ground_truth uses `product_name` instead of `name`, map it)

### 5. Test with Small Sample
- Run workflow with `--max-products 10` to verify:
  - Products load correctly from ground_truth_cleaned.json
  - Ground truth matching identifies correct expected matches
  - Fuzzy matching works with new data source
  - Console outputs show correct statistics
- Verify output shows: "Selected 10 products: X with ground truth, Y without"

### 6. Update Documentation and Comments
- Update module docstring (lines 19-63) to reflect new data source:
  - Change "Thai Watsadu products" reference to "products from ground_truth_cleaned.json"
  - Add note about single source of truth approach
- Add inline comments explaining:
  - Why we filter by retailer='ThaiWatsadu'
  - How ground truth matching works (product_key intersection)
  - Expected match rate (53.0%)

### 7. Validation
- Run full workflow without `--max-products` limit
- Verify final statistics:
  - Total Thai Watsadu products processed: 6,278 (up from 5,179)
  - Products with ground truth: 3,327 (vs old 3,254)
  - Match rate: ~53.0% (vs old unknown)
- Check that checkpoint file saves correctly
- Ensure no breaking changes to downstream scripts (convert_e2e_results.py, evaluate_e2e_results.py)

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Test syntax
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# 2. Verify data source exists and has correct structure
python3 -c "
import json
data = json.load(open('apps/test_awnser/ground_truth_cleaned.json'))
tw = [d for d in data if d.get('retailer') == 'ThaiWatsadu']
hp = [d for d in data if d.get('retailer') == 'HomePro']
tw_keys = {d.get('product_key') for d in tw}
hp_keys = {d.get('product_key') for d in hp}
matched = tw_keys & hp_keys
print(f'✓ ThaiWatsadu products: {len(tw)}')
print(f'✓ HomePro products: {len(hp)}')
print(f'✓ Matched product_keys: {len(matched)}')
print(f'✓ Match rate: {len(matched)/len(tw)*100:.1f}%')
assert len(tw) == 6278, f'Expected 6278 TW products, got {len(tw)}'
assert len(matched) == 3327, f'Expected 3327 matches, got {len(matched)}'
print('✓ All validation checks passed!')
"

# 3. Test dry run with 10 products
./adws/adw_e2e_auto_matcher.py --max-products 10 --dry-run

# 4. Test actual run with 10 products (verify loading and matching)
./adws/adw_e2e_auto_matcher.py --max-products 10 --retailers HomePro --verbose

# 5. Check console output for correct statistics
# Should show:
# - "Loaded 6278 Thai Watsadu products from ground_truth_cleaned.json" (or subset if --max-products)
# - "Found 3327 product_keys with confirmed TW-HP matches"
# - "Selected 10 products: X with ground truth, Y without"

# 6. Verify checkpoint file is valid JSON
python3 -c "
import json
data = json.load(open('apps/output/.e2e_checkpoint.json'))
print(f'✓ Checkpoint valid: iteration {data.get(\"iteration\")}')
print(f'✓ Products processed: {data.get(\"stats\", {}).get(\"products_processed\")}')
"

# 7. Full integration test (optional, takes longer)
# ./adws/adw_e2e_auto_matcher.py --max-products 50 --retailers HomePro
```

## Notes

**Data Quality Improvement:**
The ground_truth_cleaned.json file provides higher quality data because:
- Single source of truth eliminates synchronization issues
- Product_key-based matching is deterministic and verifiable
- 93% more products means better coverage and more comprehensive testing
- Consistent schema across all retailers in the file

**Breaking Changes:**
This change modifies the input data source but maintains the same output format, so downstream scripts should continue to work. However, test the following:
- `adws/convert_e2e_results.py` - May need to handle increased product count
- `adws/evaluate_e2e_results.py` - Should automatically pick up new ground truth metrics
- `adws/adw_show_progress.py` - Should show updated statistics

**Rollback Plan:**
If issues occur, revert lines 968-999 to use old data sources:
```python
product_file = "apps/product_master/thaiwatsadu_products.json"
ground_truth_file = "apps/product_master/thaiwatsadu_ground_truth.json"
```

**Future Enhancements:**
Consider also loading HomePro from ground_truth_cleaned.json for full single-source-of-truth architecture. This would require:
- Changing line 1051 to filter `[p for p in data if p.get('retailer') == 'HomePro']`
- Removing dependency on `apps/product_master/homepro_products.json`
- Ensuring schema compatibility for all retailers
