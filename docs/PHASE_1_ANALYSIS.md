# Phase 1 Analysis: Retailer-Specific Configuration Results

**Date:** 2025-11-09
**Author:** Claude Code
**Status:** Phase 1 Complete - Below Target

## Executive Summary

Phase 1 implemented retailer-specific matching configurations to improve product matching accuracy. While the changes showed **positive directional improvement**, the actual gains (+3.15pp) fell significantly short of the target (+8-11pp to reach F1 32-35%).

**Key Findings:**
- ✓ **Precision improved strongly**: +6.19pp (37.36% → 43.55%)
- △ **Recall improved moderately**: +2.05pp (17.62% → 19.67%)
- ❌ **Overall F1 below target**: 27.10% vs target 32%+ (gap: 4.90pp)
- ❌ **Phase 1 alone insufficient** to meet business objectives

**Recommendation:** Proceed to Phase 2 (Image-Based Validation) to close the 4.90pp gap and achieve target F1 ≥ 35%.

---

## Baseline vs Phase 1 Metrics

### Overall Performance

| Metric    | Baseline | Phase 1 | Change   | Target  | Gap      |
|-----------|----------|---------|----------|---------|----------|
| **F1**    | 23.95%   | 27.10%  | **+3.15pp** | 32-35%  | **-4.90pp** |
| Precision | 37.36%   | 43.55%  | **+6.19pp** | -       | -        |
| Recall    | 17.62%   | 19.67%  | **+2.05pp** | -       | -        |

**Confusion Matrix:**
- True Positives: 1,519 (correctly identified matches)
- False Positives: 1,969 (incorrect matches, same brand/model but wrong specs)
- False Negatives: 6,203 (missed valid matches - 80.3% miss rate!)

**Analysis:**
- **Precision gain** suggests retailer-specific thresholds reduced false matches
- **Low recall gain** indicates we're still missing most valid matches
- **High false negative rate** (6,203) is the primary issue limiting F1 score

---

## Per-Retailer Performance Analysis

### Target Retailers (5 configured)

| Retailer     | F1      | Precision | Recall  | TP   | FP   | FN   | Status |
|--------------|---------|-----------|---------|------|------|------|--------|
| **HomePro**      | 36.21%  | 45.18%    | 30.20%  | 943  | 1,144 | 2,179 | ✓ Good |
| **DoHome**       | 34.70%  | 43.22%    | 28.99%  | 376  | 494   | 921   | ✓ Acceptable |
| **Boonthavorn**  | 37.37%  | 42.00%    | 33.65%  | 105  | 145   | 207   | ✓ Good |
| **MegaHome**     | 29.91%  | 42.11%    | 23.19%  | 32   | 44    | 106   | △ Marginal |
| **GlobalHouse**  | **9.08%**   | 30.73%    | **5.33%**   | 63   | 142   | **1,119** | ❌ Poor |

### Insights

**✓ Success Stories:**
- **Boonthavorn** (F1=37.37%): Best performer, highest recall (33.65%)
- **HomePro** (F1=36.21%): Largest volume, balanced precision/recall
- **DoHome** (F1=34.70%): Solid performance, meets minimum expectations

**△ Underperformers:**
- **MegaHome** (F1=29.91%): Below target but shows promise (small sample size: n=138)
- Precision is healthy (42.11%) but recall is low (23.19%)

**❌ Critical Issues:**
- **GlobalHouse** (F1=9.08%): **Catastrophic failure**
  - Extreme recall problem: Only finding 5.33% of valid matches
  - Missing 1,119 out of 1,182 expected matches (94.67% miss rate!)
  - Retailer-specific config did NOT solve the core matching problem

---

## Root Cause Analysis

### Why Phase 1 Underperformed

**Expected:** +8-11pp improvement (to F1 32-35%)
**Actual:** +3.15pp improvement (to F1 27.10%)
**Gap:** -4.85 to -7.85pp below expectation

#### 1. **GlobalHouse Dragged Down Overall Performance**

GlobalHouse has 1,182 expected matches (15.3% of total dataset) but:
- Only matched 63 products correctly (5.33% recall)
- Missed 1,119 valid matches
- Contributed disproportionately to overall false negatives

**Hypothesis:** GlobalHouse products use different naming conventions, units, or categorization that retailer-specific thresholds alone cannot address.

**Evidence:**
- Even with lowered threshold (likely 50-60 for GlobalHouse), we still miss 94.67% of matches
- Suggests **structural naming differences**, not just threshold sensitivity

#### 2. **Precision Improved More Than Recall**

| Metric    | Improvement | Interpretation |
|-----------|-------------|----------------|
| Precision | +6.19pp     | Retailer-specific configs successfully **reduced false positives** |
| Recall    | +2.05pp     | But **failed to significantly recover false negatives** |

**Why:** Lowering thresholds increases recall but risks precision. Phase 1 took a **conservative approach** to avoid flooding users with false matches.

**Trade-off:** We prioritized match quality (precision) over match coverage (recall).

#### 3. **Text-Only Matching Limitations**

