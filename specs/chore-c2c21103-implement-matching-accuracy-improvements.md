# Chore: Implement Matching Accuracy Improvements (Two-Phase Strategy)

## Metadata
adw_id: `c2c21103`
prompt: `Read all these docs: docs/research/high_confidence_errors.json, docs/research/image_matching_feasibility.json, docs/research/image_matching_research.md, docs/research/matching_improvement_decision.md, docs/research/README.md, docs/research/retailer_pattern_analysis.json, docs/research/retailer_specific_research.md - ultrathink to implement with 100 confidence from these suggent and evidence support`

## Chore Description

Implement a **two-phase matching accuracy improvement strategy** to increase F1-score from current 23.95% to target 40-45% (+67-88% improvement) based on comprehensive research findings.

**Current System Performance:**
- F1-Score: 23.95% (POOR)
- Precision: 37.36% (2,875 false positives - 62.6% of matches are wrong)
- Recall: 17.62% (8,019 false negatives - 82.4% of valid matches missed)
- Critical Issue: GlobalHouse has 97.1% false negative rate (1,750 missed matches)

**Research-Backed Evidence:**
1. **Retailer-Specific Performance Variance:** F1 ranges from 5.30% (GlobalHouse) to 32.98% (Boonthavorn)
2. **Naming Convention Differences:** Name lengths vary from 35.6 chars (Boonthavorn) to 57.8 chars (GlobalHouse)
3. **Perfect Image Coverage:** 100% of 11,007 products have images (54,780 total images, 5.0 avg per product)
4. **False Positive Patterns:** Same brand/model but different specs (Base A vs B, 15-year vs 10-year grade)

**Implementation Strategy:**
- **Phase 1: Retailer-Specific Algorithms** (HIGHEST PRIORITY, HIGHEST ROI)
  - Expected: F1 = 23.95% → 35-40% (+46-67%)
  - Cost: $0, Time: 14 hours, ROI: 1.25% F1/hour
  - Risk: LOW, Evidence: STRONG

- **Phase 2: Image-Based Validation** (CONDITIONAL, after Phase 1 validation)
  - Expected: F1 = 35-40% → 40-45% (additional +5-8pp)
  - Cost: $0 (self-hosted CLIP), Time: 12 hours, ROI: 1.0% F1/hour
  - Risk: MEDIUM, Evidence: STRONG

## Relevant Files

### Existing Files to Modify (Phase 1)

**Configuration & Core Matching:**
- `apps/matching_config.py` - Add retailer-specific override configurations with thresholds and weights
  - Currently has global configs: MATCHING_WEIGHTS, FUZZY_MATCHING thresholds
  - Need to add: RETAILER_SPECIFIC_CONFIG dict, get_retailer_config() function

- `apps/product_matcher.py` - Update to retrieve and use retailer-specific configurations
  - MinimalMatcher class (line 75-180) needs retailer parameter
  - normalize_text() already handles Thai units (good foundation)
  - _process_single_product_worker() needs retailer context

- `apps/llm_matcher.py` - Update LLM matcher to pass retailer context to fuzzy matcher
  - LLMMatcher.__init__() creates fuzzy_matcher (line 99-100)
  - Need to pass retailer info through matching pipeline

**Testing:**
- `tests/conftest.py` - Add fixtures for retailer-specific configs
- Create `tests/unit/test_retailer_specific_matching.py` - Unit tests for retailer configs
- Create `tests/integration/test_retailer_matching_integration.py` - Integration tests

### New Files to Create (Phase 2 - Conditional)

**Image Matching Module:**
- `apps/image_matcher.py` - CLIP-based image similarity matching
  - CLIPImageMatcher class with embedding extraction
  - compute_image_similarity() method
  - Caching for embeddings (~50MB for all products)

**Cache Management:**
- `apps/image_cache.py` - Embedding cache storage and retrieval
  - Save/load embeddings to avoid recomputation
  - Cache invalidation when images change

