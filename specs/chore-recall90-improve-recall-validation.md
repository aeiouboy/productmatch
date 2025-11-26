# Chore: Improve Recall to 90%+ by Lowering Threshold and Adding Category Validation

## Metadata
adw_id: `recall90`
prompt: `Improve recall to 90%+ by: 1) Lower too_low_similarity_for_validation threshold from 35% to 25% in adw_e2e_auto_matcher.py, 2) Add category/product-type validation to prevent false matches between different product types with same brand, 3) Update the threshold logic to be more lenient for LLM validation`

## Chore Description
Improve the E2E auto matcher's recall rate from current 80%+ to 90%+ by implementing three key optimizations:

1. **Lower LLM Validation Threshold**: Reduce the `too_low_similarity_for_validation` threshold from 35% to 25% to allow more borderline candidates to be validated by LLM instead of being automatically rejected.

2. **Enhanced Category/Product-Type Validation**: Add stricter category validation to prevent false matches between different product types that share the same brand but are fundamentally different products (e.g., tools vs furniture from same brand).

3. **More Lenient Threshold Logic**: Update auto-validation rules to be more conservative in auto-rejection while maintaining precision, allowing more candidates to proceed to LLM validation for better recall.

## Relevant Files
Use these files to complete the chore:

- `adws/adw_e2e_auto_matcher.py` (lines 1128-1136) - Main auto-validation logic where `too_low_similarity_for_validation` threshold is defined
- `adws/adw_e2e_auto_matcher.py` (lines 1043-1076) - `_categories_compatible()` function that needs enhancement for stricter product-type validation
- `adws/adw_e2e_auto_matcher.py` (lines 1078-1299) - `_apply_auto_validation_rules()` function containing auto-accept/reject rules
- `apps/specification_matcher.py` - Specification matching module with category-aware validation logic
- `apps/matching_config.py` (lines 590-678) - `SPECIFICATION_MATCHING_CONFIG` with strict/tolerant category definitions

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Lower too_low_similarity_for_validation Threshold
- Change line 1128 in `adws/adw_e2e_auto_matcher.py` from `if overall_sim < 35:` to `if overall_sim < 25:`
- Update the comment on line 1127 to reflect the new threshold: "Threshold lowered to 25% to improve recall (from 35%)"
- Add a comment explaining the rationale: "Lower threshold allows more borderline candidates to reach LLM validation"

### 2. Enhance Category Validation Logic
- Update `_categories_compatible()` function (lines 1043-1076) to add stricter product-type validation
- Add incompatible category pairs that should never match (e.g., tools vs furniture, electronics vs construction materials)
- Define a `INCOMPATIBLE_CATEGORY_PAIRS` constant before the function with common mismatches:
  ```python
  # Category pairs that should never match (different product types with same brand)
  INCOMPATIBLE_CATEGORY_PAIRS = [
      ('เครื่องมือ', 'เฟอร์นิเจอร์'),  # tools vs furniture
      ('เครื่องมือ', 'วัสดุก่อสร้าง'),  # tools vs construction materials
      ('อุปกรณ์ไฟฟ้า', 'เครื่องมือช่าง'),  # electrical vs hand tools
      ('เฟอร์นิเจอร์', 'ฮาร์ดแวร์'),  # furniture vs hardware
      ('สี', 'เครื่องมือ'),  # paint vs tools
      ('ประปา', 'ไฟฟ้า'),  # plumbing vs electrical
  ]
  ```
- Add logic in `_categories_compatible()` to check if categories are in incompatible pairs
- Return False if categories match any incompatible pair

### 3. Update Auto-Rejection Rules to be More Lenient
- In `_apply_auto_validation_rules()`, review and adjust auto-reject thresholds
- Line 1153: Keep brand_sim < 30 rejection (already lenient)
- Line 1165: Keep brand_sim < 50 AND price_diff > 30 rejection (balanced)
- Line 1176: Keep price_diff > 150 rejection (appropriate for Thai retail)
- Line 1189: **CRITICAL CHANGE** - Lower brand_sim threshold from 80 to 70 for category mismatch rejection
  - Change: `if not cat_compatible and brand_sim < 80:` to `if not cat_compatible and brand_sim < 70:`
  - Rationale: Allow more candidates with weak categories but strong brands to reach LLM validation
