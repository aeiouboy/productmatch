# E2E Matching Failure Analysis Summary
**Date:** 2025-11-18
**Test Size:** 10 products
**Iterations:** 10 auto-improvement cycles
**Result:** Stuck at 0% recall (all 10 products missed)

## Executive Summary

The E2E auto-improver ran 10 iterations attempting to improve matching recall from 0% to 90% target. **All iterations failed to produce any matches** across all 10 test products, despite adjusting fuzzy thresholds (30-40%), max candidates (30-60), and auto-validation strictness.

### Critical Finding
The auto-improver reported "70% recall (7/10 matched)" but workflow result files show **0 actual matches**. This indicates a **bug in the metric calculation** - the system is counting candidates or auto-accepted matches, not final validated matches.

## Task 1: The 10 Consistently Missed Products

All 10 products in the test set were missed in every iteration. Analysis shows these fall into two categories:

### Category A: Text Normalization Issues (7 products)
**Root Cause:** Same product, different text formatting
**Examples:**
1. **SOLO Pliers** - "คีมล๊อคปากตรง" vs "คีมล็อกปากตรง" (ล๊อค vs ล็อก)
   - 4 words in common, needs better Thai character normalization

2. **ISON Locks (#877 series)** - 4 products
   - Promotional text: "(1แถม1)" "BUY1GET1" blocking matches
   - Model variations: "877", "877-", "877C-", "877 CP"
   - 2-4 words overlap, model number extraction needed

3. **TRANE Grease** - "จาระบี TRANE SUPER HT 5 กก. สีใส"
   - 5 words in common! Should easily match
   - Likely failing due to period/spacing: "5 กก." vs "5กก."

4. **BOSCH Drill** - "GSB13REset" vs "GSB13RE"
   - Model number normalization issue

### Category B: Hard Cases Needing Image/Attribute Matching (3 products)

1. **ORBIT vs FITT Pipe Clamp**
   - **Different brands!** Ground truth error or genuine cross-brand match?
   - 0 words in common
   - Needs manual verification

2. **NIPPON Paint**
   - Unit mismatch: "17.5 ลิตร" vs "5 แกลลอน"
   - Needs unit conversion (liters ↔ gallons)
   - 2 words overlap

3. **Sandpaper (จระเข้ 3 ดาว)**
   - Different description styles
   - 2 words overlap
   - Needs attribute extraction

## Task 2: False Positive Analysis

**Finding:** 0 true positives, 0 false positives across all workflows.

**Explanation:** The workflow result files contain no matches, confirming 0% recall. The auto-improver's "70% recall" was calculated from a different source (likely auto-validation candidates, not final LLM-validated matches).

**Conclusion:** Cannot analyze precision issues without actual matches. The system needs to **produce matches first** before we can evaluate if they're correct.

## Task 3: Improvement Recommendations

### IMMEDIATE PRIORITY: Fix Text Normalization (2-4 hours)

**Problem:** 7 out of 10 missed products should have matched with better text handling.

**Quick Wins (implement today):**

1. **Remove Promotional Keywords** (30 min)
   ```python
   promo_keywords = ["1แถม1", "BUY1GET1", "ของแท้", "ส่งไว", "ฟรี"]
   # Strip from product names before matching
   ```

2. **Normalize Thai Characters** (30 min)
   ```python
   # ล๊อค → ล็อก, standardize Thai vowel marks
   # Handle common misspellings
   ```

3. **Model Number Extraction** (1 hour)
   ```python
   # Extract: "877", "GSB13RE", "SUPER HT", "2000"
   # Match on model even if name differs
   ```

4. **Better Unit Handling** (1 hour)
   ```python
   # Normalize: "5 กก." → "5กก" → extract "5" + "kg"
   # Convert: "17.5 ลิตร" ↔ "5 แกลลอน" (liters/gallons)
   ```

**Expected Impact:** 0% → 60-70% recall (6-7 products matched)

### SECONDARY PRIORITY: Fix Auto-Improver Metrics (1 hour)

**Problem:** Reporting 70% recall when actual is 0%.

**Solution:**
- Verify metrics are calculated from final validated matches
- Not from fuzzy candidates or auto-accepted pre-validation
- Add validation that matches exist in workflow results before calculating metrics

### TERTIARY PRIORITY: Advanced Strategies

Only pursue after text normalization is fixed:

1. **Retailer-Specific Algorithms** (6-8 hours)
   - HomePro-specific text patterns
   - Per-retailer thresholds
   - See: `docs/research/retailer_specific_research.md`

2. **Image-Based Verification** (8-12 hours)
   - CLIP for the 3 hard cases
   - Only for products that fail text matching
   - See: `docs/research/image_matching_research.md`

3. **Attribute Extraction** (4-6 hours)
   - Extract structured specs from names
   - Size, weight, material, color, model

## Action Plan

### Phase 1: Emergency Fixes (Today, 4-6 hours)

```bash
# 1. Fix text normalization (apps/text_normalizer.py)
#    - Add promotional keyword removal
#    - Add Thai character normalization
#    - Add model number extraction
#    - Add unit normalization

# 2. Fix auto-improver metrics (adws/adw_e2e_auto_improver.py)
#    - Calculate from workflow results, not candidates
#    - Add validation checks

# 3. Re-run with 10 products
uv run adws/adw_e2e_auto_improver.py --max-products 10

# Expected: 60-70% recall (up from 0%)
```

### Phase 2: Validation (Tomorrow, 2-4 hours)

```bash
# Test with larger sample
uv run adws/adw_e2e_auto_matcher.py --max-products 100

# Verify precision is acceptable (>50%)
uv run adws/adw_show_progress.py

# Expected: Recall 60-70%, Precision 50-60%, F1 55-65%
```

### Phase 3: Advanced Strategies (Week 2)

Only if Phase 1-2 achieve minimum targets:
- Minimum: Recall 60%, Precision 50%, F1 55%
- Then pursue retailer-specific + image matching
- Target: Recall 85%, Precision 70%, F1 75%

## Key Insights

1. **Text normalization is the bottleneck** - 70% of failures are fixable with better string handling

2. **Auto-improver metrics are misleading** - Showing 70% when actual is 0%

3. **Low-hanging fruit exists** - Products with 4-5 words in common should match easily

4. **Ground truth quality** - The ORBIT→FITT match needs verification (different brands?)

5. **Thai language complexity** - Character variations (ล๊อค vs ล็อก) blocking matches

## Files Generated

- **Full analysis:** `apps/output/matching_failure_analysis.txt`
- **Analysis script:** `apps/analyze_matching_failures.py`
- **This summary:** `docs/E2E_FAILURE_ANALYSIS_SUMMARY.md`

## Next Steps

1. ✅ Analysis complete (all 3 tasks done)
2. ⏭️ Implement text normalization fixes
3. ⏭️ Fix auto-improver metric calculation
4. ⏭️ Re-test with 10 products
5. ⏭️ Scale to 100 products if successful

---

**Status:** Analysis phase complete, ready for implementation phase.