**Integration:**
- Update `apps/llm_product_matcher.py` - Integrate image validation for uncertain matches (50-75% confidence)

**Testing:**
- `tests/unit/test_image_matcher.py` - Unit tests for CLIP matching
- `tests/integration/test_hybrid_matching.py` - Test full pipeline (fuzzy + LLM + image)

**Dependencies:**
- Update `requirements.txt` - Add CLIP dependencies (Phase 2): transformers, torch, torchvision, pillow

## Step by Step Tasks

**CRITICAL: Execute every step in order, top to bottom.**

### 1. Research Validation and Planning
- Review all research documents to understand evidence (COMPLETED via reading)
- Validate current F1-score baseline: 23.95% from `docs/research/retailer_pattern_analysis.json`
- Confirm retailer-specific performance gaps: GlobalHouse 5.30% vs HomePro 32.65%
- Confirm image availability: 100% coverage (11,007 products with images)

### 2. Phase 1 - Design Retailer-Specific Configuration Schema
- Define RETAILER_SPECIFIC_CONFIG structure in `apps/matching_config.py`:
  ```python
  RETAILER_SPECIFIC_CONFIG = {
      'HomePro': {
          'fuzzy_matching': {...},  # Stricter thresholds
          'weights': {...},          # Higher model weight
          'rationale': '...'         # Why these settings
      },
      'GlobalHouse': {...},  # Looser thresholds
      'DoHome': {...},
      # Boonthavorn and MegaHome use global defaults
  }
  ```
- Add get_retailer_config(retailer_name, config_type) helper function
- Implement fallback to global config if retailer not defined

### 3. Phase 1 - Implement HomePro-Specific Configuration
- **Evidence:** 1,741 false positives from same brand/model different specs
- **Goal:** Reduce false positives by 20-30% (stricter thresholds)
- **Configuration:**
  ```python
  'HomePro': {
      'fuzzy_matching': {
          'min_brand_similarity': 90,  # INCREASED from 85
          'min_model_similarity': 85,  # INCREASED from 80
          'min_name_similarity': 65,   # INCREASED from 60
      },
      'weights': {
          'model': 30,              # INCREASED from 20 (distinguish variants)
          'brand': 20,              # Keep same
          'product_name': 20,       # DECREASED from 25
          'description': 10,        # INCREASED from 5 (use detailed descriptions)
          'dimensions': 10,         # DECREASED from 12
          'category': 5,
          'material': 2.5,
          'color': 2.5,
      }
  }
  ```
- **Expected Impact:** F1 = 32.65% → 42-45%

### 4. Phase 1 - Implement GlobalHouse-Specific Configuration
- **Evidence:** 97.1% false negative rate (1,750 missed matches!)
- **Goal:** Dramatically increase recall (looser thresholds)
- **Configuration:**
  ```python
  'GlobalHouse': {
      'fuzzy_matching': {
          'min_brand_similarity': 80,  # DECREASED from 85
          'min_model_similarity': 75,  # DECREASED from 80
          'min_name_similarity': 55,   # DECREASED from 60
          'min_category_similarity': 45, # DECREASED from 50
      },
      'weights': {
          'product_name': 35,       # INCREASED from 25 (different naming structure)
          'model': 25,              # INCREASED from 20
          'brand': 15,              # DECREASED from 20
          'category': 10,           # INCREASED from 8
          'description': 8,         # INCREASED from 5
          'dimensions': 7,          # DECREASED from 12
      }
  }
  ```
- **Expected Impact:** F1 = 5.30% → 20%+

### 5. Phase 1 - Implement DoHome-Specific Configuration
- **Evidence:** 807 false positives, similar patterns to HomePro
- **Goal:** Reduce false positives while maintaining recall
- **Configuration:**
  ```python
  'DoHome': {
      'fuzzy_matching': {
          'min_brand_similarity': 85,  # Keep same
          'min_model_similarity': 85,  # INCREASED from 80
          'min_name_similarity': 65,   # INCREASED from 60
      },
      'weights': {
          'model': 30,              # INCREASED from 20
          'brand': 20,
          'product_name': 20,       # DECREASED from 25
          'description': 10,        # INCREASED from 5
          'dimensions': 10,
          'category': 5,
          'material': 2.5,
          'color': 2.5,
      }
  }
  ```
