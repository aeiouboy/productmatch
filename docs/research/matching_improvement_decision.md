# Product Matching Improvement Decision Matrix

## Executive Summary

**Current Performance:** F1-Score = 23.95% (POOR)  
**Target Performance:** F1-Score ≥ 35% (Minimum Acceptable)  
**Stretch Goal:** F1-Score ≥ 50% (Excellent)

**Recommendation:** **IMPLEMENT BOTH STRATEGIES IN SEQUENCE**
1. **Phase 1: Retailer-Specific Algorithms** (HIGHEST ROI, QUICKEST WIN)
2. **Phase 2: Image-Based Validation** (COMPLEMENTARY ENHANCEMENT)

## Current System Performance

| Metric | Current | Target | Gap |
|--------|---------|--------|-----|
| **Precision** | 37.36% | 50%+ | +12.64pp |
| **Recall** | 17.62% | 30%+ | +12.38pp |
| **F1-Score** | 23.95% | 35%+ | +11.05pp |
| **Accuracy** | 13.60% | 25%+ | +11.40pp |
| **False Positives** | 2,875 | <2,000 | -875 |
| **False Negatives** | 8,019 | <6,000 | -2,019 |

**Critical Issues:**
- 82.4% of valid matches are missed (high false negative rate)
- 62.6% of found matches are incorrect (high false positive rate)
- Significant retailer-specific performance variance (F1: 5.30% to 32.98%)

## Strategy Comparison Matrix

### Strategy 1: Retailer-Specific Matching Algorithms

| Aspect | Details | Score (1-5) |
|--------|---------|-------------|
| **Expected F1 Improvement** | +10-15 percentage points | ⭐⭐⭐⭐⭐ 5 |
| **Implementation Complexity** | Low-Medium (extend config) | ⭐⭐⭐⭐ 4 |
| **Time to Production** | 8-12 hours | ⭐⭐⭐⭐⭐ 5 |
| **Cost (One-Time)** | $0 | ⭐⭐⭐⭐⭐ 5 |
| **Cost (Ongoing)** | $0 | ⭐⭐⭐⭐⭐ 5 |
| **Latency Impact** | <1ms overhead | ⭐⭐⭐⭐⭐ 5 |
| **Maintenance Burden** | Medium (per-retailer tuning) | ⭐⭐⭐ 3 |
| **Risk Level** | Low (incremental change) | ⭐⭐⭐⭐ 4 |
| **Data Requirements** | None (uses existing data) | ⭐⭐⭐⭐⭐ 5 |
| **Reversibility** | High (config toggle) | ⭐⭐⭐⭐⭐ 5 |
| **Weighted Score** | - | **4.5/5** |

**Pros:**
- ✅ Addresses root cause of variance (retailer-specific naming patterns)
- ✅ Highest ROI per development hour (~1.25% F1 improvement per hour)
- ✅ Zero cost (no APIs, no infrastructure)
- ✅ Immediate impact (can deploy same day)
- ✅ Low risk (config changes, easy rollback)
- ✅ Fixes both false positives AND false negatives

**Cons:**
- ❌ Requires per-retailer configuration and monitoring
- ❌ May not generalize to new retailers
- ❌ Config complexity increases (1 global → 5+ retailer configs)

**Expected Impact:**
- HomePro F1: 32.65% → **45%+** (+38%)
- DoHome F1: 28.98% → **40%+** (+38%)
- GlobalHouse F1: 5.30% → **20%+** (+277%)
- **Overall F1: 23.95% → 35-40%** (+46-67%)

### Strategy 2: Image-Based Visual Similarity

| Aspect | Details | Score (1-5) |
|--------|---------|-------------|
| **Expected F1 Improvement** | +5-8 percentage points | ⭐⭐⭐ 3 |
| **Implementation Complexity** | Medium (image pipeline setup) | ⭐⭐⭐ 3 |
| **Time to Production** | 3-6 hours | ⭐⭐⭐⭐ 4 |
| **Cost (One-Time)** | $0 (self-hosted CLIP) | ⭐⭐⭐⭐⭐ 5 |
| **Cost (Ongoing)** | $0 (self-hosted) or $15-50/mo (cloud) | ⭐⭐⭐⭐ 4 |
| **Latency Impact** | +45 minutes batch processing | ⭐⭐⭐ 3 |
| **Maintenance Burden** | Low (stable models) | ⭐⭐⭐⭐ 4 |
| **Risk Level** | Medium (new pipeline) | ⭐⭐⭐ 3 |
| **Data Requirements** | 100% coverage (perfect!) | ⭐⭐⭐⭐⭐ 5 |
| **Reversibility** | High (optional pipeline stage) | ⭐⭐⭐⭐⭐ 5 |
| **Weighted Score** | - | **3.85/5** |

