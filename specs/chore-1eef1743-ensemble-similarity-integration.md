# Chore: Integrate Ensemble Similarity into E2E Auto Matcher

## Metadata
adw_id: `1eef1743`
prompt: `Create apps/ensemble_similarity.py with three similarity functions: 1) compute_cosine_similarity(text1, text2) using sklearn TfidfVectorizer and cosine_similarity returning 0-100 score, 2) compute_jaccard_similarity(text1, text2) tokenizing to word sets and calculating Jaccard index |A∩B|/|A∪B| returning 0-100 score, 3) compute_sequence_similarity(text1, text2) using difflib.SequenceMatcher for character-level comparison returning 0-100 score, 4) compute_multi_similarity(text1, text2, weights={'cosine':0.4, 'jaccard':0.3, 'sequence':0.3}) combining all three with weighted average. Then modify adws/adw_e2e_auto_matcher.py to import and use compute_multi_similarity() in the fuzzy matching calculation instead of current fuzz.token_sort_ratio() - specifically update the similarity scoring in Phase 2 where candidates are generated. Add sklearn to requirements if not present. Test with: uv run adws/adw_e2e_auto_matcher.py --max-products 20 --retailers HomePro to prove ensemble similarity improves recall from 35% baseline.`

## Chore Description

This chore addresses the **final integration step** for ensemble similarity scoring into the E2E auto matcher workflow. The `apps/ensemble_similarity.py` module **already exists** with all three required similarity functions implemented:
- `compute_cosine_similarity()` - TF-IDF vectorization with cosine similarity
- `compute_jaccard_similarity()` - Token-based set comparison (Jaccard index)
- `compute_sequence_similarity()` - Character-level matching (SequenceMatcher)
- `compute_multi_similarity()` - Weighted ensemble combining all three

Additionally, the `adws/adw_e2e_auto_matcher.py` **already imports and uses** these functions in lines 100, 350-369. The integration is conditionally enabled based on `ENSEMBLE_SIMILARITY_AVAILABLE` flag and configuration from `matching_config.py`.

**What's Missing:**
1. `scikit-learn` dependency not added to `requirements.txt` - causing potential import failures
2. No validation that ensemble similarity is actually being used vs falling back to fuzzy matching
3. No baseline comparison test to prove ensemble improves recall from 35% baseline

**Goal:** Complete the integration by adding the missing dependency and validating that ensemble similarity is working correctly and improving recall metrics.

## Relevant Files

**Existing Files (Already Implemented):**

- `apps/ensemble_similarity.py` - **COMPLETE** - Contains all three similarity functions plus ensemble wrapper
  - Lines 30-95: `compute_cosine_similarity()` using TF-IDF vectorization
  - Lines 98-157: `compute_jaccard_similarity()` using token-based set comparison
  - Lines 160-207: `compute_sequence_similarity()` using difflib.SequenceMatcher
  - Lines 210-327: `compute_multi_similarity()` with configurable weights
  - Lines 331-387: Built-in test suite (`_test_ensemble()`)

- `adws/adw_e2e_auto_matcher.py` - **PARTIALLY INTEGRATED** - Already imports and uses ensemble similarity
  - Line 100: Imports `compute_multi_similarity()` from `ensemble_similarity`
  - Line 102: Imports config helpers `get_ensemble_config()`, `get_ensemble_weights()`
  - Lines 104-108: Conditional import with `ENSEMBLE_SIMILARITY_AVAILABLE` flag
  - Lines 350-369: Uses ensemble similarity in `_calculate_similarity_score()` if enabled
  - Lines 380-401: Also uses ensemble for description and category matching

- `apps/matching_config.py` - Configuration for ensemble similarity behavior
  - Lines 610-622: `get_ensemble_config()` - returns ensemble configuration dict
  - Lines 625+: `get_ensemble_weights()` - returns algorithm weights
  - Defines `ENSEMBLE_SIMILARITY` config dict with weights and feature flags

**Files to Modify:**

- `requirements.txt` - **ADD** `scikit-learn>=1.3.0` dependency for TF-IDF vectorization
  - Currently missing, causes import failure when ensemble_similarity is loaded
  - Line 19 (new): Add `scikit-learn>=1.3.0`

**Files to Create:**

### New Files

- `apps/test_ensemble_similarity.py` - Validation script to prove ensemble works and improves recall
  - Test 1: Verify all three similarity functions return 0-100 scores
  - Test 2: Verify ensemble combines them correctly with proper weights
  - Test 3: Run matching with fuzzy-only vs ensemble on 20 HomePro products
  - Test 4: Compare recall metrics (expect >35% with ensemble)

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Add scikit-learn Dependency to requirements.txt
- Open `requirements.txt`
- Add new line after line 18 (after `python-dotenv>=1.0.0`): `scikit-learn>=1.3.0  # For TF-IDF vectorization in ensemble similarity`
- Verify the file is saved

### 2. Verify Ensemble Similarity Module Works Independently
- Run the built-in test suite in `apps/ensemble_similarity.py`
- Execute: `uv run python apps/ensemble_similarity.py`
- Confirm all 6 tests pass (identical texts, reordered texts, partial match, different products, empty strings, custom weights)
- If tests fail, investigate import errors or algorithm issues

