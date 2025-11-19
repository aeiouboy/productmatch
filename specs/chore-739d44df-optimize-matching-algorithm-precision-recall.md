# Chore: Optimize Matching Algorithm to Improve Precision and Recall

## Metadata
adw_id: `739d44df`
prompt: `Optimize adws/adw_e2e_auto_matcher.py matching algorithm to improve from current 80% recall, 30% precision to target 90% recall, 60% precision: 1) Implement multi-algorithm similarity scoring in the fuzzy matching phase - add compute_multi_similarity() function that combines: cosine similarity (40% weight) using TF-IDF on normalized text, token-based Jaccard similarity (30% weight) for word-order independence, sequence similarity (30% weight) using SequenceMatcher for character-level matching, 2) Enhance text_normalizer.py with: remove_promo_keywords() for (1แถม1, BUY1GET1, ของแท้, ส่งไว, ฟรี), normalize_thai_chars() for vowel/tone mark standardization (ล๊อค→ล็อก), extract_model_number() to handle variations (877/877-/877C-/877 CP), normalize_units() for spacing (5 กก.→5กก, 17.5 ลิตร), 3) Update _calculate_similarity() in adw_e2e_auto_matcher.py to: apply text normalization before all comparisons, use ensemble similarity instead of simple weighted average, add model number matching as bonus signal (+10% if models match), 4) Tighten auto-validation rules in Phase 3: reject if brand mismatch AND price diff >20%, reject if price diff >50%, add post-LLM filtering to catch obvious false positives. Test with 10 products and verify metrics improve. Files to modify: adws/adw_e2e_auto_matcher.py, apps/text_normalizer.py, apps/matching_config.py`

## Chore Description

This chore aims to significantly improve the product matching algorithm's precision (from 30% to 60%) and recall (from 80% to 90%) by implementing a multi-algorithm ensemble similarity scoring approach and enhancing text normalization capabilities.

### Current State (Baseline)
- **Recall:** 80% (finds 80% of true matches)
- **Precision:** 30% (30% of matches are correct)
- **F1 Score:** ~43.6%
- **Issues:** High false positive rate (70% of matches are incorrect)

### Target State
- **Recall:** 90% (finds 90% of true matches) - **+12.5% improvement**
- **Precision:** 60% (60% of matches are correct) - **+100% improvement**
- **F1 Score:** ~72% - **+65% improvement**

### Key Improvements

**1. Multi-Algorithm Ensemble Similarity Scoring**
- Replace single fuzzy algorithm (token_sort_ratio) with ensemble of three algorithms:
  - **Cosine Similarity (40%):** TF-IDF vectorization handles semantic similarity
  - **Jaccard Similarity (30%):** Token-set comparison handles word reordering
  - **Sequence Similarity (30%):** Character-level matching handles typos/variations
- Expected impact: +15% precision, +5% recall

**2. Enhanced Text Normalization**
- Promotional keyword removal already exists (via `remove_promotional_text()`)
- Thai character normalization already exists (via `normalize_thai_chars()`)
- Model number extraction already exists (via `extract_model_number()`)
- Unit normalization already exists (via `normalize_units_comprehensive()`)
- **Need to integrate these into matching pipeline consistently**

**3. Ensemble Similarity Integration**
- Update `_calculate_similarity()` to use ensemble scoring
- Apply text normalization before all comparisons
- Add model number bonus (+10% when models match exactly)

**4. Stricter Auto-Validation Rules**
- Current rules are too lenient (brand_sim ≥70, model_sim ≥70)
- New rules:
  - Reject if brand_sim <70 AND price_diff >20%
  - Reject if price_diff >50% (absolute)
  - Reject if brand_sim <50 (very different brands)
  - Add post-LLM filtering for obvious errors

## Relevant Files

### Core Files to Modify

- **adws/adw_e2e_auto_matcher.py** (1,639 lines)
  - Main matching workflow script
  - Contains `_calculate_similarity()` function (lines 262-392) - needs ensemble scoring
  - Contains `_apply_auto_validation_rules()` function (lines 589-671) - needs stricter rules
  - Contains `_normalize_text()` function (lines 110-124) - needs to call text_normalizer module

- **apps/text_normalizer.py** (1,025 lines)
  - **Already has all required functions implemented!**
  - `remove_promotional_text()` (lines 450-474)
  - `normalize_thai_chars()` (lines 320-353)
  - `extract_model_number()` (lines 894-939)
  - `normalize_units_comprehensive()` (lines 476-557)
  - `normalize_product_name()` (lines 754-809) - master normalization function
  - **No changes needed, just integrate into matcher**

