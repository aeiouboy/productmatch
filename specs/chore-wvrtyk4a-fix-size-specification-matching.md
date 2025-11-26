# Chore: Fix Size and Specification Matching for Products with Critical Dimensions

## Metadata
adw_id: `wvrtyk4a`
prompt: `Fix size and specification matching for products with critical dimensions - prevent matching different sizes of same brand/model (e.g., STANLEY wrenches of different mm sizes, SCG pipes of different classes). Add specification-aware matching rules that require exact size match for tools, pipes, and fittings. Lower auto-accept threshold when model data is missing to reduce false positives from perfect_brand_perfect_price_no_model_data cases.`

## Chore Description

This chore addresses a critical false positive issue where products with the same brand and model but different specifications (sizes, dimensions, pipe classes, voltage ratings) are incorrectly matched. Examples include:
- STANLEY wrenches in different sizes (40mm vs 50mm)
- SCG pipes with different classes (Class 5 vs Class 13.5)
- ISON locks with different dimensions (40MM vs 50MM)
- Paint products with different volumes (5L vs 17.5L)

The current matching system over-relies on brand and model similarity without sufficiently validating critical specifications like dimensions, sizes, and capacity. Additionally, the auto-validation rule "perfect_brand_perfect_price_no_model_data" has a threshold that's too high (50% name similarity), leading to false positives when model data is missing.

**Goals:**
1. Add specification-aware matching that extracts and compares critical dimensions from product names
2. Implement category-specific rules that require exact size matches for tools, pipes, fittings, and similar products
3. Lower auto-accept confidence when model data is missing to reduce false positives
4. Maintain or improve recall while significantly reducing false positives from size/spec mismatches

**Expected Impact:**
- Reduce false positives from same-brand-different-size products by 60-80%
- Reduce "perfect_brand_perfect_price_no_model_data" false acceptances by 40%
- Maintain recall (not reject valid matches with minor spec differences)
- Target: Precision increase from 30% to 45%+ while keeping recall at 80%+

## Relevant Files

Use these files to complete the chore:

- **apps/attribute_extractor.py** - Extracts structured attributes (voltage, power, dimensions, capacity, model). Already has dimension extraction patterns, needs enhancement for size-critical validation
- **adws/adw_e2e_auto_matcher.py** - End-to-end matching workflow with auto-validation rules. Contains `_apply_auto_validation_rules()` function that needs modification for spec-aware validation
- **apps/matching_config.py** - Configuration for matching weights, thresholds, and category-specific rules. Contains ATTRIBUTE_MATCHING_CONFIG and category weights
- **apps/exact_match_normalizer.py** - Field-specific normalization for exact matching. May need size extraction utilities
- **apps/text_normalizer.py** - Fuzzy matching normalization. Should NOT be used for specification extraction (too aggressive)

### New Files

#### apps/specification_matcher.py
New module for specification-aware matching:
- Extract critical dimensions from product names (mm, cm, L, V, class/grade)
- Compare specifications with tolerance (exact match for critical specs, small tolerance for non-critical)
- Category-specific specification rules (tools require exact size, furniture allows tolerance)
- Integration with auto-validation to prevent size mismatches

## Step by Step Tasks

### 1. Create Specification Extraction Module
- Create `apps/specification_matcher.py` with functions to extract critical specifications:
  - `extract_size_specs(product_name: str) -> Dict` - Extract size/dimension values (40mm, 50cm, 5L, etc.)
  - `extract_pipe_class(product_name: str) -> Optional[str]` - Extract pipe class/grade (Class 5, Grade A, etc.)
  - `extract_voltage_specs(product_name: str) -> Optional[str]` - Extract voltage ratings (220V, 110-240V)
  - `get_critical_spec_categories() -> List[str]` - Return categories requiring exact spec match
  - `compare_specifications(spec1: Dict, spec2: Dict, category: str) -> Tuple[bool, float, str]` - Compare specs with category-aware tolerance
