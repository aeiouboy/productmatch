# Chore: Fix Auto-Validation Being Too Strict

## Metadata
adw_id: `095962ae`
prompt: `Fix auto-validation being too strict - currently rejecting 93% of candidates (78 out of 84) with only 6 auto-accepted matches. Review and adjust auto-validation thresholds in auto-validation logic to improve acceptance rate while maintaining accuracy. The current thresholds are likely set too conservatively, causing excessive LLM validation overhead. Analyze typical match scores and adjust acceptance criteria to auto-accept more high-confidence matches (e.g., lower threshold from current setting, allow for price variance, improve brand/model matching logic). Target: 30-50% auto-acceptance rate for high-quality matches.`

## Chore Description

The auto-validation system in `adws/adw_e2e_auto_matcher.py` is currently rejecting 93% of candidates (78 out of 84), with only 6 auto-accepted matches. This creates excessive LLM validation overhead and defeats the purpose of auto-validation cost savings.

**Current Performance:**
- Auto-accepted: 6 (7%)
- Auto-rejected: 78 (93%)
- Needs review: 0 (0%)

**Rejection Analysis:**
- Extreme price difference: 63 (81%)
- Very different brand: 15 (19%)

**Score Distributions:**
- Price diff: Mean 340.7%, Median 100.0% (range: 1.1% - 3222.5%)
- Brand similarity: Mean 79.4%, Median 88.9% (range: 15.4% - 100.0%)

**Root Cause:**
The current threshold of "price_diff > 70%" is rejecting candidates with high brand similarity (median 88.9%). Analysis shows 6 candidates with brand_sim ≥60% and price_diff <100% were incorrectly rejected due to the 70% price threshold.

**Target Outcome:**
- 30-50% auto-acceptance rate for high-quality matches
- Maintain precision while reducing LLM validation overhead
- Allow reasonable price variance for cross-retailer comparison (Thai retail market has significant price variation)

## Relevant Files

Use these files to complete the chore:

- **adws/adw_e2e_auto_matcher.py** (lines 990-1114) - Contains `_apply_auto_validation_rules()` function with current thresholds
  - Current auto-reject rules at lines 1027-1073
  - Current auto-accept rules at lines 1075-1099
  - Price threshold: 70% (line 1054, 1079, 1091)
  - Brand threshold: 30%, 50%, 70%, 80% (lines 1031, 1043, 1079, 1091)
  - Model threshold: 70% (line 1079)

- **apps/output/.auto_validation_audit.json** - Contains validation stats and current rule documentation
  - Current rules: "Brand sim ≥80%, Model sim ≥80%, Price diff <50%, Same category"
  - Should be updated to reflect new thresholds

- **apps/output/e2e_results/workflow_25397e72_results.json** - Contains actual rejection/acceptance data for analysis
  - Shows 63 rejections due to extreme_price_difference
  - Shows 6 potential candidates that could have been auto-accepted

- **CLAUDE.md** (lines 36-57) - Documents auto-validation usage and expected behavior
  - Should be updated with new threshold recommendations

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Analyze Current Rejection Patterns and Identify Optimal Thresholds

- Read `apps/output/e2e_results/workflow_25397e72_results.json` to analyze all 78 auto-rejected candidates
- Calculate score distributions for rejected candidates:
  - Brand similarity distribution (min, max, mean, median, p25, p75, p90)
  - Price difference distribution (excluding outliers >200%)
  - Model similarity distribution (if available)
  - Category compatibility rate
- Identify candidates that should have been auto-accepted:
  - High brand similarity (≥70%) + moderate price difference (<150%)
  - Very high brand similarity (≥85%) + any reasonable price (<200%)
  - High brand+model similarity (both ≥70%) with category match
- Document findings in a temporary analysis report (for validation step)

### 2. Update Auto-Validation Thresholds in `_apply_auto_validation_rules()`

- Modify `adws/adw_e2e_auto_matcher.py` lines 990-1114
- **Auto-reject rules** (lines 1027-1073):
  - Change "extreme_price_difference" threshold from 70% to **150%** (line 1054)
    - Rationale: Thai retail has wide price variance; 70% is too strict for cross-retailer comparison
  - Keep "very_different_brand" threshold at 30% (line 1031)
  - Keep "brand_mismatch_and_price_diff" at brand<50% AND price>30% (lines 1043-1051)
  - Keep "incompatible_categories" check (lines 1065-1073)