- **apps/matching_config.py** (643 lines)
  - Configuration for matching weights and thresholds
  - May need to adjust FUZZY_MATCHING thresholds after implementing ensemble

### New Files to Create

- **apps/ensemble_similarity.py**
  - New module for multi-algorithm similarity scoring
  - Contains `compute_multi_similarity()` function
  - Contains TF-IDF vectorization, Jaccard, and SequenceMatcher implementations

### Supporting Files (Reference Only)

- **apps/attribute_extractor.py**
  - Used by existing attribute matching feature
  - No changes needed

- **apps/image_matcher.py**
  - Used by existing image matching feature
  - No changes needed

## Step by Step Tasks

### 1. Create Ensemble Similarity Scoring Module

- Create `apps/ensemble_similarity.py` with the following functions:
  - `compute_cosine_similarity(text1: str, text2: str) -> float`
    - Use TfidfVectorizer from sklearn to create term-document matrices
    - Compute cosine similarity between vectors
    - Return score 0-100
  - `compute_jaccard_similarity(text1: str, text2: str) -> float`
    - Tokenize both texts into sets of words
    - Calculate Jaccard index: |A ∩ B| / |A ∪ B|
    - Return score 0-100
  - `compute_sequence_similarity(text1: str, text2: str) -> float`
    - Use difflib.SequenceMatcher for character-level comparison
    - Return score 0-100
  - `compute_multi_similarity(text1: str, text2: str, weights: Dict = None) -> float`
    - Combine all three algorithms with configurable weights
    - Default weights: cosine=0.4, jaccard=0.3, sequence=0.3
    - Return weighted ensemble score 0-100
  - Add docstrings with examples and expected inputs/outputs
  - Add type hints for all parameters and return values

### 2. Integrate Text Normalization into Matcher

- Update `adws/adw_e2e_auto_matcher.py`:
  - Add import: `from text_normalizer import normalize_product_name, extract_model_number`
  - Replace `_normalize_text()` function (lines 110-124) with call to `normalize_product_name(text, mode='fuzzy')`
  - Update `_calculate_similarity()` to:
    - Apply `normalize_product_name()` to all product fields before comparison
    - Call `extract_model_number()` on product names for model bonus calculation
  - Ensure normalization is applied consistently across all similarity calculations

### 3. Update _calculate_similarity() with Ensemble Scoring

- Modify `_calculate_similarity()` function in `adws/adw_e2e_auto_matcher.py` (lines 262-392):
  - Import `compute_multi_similarity` from `ensemble_similarity`
  - For each field comparison (name, description, category):
    - Apply `normalize_product_name()` first
    - Replace single `fuzz.token_sort_ratio()` with `compute_multi_similarity()`
  - Keep existing brand comparison (simple ratio is fine for brands)
  - Add model number bonus logic:
    - Extract model numbers from both products using `extract_model_number()`
    - If both models exist and match exactly (after normalization): add 10% bonus
    - Cap final score at 100%
  - Update docstring to reflect ensemble approach

### 4. Enhance Auto-Validation Rules

- Update `_apply_auto_validation_rules()` function in `adws/adw_e2e_auto_matcher.py` (lines 589-671):
  - **Stricter rejection criteria:**
    - Reject if `brand_sim < 70 AND price_diff > 20%` (was: brand_sim < 40)
    - Reject if `price_diff > 50%` (absolute threshold, new)
    - Reject if `brand_sim < 50` (very different brands, new)
  - **Adjust acceptance criteria for precision:**
    - Increase brand threshold: `brand_sim >= 80` (was: 70)
    - Increase model threshold: `model_sim >= 80` (was: 70)
    - Keep category requirement and price diff < 50%
  - Update function docstring with new rules

### 5. Add Configuration for Ensemble Weights

- Update `apps/matching_config.py`:
  - Add new configuration section:
    ```python
    # Ensemble Similarity Configuration
    ENSEMBLE_SIMILARITY = {
        'enabled': True,
        'weights': {
            'cosine': 0.4,      # TF-IDF cosine similarity
            'jaccard': 0.3,     # Token-based Jaccard similarity
            'sequence': 0.3,    # Character-level sequence matching
        },
        'use_for_fields': ['product_name', 'description', 'category'],  # Apply to these fields
        'fallback_to_fuzzy': True,  # Fall back to rapidfuzz if ensemble fails
    }
    ```
  - Add getter function: `get_ensemble_config() -> Dict`
  - Update `validate_config()` to validate ensemble weights sum to 1.0