- Use regex patterns similar to `attribute_extractor.py` but focused on validation (not normalization)
- Support both Thai and English units (มม, mm, ลิตร, L, นิ้ว, inches)
- Return match result: (is_compatible: bool, similarity_score: float, mismatch_reason: str)

### 2. Define Category-Specific Specification Rules
- Add to `apps/matching_config.py`:
  - `SPECIFICATION_MATCHING_CONFIG` dict with category-specific rules:
    - Categories requiring EXACT size match: tools, pipes, fittings, locks, fasteners, electrical_components
    - Categories allowing tolerance: furniture (±5%), paint (±10% volume), construction materials (±3%)
    - Specification attributes to check per category (dimensions, voltage, capacity, class/grade)
  - `CRITICAL_SPEC_CATEGORIES` - List of categories where spec mismatch = auto-reject
  - `SPEC_TOLERANCE_RULES` - Dict mapping categories to tolerance percentages
- Example config structure:
  ```python
  SPECIFICATION_MATCHING_CONFIG = {
      'strict_categories': ['tools', 'pipes', 'fittings', 'locks', 'fasteners'],
      'tolerant_categories': ['furniture', 'paint', 'construction'],
      'critical_attributes': {
          'tools': ['dimensions', 'size'],
          'pipes': ['dimensions', 'class', 'grade'],
          'electronics': ['voltage', 'power'],
          'paint': ['capacity', 'volume'],
      },
      'tolerance_percent': {
          'strict': 0,      # 0% tolerance for exact match
          'moderate': 5,    # ±5% for furniture dimensions
          'lenient': 10,    # ±10% for paint volumes
      }
  }
  ```

### 3. Enhance Auto-Validation Rules in E2E Matcher
- Modify `adws/adw_e2e_auto_matcher.py` function `_apply_auto_validation_rules()`:
  - Import `specification_matcher` module
  - Add specification check BEFORE existing auto-accept rules
  - For each candidate:
    1. Extract specifications from both product and candidate names
    2. Determine product category
    3. Call `compare_specifications()` with category
    4. If specifications are INCOMPATIBLE (different critical sizes):
       - Auto-reject with reason: `'specification_mismatch'`
       - Include details: `'spec_reason': mismatch_reason` (e.g., "Different sizes: 40mm vs 50mm")
    5. If specifications are COMPATIBLE, continue with existing rules
  - This check should happen at line 1094-1112 (after brand/category extraction, before auto-reject rules)

### 4. Lower Auto-Accept Threshold for Missing Model Data
- Modify `adws/adw_e2e_auto_matcher.py` Rule 4 (lines 1209-1226):
  - Current rule: `brand_sim >= 98 and model_sim < 10 and price_diff < 5 and name_sim >= 50`
  - Change name_sim threshold from 50 to **65** (more conservative)
  - Add specification compatibility check:
    ```python
    # Extract specs and verify compatibility
    specs_compatible, spec_score, spec_reason = compare_specifications(
        extract_size_specs(product.get('product_name', '')),
        extract_size_specs(product_data.get('product_name', '')),
        category=product_category
    )
    if not specs_compatible:
        needs_review.append({...})  # Don't auto-accept if specs mismatch
        continue
    ```
  - Update confidence from 0.80 to **0.75** (reflect higher uncertainty)
  - Update comment to document stricter threshold

### 5. Add Specification Mismatch Detection to Pre-Ranking
- Modify `adws/adw_e2e_auto_matcher.py` function `_pre_rank_candidates()` (lines 1244-1290):
  - After calculating base score, apply specification penalty:
    ```python
    # Check specification compatibility
    specs_compatible, spec_score, _ = compare_specifications(
        extract_size_specs(source_product_name),
        extract_size_specs(candidate_product_name),
        category=source_category
    )
    if not specs_compatible:
        score *= 0.5  # Heavy penalty for spec mismatch
    else:
        score *= (1.0 + spec_score * 0.1)  # Small bonus for exact spec match
    ```
  - This ensures candidates with mismatched specifications rank lower and may be filtered out

