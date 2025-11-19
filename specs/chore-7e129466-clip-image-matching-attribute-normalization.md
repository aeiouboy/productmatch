# Chore: Integrate CLIP-based Image Matching and Advanced Attribute Normalization

## Metadata
adw_id: `7e129466`
prompt: `Integrate CLIP-based image matching and advanced attribute normalization into the E2E product matching workflow (adw_e2e_auto_matcher.py and adw_e2e_auto_improver.py) to break through the current 65-70% recall ceiling and achieve 90%+ recall.`

## Chore Description
This chore integrates two major enhancements into the E2E product matching workflow to improve recall from 65% to 90%+:

1. **CLIP-Based Image Matching**: Leverage existing CLIP infrastructure (`apps/image_matcher.py`) to add visual similarity comparison. Combine text similarity (60%) + attribute matching (20%) + image similarity (20%) for final scores.

2. **Advanced Attribute Normalization**: Implement structured attribute extraction and normalization for product specifications (color, size, dimensions, voltage, material, capacity, model number). Handle unit conversions and synonyms to improve matching accuracy.

The system already has CLIP infrastructure in place (`apps/image_matcher.py`, `apps/image_cache.py`, `apps/image_utils.py`) and all 11,007 products have image URLs available. This chore focuses on integrating these capabilities into the E2E matcher workflow.

## Relevant Files

### Existing Files to Modify

- **`adws/adw_e2e_auto_matcher.py`** (1201 lines)
  - Main E2E matching workflow script
  - Add `_calculate_image_similarity()` function
  - Add `_extract_product_attributes()` function
  - Modify `_calculate_similarity()` to use new scoring: text (60%) + attributes (20%) + images (20%)
  - Add image/attribute configuration parameters to CLI
  - Integrate with existing fuzzy matching and LLM validation phases

- **`adws/adw_e2e_auto_improver.py`** (498 lines)
  - Self-improving loop that tunes parameters
  - Extend `MatchingParameters` class with `use_images`, `use_attributes`, `image_weight`, `attribute_weights`
  - Add parameter tuning logic for image and attribute weights
  - Add benchmark mode to measure impact with/without new features

- **`apps/matching_config.py`** (569 lines)
  - Configuration module for matching weights and thresholds
  - Add attribute extraction patterns and synonym mappings
  - Add attribute weight configuration per product category
  - Define unit conversion rules

### Existing Infrastructure (No Changes Required)

- **`apps/image_matcher.py`** (200+ lines)
  - CLIP-based image embedding extraction with caching
  - Already handles batch processing, rate limiting, retry logic
  - Ready to use via `CLIPImageMatcher` class

- **`apps/image_cache.py`**
  - Embedding cache with TTL support
  - Already integrated with `image_matcher.py`

- **`apps/image_utils.py`**
  - Image fetching with anti-bot protection
  - Already handles 403 errors, rate limiting, exponential backoff

### New Files

#### `apps/attribute_extractor.py`
- Structured attribute extraction from product names/descriptions
- Unit normalization functions
- Synonym mapping dictionaries
- Attribute-level similarity calculation

## Step by Step Tasks

### 1. Create Attribute Extraction Module
- Create `apps/attribute_extractor.py` with core functions:
  - `extract_attributes(product: Dict) -> Dict`: Extract color, size, dimensions, voltage, material, capacity, model
  - `normalize_units(value: str, unit: str) -> Tuple[float, str]`: Convert inches→cm, pounds→kg, liters→ml, เมตร→m
  - `normalize_synonyms(value: str, attribute_type: str) -> str`: Handle 'crimson'→'red', 'SS'→'stainless steel'
  - `calculate_attribute_similarity(attrs1: Dict, attrs2: Dict, category: str) -> Dict`: Per-attribute similarity with category-specific weights
- Add unit conversion rules (Thai and English units)
- Add synonym dictionaries for common materials, colors
- Add category-specific attribute importance weights (e.g., voltage critical for electronics, dimensions for construction)