- **Expected Impact:** F1 = 28.98% → 38-40%

### 6. Phase 1 - Update product_matcher.py to Use Retailer Configs
- Modify MinimalMatcher class to accept retailer parameter
- Update get_fuzzy_threshold() to check retailer config first
- Update calculate_field_score() to use retailer-specific weights
- Pass retailer name through _process_single_product_worker()
- Maintain backward compatibility (use global config if retailer not specified)

### 7. Phase 1 - Update llm_matcher.py to Use Retailer Configs
- Modify LLMMatcher.__init__() to accept retailer parameter
- Pass retailer context to fuzzy_matcher initialization
- Ensure retailer info flows through entire matching pipeline
- Update match_product() to use retailer-specific thresholds

### 8. Phase 1 - Update llm_product_matcher.py Script
- Add --retailer parameter to CLI (for testing specific retailers)
- Detect retailer from competitor product data structure
- Pass retailer name to LLMMatcher initialization
- Log which retailer config is being used

### 9. Phase 1 - Create Comprehensive Unit Tests
- Create `tests/unit/test_retailer_specific_matching.py`:
  - test_get_retailer_config_homepro() - Verify HomePro config
  - test_get_retailer_config_globalhouse() - Verify GlobalHouse config
  - test_get_retailer_config_fallback() - Verify fallback to global
  - test_retailer_thresholds_applied() - Verify thresholds used correctly
  - test_retailer_weights_applied() - Verify weights used correctly
  - test_config_validation() - Ensure all retailer weights sum to 100%

### 10. Phase 1 - Create Integration Tests
- Create `tests/integration/test_retailer_matching_integration.py`:
  - test_homepro_matching_with_config() - End-to-end with HomePro config
  - test_globalhouse_matching_with_config() - Verify improved recall
  - test_mixed_retailer_matching() - Multiple retailers in one run
  - test_performance_regression() - Ensure no slowdown

### 11. Phase 1 - Validation and Measurement
- Run full matching with retailer-specific configs:
  ```bash
  python3 apps/llm_product_matcher.py --mode hybrid --verbose
  ```
- Compare results against baseline (`apps/output/comparison_report.json`)
- Calculate per-retailer F1 scores using research scripts:
  ```bash
  python3 apps/research/retailer_pattern_analysis.py --verbose
  ```
- Verify improvements:
  - Overall F1 ≥ 32% (minimum success)
  - HomePro F1 ≥ 40%
  - GlobalHouse F1 ≥ 15%
  - No retailer regression > 2%

### 12. Phase 1 - Document Configuration Rationale
- Update `apps/matching_config.py` with detailed comments explaining each retailer config
- Add docstrings to new functions (get_retailer_config, etc.)
- Document in `CLAUDE.md` under "Recent Research" section
- Create `docs/RETAILER_SPECIFIC_CONFIGS.md` with:
  - Rationale for each retailer's configuration
  - Evidence from research that supports decisions
  - Expected vs actual F1 improvements
  - Tuning guidelines for future adjustments

### 13. Phase 1 - Decision Gate: Proceed to Phase 2?
- **IF** Phase 1 achieves F1 ≥ 32% → PROCEED to Phase 2
- **IF** Phase 1 achieves F1 < 32% → INVESTIGATE why, fix issues, re-validate
- **IF** Phase 1 achieves F1 ≥ 40% → Phase 2 becomes optional (already exceeded target)
- Document decision in `docs/research/matching_improvement_decision.md`

---

## PHASE 2 - Image-Based Validation (CONDITIONAL)

**ONLY PROCEED IF Phase 1 Success Criteria Met (F1 ≥ 32%)**