### 6. Update Matching Configuration
- Add specification matching to `apps/matching_config.py`:
  - Enable specification validation: `SPECIFICATION_MATCHING_CONFIG['enabled'] = True`
  - Document configuration options with examples
  - Add validation in `validate_config()` to check spec config structure

### 7. Add Unit Tests for Specification Matching
- Create `tests/unit/test_specification_matcher.py`:
  - Test `extract_size_specs()` with various formats:
    - "40mm", "40 มม", "40 MM", "50cm" → extract correctly
    - "ISON 877 CP 40MM" → extract 40mm
    - "SCG Class 5" → extract class 5
  - Test `compare_specifications()`:
    - Same size → compatible (40mm vs 40mm)
    - Different sizes → incompatible (40mm vs 50mm)
    - Tolerance categories → respect tolerance (furniture ±5%)
  - Test edge cases:
    - Missing specifications → compatible (no spec = no mismatch)
    - Multiple dimensions "10x20x30" → extract all
    - Range specifications "110-240V" → handle ranges
  - Test Thai/English unit normalization
- Create `tests/integration/test_e2e_specification_validation.py`:
  - Test auto-validation with specification mismatches
  - Verify false positives are caught (ISON 40MM vs ISON 50MM)
  - Verify valid matches pass (ISON 40MM vs ISON 40MM with different Thai/English)

### 8. Document Specification Matching Behavior
- Update `CLAUDE.md` section "Key Implementation Details":
  - Add subsection "### Specification-Aware Matching"
  - Document categories requiring exact size match
  - Explain tolerance rules for different product types
  - Provide examples of prevented false positives
- Update docstrings in `specification_matcher.py` with examples
- Add comments in `_apply_auto_validation_rules()` explaining spec check flow

### 9. Test with Real Product Data
- Run E2E matcher on sample products with known size mismatches:
  ```bash
  ./adws/adw_e2e_auto_matcher.py --max-products 20 --enable-auto-validation --verbose
  ```
- Verify specification mismatches are caught in output:
  - Check for `'reason': 'specification_mismatch'` in auto-rejected candidates
  - Verify ISON 40MM vs ISON 50MM are not matched
  - Verify ISON 40MM (Thai) vs ISON 40MM (English) are still matched
- Review auto-validation statistics:
  - Target: Reduce auto-accept rate from 30-50% to 20-35%
  - Increase auto-reject rate for spec mismatches by 15-20%

### 10. Validate Precision and Recall Impact
- Compare before/after metrics on test set:
  ```bash
  # Baseline (before changes)
  ./adws/adw_e2e_auto_matcher.py --max-products 50 --disable-auto-opt

  # After specification matching
  ./adws/adw_e2e_auto_matcher.py --max-products 50 --disable-auto-opt
  ```
- Measure:
  - False positive reduction (target: -60% on size mismatches)
  - Precision improvement (target: 30% → 45%+)
  - Recall maintenance (target: keep at 80%+)
  - Auto-validation accuracy (target: 90%+ correct auto-accept/reject)
- Document results in `apps/output/specification_matching_validation.txt`

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Check Python syntax
python3 -m py_compile apps/specification_matcher.py
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# 2. Run unit tests for specification matching
pytest tests/unit/test_specification_matcher.py -v

# 3. Run integration tests
pytest tests/integration/test_e2e_specification_validation.py -v

# 4. Validate configuration
python3 apps/matching_config.py

# 5. Test with real products (20 products, auto-validation enabled)
./adws/adw_e2e_auto_matcher.py --max-products 20 --enable-auto-validation --verbose

# 6. Check for specification mismatch rejections in output
grep -r "specification_mismatch" apps/output/e2e_results/ | head -20

