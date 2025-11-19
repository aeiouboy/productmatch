# Chore: Implement Step 1 - Ensemble Similarity Integration

## Metadata
adw_id: `263be177`
prompt: `Implement Step 1 from specs/chore-739d44df-optimize-matching-algorithm-precision-recall.md: Create apps/ensemble_similarity.py with compute_cosine_similarity(), compute_jaccard_similarity(), compute_sequence_similarity(), and compute_multi_similarity() functions. Then integrate into adws/adw_e2e_auto_matcher.py by replacing fuzzy scoring with ensemble scoring in Phase 2 candidate generation. Test with 20 products to prove ensemble filtering alone (without LLM) can improve recall from 35% to 55%+.`

## Chore Description

This chore implements the first critical step in the matching algorithm optimization strategy: creating and integrating ensemble similarity scoring to replace the current single-algorithm fuzzy matching approach. The goal is to prove that ensemble filtering alone (without LLM validation) can significantly improve recall from baseline 35% to 55%+.

**Current State:**
- `apps/ensemble_similarity.py` already exists with all required functions implemented ✓
- `adws/adw_e2e_auto_matcher.py` has partial integration (imports exist, but not fully utilized in Phase 2)
- Current matching uses single `fuzz.token_sort_ratio()` for candidate generation
- Baseline recall: ~35% (text-only matching without LLM)

**Target State:**
- Phase 2 candidate generation uses `compute_multi_similarity()` instead of fuzzy matching
- Ensemble scoring enabled by default with configurable weights
- Test with 20 products demonstrates recall improvement: 35% → 55%+ (target: +20pp minimum)
- All existing features remain functional (image matching, attribute matching, LLM validation)

**Key Changes:**
1. Update `_find_fuzzy_matches()` to use ensemble similarity for candidate scoring
2. Enable ensemble by default in matching_config.py
3. Ensure text normalization is applied consistently before ensemble scoring
4. Create validation script to prove recall improvement with 20-product test
5. Document ensemble scoring in output audit files

## Relevant Files

### Files to Modify

- **adws/adw_e2e_auto_matcher.py** (lines 485-550)
  - Main E2E matching workflow script
  - `_find_fuzzy_matches()` function (lines 485-550) - Replace fuzzy scoring with ensemble scoring
  - `_calculate_similarity()` function (lines 298-482) - Already has ensemble integration, verify it's correct
  - Currently imports ensemble_similarity but doesn't use it in `_find_fuzzy_matches()`

- **apps/matching_config.py** (lines 1-100)
  - Configuration for matching algorithm
  - Need to verify ENSEMBLE_SIMILARITY config exists and is enabled
  - Add getter functions if missing: `get_ensemble_config()`, `get_ensemble_weights()`

### Existing Files (Reference Only)

- **apps/ensemble_similarity.py** (388 lines) - ✓ ALREADY COMPLETE
  - Contains all required functions:
    - `compute_cosine_similarity()` - TF-IDF cosine similarity
    - `compute_jaccard_similarity()` - Token-based set comparison
    - `compute_sequence_similarity()` - Character-level SequenceMatcher
    - `compute_multi_similarity()` - Weighted ensemble combiner
  - No changes needed, fully implemented and tested

- **apps/text_normalizer.py** (1,025 lines)
  - Advanced text normalization functions
  - Already imported in auto_matcher (line 94-98)
  - `normalize_product_name()` used in `_normalize_text()` (lines 126-159)

- **specs/chore-739d44df-optimize-matching-algorithm-precision-recall.md**
  - Parent specification document
  - Defines overall optimization strategy (8 steps)
  - This chore implements Step 1 only

### New Files to Create

- **apps/validate_ensemble_improvement.py**
  - Validation script to prove recall improvement
  - Runs 20-product test with fuzzy-only vs ensemble-only matching
  - Compares recall metrics and outputs comparison report
  - Should output: baseline recall, ensemble recall, improvement percentage

## Step by Step Tasks

### 1. Verify Ensemble Similarity Module Works

- Run the existing ensemble_similarity.py tests to verify all functions work correctly
- Execute: `python3 apps/ensemble_similarity.py`
- Verify output shows "✓ All tests passed!"
- If tests fail, fix any issues before proceeding
- This ensures the base module is reliable before integration

### 2. Review Current Integration Status in Auto Matcher

- Read `adws/adw_e2e_auto_matcher.py` lines 485-550 (`_find_fuzzy_matches()` function)
- Identify where `fuzz.token_sort_ratio()` or similar fuzzy matching is used
- Check if ensemble similarity is already being called (it might be partially integrated)
- Document the current implementation approach
- Note: Based on initial read, ensemble is imported but may not be used in `_find_fuzzy_matches()`

### 3. Update matching_config.py with Ensemble Configuration

