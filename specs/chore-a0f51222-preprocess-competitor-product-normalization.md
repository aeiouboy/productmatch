# Chore: Preprocess Competitor Product Normalization

## Metadata
adw_id: `a0f51222`
prompt: `Fix the text normalization preprocessing in adws/adw_e2e_auto_matcher.py to normalize ALL competitor products BEFORE fuzzy matching starts. In Phase 2 after loading competitor products (around line 1500), add a preprocessing step that: 1) Imports normalize_product_name from apps.text_normalizer, 2) For each competitor product, create a 'normalized_name' field by calling normalize_product_name(product['product_name'], mode='fuzzy'), 3) Store normalized_name alongside original product_name, 4) Update try_fuzzy_fallback() function to use comp_prod['normalized_name'] instead of comp_prod['product_name'] when calculating similarity scores, 5) Keep using original product_name for display and debugging. This ensures promotional text (1แถม1, BUY1GET1), Thai character variations (ล๊อค→ล็อก), unit spacing (5 กก.→5กก), and model numbers are normalized ONCE before any matching. Test with 20 products at 30% threshold and verify recall improves from 35% to 55%+ by finding the 13 previously-missed products.`

## Chore Description

Currently, the E2E auto matcher performs text normalization during every fuzzy matching calculation via the `_normalize_text()` function. This is inefficient as it normalizes the same competitor product names thousands of times (once for each Thai Watsadu product comparison).

This chore fixes the inefficiency and improves matching accuracy by:

1. **Pre-processing competitor products once** after loading them in Phase 2 (around line 1500)
2. **Storing normalized names** alongside original product names for efficient reuse
3. **Using pre-normalized names** in fuzzy matching calculations
4. **Preserving original names** for display, debugging, and ground truth validation

The normalization will apply `normalize_product_name(text, mode='fuzzy')` from `apps.text_normalizer`, which handles:
- Promotional text removal: `(1แถม1)`, `BUY1GET1`, etc.
- Thai character variations: `ล๊อค` → `ล็อก`
- Unit normalization: `5 กก.` → `5kg`, `40 มม` → `40mm`
- Model number standardization: `877 CP 40MM` → `877CP40MM`

**Expected Impact:** Improve recall from 35% to 55%+ by finding 13+ previously-missed matches, while reducing computation by ~50% (normalize once vs. normalize per comparison).

## Relevant Files

- `adws/adw_e2e_auto_matcher.py` - Main E2E auto matcher script
  - Lines 1493-1507: Phase 2 competitor product loading (add preprocessing here)
  - Lines 719-744: `try_fuzzy_fallback()` function (update to use normalized_name)
  - Lines 485-584: `_find_fuzzy_matches()` function (update to use normalized_name)
  - Lines 298-482: `_calculate_similarity()` function (update to use normalized_name)
  - Lines 126-159: `_normalize_text()` function (reference for current normalization logic)

- `apps/text_normalizer.py` - Text normalization module
  - Lines 754-808: `normalize_product_name()` function (import and use this)
  - Lines 320-352: `normalize_thai_chars()` function
  - Lines 450-473: `remove_promotional_text()` function
  - Lines 476-556: `normalize_units_comprehensive()` function

## Step by Step Tasks

### 1. Add Import for Text Normalizer
- Add `from apps.text_normalizer import normalize_product_name` to the imports section at the top of `adws/adw_e2e_auto_matcher.py`
- Place it near other `apps.*` imports (around line 95-110 where CLIP and attribute matching imports are)
- Verify import works by checking that `ENSEMBLE_SIMILARITY_AVAILABLE` flag is already checking for it

### 2. Add Preprocessing Step After Loading Competitor Products
- Locate Phase 2 competitor product loading (lines 1493-1507)
- After line 1506 (`console.print(f"\n[cyan]Total competitor products: {len(competitor_products)}[/cyan]")`), add preprocessing logic:
  - Loop through all `competitor_products`
  - For each product, create `normalized_name` field by calling `normalize_product_name(product.get('product_name', ''), mode='fuzzy')`
  - Store both `product_name` (original) and `normalized_name` in the product dict
  - Add progress indicator using `rich.progress` for large datasets
  - Add console output showing: `[green]✓ Pre-normalized {len(competitor_products)} competitor product names[/green]`

### 3. Update `_calculate_similarity()` to Use Normalized Names
- Locate `_calculate_similarity()` function (lines 298-482)
- Find where `name2 = _normalize_text(prod2.get('name', ''))` is called (line 347)
- Change to: `name2 = prod2.get('normalized_name', _normalize_text(prod2.get('name', '')))`
  - This uses `normalized_name` if available (for competitor products)
  - Falls back to `_normalize_text()` if not available (for Thai Watsadu products, which still need normalization)