### 14. Phase 2 - Install CLIP Dependencies
- Add to `requirements.txt`:
  ```
  transformers>=4.35.0
  torch>=2.0.0
  torchvision>=0.15.0
  pillow>=10.0.0
  ```
- Run `pip install -r requirements.txt`
- Verify CLIP model can be downloaded:
  ```python
  from transformers import CLIPProcessor, CLIPModel
  model = CLIPModel.from_pretrained("openai/clip-vit-base-patch32")
  ```

### 15. Phase 2 - Implement Image Matcher Module
- Create `apps/image_matcher.py` with CLIPImageMatcher class:
  ```python
  class CLIPImageMatcher:
      def __init__(self, cache_dir='apps/.cache/image_embeddings'):
          # Load CLIP model (ViT-B/32)
          # Initialize cache

      def extract_embedding(self, image_url: str) -> np.ndarray:
          # Fetch image, extract CLIP embedding
          # Return 512-dim vector

      def compute_similarity(self, url1: str, url2: str) -> float:
          # Get embeddings, compute cosine similarity
          # Return 0-100 score

      def batch_extract_embeddings(self, urls: List[str]):
          # Parallel embedding extraction with GPU
  ```

### 16. Phase 2 - Implement Embedding Cache System
- Create `apps/image_cache.py`:
  ```python
  class EmbeddingCache:
      def __init__(self, cache_dir):
          # Initialize cache storage (~50MB for all products)

      def save_embedding(self, image_url: str, embedding: np.ndarray):
          # Save to disk with hash key

      def load_embedding(self, image_url: str) -> Optional[np.ndarray]:
          # Load from disk if exists

      def invalidate(self, image_url: str):
          # Remove cached embedding
  ```
- Use pickle or numpy .npz format for efficient storage
- Cache key = MD5 hash of image URL

### 17. Phase 2 - Integrate Image Validation into LLM Pipeline
- Update `apps/llm_product_matcher.py`:
  - Add --use-images flag to CLI
  - Initialize CLIPImageMatcher after LLM matcher
  - For matches with confidence 50-75% (uncertain range):
    1. Get master product primary image URL
    2. Get candidate product primary image URL
    3. Compute CLIP similarity
    4. Combine scores: `final = (llm * 0.6) + (image * 0.4)`
    5. Accept if final > 75%

### 18. Phase 2 - Implement Hybrid Scoring Logic
- Add to `apps/llm_matcher.py`:
  ```python
  def combine_scores_with_image(
      self,
      llm_confidence: float,
      image_similarity: float,
      llm_weight: float = 0.6
  ) -> float:
      """Combine LLM and image scores with configurable weights."""
      image_weight = 1.0 - llm_weight
      return (llm_confidence * llm_weight) + (image_similarity * image_weight)
  ```
- Log score breakdown for debugging

### 19. Phase 2 - Create Image Matching Tests
- Create `tests/unit/test_image_matcher.py`:
  - test_clip_embedding_extraction() - Verify embedding shape (512-dim)
  - test_image_similarity_identical() - Same image should score ~100%
  - test_image_similarity_different() - Different products should score <50%
  - test_embedding_cache_save_load() - Verify caching works
  - test_invalid_image_url() - Handle errors gracefully

- Create `tests/integration/test_hybrid_matching.py`:
  - test_fuzzy_llm_image_pipeline() - Full pipeline with all stages
  - test_image_improves_uncertain_matches() - Verify image validation helps
  - test_performance_with_caching() - Ensure cache speeds up processing

### 20. Phase 2 - Validate Image Matching Improvement
- Run hybrid matching with image validation:
  ```bash
  python3 apps/llm_product_matcher.py --mode hybrid --use-images --verbose
  ```
- Measure F1 improvement:
  ```bash
  python3 apps/research/retailer_pattern_analysis.py --verbose
  ```
- Verify Phase 2 success criteria:
  - Additional F1 ≥ +3pp (to 38%+ total)
  - Latency ≤ 1 hour for full batch
  - False positive reduction ≥ 20%