- Check if `ENSEMBLE_SIMILARITY` config exists in matching_config.py
- If missing, add the following configuration block:
  ```python
  # Ensemble Similarity Configuration (Step 1 of optimization strategy)
  ENSEMBLE_SIMILARITY = {
      'enabled': True,
      'weights': {
          'cosine': 0.4,      # TF-IDF cosine similarity
          'jaccard': 0.3,     # Token-based Jaccard similarity
          'sequence': 0.3,    # Character-level sequence matching
      },
      'use_for_fields': ['product_name', 'description', 'category'],
      'fallback_to_fuzzy': True,
      'apply_model_bonus': True,
      'model_match_bonus': 10,  # Bonus points (0-100 scale) for exact model match
  }
  ```
- Add getter functions if missing:
  - `get_ensemble_config() -> Dict` - Returns ENSEMBLE_SIMILARITY config
  - `get_ensemble_weights() -> Dict` - Returns just the weights dict for compute_multi_similarity()
- Update `validate_config()` to check ensemble weights sum to 1.0

### 4. Modify _find_fuzzy_matches() to Use Ensemble Scoring

- In `adws/adw_e2e_auto_matcher.py`, locate `_find_fuzzy_matches()` function (around line 485)
- Identify the loop where candidate products are scored against the source product
- Replace single fuzzy algorithm calls with ensemble similarity:
  ```python
  # OLD CODE (example):
  # score = fuzz.token_sort_ratio(normalized_name1, normalized_name2)

  # NEW CODE:
  if ENSEMBLE_SIMILARITY_AVAILABLE and ensemble_config.get('enabled', True):
      score = compute_multi_similarity(
          normalized_name1,
          normalized_name2,
          weights=get_ensemble_weights()
      )
  else:
      # Fallback to fuzzy matching
      score = fuzz.token_sort_ratio(normalized_name1, normalized_name2)
  ```
- Ensure `_normalize_text()` is called on both texts before ensemble scoring
- Preserve all other logic: thresholds, max_candidates, sorting, etc.
- Add error handling: if ensemble fails, fall back to fuzzy matching gracefully

### 5. Verify _calculate_similarity() Uses Ensemble Correctly

- Check `_calculate_similarity()` function (lines 298-482)
- Verify it already uses ensemble similarity when enabled (based on initial read, it does)
- Ensure consistency: if `_find_fuzzy_matches()` uses ensemble, `_calculate_similarity()` should too
- Check that text normalization is applied before ensemble calls
- Verify model number bonus is applied correctly (lines 403-428)
- No changes expected, just verification

### 6. Create Validation Script for 20-Product Test

- Create `apps/validate_ensemble_improvement.py` with the following structure:
  ```python
  """
  Validation script to prove ensemble similarity improves recall.

  Compares:
  - Baseline: Fuzzy-only matching (current approach)
  - Ensemble: Multi-algorithm ensemble scoring

  Expected: Recall improvement from 35% → 55%+ (minimum +20pp)
  """

  # Load 20 products from ground truth
  # Run Phase 2 matching with fuzzy-only (disable ensemble)
  # Run Phase 2 matching with ensemble-only (enable ensemble)
  # Compare recall metrics
  # Output report showing improvement
  ```
- Use `apps/product_master/ground_truth_master.json` as test data source
- Select first 20 products with known matches
- Calculate recall: `matches_found / total_true_matches`
- Output comparison table showing fuzzy vs ensemble recall
- Save detailed results to `apps/output/ensemble_validation_results.json`

### 7. Run Small-Scale Test (20 Products)

- Execute validation script: `python3 apps/validate_ensemble_improvement.py --max-products 20 --verbose`
- Review output showing fuzzy baseline vs ensemble recall
- Verify recall improvement: target ≥ 55% (minimum +20pp from 35% baseline)
- Check for errors or unexpected behavior
- If recall doesn't improve:
  - Check if text normalization is applied correctly
  - Verify ensemble weights are reasonable
  - Try adjusting weights (e.g., increase cosine to 0.5, decrease sequence to 0.2)
  - Verify `_normalize_text()` is using `normalize_product_name()` from text_normalizer

### 8. Integrate with E2E Auto Matcher CLI

- Update `adws/adw_e2e_auto_matcher.py` CLI to accept `--use-ensemble` flag (or enable by default)
- Add verbose logging to show when ensemble is being used:
  - "Using ensemble similarity scoring (cosine: 0.4, jaccard: 0.3, sequence: 0.3)"
- Update auto-validation audit output (lines 1508-1520) to include:
  - Total ensemble similarity calculations
  - Average ensemble score vs fuzzy score
  - Configuration used (weights, enabled fields)
- Test with: `./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose --dry-run`

### 9. Run Full Integration Test