**Pros:**
- ✅ Perfect image coverage (100% of products have images)
- ✅ Complements text-based matching (visual verification)
- ✅ High accuracy for "same brand/model, different spec" errors
- ✅ Zero ongoing cost with self-hosted CLIP
- ✅ Reduces false positives in high-confidence range

**Cons:**
- ❌ Moderate implementation complexity (image fetching, processing, caching)
- ❌ Latency overhead (~45 min for batch processing with CLIP)
- ❌ Requires GPU for acceptable performance (or slow CPU processing)
- ❌ May not help with missing matches (false negatives)
- ❌ Lower ROI per development hour (~1.0% F1 improvement per hour)

**Expected Impact:**
- False Positives: 2,875 → **2,000** (-30%)
- High-Confidence Errors (≥70%): 9 → **2-3** (-67-78%)
- **Overall F1: 23.95% → 27-32%** (+13-34%, assuming combined with Strategy 1)

## Combined Strategy Analysis

### Recommended Phased Approach

**Phase 1: Retailer-Specific Algorithms (Week 1)**
- **Timeline:** 8-12 hours development + 2-4 hours testing
- **Expected Improvement:** F1 = 23.95% → 35-40%
- **Go/No-Go Decision:** If F1 < 32%, investigate before proceeding to Phase 2

**Phase 2: Image-Based Validation (Week 2, if Phase 1 successful)**
- **Timeline:** 3-6 hours development + 2-3 hours integration testing
- **Expected Improvement:** F1 = 35-40% → 40-45%
- **Go/No-Go Decision:** If F1 improvement < +3%, image matching not worth maintaining

**Combined Expected Impact:**
- **Overall F1: 23.95% → 40-45%** (+67-88% improvement)
- **Precision: 37.36% → 55-65%**
- **Recall: 17.62% → 30-40%**
- **False Positives: 2,875 → 1,500-2,000** (-30-48%)
- **False Negatives: 8,019 → 5,000-6,500** (-19-38%)

### Why This Order?

1. **Retailer-specific first:**
   - Higher ROI (1.25% F1/hour vs 1.0% F1/hour)
   - Faster to implement (config changes vs new pipeline)
   - Lower risk (no new dependencies)
   - Addresses root cause (retailer naming patterns)

2. **Image matching second:**
   - Builds on improved baseline (35-40% F1)
   - Complements rather than duplicates retailer-specific gains
   - Easier to measure incremental value
   - Can be skipped if Phase 1 achieves targets

## Decision Criteria

### Strategy 1 (Retailer-Specific): **GO ✓**

**Criteria Met:**
- ✅ Expected F1 improvement ≥ 10% → YES (+11-16%)
- ✅ Implementation complexity ≤ Medium → YES (Low-Medium)
- ✅ Time to production ≤ 2 days → YES (8-12 hours)
- ✅ Cost ≤ $100 → YES ($0)
- ✅ Risk level ≤ Medium → YES (Low)
- ✅ F1 improvement for 2+ major retailers ≥ 10% → YES (HomePro, DoHome, GlobalHouse)

**Decision: IMMEDIATE GO**

**Success Metrics:**
- Minimum: Overall F1 ≥ 32% (+8pp from baseline)
- Target: Overall F1 ≥ 35% (+11pp from baseline)
- Stretch: Overall F1 ≥ 40% (+16pp from baseline)

### Strategy 2 (Image-Based): **CONDITIONAL GO**

**Criteria Met:**
- ✅ Image coverage ≥ 80% → YES (100%)
- ✅ Implementation complexity ≤ Medium → YES (Medium)
- ✅ Cost ≤ $100/month → YES ($0 with self-hosted)
- ⚠️ Expected F1 improvement ≥ 5% → UNCERTAIN (+5-8% projected, needs validation)
- ⚠️ Latency ≤ 2 hours → UNCERTAIN (45 min with GPU, 6+ hours without)