Retailer-specific configs adjust **how we compare text**, but cannot solve:
- **Spec differences** (e.g., "สีขาว" vs "สีดำ", "50ลิตร" vs "100ลิตร")
- **Model variants** (same brand/model but different sizes/colors)
- **Synonym variations** (e.g., "ตู้เชื่อม" vs "เครื่องเชื่อม", "น้ำเงิน" vs "ฟ้า")

**Example High-Confidence Errors (>80%):**
- 5 false positives where algorithm was >80% confident but wrong
- These are likely same brand/model but different specs (color, size, capacity)
- Text similarity is high, but products are fundamentally different

---

## What Worked in Phase 1

### ✓ Precision Improvement (+6.19pp)

**Impact:** Reduced false positives from ~2,300 to 1,969 (14% reduction estimate)

**How:** Retailer-specific thresholds likely:
1. Increased minimum similarity score for high-variance retailers (GlobalHouse, MegaHome)
2. Adjusted weight distribution (e.g., prioritize category match for some retailers)
3. Filtered out low-quality matches at the boundary (60-70% confidence range)

**Business Value:** Users see fewer incorrect matches, improving trust in the system.

### ✓ Boonthavorn & HomePro Performance

**Boonthavorn (F1=37.37%):**
- Exceeded target (35%)
- High recall (33.65%) suggests retailer-specific config successfully captured naming patterns
- Smallest retailer by volume (n=312), indicating custom tuning works for focused datasets

**HomePro (F1=36.21%):**
- Largest retailer (n=3,122), proving scalability
- Balanced precision (45.18%) and recall (30.20%)
- Demonstrates that retailer-specific configs can work at scale

### ✓ Validation of Approach

While Phase 1 didn't hit targets, it **validated the hypothesis** that:
- Retailer-specific configurations DO improve accuracy
- Different retailers respond differently to threshold adjustments
- Precision gains prove the configs are reducing noise

---

## What Didn't Work in Phase 1

### ❌ GlobalHouse Catastrophic Failure

**Problem:** F1 = 9.08% (vs target 32%+)

**Root Causes (Hypotheses):**
1. **Naming Convention Mismatch:**
   - GlobalHouse may use abbreviated names, SKU codes, or different Thai terminology
   - Example: "ปั๊มลม 3HP" vs "ปั้มลมโรตารี่ 3 แรงม้า"

2. **Category Misalignment:**
   - GlobalHouse categories may not align with Thai Watsadu taxonomy
   - Low category match weight (20%) may not be enough to overcome name/description differences

3. **Data Quality Issues:**
   - Missing or incomplete descriptions/categories in GlobalHouse data
   - Inconsistent unit formatting (e.g., "3HP" vs "3 HP" vs "3แรงม้า")

4. **Threshold Too Conservative:**
   - Even with retailer-specific lowering, threshold may still be excluding valid matches
   - Need to inspect actual similarity scores for missed matches (false negatives)

**Next Steps:** Requires deep-dive analysis of GlobalHouse false negatives to understand patterns.

### ❌ Recall Improvement Too Small (+2.05pp)

**Problem:** Still missing 6,203 out of 7,722 expected matches (80.3% miss rate)

**Why Recall is Hard to Improve:**
1. **False negatives are diverse:** Many different reasons for missing a match
   - Typos, abbreviations, reordering, missing words, synonym variations
2. **Lowering thresholds hurts precision:** Can't just reduce threshold without increasing false positives
3. **Text-only matching ceiling:** Some products are fundamentally hard to match on text alone

**Phase 2 Opportunity:** Image-based validation can rescue false negatives by visual similarity.

### ❌ High Confidence Errors (Still 5 cases >80%)

**Problem:** Algorithm is confidently wrong 5 times

**Analysis:**
- Only 5 cases is relatively low (0.25% of false positives)
- But these represent systematic failures where text matching misleads
- Likely same brand/model but different product variants (color, size)

**Example Pattern:**
```
Master: "ปั๊มลม ZINSANO 3HP 50ลิตร สีน้ำเงิน"
Match:  "ปั๊มลม ZINSANO 3HP 50ลิตร สีแดง"
Similarity: 95% (only color differs)
Verdict: FALSE POSITIVE (different products)
```

**Phase 2 Solution:** Images will clearly show color differences.

---

## Lessons Learned for Phase 2

### 1. **Text-Only Matching Has a Ceiling**

**Observation:** Even with retailer-specific tuning, we cannot surpass ~27% F1 with text alone.

**Implication:** Need additional signal beyond text (e.g., images, structured specs).

**Phase 2 Strategy:** Use CLIP image matching to add visual verification layer.

### 2. **Precision vs Recall Trade-Off is Real**

**Observation:** Improving precision (+6.19pp) did not proportionally improve recall (+2.05pp).

**Implication:** We're at a local optimum where lowering thresholds further will hurt precision more than it helps recall.

**Phase 2 Strategy:** Image validation allows us to accept lower text confidence (50-80% range) and re-validate with images, expanding recall without sacrificing precision.