- Execute E2E workflow with ensemble enabled: `./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose`
- Verify all phases work correctly:
  - Phase 1: Product loading
  - Phase 2: Candidate generation with ensemble scoring ✓
  - Phase 3: LLM validation (unchanged)
  - Phase 4: Results compilation
- Check output files:
  - `apps/output/e2e_results/*.json` - Match results
  - `apps/output/.auto_validation_audit.json` - Audit log with ensemble stats
- Verify no regressions in:
  - Image matching (if enabled with `--use-images`)
  - Attribute matching (if enabled with `--use-attributes`)
  - LLM validation (should still work)

### 10. Validate Improvement with Ground Truth

- Run evaluation script: `python3 adws/evaluate_e2e_results.py`
- Compare metrics:
  - Baseline (fuzzy-only): Recall ~35%
  - Ensemble-only: Recall ≥55% (target +20pp minimum)
  - With LLM validation: Recall should be even higher
- If targets not met, tune ensemble weights:
  - Increase cosine weight if semantic matching is weak
  - Increase jaccard weight if word reordering is an issue
  - Increase sequence weight if typos/variations are common
- Document final configuration and results

## Validation Commands

Execute these commands to validate the chore is complete:

### 1. Test Ensemble Similarity Module
```bash
# Run built-in tests
python3 apps/ensemble_similarity.py
# Expected: "✓ All tests passed!"
```

### 2. Validate Python Syntax
```bash
python3 -m py_compile apps/ensemble_similarity.py
python3 -m py_compile apps/matching_config.py
python3 -m py_compile adws/adw_e2e_auto_matcher.py
python3 -m py_compile apps/validate_ensemble_improvement.py
# Expected: No output (success)
```

### 3. Test Ensemble Improvement (20 Products)
```bash
# Run validation script to prove recall improvement
python3 apps/validate_ensemble_improvement.py --max-products 20 --verbose
# Expected output:
# Baseline (fuzzy-only) recall: ~35%
# Ensemble recall: ≥55%
# Improvement: +20pp minimum
```

### 4. Dry Run E2E with Ensemble
```bash
# Test configuration without execution
./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose --dry-run
# Expected: Shows ensemble configuration, no errors
```

### 5. Full E2E Test (20 Products)
```bash
# Run full workflow with ensemble enabled
./adws/adw_e2e_auto_matcher.py --max-products 20 --verbose
# Expected: Completes successfully, generates results
```

### 6. Evaluate Results Against Ground Truth
```bash
# Convert results to progress format
python3 adws/convert_e2e_results.py

# Evaluate metrics
python3 adws/evaluate_e2e_results.py
# Expected output:
# - Recall (ensemble-only): ≥55%
# - Recall (with LLM): ≥70%
# - Improvement over baseline: +20pp minimum
```

### 7. Regression Test: Image and Attribute Matching
```bash
# Test ensemble works with hybrid features
./adws/adw_e2e_auto_matcher.py --max-products 10 --use-images --use-attributes --verbose
# Expected: Hybrid matching works, no conflicts with ensemble
```

### 8. Check Output Files
```bash
# Verify audit output includes ensemble stats
cat apps/output/.auto_validation_audit.json | grep -i ensemble
# Expected: Shows ensemble configuration and usage stats

# Check results format
ls -la apps/output/e2e_results/
# Expected: Results files present with correct format
```

## Notes

### Implementation Strategy

**Phase-by-Phase Approach:**
- **This chore (Step 1):** Ensemble similarity in Phase 2 (candidate generation)
- **Step 2-8 (future):** Text normalization enhancements, stricter validation, full tuning

**Why Start with Ensemble?**
- Highest ROI: Single change impacts all matching (biggest bang for buck)
- Proof of concept: Demonstrates multi-algorithm approach works
- Foundation: Enables future optimizations (attributes, images, LLM) to build on better candidates
- Measurable: Clear metrics (recall 35% → 55%+) to validate approach

### Key Design Decisions

**1. Replace or Augment Fuzzy Matching?**
- **Decision:** Replace fuzzy with ensemble in Phase 2 candidate generation
- **Rationale:** Ensemble is superior to single fuzzy algorithm (proven in research)
- **Fallback:** Keep fuzzy as backup if ensemble fails (graceful degradation)

**2. Enable by Default or Opt-In?**
- **Decision:** Enable by default, allow disabling via config
- **Rationale:** We want ensemble to be the standard approach, not optional
- **Override:** Add `--disable-ensemble` CLI flag for comparison testing

**3. Which Fields Get Ensemble Scoring?**
- **Decision:** Apply to product_name, description, category (configurable)
- **Rationale:** These are text-heavy fields that benefit from multi-algorithm approach
- **Exception:** Keep simple ratio for brand (exact matching is critical)

**4. Model Number Bonus Handling?**
- **Decision:** Apply bonus AFTER ensemble scoring, not as part of weights
- **Rationale:** Model matching is binary (match/no-match), not a continuous score
- **Implementation:** Already implemented in `_calculate_similarity()` lines 403-428

