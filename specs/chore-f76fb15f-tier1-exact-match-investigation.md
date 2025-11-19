# Chore: Investigate Tier 1 Exact Match Zero Matches Issue

## Metadata
adw_id: `f76fb15f`
prompt: `Investigate why Tier 1 exact match finds 0 matches for products that LLM rates at 92-99% confidence as exact matches. Review exact match criteria and normalization logic to improve tier distribution from current 0/0/100% to expected 30/60/10%`

## Chore Description

The tiered matching strategy is currently failing to identify any Tier 1 (exact match) candidates, even for products that the LLM rates at 92-99% confidence as exact matches. All products are falling through to Tier 3 (fuzzy matching), resulting in a 0/0/100% tier distribution instead of the expected 30/60/10% distribution (Tier 1/Tier 2/Tier 3).

**Current State:**
- Tier 1 (Exact Match): 0% of products (expected: 30%)
- Tier 2 (Vector Search): 0% of products (expected: 60%)
- Tier 3 (Fuzzy Fallback): 100% of products (expected: 10%)

**Root Cause Hypothesis:**
The exact match logic in `try_exact_match()` is too strict. It normalizes fields like SKU, product_code, barcode, and model using `normalize_product_name()`, which applies aggressive transformations designed for fuzzy matching (removes promotional text, normalizes units, removes color descriptors, standardizes formatting). This aggressive normalization may be counterproductive for exact matching, where we need stricter field-level equality checks.

**Key Issues to Investigate:**
1. **Field-level normalization mismatch**: `normalize_product_name()` is designed for fuzzy matching, not exact matching. For exact matches, we should use field-specific normalization:
   - SKU: numeric/alphanumeric comparison (case-insensitive, trim whitespace)
   - Barcode: strict numeric comparison
   - Model: normalize model numbers but preserve core structure
   - Product code: alphanumeric comparison

2. **Missing brand+model combination matching**: Products like "กาวตะปู TOA FAST BOND" (92-99% LLM confidence) have:
   - Source: brand="TOA", model="FAST BOND", sku="60328378"
   - Target: brand="TOA", model="A100", sku="1005037"

   These should NOT match (different models), but there may be other products where brand+model DO match but are being missed because we're only checking individual fields.

3. **Normalization destroying discriminative features**: The current normalization removes too much information:
   - Example: "TOA A100" vs "TOA FAST BOND" after normalization might become too similar
   - Color/finish descriptors removed even when they're part of the model number
   - Unit normalization might remove size specs that differentiate products

4. **No composite key matching**: Currently checking fields individually. Should consider:
   - Brand + Model (exact match on both)
   - Brand + Model + Primary Dimension
   - SKU prefix matching (same product family)

## Relevant Files

### Core Matching Logic
- `adws/adw_e2e_auto_matcher.py:602-660` - `try_exact_match()` function
  - Contains Tier 1 exact match logic
  - Uses `normalize_product_name()` for field normalization
  - Checks fields: SKU, product_code, barcode, model
  - Returns candidates with 100% confidence

- `apps/text_normalizer.py:754-808` - `normalize_product_name()` function
  - Master normalization function designed for fuzzy matching
  - Applies: Thai char normalization, promotional text removal, unit normalization, color descriptor removal, model number normalization, formatting standardization
  - Too aggressive for exact matching use case

### Configuration
- `apps/matching_config.py:649-672` - `TIERED_MATCHING_CONFIG`
  - Defines `tier1_exact_fields`: ['sku', 'product_code', 'barcode', 'model']
  - Expected tier distribution: 30/60/10%
  - Configuration for all three tiers

### Data Files
- `apps/product_master/thaiwatsadu_products.json` - Source products (5,179 products)
- `apps/product_master/homepro_products.json` - Competitor products (3,743 products)
- `apps/product_master/dohome_products.json` - Competitor products (1,441 products)
- Other retailers: Boonthavorn (244), GlobalHouse (264), MegaHome (136)

### Output Files (for validation)
- `apps/output/e2e_results/workflow_ed19de05_results.json` - Recent workflow results
  - Shows all 5 products matched at Tier 3
  - Contains LLM confidence scores (92-99% for some matches)
  - Structure: `{product_key: {matched_tier: 3, candidates: [...]}}`

### New Files

#### `apps/exact_match_normalizer.py`
New module for field-specific normalization optimized for exact matching (not fuzzy matching). Will include:
- `normalize_sku()`: Trim, uppercase, remove non-alphanumeric
- `normalize_barcode()`: Strict numeric extraction
- `normalize_model_exact()`: Preserve model structure, minimal normalization
- `normalize_brand()`: Case-insensitive, trim, remove "®" "™"
- `normalize_composite_key()`: For brand+model combinations

#### `apps/analyze_tier_distribution.py`
Analysis script to:
- Load workflow results and ground truth data
- Analyze which products should have matched at Tier 1 but didn't
- Compare normalization outputs between `normalize_product_name()` and new field-specific normalizers
- Generate report on missed exact matches
- Identify patterns in high-confidence LLM matches that Tier 1 missed

#### `tests/unit/test_exact_match_normalizer.py`
Unit tests for the new exact match normalizer module:
- Test SKU normalization (with/without spaces, case variations)
- Test barcode normalization (numeric extraction)
- Test model normalization (preserve structure)
- Test brand normalization (case, symbols)
- Test composite key generation

## Step by Step Tasks