### 2. Extend Matching Configuration
- Add to `apps/matching_config.py`:
  - `ATTRIBUTE_EXTRACTION_PATTERNS`: Regex patterns for extracting structured attributes
  - `UNIT_CONVERSIONS`: Mapping of unit equivalents
  - `ATTRIBUTE_SYNONYMS`: Dictionaries for color, material, size synonyms
  - `CATEGORY_ATTRIBUTE_WEIGHTS`: Per-category importance weights (e.g., electronics: voltage=0.4, dimensions=0.3)
  - `ATTRIBUTE_MATCHING_CONFIG`: Configuration for attribute-level matching thresholds

### 3. Add Image Similarity to E2E Matcher
- Modify `adws/adw_e2e_auto_matcher.py`:
  - Import `CLIPImageMatcher` from `apps.image_matcher`
  - Add CLI options: `--use-images/--no-images`, `--image-weight` (default 0.2)
  - Add global `CLIPImageMatcher` instance initialization in `main()` (lazy load)
  - Create `_calculate_image_similarity(product1: Dict, product2: Dict, clip_matcher: CLIPImageMatcher) -> float`:
    - Extract primary image URLs using `image_matcher.get_primary_image_url()`
    - Return 0.0 if either product has no images (graceful degradation)
    - Use `clip_matcher.compute_similarity(url1, url2, use_cache=True)` to get score
    - Handle exceptions and return 0.0 on failure
    - Cache embeddings automatically via `CLIPImageMatcher`
  - Add image similarity caching to checkpoint system

### 4. Add Attribute Matching to E2E Matcher
- Continue modifying `adws/adw_e2e_auto_matcher.py`:
  - Import `extract_attributes`, `calculate_attribute_similarity` from `apps.attribute_extractor`
  - Add CLI options: `--use-attributes/--no-attributes`, `--attribute-weight` (default 0.2)
  - Create `_calculate_attribute_similarity(product1: Dict, product2: Dict, category_hint: str = None) -> Tuple[float, Dict]`:
    - Extract attributes from both products using `extract_attributes()`
    - Calculate per-attribute similarity scores
    - Apply category-specific weights if category available
    - Return overall score (0-100) and detailed breakdown dict
  - Add attribute extraction to fuzzy matching results for debugging

### 5. Integrate Hybrid Scoring in _calculate_similarity()
- Modify `_calculate_similarity()` function in `adws/adw_e2e_auto_matcher.py`:
  - Add optional parameters: `clip_matcher=None`, `use_images=False`, `image_weight=0.2`, `use_attributes=False`, `attribute_weight=0.2`
  - Keep existing fuzzy text score calculation (lines 162-228)
  - Calculate attribute score if `use_attributes=True`: `attr_score, attr_details = _calculate_attribute_similarity(prod1, prod2)`
  - Calculate image score if `use_images=True` and both products have images: `img_score = _calculate_image_similarity(prod1, prod2, clip_matcher)`
  - Implement hybrid scoring based on available signals:
    ```python
    # If both images and attributes available
    if use_images and use_attributes and img_score > 0:
        text_weight = 1.0 - image_weight - attribute_weight  # e.g., 0.6
        final_score = (text_score * text_weight +
                      attr_score * attribute_weight +
                      img_score * image_weight)
    # If only attributes available
    elif use_attributes:
        text_weight = 1.0 - attribute_weight  # e.g., 0.8
        final_score = (text_score * text_weight + attr_score * attribute_weight)
    # If only images available
    elif use_images and img_score > 0:
        text_weight = 1.0 - image_weight  # e.g., 0.8
        final_score = (text_score * text_weight + img_score * image_weight)
    # Text-only fallback
    else:
        final_score = text_score
    ```
  - Return `min(final_score, 100.0)` to cap at 100%
  - Add detailed scoring breakdown to candidate dict for debugging