- **Auto-accept rules** (lines 1075-1099):
  - Rule 1 (line 1079): Change to brand≥**60%**, model≥**60%**, category match, price<**150%**
    - Rationale: Current 70%/70%/70% is too strict; 60%/60%/150% captures more valid matches
  - Rule 2 (line 1091): Change to brand≥**75%**, price<**150%**, category match
    - Rationale: Lower from 80%/50% to 75%/150% for better recall
  - Add new Rule 3: brand≥**85%**, category match (no price limit for very high brand match)
    - Insert after line 1099, before "needs_review" section (line 1101)
    - Rationale: Very high brand similarity (85%+) is strong signal even with price variance
- Update inline comments to reflect new thresholds and rationale
- Update function docstring (lines 992-999) with new thresholds

### 3. Update Auto-Validation Audit Documentation

- Modify `apps/output/.auto_validation_audit.json` (lines 10-11)
- Update "auto_accept" rule description to reflect new thresholds:
  - From: "Brand sim ≥80%, Model sim ≥80%, Price diff <50%, Same category"
  - To: "Brand sim ≥60% + Model sim ≥60% + Price <150% + Category, OR Brand ≥75% + Price <150% + Category, OR Brand ≥85% + Category"
- Update "auto_reject" rule description:
  - From: "Brand sim <50% OR (Brand sim <70% AND Price diff >20%) OR Price diff >50% OR Incompatible categories"
  - To: "Brand sim <30%, OR (Brand <50% AND Price >30%), OR Price >150%, OR Incompatible categories"

### 4. Update Documentation in CLAUDE.md

- Modify `/Users/tachongrak/Projects/productmatch/CLAUDE.md` (lines 55-56)
- Update the comment about auto-validation:
  - From: "# Enable auto-validation for cost savings (lower recall)"
  - To: "# Enable auto-validation for cost savings (balanced thresholds: 30-50% auto-accept)"
- Add a note about the threshold tuning:
  ```markdown
  # Auto-validation thresholds optimized for Thai retail price variance
  # - Price threshold: 150% (was 70%) to accommodate cross-retailer variance
  # - Brand threshold: 60%/75%/85% tiered rules (was 80% single rule)
  # - Expected: 30-50% auto-acceptance rate for high-quality matches
  ```

### 5. Validate Threshold Changes with Test Run

- Run the E2E matcher with auto-validation enabled on a small sample:
  ```bash
  ./adws/adw_e2e_auto_matcher.py --max-products 10 --enable-auto-validation
  ```
- Check `.auto_validation_audit.json` for new acceptance rate:
  - Target: 30-50% auto-accepted
  - Expected: 10-30% auto-rejected
  - Expected: 20-60% needs_review
- If auto-acceptance rate is still <20%, further relax thresholds:
  - Lower brand threshold to 55% in Rule 1
  - Lower price threshold to 200% across all rules
- If auto-acceptance rate is >60%, tighten thresholds:
  - Raise brand threshold to 65% in Rule 1
  - Lower price threshold to 120%
- Document final thresholds in the analysis report

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is correct
- `python3 -c "import json; json.load(open('apps/output/.auto_validation_audit.json'))"` - Verify audit JSON is valid
- `./adws/adw_e2e_auto_matcher.py --max-products 10 --enable-auto-validation` - Test run with new thresholds
- `python3 -c "import json; data = json.load(open('apps/output/.auto_validation_audit.json')); stats = data['stats']; total = sum(stats.values()); print(f'Auto-accept rate: {stats[\"auto_accepted\"]/total*100:.1f}% (target: 30-50%)')"` - Calculate acceptance rate

## Notes

**Price Variance Context:**
Thai retail market has significant price variation across retailers due to:
- Different sourcing channels (official distributors vs parallel imports)
- Promotional discounts and seasonal sales
- Regional pricing differences
- Bundle deals and loyalty programs

A 70% price threshold is too strict for this context. The updated 150% threshold allows reasonable cross-retailer comparison while still rejecting extreme outliers (likely wrong matches).

**Brand Similarity Tiering:**
The new tiered approach (60%/75%/85%) provides:
- Rule 1 (60% + model + price): High-confidence matches with multiple signals
- Rule 2 (75% + price): Strong brand match with reasonable price
- Rule 3 (85%): Very strong brand match, price-agnostic (trusted signal)

This balances precision (avoid false positives) with recall (catch valid matches) while reducing LLM validation overhead.

**Expected Impact:**
- Reduce LLM validation calls by 30-50%
- Maintain precision (avoid false positives)
- Improve recall (catch more valid matches)
- Lower API costs for large-scale matching runs