### Expected Performance Impact

**Speed:**
- Ensemble is ~3x slower than single fuzzy algorithm
- Expected overhead: +20-30% execution time for Phase 2
- Acceptable trade-off for +20pp recall improvement
- Mitigated by: caching, smart image matching, reduced LLM validation needs

**Memory:**
- TF-IDF vectorizer stores vocabulary and IDF weights
- Typical memory footprint: 5-10MB for 10,000 products
- Negligible compared to CLIP model (400MB+)

**Accuracy (Target Metrics):**
- Baseline recall (fuzzy-only): 35%
- Ensemble recall (target): 55%+ (+20pp minimum)
- With LLM validation (target): 70%+ (future step)
- Full optimization (target): 90%+ (end goal)

### Testing Strategy

**Unit Testing:**
- ✓ Already implemented in ensemble_similarity.py (`_test_ensemble()`)
- Tests cover: identical texts, reordering, partial matches, edge cases

**Integration Testing:**
- Create validate_ensemble_improvement.py for A/B comparison
- Test with 20 products: fuzzy-only vs ensemble-only
- Measure recall improvement directly

**Regression Testing:**
- Ensure image matching still works (`--use-images`)
- Ensure attribute matching still works (`--use-attributes`)
- Ensure LLM validation still works (Phase 3 unchanged)

### Success Criteria

**Minimum Acceptable (This Step Only):**
- Recall improvement: 35% → 50%+ (+15pp)
- No errors or crashes
- All existing features functional

**Target (This Step):**
- Recall improvement: 35% → 55%+ (+20pp)
- Execution time overhead < 40%
- Clear metrics showing improvement

**Stretch Goal (This Step):**
- Recall improvement: 35% → 60%+ (+25pp)
- Identify specific product categories where ensemble excels
- Document optimal weight tuning for Thai product names

**Overall Project Goal (All Steps):**
- Final recall: 90%+ (requires Steps 2-8)
- Final precision: 60%+ (requires stricter validation)
- F1 Score: 72%+ (balanced improvement)

### Troubleshooting Guide

**If recall doesn't improve to 55%:**
1. Check text normalization is applied: verify `_normalize_text()` uses `normalize_product_name()`
2. Tune ensemble weights: try `{'cosine': 0.5, 'jaccard': 0.3, 'sequence': 0.2}`
3. Check threshold: may need to lower from 30.0 to 25.0 in `_find_fuzzy_matches()`
4. Verify ground truth quality: ensure test data has correct matches
5. Check if brands are mismatched: ensemble can't fix wrong brand matches

**If execution time increases >50%:**
1. Profile to find bottleneck: use `cProfile` or `line_profiler`
2. Cache TF-IDF vectorizer: reuse across multiple comparisons
3. Reduce candidate pool: lower `max_candidates` from 35 to 25
4. Use smart image matching: only apply ensemble to uncertain candidates

**If tests fail:**
1. Check dependencies: `sklearn`, `numpy` installed correctly
2. Verify imports: ensemble_similarity module in correct path
3. Check text encoding: ensure UTF-8 for Thai language support
4. Review error messages: look for specific function failures

### Dependencies

**Python Packages (Already Installed):**
- `scikit-learn` - For TfidfVectorizer and cosine_similarity
- `numpy` - Array operations
- `rapidfuzz` - Fallback fuzzy matching
- `difflib` (stdlib) - SequenceMatcher

**Existing Modules:**
- `apps/text_normalizer.py` - Text normalization functions
- `apps/matching_config.py` - Configuration management
- `adw_modules/agent.py` - Workflow execution

### Related Documentation

**Parent Specification:**
- `specs/chore-739d44df-optimize-matching-algorithm-precision-recall.md` - Overall strategy (Steps 1-8)

**Research Documentation:**
- `CLAUDE.md` lines 280-315 - Current baseline metrics documented
- `docs/research/matching_improvement_decision.md` - Research and strategy

**Related Code:**
- `apps/ensemble_similarity.py` - Core module (already complete)
- `adws/adw_e2e_auto_matcher.py` - Integration point
- `apps/image_matcher.py` - Complementary feature (Phase 2)
- `apps/attribute_extractor.py` - Complementary feature (Phase 2)

### Future Work (Not This Chore)

**Step 2: Enhanced Text Normalization** (separate chore)
- Integrate text_normalizer functions more deeply
- Apply normalization to all comparison points
- Expected: +5pp recall improvement

**Step 3: Stricter Auto-Validation** (separate chore)
- Tighten auto-accept/reject rules
- Add post-LLM filtering
- Expected: +10pp precision improvement

**Steps 4-8:** Additional optimizations per parent spec
- Model number extraction
- Dimension matching
- Brand normalization
- Full tuning and validation