# 7. Verify ISON lock size variants are handled correctly
grep -i "ISON.*40MM\|ISON.*50MM" apps/output/e2e_results/*/validation_result.json | head -10

# 8. Run full validation (50 products) and compare metrics
./adws/adw_e2e_auto_matcher.py --max-products 50 --disable-auto-opt > apps/output/specification_test_results.txt

# 9. Check that tests pass
pytest tests/ -v -k "specification"
```

## Notes

### Design Principles

1. **Specification Extraction vs Normalization**: Use `specification_matcher.py` for validation (exact comparison), NOT `text_normalizer.py` (aggressive normalization). The fuzzy normalizer destroys discriminative information needed to distinguish 40mm from 50mm.

2. **Category-Aware Tolerance**: Different product categories have different specification requirements:
   - Tools/pipes/fittings: EXACT match required (0% tolerance)
   - Furniture: ±5% tolerance (20cm vs 21cm is acceptable)
   - Paint volumes: ±10% tolerance (5L vs 5.5L may be acceptable)
   - Electronics: Exact voltage/power required (220V ≠ 110V)

3. **Fail-Safe Behavior**: If specification extraction fails or specs are missing, assume compatible (no mismatch). This prevents over-rejecting valid matches.

4. **Auto-Validation Conservative Approach**: When model data is missing, be MORE conservative (higher name_sim threshold) to avoid false positives. Better to send uncertain matches to LLM than auto-accept wrong matches.

### Examples of Prevented False Positives

**Before (False Positive):**
- Thai Watsadu: "ISON 877 CP 40MM" (40mm lock)
- HomePro: "ISON 877 CP 50MM" (50mm lock)
- Match: ✗ INCORRECTLY MATCHED (brand=ISON, model=877, different sizes ignored)

**After (Correct Rejection):**
- Specification check: extract_size_specs("ISON 877 CP 40MM") → {size: 40, unit: "mm"}
- Specification check: extract_size_specs("ISON 877 CP 50MM") → {size: 50, unit: "mm"}
- Category: "locks" → requires exact size match
- Result: INCOMPATIBLE (reason: "Different sizes: 40mm vs 50mm")
- Auto-rejected with `'reason': 'specification_mismatch'`

**Valid Match Still Works:**
- Thai Watsadu: "คีมล๊อคปากตรง SOLO รุ่น 2000 ขนาด 10 นิ้ว" (10 inch pliers)
- HomePro: "คีมล็อกปากตรง SOLO NO.2000 10 นิ้ว" (10 inch pliers)
- Specification check: both extract {size: 10, unit: "inches"}
- Result: COMPATIBLE (exact size match)
- Proceeds to normal matching rules

### Performance Considerations

- Specification extraction adds ~5-10ms per candidate (negligible)
- Pre-ranking specification penalty may reduce LLM validation calls by 15-20% (cost savings)
- Auto-rejection of spec mismatches improves precision without hurting recall
- Expected overall speedup: 10-15% due to fewer LLM validations on obvious mismatches

### Risk Mitigation

1. **Risk**: Over-aggressive rejection of valid size variants (e.g., "10-inch" vs "10 นิ้ว")
   - **Mitigation**: Normalize units before comparison, support multiple unit formats

2. **Risk**: Missing specifications in product names (extraction fails)
   - **Mitigation**: Treat missing specs as compatible (no mismatch), fall back to existing rules

3. **Risk**: False rejections due to typos ("40mm" vs "4Omm" with letter O)
   - **Mitigation**: Normalize digit extraction, handle OCR-like errors

4. **Risk**: Reduced recall from overly strict specification matching
   - **Mitigation**: Apply strict matching only to CRITICAL_SPEC_CATEGORIES, use tolerance for others

### Success Metrics

- **Precision**: 30% → 45%+ (target: +50% improvement)
- **False Positives from Size Mismatch**: Reduce by 60-80%
- **Recall**: Maintain at 80%+ (no significant drop)
- **Auto-Validation Accuracy**: 90%+ correct auto-accept/reject decisions
- **LLM Cost**: Reduce by 10-15% (fewer validations on obvious mismatches)