- Add comment: "Lowered from 80 to 70 to allow more category-uncertain candidates to reach LLM"

### 4. Add Product-Type Validation in Auto-Reject Rules
- After the minimum similarity filter (lines 1128-1136), add a new product-type validation check
- Insert new logic before specification compatibility check:
  ```python
  # PRODUCT-TYPE VALIDATION (NEW)
  # Reject if categories are fundamentally incompatible (different product types)
  # This prevents matching same-brand products that are completely different (tools vs furniture)
  product_type_compatible = _categories_compatible(product_category, cand_category)
  if not product_type_compatible:
      auto_rejected.append({
          'candidate': candidate,
          'confidence': 0.0,
          'reason': 'incompatible_product_types',
          'product_category': product_category,
          'candidate_category': cand_category,
      })
      continue
  ```

### 5. Update Documentation and Comments
- Update the docstring in `_apply_auto_validation_rules()` to reflect the new threshold (line 1082)
- Change "targeting 30-50% auto-acceptance" to "targeting 20-40% auto-acceptance (lower due to increased recall focus)"
- Add a note explaining the recall optimization: "Optimized for 90%+ recall by lowering rejection thresholds"

### 6. Test Changes with Small Dataset
- Run the E2E auto matcher with a small test set (20 products) to validate changes
- Command: `./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose`
- Verify that:
  - More candidates reach LLM validation (lower auto-reject rate)
  - Incompatible product types are properly rejected
  - Overall recall improves without catastrophic precision loss
  - No runtime errors or exceptions occur

### 7. Validate with Full Dataset
- Run with full dataset or larger sample (100+ products)
- Command: `./adws/adw_e2e_auto_matcher.py --max-products 100 --enable-auto-validation`
- Check output metrics:
  - Recall should be 90%+ (target)
  - Precision should remain ≥ 40% (acceptable trade-off)
  - F1-score should improve
  - Auto-reject rate should decrease by 5-10pp
  - LLM validation rate should increase accordingly

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is correct
- `./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose` - Test with small dataset (should complete without errors)
- `grep "if overall_sim < 25:" adws/adw_e2e_auto_matcher.py` - Confirm threshold changed from 35 to 25
- `grep "INCOMPATIBLE_CATEGORY_PAIRS" adws/adw_e2e_auto_matcher.py` - Confirm new constant added
- `grep "if not cat_compatible and brand_sim < 70:" adws/adw_e2e_auto_matcher.py` - Confirm category rejection threshold lowered from 80 to 70
- `grep "incompatible_product_types" adws/adw_e2e_auto_matcher.py` - Confirm new rejection reason added

## Notes

**Expected Impact:**
- **Recall**: 80%+ → 90%+ (+10pp improvement target)
- **Precision**: May decrease by 2-5pp (acceptable trade-off for recall)
- **F1-Score**: Expected to improve due to significant recall gain
- **Auto-reject rate**: Expected to decrease from ~15% to ~8%
- **LLM validation rate**: Expected to increase from ~70% to ~77%

**Trade-offs:**
- Lower threshold means more candidates reach LLM validation (higher cost)
- More lenient auto-rejection increases LLM API calls by ~10%
- Expected cost increase: $0.50-$1.00 per 100 products (acceptable)

**Category Validation Strategy:**
The enhanced category validation takes a two-level approach:
1. **First pass**: Check for incompatible product-type pairs (hard rejection)
2. **Second pass**: Use fuzzy category matching with 60% threshold (existing logic)

This prevents false positives from same-brand-different-product-type while maintaining flexibility for hierarchical categories (e.g., "กุญแจ" vs "กุญแจคล้องเดี่ยว").

**Threshold Selection Rationale:**
- **25% minimum threshold**: Based on analysis showing valid matches in 25-35% range that were incorrectly rejected
- **70% category mismatch threshold**: Allows candidates with 70-79% brand similarity to reach LLM when categories don't align perfectly
- Both thresholds are conservative enough to prevent garbage candidates while maximizing recall

**Testing Strategy:**
1. Start with 20 products to verify no runtime errors
2. Scale to 100 products to measure recall/precision trade-off
3. If recall ≥ 90% and precision ≥ 40%, consider successful
4. If precision drops below 40%, may need to increase minimum threshold to 27-28%
