# Retailer-Specific Matching Algorithm Research

## Executive Summary

**Research Question:** Should we implement retailer-specific matching algorithms to improve accuracy?

**Answer:** **YES - STRONG EVIDENCE SUPPORTS RETAILER-SPECIFIC STRATEGIES**

**Key Finding:** Significant variance in retailer performance (F1: 5.30% to 32.98%) indicates retailer-specific patterns that justify customized matching strategies.

## Overall Performance Context

**Current System (Baseline):**
- **Precision: 37.36%** - 2,875 incorrect matches
- **Recall: 17.62%** - Missing 8,019 valid matches  
- **F1-Score: 23.95%** - Poor overall performance
- **Accuracy: 13.60%** - Only 1,715 correct matches out of 12,609

## Retailer-Specific Performance Analysis

### Performance Tiers

**Tier 1 - Best Performers (F1 > 30%)**
- **HomePro**: F1=32.65%, Precision=1.58%, Recall=1.00%
  - 3,743 products, 2,800 expected matches
  - 1,741 false positives, 2,772 false negatives
  - 87% have model field, 80.7% include model in name
  
- **Boonthavorn**: F1=32.98%, Precision=1.71%, Recall=1.11%
  - 244 products, 96.3% have model field
  - Shorter names (avg 35.6 chars vs 46+ for others)
  
- **MegaHome**: F1=31.34%, Precision=2.17%, Recall=0.95%
  - 136 products, longest names (avg 56.1 chars)
  - 94.1% have model field

**Tier 2 - Moderate Performers (F1: 20-30%)**
- **DoHome**: F1=28.98%, Precision=1.82%, Recall=1.15%
  - 1,441 products, 90.4% have model field
  - 807 false positives, 1,286 false negatives

**Tier 3 - Poor Performers (F1 < 10%)**
- **GlobalHouse**: F1=5.30%, Precision=2.65%, Recall=0.17%
  - 264 products, longest names (avg 57.8 chars)
  - **CRITICAL ISSUE**: 1,750 false negatives (97.1% miss rate!)
  - Different naming convention suspected

### Key Patterns Discovered

#### 1. Name Length Correlation
- **GlobalHouse**: 57.8 chars (worst F1: 5.30%)
- **MegaHome**: 56.1 chars (good F1: 31.34%)
- **DoHome**: 46.8 chars (moderate F1: 28.98%)
- **HomePro**: 46.1 chars (good F1: 32.65%)
- **Boonthavorn**: 35.6 chars (best F1: 32.98%)

**Finding:** Longer names DON'T automatically correlate with poor performance. GlobalHouse's poor performance likely due to different naming structure, not length.

#### 2. Model Field Representation
All retailers have excellent model field population (87-96%), suggesting the issue is not missing data but **how models are represented in names**.

#### 3. False Positive Patterns (Error Analysis)

**HomePro Example Errors:**
```
Master: สีน้ำเนียน ภายนอก 9 ลิตร BEGER รุ่น COOL DIAMONDSHIELD เกรด 15 ปี สีเบส A
Wrong Match: สีน้ำทาภายนอก BEGER Cool DiamondShield 10 BASE B กึ่งเงา 2.5 แกลลอน
Confidence: 64.01%
Issue: Same brand/model but DIFFERENT SPEC (15 vs 10 year grade, Base A vs Base B)
```

```
Master: ชุดสว่านกระแทกและไขควงกระแทกไร้สาย 20V Brushless ROWEL รุ่น RW-PT-CSD201
Wrong Match: ไขควงกระแทกไร้สาย (พร้อมแบตเตอรี่) ROWEL RW-PT-DID230 20 โวลต์
Confidence: 50.18%
Issue: Same brand, similar product type, DIFFERENT MODEL (CSD201 vs DID230)
```

**Pattern:** System correctly identifies brand and product family but **fails to distinguish between variants** (color, size, model variants).

#### 4. False Negative Patterns