### 1. Analyze Current Exact Match Failures
- Load recent workflow results from `apps/output/e2e_results/workflow_ed19de05_results.json`
- For each product that matched at Tier 3 with LLM confidence ≥ 92%:
  - Extract source product fields: sku, product_code, barcode, model, brand
  - Extract matched candidate fields
  - Apply current `normalize_product_name()` to both
  - Document why exact match failed (field mismatch, over-normalization, missing field)
- Generate report: `apps/output/tier1_failure_analysis.md`

### 2. Design Field-Specific Normalization Strategy
- Create `apps/exact_match_normalizer.py` with functions:
  - `normalize_sku(sku: str) -> str`: Uppercase, trim, keep only alphanumeric
  - `normalize_barcode(barcode: str) -> str`: Extract digits only
  - `normalize_model_exact(model: str) -> str`: Minimal normalization (trim, case-insensitive, normalize spaces)
  - `normalize_brand(brand: str) -> str`: Trim, case-insensitive, remove ® ™ symbols
  - `create_composite_key(brand: str, model: str, size: Optional[str] = None) -> str`: For multi-field matching
- Add comprehensive docstrings with examples
- Consider Thai language specifics (Unicode normalization for Thai characters)

### 3. Implement Enhanced Tier 1 Exact Match Logic
- Update `adws/adw_e2e_auto_matcher.py:602-660` (`try_exact_match()` function):
  - Replace `normalize_product_name()` calls with field-specific normalizers from `exact_match_normalizer.py`
  - For SKU field: use `normalize_sku()`
  - For barcode field: use `normalize_barcode()`
  - For model field: use `normalize_model_exact()`
  - Add brand+model composite matching:
    - Create composite key: `create_composite_key(brand, model)`
    - Match if composite keys are identical
  - Add brand+model+primary_dimension composite matching:
    - Extract primary dimension (first dimension found in name/description)
    - Create key: `create_composite_key(brand, model, primary_dimension)`
    - Match if keys are identical
- Add detailed logging for debugging:
  - Log which fields are being compared
  - Log normalized values
  - Log match reason (sku match, barcode match, brand+model match, etc.)

### 4. Update Configuration
- Review `apps/matching_config.py:649-672` (`TIERED_MATCHING_CONFIG`):
  - Add `tier1_composite_matching`: True (enable brand+model composite matching)
  - Add `tier1_include_dimensions`: True (enable brand+model+dimension matching)
  - Update comments to reflect new matching strategy
  - Consider adding `tier1_min_field_confidence`: 0.95 (for partial field matches)

### 5. Create Analysis and Testing Tools
- Create `apps/analyze_tier_distribution.py`:
  - Load workflow results from `apps/output/e2e_results/`
  - Calculate actual tier distribution (% of products at each tier)
  - Compare against expected 30/60/10% distribution
  - Identify products with LLM confidence ≥ 92% that matched at Tier 2/3
  - Generate detailed report with recommendations
- Create `tests/unit/test_exact_match_normalizer.py`:
  - Test each normalization function with edge cases
  - Test Thai language handling
  - Test composite key generation
  - Test with real product data samples

### 6. Run Validation Tests
- Run unit tests: `pytest tests/unit/test_exact_match_normalizer.py -v`
- Run small-scale E2E test with new logic:
  - `./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose`
  - Review tier distribution in output
  - Verify Tier 1 matches are truly exact (manual spot check)
- Run analysis script: `python apps/analyze_tier_distribution.py --workflow-id ed19de05`
- Compare before/after tier distributions

### 7. Iterate and Refine Based on Results
- Review validation results from step 6
- If Tier 1 still at 0%:
  - Investigate data quality: do products actually have matching SKUs/barcodes?
  - Check for data schema mismatches (e.g., SKU field named differently across retailers)
  - Consider relaxing exact match criteria (e.g., SKU prefix matching)
- If Tier 1 > 50%:
  - Tighten criteria to avoid false positives
  - Add validation: ensure brand matches too (not just SKU)
- Target: Tier 1 between 20-40%, Tier 2 between 40-70%, Tier 3 < 30%

### 8. Document Findings and Update Documentation
- Create `docs/TIER1_EXACT_MATCH_INVESTIGATION.md`:
  - Document root cause analysis
  - Explain normalization strategy changes
  - Show before/after tier distributions
  - Provide examples of matches that now work
  - Include lessons learned
- Update `CLAUDE.md`:
  - Add section on exact match normalization vs fuzzy match normalization
  - Update expected tier distribution based on actual results
  - Add troubleshooting guide for tier distribution issues

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Run unit tests for new exact match normalizer
pytest tests/unit/test_exact_match_normalizer.py -v

# 2. Validate Python syntax
python3 -m py_compile apps/exact_match_normalizer.py apps/analyze_tier_distribution.py

# 3. Run small-scale E2E test to check tier distribution
./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose

# 4. Analyze tier distribution from latest workflow
python3 apps/analyze_tier_distribution.py --latest

# 5. Run full integration test suite
pytest tests/integration/test_enhanced_matching.py -v -k tier
```

## Notes

- **Data Quality Consideration**: If products don't have populated SKU/barcode/product_code fields, Tier 1 exact matching will naturally have low hit rate. We may need to check data availability first.
- **Retailer Variance**: Different retailers may use different field names or formats for SKU/barcode. May need retailer-specific normalization.
- **Performance**: Composite key matching adds computational overhead. Monitor performance impact on large batches.
- **Ground Truth Validation**: Consider creating a small ground truth dataset of products that SHOULD match at Tier 1 to validate the logic.
- **LLM Confidence Threshold**: Products with 92-99% LLM confidence are strong candidates for Tier 1, but some may legitimately be Tier 2 (similar but not identical). Don't force all high-confidence matches to Tier 1.