### 6. Update Fuzzy Matching to Use Hybrid Scoring
- Modify `_find_fuzzy_matches()` in `adws/adw_e2e_auto_matcher.py`:
  - Add parameters: `clip_matcher=None`, `use_images=False`, `image_weight=0.2`, `use_attributes=False`, `attribute_weight=0.2`
  - Pass new parameters to `_calculate_similarity()` calls
  - Add image and attribute scores to candidate metadata
  - Update candidate dict to include: `image_similarity`, `attribute_similarity`, `attribute_details`
  - Ensure backward compatibility when features are disabled

### 7. Add Optimization Mode for Uncertain Matches
- Modify `_find_fuzzy_matches()` in `adws/adw_e2e_auto_matcher.py`:
  - Add logic to only use image matching for uncertain matches (similarity 20-80%):
    ```python
    # First pass: Text + attributes only
    text_attr_score = _calculate_similarity(prod1, prod2, use_attributes=True, use_images=False)

    # Second pass: Add images only if uncertain
    if 20 <= text_attr_score <= 80 and use_images:
        final_score = _calculate_similarity(prod1, prod2, use_attributes=True,
                                           use_images=True, clip_matcher=clip_matcher)
    else:
        final_score = text_attr_score
    ```
  - This optimization reduces image processing overhead for obvious matches/non-matches
  - Add CLI flag `--smart-image-matching` to enable this optimization

### 8. Extend Parameter Evolution in Auto-Improver
- Modify `MatchingParameters` class in `adws/adw_e2e_auto_improver.py`:
  - Add fields:
    ```python
    self.use_images = True
    self.use_attributes = True
    self.image_weight = 0.2
    self.attribute_weight = 0.2
    self.text_weight = 0.6  # 1.0 - image_weight - attribute_weight
    ```
  - Update `to_dict()` to include new parameters
  - Update `adjust_for_low_recall()` to decrease image/attribute weights if needed
  - Update `adjust_for_low_precision()` to increase image/attribute weights for stricter matching
  - Add `fine_tune_weights()` logic:
    ```python
    if error_analysis.get("visual_mismatches", 0) > threshold:
        # Increase image weight
        self.image_weight = min(0.4, self.image_weight + 0.05)
        # Rebalance text/attribute weights
        self.text_weight = 1.0 - self.image_weight - self.attribute_weight
    ```

### 9. Add Benchmark Mode
- Add to `adws/adw_e2e_auto_improver.py`:
  - Create `run_benchmark(params: MatchingParameters, max_products: int) -> Dict`:
    - Run matcher 4 times in parallel:
      1. Text-only baseline (no images, no attributes)
      2. Text + attributes
      3. Text + images
      4. Text + attributes + images (full hybrid)
    - Compare recall, precision, F1-score across all 4 configurations
    - Return detailed comparison report with improvement percentages
  - Add CLI option `--benchmark` to trigger benchmark mode
  - Save benchmark results to `apps/output/.benchmark_results.json`
  - Display comparison table showing which features contribute most to recall improvement

### 10. Add CLI Parameters and Integration
- Update `main()` in `adws/adw_e2e_auto_matcher.py`:
  - Add Click options for all new parameters
  - Initialize `CLIPImageMatcher` only if `use_images=True` (lazy loading)
  - Pass `clip_matcher`, `use_images`, `image_weight`, `use_attributes`, `attribute_weight` through to all matching functions
  - Update progress console output to show which features are enabled
  - Add statistics on image/attribute usage to final summary
  - Update checkpoint to save image/attribute configuration

### 11. Update Auto-Improver Integration
- Modify `run_e2e_matcher()` in `adws/adw_e2e_auto_improver.py`:
  - Pass image/attribute parameters from `MatchingParameters` to matcher command:
    ```python
    if params.use_images:
        cmd.extend(["--use-images", "--image-weight", str(params.image_weight)])
    if params.use_attributes:
        cmd.extend(["--use-attributes", "--attribute-weight", str(params.attribute_weight)])
    ```
  - Parse image/attribute statistics from matcher output
  - Update error analysis to categorize failures by signal type (text, image, attribute)

### 12. Add Comprehensive Testing and Validation
- Test attribute extraction:
  - `python3 -m pytest apps/test_attribute_extractor.py -v`
  - Verify unit conversions, synonym mappings, Thai language support