### 6. Update Auto-Validation Audit Logging

- Modify auto-validation audit output in `adws/adw_e2e_auto_matcher.py` (lines 1508-1520):
  - Update rule descriptions to reflect new stricter thresholds:
    - `"auto_accept": "Brand sim ≥80%, Model sim ≥80%, Price diff <50%, Same category"`
    - `"auto_reject": "Brand sim <50% OR (Brand sim <70% AND Price diff >20%) OR Price diff >50% OR Incompatible categories"`
  - Add statistics:
    - Count of ensemble similarity calculations
    - Count of model number bonuses applied
    - Average ensemble score vs. traditional fuzzy score

### 7. Add Testing and Validation

- Create test script `apps/test_ensemble_similarity.py`:
  - Test `compute_multi_similarity()` with known product pairs
  - Verify ensemble scores are more accurate than single-algorithm scores
  - Test edge cases: empty strings, identical strings, very different strings
  - Test Thai language text normalization integration
- Run E2E matcher with `--max-products 10 --verbose` to verify:
  - Ensemble similarity is being used correctly
  - Text normalization is applied consistently
  - Model number bonuses are calculated
  - Auto-validation rules are stricter
  - No errors or crashes
- Compare metrics before/after:
  - Collect precision, recall, F1 from 10-product test
  - Ensure recall ≥ 80% and precision ≥ 40% (intermediate target)

### 8. Run Full Evaluation and Tune

- Run full E2E workflow with all optimizations:
  - `./adws/adw_e2e_auto_matcher.py --max-products 100 --validation-model haiku`
  - Wait for completion and collect metrics
- Analyze results using `adws/evaluate_e2e_results.py`:
  - Check if recall ≥ 90% and precision ≥ 60%
  - Identify remaining error patterns
- If targets not met, tune ensemble weights:
  - Adjust ENSEMBLE_SIMILARITY weights in matching_config.py
  - Adjust auto-validation thresholds
  - Re-run and re-evaluate
- Document final configuration and metrics in chore completion notes

## Validation Commands

Execute these commands to validate the chore is complete:

### 1. Python Syntax Validation
```bash
python3 -m py_compile apps/ensemble_similarity.py
python3 -m py_compile apps/text_normalizer.py
python3 -m py_compile apps/matching_config.py
python3 -m py_compile adws/adw_e2e_auto_matcher.py
```

### 2. Configuration Validation
```bash
# Validate matching_config.py configuration
python3 apps/matching_config.py
# Expected: "Configuration validation passed ✓"
```

### 3. Unit Tests
```bash
# Test ensemble similarity module
python3 apps/test_ensemble_similarity.py
# Expected: All tests pass, no errors
```

### 4. Integration Test (Small)
```bash
# Test with 10 products to verify basic functionality
./adws/adw_e2e_auto_matcher.py --max-products 10 --verbose --dry-run
# Expected: No errors, configuration displayed correctly

# Run actual test with 10 products
./adws/adw_e2e_auto_matcher.py --max-products 10 --verbose
# Expected: Completes without errors, outputs validation results
```

### 5. Metrics Validation (Small Sample)
```bash
# Convert results to progress format
python3 adws/convert_e2e_results.py

# Show progress metrics
uv run adws/adw_show_progress.py

# Evaluate results with ground truth
python3 adws/evaluate_e2e_results.py
# Expected output should show:
# - Recall ≥ 80% (baseline, should maintain)
# - Precision ≥ 40% (improvement from 30%)
# - F1 score improvement visible
```

### 6. Full Validation (100 Products)
```bash
# Run with 100 products for more reliable metrics
./adws/adw_e2e_auto_matcher.py --max-products 100 --validation-model haiku

# Evaluate full results
python3 adws/evaluate_e2e_results.py
# Expected target metrics:
# - Recall: 90% (±2%)
# - Precision: 60% (±5%)
# - F1 Score: 72% (±3%)
```

### 7. Regression Testing
```bash
# Ensure no regression in existing features
pytest tests/unit/test_text_normalizer.py -v
# Expected: All existing tests pass

# Test integration with image and attribute matching
./adws/adw_e2e_auto_matcher.py --max-products 20 --use-images --use-attributes
# Expected: Hybrid matching works with ensemble similarity
```

## Notes