- Keep `name1 = _normalize_text(prod1.get('name', ''))` unchanged (Thai Watsadu products)
- Add comment explaining the optimization

### 4. Update Brand, Description, and Category Normalization
- In `_calculate_similarity()`, find brand comparison (around line 371-377):
  - Change `brand2 = _normalize_text(prod2.get('brand', ''))` to use `normalized_brand` if available
- Find description comparison (around line 380-386):
  - Change `desc2 = _normalize_text(prod2.get('description', ''))` to use `normalized_description` if available
- Find category comparison (around line 389-395):
  - Change `cat2 = _normalize_text(prod2.get('category', ''))` to use `normalized_category` if available
- **Note:** For simplicity, may only normalize `product_name` in Step 2 and keep other fields using on-the-fly normalization

### 5. Verify `_find_fuzzy_matches()` Works Correctly
- Locate `_find_fuzzy_matches()` function (lines 485-584)
- Verify it calls `_calculate_similarity()` which now uses normalized names (line 545)
- Check that brand/model similarity calculations (lines 557-566) use proper field names
- Ensure no other places in the function call `_normalize_text()` on competitor products unnecessarily

### 6. Update `try_fuzzy_fallback()` Function
- Locate `try_fuzzy_fallback()` function (lines 719-744)
- Verify it passes `competitor_products` to `_find_fuzzy_matches()` (line 736)
- No changes needed here since it delegates to `_find_fuzzy_matches()`
- Add comment explaining that competitor products now have `normalized_name` field

### 7. Preserve Original Names for Display and Debugging
- Verify that all console output uses `product.get('product_name')` or `product.get('name')` (original)
- Check display in:
  - Match results output
  - Ground truth validation comparisons
  - LLM validation batch creation
  - Final report generation
- Ensure `normalized_name` is ONLY used for similarity calculations, never for display

### 8. Test with 20 Products at 30% Threshold
- Run: `./adws/adw_e2e_auto_matcher.py --max-products 20 --fuzzy-threshold 30`
- Capture baseline metrics BEFORE the changes
- Apply the changes from steps 1-7
- Run the same command again
- Compare results:
  - Verify recall improves from ~35% to 55%+
  - Verify precision remains stable (within 5% of baseline)
  - Verify 13+ previously-missed matches are now found
  - Check that processing time decreases (fewer normalization calls)

### 9. Validate Code Quality and Documentation
- Ensure proper error handling in preprocessing step (handle missing `product_name`)
- Add docstring updates to modified functions explaining normalized_name usage
- Check that no existing tests break (if any test `_calculate_similarity()` directly)
- Run syntax check: `python3 -m py_compile adws/adw_e2e_auto_matcher.py`
- Verify no import errors when running the script

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is valid
- `python3 -c "from apps.text_normalizer import normalize_product_name; print('Import OK')"` - Verify import works
- `./adws/adw_e2e_auto_matcher.py --max-products 5 --fuzzy-threshold 30 --skip-fuzzy` - Quick smoke test (skip fuzzy to test faster)
- `./adws/adw_e2e_auto_matcher.py --max-products 20 --fuzzy-threshold 30` - Full test with 20 products
- `grep -n "normalized_name" adws/adw_e2e_auto_matcher.py` - Verify normalized_name is used in code
- Check output metrics show recall ≥ 55% (previously ~35%)
- Verify processing time is reduced (check console output timestamps)

## Notes

**Performance Impact:**
- **Before:** Normalize ~6,000 competitor names × ~5,000 Thai products = 30M normalization calls
- **After:** Normalize ~6,000 competitor names once = 6K normalization calls (5,000x reduction!)
- Expected speedup: 30-50% faster fuzzy matching phase

**Accuracy Impact:**
- Ensures consistent normalization across all comparisons
- Previously, normalization could vary slightly due to race conditions or errors
- Now guaranteed that every comparison uses identically-normalized competitor names

**Backward Compatibility:**
- Fallback to `_normalize_text()` if `normalized_name` not present
- This allows incremental rollout and doesn't break if older product dicts are used
- Original `product_name` always preserved for display/debugging

**Alternative Considered:**
- Could also pre-normalize Thai Watsadu products, but they're processed once per run anyway
- Competitor products are the bottleneck (6,000+ products reused across all comparisons)
- Focusing on competitor products gives 90% of the benefit with 10% of the complexity

**Testing Strategy:**
- Start with 20 products to validate approach quickly
- If successful, run full test with 100+ products to confirm scalability
- Monitor memory usage (storing extra `normalized_name` field for 6,000 products ~= 1MB extra)