- Test image similarity with sample products:
  - `python3 apps/attribute_extractor.py --test` (standalone test mode)
- Run E2E matcher with new features on small dataset:
  - `./adws/adw_e2e_auto_matcher.py --max-products 50 --use-images --use-attributes --verbose`
- Run benchmark mode:
  - `./adws/adw_e2e_auto_improver.py --benchmark --max-products 100`
  - Verify recall improvement: baseline (65%) → hybrid (85%+)
- Run full self-improvement loop:
  - `./adws/adw_e2e_auto_improver.py --target-recall 90 --max-products 500 --max-iterations 5`
  - Verify automatic weight tuning achieves 90%+ recall

### 13. Update Documentation
- Update `adws/adw_e2e_auto_matcher.py` docstring with new features and examples
- Update `adws/adw_e2e_auto_improver.py` docstring with benchmark mode
- Add docstring to `apps/attribute_extractor.py` explaining attribute types and usage
- Update `CLAUDE.md` with new CLI options and usage examples
- Document expected performance improvements and configuration recommendations

## Validation Commands
Execute these commands to validate the chore is complete:

```bash
# 1. Validate Python syntax
python3 -m py_compile adws/adw_e2e_auto_matcher.py
python3 -m py_compile adws/adw_e2e_auto_improver.py
python3 -m py_compile apps/attribute_extractor.py

# 2. Test attribute extraction module
python3 apps/attribute_extractor.py --test

# 3. Run E2E matcher with new features (small dataset)
./adws/adw_e2e_auto_matcher.py --max-products 50 --use-images --use-attributes --verbose

# 4. Run benchmark mode to measure impact
./adws/adw_e2e_auto_improver.py --benchmark --max-products 100 --quick-mode

# 5. Verify image matching works
python3 -c "
from apps.image_matcher import CLIPImageMatcher
matcher = CLIPImageMatcher()
print('✓ CLIP matcher initialized')
"

# 6. Run self-improvement loop (if previous tests pass)
./adws/adw_e2e_auto_improver.py --target-recall 85 --max-products 200 --max-iterations 3

# 7. Verify final recall improvement
python3 adws/evaluate_e2e_results.py
# Expected: Recall >= 85%, F1-score >= 75%
```

## Notes

### Dependencies Already Satisfied
- CLIP model: `transformers>=4.35.0`, `torch>=2.1.0` already in `requirements.txt`
- Image processing: `pillow>=10.0.0` already installed
- Infrastructure: `apps/image_matcher.py`, `apps/image_cache.py`, `apps/image_utils.py` already implemented

### Performance Considerations
- **Image embeddings are cached**: First run will be slower (download + process), subsequent runs are fast
- **Smart image matching optimization**: Only process images for uncertain matches (20-80% similarity) to reduce overhead
- **Batch processing**: CLIP matcher already supports batch extraction for efficiency
- **Rate limiting**: Anti-bot protection already configured in `matching_config.py`

### Expected Improvements
Based on research findings (`docs/research/image_matching_research.md`):
- **Text-only baseline**: 65% recall
- **Text + attributes**: 75-80% recall (+10-15pp)
- **Text + images**: 80-85% recall (+15-20pp)
- **Text + attributes + images**: 90%+ recall (+25pp)

### Fallback Behavior
- **No images available**: Gracefully falls back to text + attributes (no errors)
- **Image fetch fails**: Individual failures don't break workflow, continues with available data
- **CLIP model not available**: CLI validation prevents execution, clear error message
- **Attributes extraction fails**: Returns empty dict, falls back to text + images

### Configuration Recommendations
- **Development/Testing**: `--use-attributes --no-images` (faster, no network calls)
- **Production**: `--use-images --use-attributes --smart-image-matching` (optimal accuracy + speed)
- **Debugging low recall**: `--use-attributes --use-images --image-weight 0.3` (increase visual weight)
- **Debugging low precision**: `--use-attributes --use-images --fuzzy-threshold 35` (increase threshold)