**Decision: GO IF:**
1. Phase 1 (Retailer-Specific) achieves F1 ≥ 32%
2. Prototype shows actual F1 improvement ≥ +3% on validation set
3. Latency ≤ 1 hour (requires GPU or optimization)
4. Maintenance burden is acceptable

**Success Metrics:**
- Minimum: Additional F1 ≥ +3pp (to 38%+ total)
- Target: Additional F1 ≥ +5pp (to 40%+ total)
- Stretch: Additional F1 ≥ +8pp (to 45%+ total)

## Risk Analysis

### Strategy 1 Risks (Retailer-Specific)

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Over-fitting to test set | Medium | Medium | Cross-validate with holdout set |
| Retailer data format changes | Low | Medium | Monitor per-retailer metrics, alerts |
| Config complexity explosion | Medium | Low | Template-based configs, documentation |
| Performance regression | Low | High | A/B testing, gradual rollout |

**Overall Risk Level:** **LOW**

### Strategy 2 Risks (Image-Based)

| Risk | Likelihood | Impact | Mitigation |
|------|------------|--------|------------|
| Images show packaging not product | Medium | Medium | Use multiple images, lower weight |
| Latency too high | Medium | Medium | Use GPU, aggressive caching |
| Image quality variations | Low | Low | Pre-processing, robust models |
| Model drift / API changes | Low | Low | Use self-hosted models |
| False confidence (image similar, product different) | Medium | High | Hybrid scoring (text + image) |

**Overall Risk Level:** **MEDIUM**

## Resource Requirements

### Strategy 1 (Retailer-Specific)

**Development:**
- Senior Engineer: 8-12 hours
- QA Testing: 2-4 hours
- Total: 10-16 hours

**Infrastructure:**
- None (uses existing infrastructure)

**Ongoing:**
- Monitoring: 1-2 hours/month
- Config tuning: 2-4 hours/quarter

**Total Cost:** **$0**

### Strategy 2 (Image-Based)

**Development:**
- Senior Engineer: 3-6 hours (implementation)
- Integration: 2-3 hours (pipeline integration)
- QA Testing: 2-3 hours
- Total: 7-12 hours

**Infrastructure:**
- GPU (optional but recommended): $0 (use existing) or $50-100/month (cloud GPU)
- Storage: ~50MB for embeddings cache
- Model download: ~2GB one-time

**Ongoing:**
- Monitoring: 1 hour/month
- Model updates: 2 hours/year

**Total Cost:** **$0** (self-hosted) or **$50-100/month** (cloud GPU)

## Implementation Timeline

### Week 1: Retailer-Specific Algorithms

**Day 1-2 (8 hours):**
- [ ] Extend `matching_config.py` with per-retailer overrides
- [ ] Implement HomePro-specific thresholds (stricter)
- [ ] Implement GlobalHouse-specific thresholds (looser)
- [ ] Implement DoHome-specific thresholds
- [ ] Update matcher to use retailer-specific configs

**Day 2-3 (4 hours):**
- [ ] Run full matching with new configs
- [ ] Validate against test set
- [ ] Measure F1 improvement per retailer
- [ ] Adjust configs based on results

**Day 3 (2 hours):**
- [ ] Document config rationale
- [ ] Create monitoring dashboard
- [ ] Deploy to production

**Total: 14 hours, Expected F1: 35-40%**

### Week 2: Image-Based Validation (Conditional)

**Day 1 (4 hours):**
- [ ] Install CLIP and dependencies
- [ ] Create image fetching module
- [ ] Implement CLIP similarity computation
- [ ] Build embedding cache

**Day 1-2 (3 hours):**
- [ ] Integrate with LLM pipeline (uncertain matches only)
- [ ] Implement hybrid scoring (text + image)
- [ ] Add caching layer

**Day 2 (3 hours):**
- [ ] Run validation on test set
- [ ] Measure F1 improvement
- [ ] Performance benchmarking

**Day 3 (2 hours):**
- [ ] Document pipeline
- [ ] Deploy if improvement ≥ +3%
- [ ] Create monitoring

**Total: 12 hours, Expected Additional F1: +5-8pp**

## Rollback Plan