### Key Design Decisions

**1. Why Ensemble Approach?**
- Single algorithms have biases: token_sort_ratio favors word reordering, ratio favors exact matches
- Ensemble combines strengths:
  - Cosine (TF-IDF): Handles semantic similarity, rare term importance
  - Jaccard: Handles word reordering, robust to word order changes
  - Sequence: Handles typos, character-level variations, fuzzy boundaries
- Expected to reduce false positives (precision ↑) while maintaining recall

**2. Why These Specific Weights?**
- Cosine (40%): Highest weight, best for semantic similarity
- Jaccard (30%): Medium weight, handles reordering well
- Sequence (30%): Medium weight, catches character-level similarities
- Weights based on empirical testing in similar matching tasks

**3. Why Stricter Auto-Validation?**
- Current precision 30% means 70% false positives
- Most false positives come from:
  - Same brand, different models (e.g., 877 vs 877C)
  - Same product, different sizes (40mm vs 50mm)
  - Different price ranges (likely different specs)
- Stricter rules target these specific error patterns

**4. Integration with Existing Features**
- Image matching (CLIP): Runs after fuzzy matching, unaffected by ensemble
- Attribute matching: Runs after fuzzy matching, unaffected by ensemble
- LLM validation: Runs on filtered candidates, will benefit from better candidates
- Text normalization: Already implemented in text_normalizer.py, just need to integrate

### Performance Considerations

**Execution Time:**
- Ensemble similarity slower than single algorithm (3x more calculations)
- Mitigated by:
  - Only applied to top-N candidates after initial filtering
  - TF-IDF vectorization can be cached
  - Smart image matching already reduces candidate pool
- Expected overhead: +20-30% execution time
- Acceptable trade-off for 2x precision improvement

**Memory Usage:**
- TF-IDF vectorizer stores vocabulary and IDF weights
- Typical memory footprint: 5-10MB for 10,000 products
- Negligible compared to CLIP model (400MB+)

### Fallback Strategy

If ensemble approach doesn't meet targets:
1. **Tune weights:** Adjust cosine/jaccard/sequence weights
2. **Add algorithms:** Consider adding Levenshtein, Jaro-Winkler
3. **Feature engineering:** Extract more structured attributes (voltage, dimensions, material)
4. **Threshold tuning:** Adjust auto-validation thresholds independently
5. **Retailer-specific tuning:** Apply different ensemble weights per retailer

### Success Metrics

**Minimum Acceptable:**
- Recall ≥ 85% (maintain most of current recall)
- Precision ≥ 50% (+20pp improvement)
- F1 Score ≥ 63%

**Target:**
- Recall ≥ 90% (+10pp improvement)
- Precision ≥ 60% (+30pp improvement)
- F1 Score ≥ 72%

**Stretch Goal:**
- Recall ≥ 92%
- Precision ≥ 65%
- F1 Score ≥ 76%

### Dependencies

**Python Packages:**
- `scikit-learn` - For TfidfVectorizer and cosine_similarity
- `difflib` (stdlib) - For SequenceMatcher
- `rapidfuzz` (existing) - Fallback algorithm
- `numpy` (existing) - Array operations

**Existing Modules:**
- `apps/text_normalizer.py` - All normalization functions already implemented
- `apps/matching_config.py` - Configuration management
- `adws/adw_modules/agent.py` - Workflow execution

### References

**Research Documentation:**
- `docs/research/matching_improvement_decision.md` - Original improvement strategy
- `CLAUDE.md` lines 280-315 - Current recall (65%) baseline documented
- `CLAUDE.md` lines 187-192 - Recent research on accuracy improvement

**Related Code:**
- `apps/image_matcher.py` - CLIP-based image similarity (Phase 2 enhancement)
- `apps/attribute_extractor.py` - Structured attribute extraction (Phase 2 enhancement)
- `adws/evaluate_e2e_results.py` - Metrics evaluation script

### Testing Strategy

**Unit Testing:**
- Test each similarity algorithm independently
- Test ensemble combination logic
- Test edge cases (empty, identical, very different)

**Integration Testing:**
- Test with 10 products (fast iteration)
- Verify no crashes, correct metrics format
- Verify ensemble scores in output

**Full Validation:**
- Test with 100 products (statistically significant)
- Compare before/after metrics
- Analyze error patterns

**Regression Testing:**
- Ensure image matching still works
- Ensure attribute matching still works
- Ensure LLM validation still works
- Run existing unit tests
