# Product Matching Accuracy Research

## Overview

This directory contains research findings and analysis for improving the product matching system's accuracy from the current F1-score of 23.95% to the target of 35%+.

**Research Status:** ✅ COMPLETE  
**Research Date:** 2025-11-08  
**Decision:** Implement both strategies in sequence

## Research Documents

### 1. Retailer-Specific Pattern Analysis
**File:** `retailer_specific_research.md`

**Key Findings:**
- Significant performance variance across retailers (F1: 5.30% to 32.98%)
- GlobalHouse has 97.1% false negative rate (worst performer)
- Same brand/model products with different specs are being matched incorrectly
- Evidence supports retailer-specific thresholds and weights

**Decision:** ✅ **GO** - Implement retailer-specific matching algorithms

**Expected Impact:** +10-15 percentage points F1 improvement

### 2. Image-Based Matching Feasibility
**File:** `image_matching_research.md`

**Key Findings:**
- Perfect image coverage: 100% of products have images (5.0 avg per product)
- CLIP (vision-language model) offers best accuracy at zero cost
- Recommended use: Secondary validation for LLM-uncertain matches only
- Expected latency: ~45 minutes for batch processing with GPU

**Decision:** ✅ **CONDITIONAL GO** - Implement after retailer-specific algorithms

**Expected Impact:** +5-8 percentage points F1 improvement (additional)

### 3. Comprehensive Decision Matrix
**File:** `matching_improvement_decision.md`

**Final Recommendation:**
- **Phase 1:** Retailer-specific algorithms (Week 1, 14 hours)
- **Phase 2:** Image-based validation (Week 2, 12 hours, conditional)

**Combined Expected Impact:** F1 = 23.95% → 40-45% (+67-88% improvement)

## Research Scripts

### Retailer Pattern Analysis
```bash
python3 apps/research/retailer_pattern_analysis.py --verbose
```

**Output:** `retailer_pattern_analysis.json`

**Analyzes:**
- Per-retailer metrics (precision, recall, F1)
- Naming conventions and field population
- Confidence score distributions
- Sample false positives and false negatives

### Image Matching Feasibility
```bash
python3 apps/research/image_matching_feasibility.py --sample-size 50
```

**Output:** `image_matching_feasibility.json`

**Analyzes:**
- Image data availability (100% coverage confirmed)
- Comparison of 4 image matching approaches (ResNet, CLIP, Cloud APIs, Specialized)
- Cost and latency estimates for different scenarios
- Recommended approach: CLIP with LLM uncertain range

## Research Data Files

- **`retailer_pattern_analysis.json`** - Quantitative analysis of retailer-specific patterns
- **`image_matching_feasibility.json`** - Cost/latency/accuracy trade-offs for image matching
- **`high_confidence_errors.json`** - Analysis of confident wrong matches (≥70% confidence)

## Key Metrics

### Current Performance (Baseline)
- **Precision:** 37.36%
- **Recall:** 17.62%
- **F1-Score:** 23.95%
- **Accuracy:** 13.60%
- **False Positives:** 2,875 (62.6% of matches found are wrong)
- **False Negatives:** 8,019 (82.4% of valid matches are missed)

### Per-Retailer Performance

| Retailer | F1-Score | Precision | Recall | False Positives | False Negatives |
|----------|----------|-----------|--------|-----------------|-----------------|
| HomePro | 32.65% | 1.58% | 1.00% | 1,741 | 2,772 |
| DoHome | 28.98% | 1.82% | 1.15% | 807 | 1,286 |
| Boonthavorn | 32.98% | 1.71% | 1.11% | 172 | 267 |
| GlobalHouse | **5.30%** | 2.65% | 0.17% | 110 | **1,750** |
| MegaHome | 31.34% | 2.17% | 0.95% | 45 | 104 |

### Target Performance (After Both Strategies)
- **Precision:** 55-65% (+48-74%)
- **Recall:** 30-40% (+70-127%)
- **F1-Score:** 40-45% (+67-88%)
- **False Positives:** 1,500-2,000 (-30-48%)
- **False Negatives:** 5,000-6,500 (-19-38%)

## Implementation Status

- [x] Research Phase Complete
- [x] Decision Matrix Created
- [ ] Strategy 1: Retailer-Specific Algorithms (Pending Approval)
- [ ] Strategy 2: Image-Based Validation (Conditional)

## Research Methodology

### 1. Data Collection
- Analyzed 12,609 matching attempts (4,590 found, 9,734 expected)
- Used URL-verified ground truth from `apps/test_awnser/test_awnser.json`
- Examined 5 active retailers with product data

### 2. Pattern Analysis
- Extracted per-retailer naming conventions
- Analyzed confidence score distributions
- Categorized error types (same brand/model vs different products)
- Measured field population rates (brand, model, description)

### 3. Feasibility Assessment
- Evaluated 4 image matching approaches
- Calculated cost and latency for 5 matching scenarios
- Tested image data availability (100% coverage)
- Estimated GPU vs CPU performance

### 4. Decision Making
- Created weighted decision matrix for each strategy
- Defined clear go/no-go criteria
- Estimated ROI per development hour
- Planned phased implementation with validation gates

## Success Criteria

### Strategy 1 (Retailer-Specific) - Minimum Success
- Overall F1 ≥ 32% (+8pp from baseline)
- HomePro F1 ≥ 40%
- GlobalHouse F1 ≥ 15%
- No retailer F1 regression > 2%

### Strategy 2 (Image-Based) - Minimum Success
- Incremental F1 ≥ +3pp (to 38%+ total)
- Latency ≤ 1 hour for full batch
- False positive reduction ≥ 20%

### Combined - Target Success
- Overall F1 ≥ 40% (+67% improvement)
- Precision ≥ 55%
- Recall ≥ 30%
- Ready for production deployment

## Next Steps

1. **Get stakeholder approval** for Strategy 1 implementation
2. **Implement retailer-specific algorithms** (Week 1, 14 hours)
   - Extend `apps/matching_config.py` with per-retailer overrides
   - Implement HomePro, DoHome, GlobalHouse specific configs
   - Validate against test set
3. **Measure improvement** against baseline
4. **Proceed to Strategy 2** if F1 ≥ 32%
5. **Document final results** and update production system

## References

- **Comparison Report:** `apps/output/comparison_report.json`
- **Matching Config:** `apps/matching_config.py`
- **Product Data:** `apps/product_master/*.json`
- **Test Answers:** `apps/test_awnser/test_awnser.json`

---

**Prepared by:** Automated Research Analysis (Claude Code)  
**Research Lead:** ADW ID 01ec1243  
**Last Updated:** 2025-11-08