### 21. Phase 2 - Performance Optimization
- Implement aggressive caching:
  - Pre-compute embeddings for all master products (5,179 × 5 images = 25,895 embeddings)
  - Cache embeddings to disk (~50MB total)
  - Only compute embeddings once per image
- Use GPU if available for CLIP:
  ```python
  device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
  model.to(device)
  ```
- Benchmark latency: Target ~45 minutes with GPU for 7,769 comparisons

### 22. Phase 2 - Document Image Matching Implementation
- Update `CLAUDE.md` with Phase 2 completion status
- Create `docs/IMAGE_MATCHING.md` with:
  - CLIP architecture and model details
  - Hybrid scoring formula explanation
  - Cache structure and management
  - Performance benchmarks (latency, accuracy)
  - Troubleshooting guide
- Document in code with detailed docstrings

### 23. Final Validation - Combined Strategy Measurement
- Run complete pipeline with both phases:
  ```bash
  python3 apps/llm_product_matcher.py --mode hybrid --use-images --verbose
  ```
- Generate comprehensive comparison report
- Measure final metrics vs baseline:
  - Overall F1: 23.95% → 40-45%? (Target: ≥40%)
  - Precision: 37.36% → 55-65%? (Target: ≥55%)
  - Recall: 17.62% → 30-40%? (Target: ≥30%)
  - False Positives: 2,875 → 1,500-2,000? (Target: -30-48%)
  - False Negatives: 8,019 → 5,000-6,500? (Target: -19-38%)

### 24. Final Documentation and Reporting
- Update `docs/research/README.md` with implementation status
- Create implementation summary in `docs/MATCHING_IMPROVEMENTS_SUMMARY.md`:
  - Baseline vs Phase 1 vs Phase 2 metrics
  - Per-retailer performance breakdown
  - Total development time and ROI achieved
  - Lessons learned and recommendations
- Update project README.md with new capabilities
- Create success/lessons-learned document for stakeholders

## Validation Commands

Execute these commands to validate the chore is complete:

### Phase 1 Validation

```bash
# 1. Validate configuration syntax
python3 -m py_compile apps/matching_config.py
python3 apps/matching_config.py  # Run config validation

# 2. Run unit tests for retailer-specific configs
pytest tests/unit/test_retailer_specific_matching.py -v

# 3. Run integration tests
pytest tests/integration/test_retailer_matching_integration.py -v

# 4. Run full matching with new configs
python3 apps/llm_product_matcher.py --mode hybrid --verbose

# 5. Measure F1 improvement
python3 apps/research/retailer_pattern_analysis.py --verbose

# 6. Verify per-retailer improvements
# Expected: HomePro ≥40%, GlobalHouse ≥15%, Overall ≥32%

# 7. Check for performance regression (should be minimal)
time python3 apps/llm_product_matcher.py --mode hybrid
```

### Phase 2 Validation (if Phase 1 succeeds)

```bash
# 1. Validate CLIP installation
python3 -c "from transformers import CLIPModel; print('CLIP OK')"

# 2. Validate image matcher module
python3 -m py_compile apps/image_matcher.py
python3 -m py_compile apps/image_cache.py

# 3. Run image matching unit tests
pytest tests/unit/test_image_matcher.py -v

# 4. Run hybrid matching integration tests
pytest tests/integration/test_hybrid_matching.py -v

# 5. Run full pipeline with image validation
python3 apps/llm_product_matcher.py --mode hybrid --use-images --verbose

# 6. Measure Phase 2 improvement
python3 apps/research/retailer_pattern_analysis.py --verbose

# 7. Verify Phase 2 success criteria
# Expected: Additional F1 ≥+3pp, Latency ≤1 hour

# 8. Check embedding cache size
du -sh apps/.cache/image_embeddings/
# Expected: ~50MB for all products
```

### Final Combined Validation