### Strategy 1 (Retailer-Specific)

**Rollback Trigger:**
- Overall F1 decreases by >2%
- Any retailer F1 decreases by >5%
- Unacceptable latency (>5% increase)

**Rollback Process:**
1. Switch config flag: `use_retailer_specific_config = False`
2. Restart matching service
3. Rollback time: <5 minutes

**Fallback:** Revert to global config (current system)

### Strategy 2 (Image-Based)

**Rollback Trigger:**
- F1 improvement < +3%
- Latency > 2 hours
- Error rate > 5%

**Rollback Process:**
1. Disable image validation pipeline
2. Remove from LLM integration
3. Rollback time: <10 minutes

**Fallback:** Use retailer-specific + LLM only (skip image step)

## Alternative Strategies Considered (Not Recommended)

### Option A: Machine Learning Classifier

**Description:** Train per-retailer classifiers using features (brand match, model match, name similarity, etc.)

**Why Not:**
- Requires labeled training data (expensive to create)
- Black box (hard to debug/explain)
- Higher complexity
- Can revisit after simpler strategies exhausted

### Option B: Better Global Normalization Only

**Description:** Improve Thai language handling globally instead of per-retailer customization

**Why Not:**
- Doesn't address retailer-specific naming conventions
- Lower expected improvement (+5% F1 vs +15% F1 with retailer-specific)
- Can be done IN ADDITION to retailer-specific (not instead of)

### Option C: Human-in-the-Loop Verification

**Description:** Manual review of uncertain matches

**Why Not:**
- Not scalable (5,179 products × 5,828 competitors)
- Slow turnaround
- High cost
- Can be used for validation/labeling, not production matching

## Final Recommendations

### Immediate Actions (This Week)

1. ✅ **APPROVE Strategy 1 (Retailer-Specific Algorithms)**
   - Start implementation immediately
   - Target: F1 = 35-40% by end of week
   - Budget: 14 hours development time

2. ⏳ **CONDITIONAL APPROVAL Strategy 2 (Image-Based Validation)**
   - Implement IF Strategy 1 achieves F1 ≥ 32%
   - Prototype first, measure actual improvement
   - Proceed IF incremental improvement ≥ +3%

### Success Criteria

**Strategy 1 Minimum Success:**
- Overall F1 ≥ 32% (+8pp from baseline)
- HomePro F1 ≥ 40%
- GlobalHouse F1 ≥ 15%
- No retailer F1 regression > 2%

**Strategy 2 Minimum Success:**
- Incremental F1 ≥ +3pp (to 38%+ total)
- Latency ≤ 1 hour for full batch
- False positive reduction ≥ 20%

**Combined Success (Target):**
- Overall F1 ≥ 40% (+67% improvement from baseline)
- Precision ≥ 55%
- Recall ≥ 30%
- System ready for production deployment

### Monitoring Plan

**Week 1 (Post-Strategy 1):**
- Daily: Monitor per-retailer F1 scores
- Daily: Check for config-related errors
- Weekly: Full validation report

**Week 2+ (Post-Strategy 2, if implemented):**
- Daily: Monitor image pipeline latency
- Daily: Check cache hit rate
- Weekly: Measure image matching contribution to F1
- Monthly: Review and tune configs

## Conclusion

**Recommendation:** **IMPLEMENT BOTH STRATEGIES IN SEQUENCE**

**Rationale:**
1. Retailer-specific algorithms offer **highest ROI** with **lowest risk**
2. Image matching provides **complementary value** for visual verification
3. Combined strategies expected to achieve **F1 = 40-45%** (vs target 35%)
4. Phased approach allows **validation at each step** with clear go/no-go criteria
5. Total investment: **26 hours** for **+16-21pp F1 improvement** (0.62-0.81pp per hour)

**Expected Outcome:**
- Current F1: **23.95%** (POOR)
- After Strategy 1: **35-40%** (ACCEPTABLE)
- After Strategy 2: **40-45%** (GOOD)
- Path to Target (50%+): Additional text normalization + LLM prompt tuning

**Next Step:** Get stakeholder approval and begin Strategy 1 implementation.

---

**Generated:** 2025-11-08  
**Author:** Automated Analysis (Claude Code)  
**Status:** Decision Complete - Awaiting Stakeholder Approval
