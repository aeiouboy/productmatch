# Chore: Fix Image Matcher and Attribute Extractor Import Errors

## Metadata
adw_id: `04e1d7d7`
prompt: `Fix the import errors in the image_matcher.py and attribute_extractor.py modules so that CLIP-based image matching and attribute normalization work properly in the E2E matcher.`

## Chore Description
The E2E auto matcher workflow (`adw_e2e_auto_matcher.py`) attempts to import `image_matcher` and `attribute_extractor` modules to enable hybrid matching (text + attributes + images), but these imports fail, causing the system to fall back to text-only matching (65% recall) instead of achieving the target hybrid recall (85-90%).

**Root Cause Analysis:**
1. `image_matcher.py` imports `torch`, `transformers`, and other dependencies at module level
2. These dependencies are NOT installed in the main Python environment
3. They ARE listed in the uv script dependencies for the E2E matcher
4. When the E2E matcher tries to import the modules, Python's import system fails before uv can install dependencies
5. The try/except block sets `IMAGE_MATCHING_AVAILABLE = False`, disabling hybrid matching

**Solution:**
Move the heavy imports (torch, transformers, PIL) inside the class methods and use lazy loading. This allows the modules to be imported successfully, and the heavy dependencies are only loaded when actually needed (inside the uv script context where they're available).

## Relevant Files

**Files to Fix:**
- `apps/image_matcher.py` - Move torch/transformers imports to lazy load inside methods (line 8-10)
- `adws/adw_e2e_auto_matcher.py` - Verify imports work and IMAGE_MATCHING_AVAILABLE becomes True (line 90-97)

**Support Files (Already Working):**
- `apps/image_cache.py` - Embedding cache implementation (✓ working)
- `apps/image_utils.py` - Image fetching utilities (✓ working)
- `apps/matching_config.py` - Contains get_image_config() function at line 464 (✓ working)
- `apps/attribute_extractor.py` - Attribute extraction (✓ working, no heavy imports)

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Fix image_matcher.py Import Structure
- Move `import torch`, `from transformers import CLIPModel, CLIPProcessor` from module level (lines 8-10) to inside `__init__` method (line 27)
- Add module-level comment explaining lazy loading strategy
- Keep lightweight imports (logging, typing, numpy) at module level
- Import support modules (`image_cache`, `image_utils`, `matching_config`) at module level since they're lightweight
- Add try/except inside `__init__` to gracefully handle missing dependencies with clear error message
- Test that module can be imported without torch/transformers installed: `python3 -c "import sys; sys.path.insert(0, 'apps'); from image_matcher import CLIPImageMatcher"`

### 2. Verify attribute_extractor.py Works
- Run test import: `python3 -c "import sys; sys.path.insert(0, 'apps'); from attribute_extractor import extract_attributes; print('✓ Success')"`
- Confirm it imports successfully (it should - no heavy dependencies)
- If any issues, fix them using same lazy loading pattern

### 3. Add Availability Check Method
- Add `@staticmethod is_available()` method to CLIPImageMatcher class that checks if torch and transformers can be imported
- This allows the E2E matcher to check availability without instantiating the class
- Return True if dependencies exist, False otherwise with logged reason
- Update E2E matcher (adws/adw_e2e_auto_matcher.py line 90-97) to use this check if needed

### 4. Test Module Imports in E2E Matcher Context
- Run import test: `python3 -c "import sys; sys.path.insert(0, 'apps'); from image_matcher import CLIPImageMatcher; print('✓ Module imported')"`
- Should succeed (module imports) even without torch installed
- Verify IMAGE_MATCHING_AVAILABLE flag behavior in the E2E script
- Confirm lazy loading allows the import to succeed while deferring torch/transformers to runtime

### 5. Test Full Integration with Dry Run
- Run: `uv run adws/adw_e2e_auto_matcher.py --max-products 5 --dry-run`
- Verify IMAGE_MATCHING_AVAILABLE is True in configuration output
- Verify ATTRIBUTE_MATCHING_AVAILABLE is True in configuration output
- Confirm no import errors occur
- Verify "Hybrid Matching Enabled" appears in configuration output

### 6. Test With Actual Matching
- Run: `uv run adws/adw_e2e_auto_matcher.py --max-products 10 --use-images --use-attributes`
- Verify CLIP matcher initializes successfully with torch/transformers now available
- Verify image embeddings are extracted from product images
- Verify attribute similarity is calculated correctly
- Confirm hybrid scoring is active (text 60% + attributes 20% + images 20%)
- Check output for improved match accuracy vs text-only baseline
- Verify cache is being used (check apps/.cache/image_embeddings/ directory)

## Validation Commands
Execute these commands to validate the chore is complete:

```bash
# 1. Test module imports without dependencies (should succeed with lazy loading)
python3 -c "import sys; sys.path.insert(0, 'apps'); from image_matcher import CLIPImageMatcher; print('✓ Module imports successfully')"

# 2. Test attribute extractor imports (should succeed)
python3 -c "import sys; sys.path.insert(0, 'apps'); from attribute_extractor import extract_attributes; print('✓ Attribute extractor imports successfully')"

# 3. Test availability check (should work without errors)
python3 -c "import sys; sys.path.insert(0, 'apps'); from image_matcher import CLIPImageMatcher; print(f'Dependencies available: {CLIPImageMatcher.is_available()}')"

# 4. Test dry run shows hybrid matching available
uv run adws/adw_e2e_auto_matcher.py --max-products 5 --dry-run | grep -A 10 "Configuration"

# 5. Test actual hybrid matching with small dataset
uv run adws/adw_e2e_auto_matcher.py --max-products 10 --use-images --use-attributes --verbose

# 6. Verify no import errors in logs
! grep -i "modulenotfounderror\|importerror.*image_matcher\|importerror.*attribute" apps/output/e2e_results/*.json 2>/dev/null || echo "No error logs found (expected if first run)"

# 7. Check cache directory was created
ls -la apps/.cache/image_embeddings/ 2>/dev/null || echo "Cache directory will be created on first run"

# 8. Verify both flags are True in E2E matcher
python3 -c "import sys; sys.path.insert(0, 'adws'); sys.path.insert(0, 'apps'); exec(open('adws/adw_e2e_auto_matcher.py').read().split('if __name__')[0]); print(f'IMAGE_MATCHING_AVAILABLE={IMAGE_MATCHING_AVAILABLE}'); print(f'ATTRIBUTE_MATCHING_AVAILABLE={ATTRIBUTE_MATCHING_AVAILABLE}')"
```

## Notes

**Key Insight:** The uv script dependencies are only available when running through `uv run`, not when importing from regular Python. The solution is lazy loading - defer heavy imports until runtime when dependencies are guaranteed to be available.

**Expected Behavior After Fix:**
- Module imports succeed in both regular Python and uv contexts
- IMAGE_MATCHING_AVAILABLE = True when importing in E2E matcher
- CLIP matcher initialization only happens when actually needed
- Clear error messages if dependencies are missing at runtime
- Hybrid matching achieves 85-90% recall (target) vs 65% text-only baseline

**Performance Impact:**
- Minimal - lazy loading adds <1ms overhead
- Benefits: Allows hybrid matching (85-90% recall vs 65% text-only)
- Cost reduction: Image matching is free (self-hosted CLIP vs paid LLM)
- Speed: CLIP inference is 100-200ms per image on CPU, faster on GPU

**Alternative Considered (Rejected):**
- Installing torch/transformers globally → Too heavy (~2GB), not needed for all use cases
- Separate module with conditional imports → More complex, harder to maintain
- Remove image matching → Defeats the purpose of improving recall to 90% target
- Mock the imports → Would break at runtime when actually trying to use CLIP

**Technical Details:**
- Lazy loading pattern: Move imports inside methods where they're used
- Availability check: Try importing in static method, catch ImportError
- Graceful degradation: Fall back to text-only if dependencies unavailable
- Clear error messages: Log why features are disabled for debugging