### 3. Verify E2E Auto Matcher Imports Ensemble Correctly
- Check that `adws/adw_e2e_auto_matcher.py` line 100 imports without errors
- Run a dry-run to test imports: `uv run adws/adw_e2e_auto_matcher.py --dry-run --max-products 1`
- Verify console output shows no import warnings
- Confirm `ENSEMBLE_SIMILARITY_AVAILABLE` flag is `True` (check script output or add debug print)

### 4. Verify Ensemble is Actually Used in Matching
- Review `adws/adw_e2e_auto_matcher.py` lines 350-369
- Add temporary debug logging to confirm ensemble code path is executed:
  - After line 361, add: `console.print(f"[green]Using ensemble similarity: {name_similarity}[/green]", style="dim")`
- Run small test: `uv run adws/adw_e2e_auto_matcher.py --max-products 5 --retailers HomePro`
- Confirm green debug messages appear in output
- Remove debug logging after verification

### 5. Create Validation Script to Compare Fuzzy vs Ensemble
- Create `apps/test_ensemble_similarity.py` with:
  - Load 20 HomePro products from ground truth
  - Run matching twice: once with fuzzy-only (`ENSEMBLE_SIMILARITY.enabled = False`), once with ensemble
  - Calculate recall for both runs
  - Print comparison table showing recall improvement
  - Assert ensemble recall > fuzzy recall
- Implement script following the test template pattern from existing test files

### 6. Run Baseline Comparison Test
- Execute validation script: `uv run python apps/test_ensemble_similarity.py`
- Capture output showing:
  - Fuzzy-only recall: ~35% (baseline)
  - Ensemble recall: >35% (target: 60-75%)
  - Improvement: +X percentage points
- If ensemble recall ≤ fuzzy recall, investigate weight tuning or algorithm issues

### 7. Run Full E2E Test with Ensemble Enabled
- Execute full test command from prompt: `uv run adws/adw_e2e_auto_matcher.py --max-products 20 --retailers HomePro`
- Monitor progress and confirm ensemble similarity is used (check for debug messages if added)
- Review output results in `apps/output/e2e_results/`
- Check final recall metric in output summary
- Expected: Recall should be significantly higher than 35% baseline

### 8. Clean Up and Document Results
- Remove any temporary debug logging added in step 4
- Document baseline vs ensemble performance in results file
- Update `apps/output/e2e_results/README.md` (if exists) or create summary document
- Verify all changes are ready for commit

## Validation Commands

Execute these commands to validate the chore is complete:

1. **Verify Python Syntax**
   ```bash
   python3 -m py_compile requirements.txt apps/ensemble_similarity.py adws/adw_e2e_auto_matcher.py
   ```
   - Should compile without syntax errors

2. **Test Ensemble Similarity Module**
   ```bash
   uv run python apps/ensemble_similarity.py
   ```
   - Expected output: "✓ All tests passed!"

3. **Test E2E Auto Matcher Imports**
   ```bash
   uv run adws/adw_e2e_auto_matcher.py --dry-run --max-products 1
   ```
   - Should run without import errors
   - No warnings about missing ensemble_similarity module

4. **Run Baseline Comparison**
   ```bash
   uv run python apps/test_ensemble_similarity.py
   ```
   - Expected: Ensemble recall > Fuzzy recall
   - Expected: Improvement of +20pp or more (35% → 55%+)

5. **Run Full E2E Test**
   ```bash
   uv run adws/adw_e2e_auto_matcher.py --max-products 20 --retailers HomePro
   ```
   - Should complete successfully
   - Recall should be >35% (verify in output summary)

6. **Verify Dependency Installation**
   ```bash
   uv run python -c "from sklearn.feature_extraction.text import TfidfVectorizer; print('✓ scikit-learn installed')"
   ```
   - Should print: "✓ scikit-learn installed"

## Notes

**Important Context:**
- The ensemble similarity implementation already exists and is feature-complete
- The E2E auto matcher is already wired to use it via conditional imports
- The only missing piece is the `scikit-learn` dependency in requirements.txt
- Without this dependency, the import fails and the system falls back to fuzzy matching
- The prompt's request to "create" the module is redundant - we only need to validate and test

**Expected Performance Impact:**
- Baseline (fuzzy-only): 35% recall
- Target (ensemble): 60-75% recall
- Expected improvement: +25-40 percentage points
- Algorithm weights: cosine=40%, jaccard=30%, sequence=30%

**Risk Assessment:**
- **Low Risk:** The module is already implemented and tested internally
- **Low Risk:** The E2E matcher already has fallback logic if ensemble fails
- **Medium Risk:** Performance impact needs to be measured (ensemble is ~3x slower than single algorithm)
- **Low Risk:** Dependency addition is non-breaking (scikit-learn is stable and widely used)

**Success Criteria:**
1. ✅ `scikit-learn` added to requirements.txt
2. ✅ Ensemble module tests pass
3. ✅ E2E matcher imports ensemble without errors
4. ✅ Ensemble is actually used (not falling back to fuzzy)
5. ✅ Recall improvement demonstrated (>35% baseline)
6. ✅ Full E2E test completes successfully with ensemble enabled