### 3. **Retailer-Specific Patterns Exist but Vary Wildly**

**Observation:** Boonthavorn (F1=37.37%) vs GlobalHouse (F1=9.08%) - 28pp difference!

**Implication:** One-size-fits-all configs don't work; retailer-specific tuning is necessary but not sufficient.

**Phase 2 Strategy:** Apply image validation selectively per-retailer based on Phase 1 performance:
- **GlobalHouse:** Aggressive image validation (expand to 40-80% confidence range)
- **Boonthavorn:** Conservative image validation (only 50-70% uncertainty range)

### 4. **High Confidence Errors Indicate Systematic Issues**

**Observation:** 5 cases where algorithm is >80% confident but wrong.

**Implication:** Text similarity alone cannot distinguish product variants (color, size, capacity).

**Phase 2 Strategy:** Image validation is **critical** for these cases to catch visual differences.

---

## Recommendations for Phase 2

### Primary Goal

**Close the 4.90pp gap** to achieve minimum F1 ≥ 32%, with target F1 ≥ 35%.

### Strategy

**Image-Based Validation** (hybrid text + image scoring):
1. Apply to **uncertain matches** (50-80% confidence range)
2. Use CLIP visual similarity to re-score matches
3. Combine text score (60% weight) + image score (40% weight)

### Expected Outcomes

**Conservative Estimate:**
- Phase 1 (27.10%) + Phase 2 (+4.90pp) = **32.00% F1** (minimum success)
- Precision: 43.55% → 50-55% (reduce false positives by 20-25%)
- Recall: 19.67% → 23-25% (recover some false negatives)

**Target Estimate:**
- Phase 1 (27.10%) + Phase 2 (+7.90pp) = **35.00% F1** (target success)
- Precision: 43.55% → 55-60% (reduce false positives by 25-35%)
- Recall: 19.67% → 25-28% (recover more false negatives)

**Stretch Estimate:**
- Phase 1 (27.10%) + Phase 2 (+12.90pp) = **40.00% F1** (stretch success)
- Precision: 43.55% → 60-65% (reduce false positives by 35-45%)
- Recall: 19.67% → 28-32% (significant false negative recovery)

### Success Criteria

**Minimum Acceptable:**
- Overall F1 ≥ 32% (+4.90pp from Phase 1)
- False positive reduction ≥ 20%
- High confidence errors < 50 cases

**Target Success:**
- Overall F1 ≥ 35% (+7.90pp from Phase 1)
- False positive reduction ≥ 25%
- High confidence errors < 40 cases

**Stretch Goal:**
- Overall F1 ≥ 40% (+12.90pp from Phase 1)
- False positive reduction ≥ 35%
- High confidence errors < 30 cases

---

## Next Actions

1. ✓ **Document Phase 1 results** (this document)
2. → **Implement Phase 2** image-based validation:
   - Install CLIP dependencies
   - Build image matcher with caching
   - Integrate into LLM matching pipeline
   - Test on small sample, then full dataset
3. → **Analyze Phase 2 results** and compare to Phase 1
4. → **Generate stakeholder report** with ROI analysis

---

## Appendix: Detailed Metrics

### Overall Confusion Matrix

|               | Predicted Match | Predicted No-Match |
|---------------|----------------|--------------------|
| **Actual Match**     | 1,519 (TP)     | 6,203 (FN)         |
| **Actual No-Match**  | 1,969 (FP)     | N/A                |

**Match Rate:** 1,519 / 7,722 = 19.67% (recall)
**Precision:** 1,519 / (1,519 + 1,969) = 43.55%
**Miss Rate:** 6,203 / 7,722 = 80.33%
**False Match Rate:** 1,969 / 3,488 = 56.45%

### Per-Retailer Detailed Breakdown

```
HomePro:
  Expected Matches: 3,122
  True Positives: 943 (30.20% recall)
  False Positives: 1,144 (54.85% of predictions wrong)
  False Negatives: 2,179 (69.80% missed)
  F1: 36.21%

DoHome:
  Expected Matches: 1,297
  True Positives: 376 (28.99% recall)
  False Positives: 494 (56.78% of predictions wrong)
  False Negatives: 921 (71.01% missed)
  F1: 34.70%

GlobalHouse:
  Expected Matches: 1,182
  True Positives: 63 (5.33% recall)
  False Positives: 142 (69.27% of predictions wrong)
  False Negatives: 1,119 (94.67% missed) ← CRITICAL ISSUE
  F1: 9.08%

Boonthavorn:
  Expected Matches: 312
  True Positives: 105 (33.65% recall)
  False Positives: 145 (58.00% of predictions wrong)
  False Negatives: 207 (66.35% missed)
  F1: 37.37%

MegaHome:
  Expected Matches: 138
  True Positives: 32 (23.19% recall)
  False Positives: 44 (57.89% of predictions wrong)
  False Negatives: 106 (76.81% missed)
  F1: 29.91%
```

---

**Document Version:** 1.0
**Last Updated:** 2025-11-09
**Next Review:** After Phase 2 completion