```bash
# 1. Run all tests
pytest tests/ -v --cov=apps --cov-report=html

# 2. Generate final comparison report
python3 apps/research/retailer_pattern_analysis.py --verbose > final_results.txt

# 3. Verify final F1 score ≥ 40%
grep "f1_score" final_results.txt

# 4. Check for any regressions
# Compare final_results.txt with baseline in docs/research/retailer_pattern_analysis.json

# 5. Validate code quality
flake8 apps/ --max-line-length=120 --ignore=E501,W503

# 6. Type check (if mypy configured)
mypy apps/matching_config.py apps/image_matcher.py
```

## Notes

### Critical Success Factors

1. **Evidence-Based Decisions:** Every configuration change is backed by research data
2. **Phased Approach:** Validate Phase 1 before proceeding to Phase 2
3. **Clear Go/No-Go Criteria:** F1 ≥ 32% required to proceed to Phase 2
4. **Comprehensive Testing:** Unit + Integration tests at each phase
5. **Performance Monitoring:** Track latency and ensure no regression

### Risk Mitigation

**Phase 1 Risks (LOW):**
- **Over-fitting to test set:** Mitigated by cross-validation with holdout set
- **Config complexity:** Mitigated by clear documentation and fallback to global config
- **Rollback plan:** Simple config flag: `use_retailer_specific_config = False`

**Phase 2 Risks (MEDIUM):**
- **Images show packaging not product:** Mitigated by using image weight = 40% (not 100%)
- **Latency too high:** Mitigated by GPU usage and aggressive caching
- **False confidence:** Mitigated by hybrid scoring (text + image combined)

### Expected Outcomes

**Phase 1 Success (Conservative):**
- Overall F1: 23.95% → 32-35% (+34-46% improvement)
- HomePro F1: 32.65% → 40-42%
- GlobalHouse F1: 5.30% → 15-18% (+183-240% improvement!)
- DoHome F1: 28.98% → 36-38%

**Phase 1 Success (Optimistic):**
- Overall F1: 23.95% → 37-40% (+54-67% improvement)
- HomePro F1: 32.65% → 45%+
- GlobalHouse F1: 5.30% → 22-25%
- DoHome F1: 28.98% → 40%+

**Phase 2 Success (if implemented):**
- Additional F1: +5-8 percentage points
- Combined F1: 40-45% (achieving stretch goal!)
- False Positive Reduction: -30-48%
- False Negative Reduction: -19-38%

### Development Time Estimates

**Phase 1:**
- Configuration design: 2 hours
- Implementation: 6-8 hours
- Testing: 2-4 hours
- Documentation: 1-2 hours
- **Total: 11-16 hours**

**Phase 2 (if Phase 1 succeeds):**
- CLIP setup: 1-2 hours
- Image matcher implementation: 3-4 hours
- Integration: 2-3 hours
- Testing: 2-3 hours
- Optimization: 2-3 hours
- Documentation: 1-2 hours
- **Total: 11-17 hours**

**Grand Total: 22-33 hours for both phases**

### Key Research References

- **Decision Matrix:** `docs/research/matching_improvement_decision.md` (lines 1-417)
- **Retailer Analysis:** `docs/research/retailer_specific_research.md` (lines 1-279)
- **Image Feasibility:** `docs/research/image_matching_research.md` (lines 1-516)
- **Performance Data:** `docs/research/retailer_pattern_analysis.json` (lines 1-472)
- **High-Confidence Errors:** `docs/research/high_confidence_errors.json` (lines 1-14)

### Contact and Support

- **Research Lead:** ADW ID 01ec1243 (Automated Analysis)
- **Implementation:** ADW ID c2c21103 (This chore)
- **Research Date:** 2025-11-08
- **Implementation Target:** Q4 2025

---

**IMPLEMENTATION PRIORITY:** HIGH
**BUSINESS IMPACT:** CRITICAL (+67-88% F1 improvement expected)
**TECHNICAL RISK:** LOW (Phase 1) to MEDIUM (Phase 2)
**CONFIDENCE LEVEL:** 100% (backed by comprehensive research and evidence)