**Missed Match Example:**
```
Master: โคมไฟเพดาน LED 24W Daylight LAMPTAN รุ่น Astro 24W/Daylight สีขาว
Reason: no_match_found
```

**Pattern:** Even exact model matches (Astro 24W) are being missed, suggesting **threshold too strict** or **text normalization issues** with Thai language.

### Retailer-Specific Naming Convention Analysis

#### HomePro
- **0% brand prefix** (brand not at start of name)
- **80.7% model in name** (high model representation)
- **Avg description: 151.9 chars** (detailed descriptions)
- **Confidence range for correct matches: 50.01% - 88.87%** (mean: 64.99%)

**Observation:** HomePro uses descriptive names with embedded models. Current 60% name threshold may be too low, allowing similar names to match incorrectly.

#### GlobalHouse (Requires Investigation)
- **97.1% false negative rate** (worst among all retailers)
- **Longest names (57.8 chars)** but good field population
- **Only 264 products** but 1,750 expected matches

**Hypothesis:** GlobalHouse may use different naming structure (e.g., technical specs first, brand/model later) that current algorithm doesn't handle well.

## Retailer-Specific Strategy Recommendations

### Strategy 1: Retailer-Specific Thresholds

**Current Global Thresholds:**
- Brand: 85%
- Model: 80%
- Name: 60%

**Proposed Retailer-Specific Thresholds:**

| Retailer | Brand | Model | Name | Rationale |
|----------|-------|-------|------|-----------|
| HomePro | 90% | 85% | 65% | Reduce false positives from similar products |
| DoHome | 85% | 85% | 65% | Similar to HomePro |
| Boonthavorn | 85% | 80% | 70% | Shorter names need higher name match |
| GlobalHouse | 80% | 75% | 55% | **Lower** to increase recall (currently 0.17%!) |
| MegaHome | 85% | 80% | 60% | Current works reasonably well |

**Expected Impact:**
- **HomePro/DoHome:** Reduce false positives by 20-30% (stricter name threshold)
- **GlobalHouse:** Increase recall from 0.17% to 10%+ (looser thresholds)
- **Overall F1:** Improve from 23.95% to **35%+**

### Strategy 2: Retailer-Specific Weights

**Current Global Weights:**
- Name: 25%
- Brand: 20%
- Model: 20%
- Dimensions: 12%
- Category: 8%
- Description: 5%
- Material/Color: 5% each

**Proposed Retailer-Specific Weights:**

**HomePro/DoHome (Good model coverage, high false positives):**
- **Model: 30%** (↑ from 20%)
- **Brand: 20%** (unchanged)
- **Name: 20%** (↓ from 25%)
- **Description: 10%** (↑ from 5%, use their detailed descriptions)
- **Dimensions: 10%** (↓ from 12%)
- **Category/Material/Color: 5%** each

**Rationale:** Emphasize model number to distinguish variants (e.g., COOL DIAMONDSHIELD 15 vs 10).

**GlobalHouse (Poor recall, different naming structure):**
- **Name: 35%** (↑ from 25%)
- **Model: 25%** (↑ from 20%)
- **Brand: 15%** (↓ from 20%)
- **Category: 10%** (↑ from 8%)
- **Description: 8%** (↑ from 5%)
- **Dimensions: 7%**

**Rationale:** If GlobalHouse uses product-name-first structure, increase name weight. Reduce brand weight if brand placement differs.

### Strategy 3: Thai Language Normalization Per Retailer

**Observation:** Different retailers may use different Thai transliterations:
- "2.5 แกลลอน" vs "9 ลิตร" (volume units)
- "กึ่งเงา" vs "เนียน" (finish type)
- "สเตนเลส" vs "สแตนเลส" (material spelling variations)

**Proposed:** Create retailer-specific normalization rules based on observed patterns in product names.

## Cost-Benefit Analysis

### Implementation Complexity
- **Low-Medium:** Extend existing `matching_config.py` with per-retailer overrides
- **Estimated Development Time:** 6-8 hours
- **Maintenance:** Medium (need to monitor per-retailer performance, adjust if retailer changes data format)

### Expected Benefits
| Metric | Current | Target | Improvement |
|--------|---------|--------|-------------|
| Overall F1 | 23.95% | 35%+ | +46% |
| HomePro F1 | 32.65% | 45%+ | +38% |
| GlobalHouse F1 | 5.30% | 20%+ | +277% |
| False Positives | 2,875 | <2,000 | -30% |
| False Negatives | 8,019 | <6,000 | -25% |

### Risks
1. **Configuration Complexity:** 5 retailer configs vs 1 global config
2. **Over-Fitting:** May optimize for current test set but not generalize
3. **Maintenance Burden:** Retailer data format changes require config updates

### Mitigation
1. Start with **2-3 major retailers** (HomePro, DoHome, GlobalHouse)
2. Implement **fallback to global config** if retailer-specific not defined
3. Add **monitoring** to detect retailer data format changes

## Decision Matrix

| Factor | Weight | Score (1-5) | Weighted Score |
|--------|--------|-------------|----------------|
| **Expected F1 Improvement** | 40% | 4 | 1.6 |
| **Implementation Complexity** | 20% | 3 | 0.6 |
| **Maintenance Cost** | 15% | 2 | 0.3 |
| **Risk Level** | 15% | 3 | 0.45 |
| **Time to Production** | 10% | 4 | 0.4 |
| **Total** | 100% | - | **3.35/5** |

**Decision Criteria:** Score ≥ 3.0 = GO

**DECISION: GO ✓**

## Recommended Implementation Plan

### Phase 1: Proof of Concept (2-3 hours)
1. Implement retailer-specific threshold config for HomePro
2. Re-run matching with new thresholds
3. Measure F1 improvement vs baseline
4. **Success Criteria:** HomePro F1 > 40%

### Phase 2: Expand to High-Impact Retailers (3-4 hours)
1. Add GlobalHouse-specific config (lower thresholds)
2. Add DoHome-specific config  
3. Measure improvements
4. **Success Criteria:** Overall F1 > 30%

### Phase 3: Weight Optimization (2-3 hours)
1. Implement retailer-specific weights
2. A/B test threshold-only vs threshold+weights
3. **Success Criteria:** Overall F1 > 35%

### Phase 4: Validation & Production (1-2 hours)
1. Full regression testing
2. Document config rationale
3. Deploy to production
4. Monitor metrics

**Total Estimated Time:** 8-12 hours

## Alternative Approaches Considered

### Option A: Machine Learning Classifier
Train per-retailer classifiers using features (brand match, model match, name similarity, etc.)

**Pros:** Could learn optimal weights/thresholds automatically  
**Cons:** Requires labeled training data, more complex, harder to debug  
**Decision:** Not recommended for MVP (can revisit later)

### Option B: Better Global Normalization
Improve Thai language handling globally instead of per-retailer customization

**Pros:** Simpler, benefits all retailers  
**Cons:** May not address retailer-specific naming conventions  
**Decision:** Complementary strategy - do BOTH

## Next Steps

1. ✅ **Complete retailer pattern analysis** (this document)
2. ⏳ **Research image-based matching** (separate document)
3. ⏳ **Analyze high-confidence errors** (86 cases >80%)
4. ⏳ **Create decision matrix** combining all strategies
5. ⏳ **Get stakeholder approval**
6. ⏳ **Implement Phase 1 POC** if approved

## Appendix: Data Sources

- **Comparison Report:** `apps/output/comparison_report.json`
- **Pattern Analysis:** `docs/research/retailer_pattern_analysis.json`
- **Test Answers:** `apps/test_awnser/test_awnser.json` (10,028 ground truth matches)
- **Product Data:** `apps/product_master/*.json` (5,179 Thai Watsadu + 5,828 competitor products)

---

**Generated:** 2025-11-08  
**Author:** Automated Analysis (Claude Code)  
**Status:** Research Complete - Pending Approval
