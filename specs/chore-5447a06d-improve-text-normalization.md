# Chore: Improve Text Normalization for Product Matching

## Metadata
adw_id: `5447a06d`
prompt: `Improve text normalization in apps/text_normalizer.py to fix the following issues: 1) Remove promotional keywords (1แถม1, BUY1GET1, ของแท้, ส่งไว, ฟรี, โปรโมชั่น) from product names before matching, 2) Normalize Thai character variations (ล๊อค→ล็อก, standardize vowel marks and tone marks), 3) Extract and normalize model numbers (handle variations like 877, 877-, 877C-, 877 CP as same model), 4) Better unit normalization (5 กก.→5กก, handle spacing and periods), 5) Add functions: remove_promo_text(), normalize_thai_chars(), extract_model_number(), normalize_units(). Update apps/matching_config.py to use these normalizers in the matching pipeline. Expected impact: improve recall from 80% to 90%+ by fixing text formatting issues that prevent valid matches.`

## Chore Description

Enhance the text normalization module (`apps/text_normalizer.py`) to address systematic formatting issues that prevent valid product matches. The current system has ~80% recall, with major gaps due to:

1. **Promotional text pollution**: Keywords like "1แถม1", "BUY1GET1", "ของแท้" (authentic), "ส่งไว" (fast shipping), "ฟรี" (free), "โปรโมชั่น" (promotion) appear in product names and prevent matching
2. **Thai character variations**: Different Unicode representations (ล๊อค vs ล็อก), inconsistent vowel marks (◌ิ vs ◌ี), tone marks (◌่ vs ◌้)
3. **Model number variations**: Same model written as "877", "877-", "877C-", "877 CP" should match as equivalent
4. **Unit formatting inconsistencies**: "5 กก.", "5กก", "5 kg", "5kg" should all normalize to "5kg"
5. **Missing normalization functions**: Need dedicated functions for promotional text removal, Thai character normalization, model extraction, and enhanced unit normalization

**Current state analysis:**
- `remove_promotional_text()` exists but incomplete (missing: ของแท้, ส่งไว, ฟรี)
- `normalize_units_comprehensive()` exists but doesn't handle spacing/periods uniformly
- No Thai character variation normalization
- No dedicated model number extraction/normalization (only `normalize_model_number()` for formatting)
- Functions exist but may need enhancement based on requirements

**Expected impact:** Improve recall from 80% → 90%+ by reducing false negatives caused by formatting variations.

## Relevant Files

**Core Implementation:**
- `apps/text_normalizer.py` - Main normalization module requiring enhancements
  - Already has: `remove_promotional_text()`, `normalize_units_comprehensive()`, `normalize_model_number()`, `extract_model_number_patterns()`
  - Needs: Enhanced promotional keywords, Thai char normalization, better model extraction, improved unit spacing

**Configuration:**
- `apps/matching_config.py` - Normalization pipeline configuration
  - Lines 49-75: `NORMALIZATION_CONFIG` dict controls normalization features
  - Already integrated with text_normalizer via `use_advanced_normalization` flag
  - May need adjustments to leverage new functions

**Integration Points:**
- `apps/product_matcher.py` - Uses text_normalizer for product name normalization
  - Lines 51, 81, 97, 382: Calls to `normalize_product_name()`
  - Already integrated, no changes needed if we enhance existing functions

**Testing:**
- `tests/unit/test_text_normalizer.py` - Comprehensive unit tests (1007 lines)
  - Already has extensive test coverage for existing functions
  - Needs: New test cases for Thai char variations, enhanced promo removal, model extraction

### New Files
None - all enhancements will be made to existing files.

## Step by Step Tasks

### 1. Enhance Promotional Text Removal
**Goal:** Add missing Thai promotional keywords to catch more promotional patterns

- Add missing keywords to `PROMOTIONAL_KEYWORDS` list (lines 24-55):
  - `ของแท้` (authentic)
  - `ส่งไว` (fast shipping)
  - `ฟรี` (free)
  - `จัดส่งฟรี` (free shipping)
  - `ประกัน` (warranty - promotional context)
  - Additional variations already in list: verify coverage
- Test with examples: "สินค้า ของแท้ รุ่น ABC", "สินค้า ส่งไว ฟรี Model XYZ"
- Ensure `remove_promotional_text()` function (lines 397-420) handles all patterns

### 2. Implement Thai Character Normalization
**Goal:** Standardize Thai character variations (vowel marks, tone marks)

- Add new function `normalize_thai_chars(text: str) -> str` to `text_normalizer.py`
- Create mapping dictionary for common variations:
  - Tone mark variations: ◌่ (mai ek), ◌้ (mai tho), ◌๊ (mai tri), ◌๋ (mai chattawa)
  - Vowel mark variations: ◌ิ, ◌ี, ◌ึ, ◌ื, ◌ุ, ◌ู
  - Character clusters: ล๊อค → ล็อก (standardize to common form)
- Use Unicode normalization (NFC/NFD) as foundation
- Handle combining characters and canonical equivalents
- Implementation approach:
  ```python
  import unicodedata
  def normalize_thai_chars(text: str) -> str:
      if not text:
          return text
      # Apply Unicode NFC normalization
      normalized = unicodedata.normalize('NFC', text)
      # Apply custom Thai character mappings
      # Return standardized form
  ```
- Add Thai char normalization to `normalize_product_name()` pipeline (line 680-729)

### 3. Enhance Model Number Extraction and Normalization
**Goal:** Improve model number extraction to handle suffixes, prefixes, variations

- Enhance existing `extract_model_number_patterns()` function (lines 761-800):
  - Handle model suffixes: "877-", "877C-", "877 CP" → all extract as "877"
  - Add pattern for alphanumeric with optional suffixes: `\d{2,4}[A-Z]?-?`
  - Normalize extracted models: remove trailing dashes, standardize spacing
- Create new function `extract_model_number(text: str) -> Optional[str]` that:
  - Returns single "best" model number (most specific/longest match)
  - Prioritizes models with Thai markers (รุ่น, โมเดล)
  - Falls back to standalone alphanumeric patterns
- Update `normalize_model_number()` (lines 492-523) to handle:
  - Trailing dashes: "877-" → "877"
  - Suffix letters: "877C" → "877C" (keep), "877 C" → "877C"
- Ensure consistency between extraction and normalization functions

### 4. Improve Unit Normalization Spacing and Periods
**Goal:** Uniformly handle spacing and periods in unit normalization

- Enhance `normalize_units_comprehensive()` function (lines 423-489):
  - Handle period variations: "กก." vs "กก" → both to "kg"
  - Normalize spacing: "5 กก." vs "5กก" → both to "5kg" (no space)
  - Current function already has comprehensive patterns, focus on consistency
- Update unit patterns in `UNIT_NORMALIZATIONS` dict (lines 86-270):
  - Ensure all patterns handle optional periods: `กก\.?` (already present)
  - Verify spacing normalization in post-processing (lines 464-473)
- Add post-processing step to remove spaces between numbers and units:
  - "40 mm" → "40mm" (consistent format)
  - Preserve spaces in dimension separators: "40mm x 50cm" (already handled)
- Test edge cases: "5 กก.", "5 กก", "5กก.", "5กก" → all to "5kg"

### 5. Create Convenience Function Aliases
**Goal:** Provide clean API matching requirements (remove_promo_text, extract_model_number, normalize_units)

- Add function alias `remove_promo_text = remove_promotional_text` for convenience
- Add function alias `normalize_units = normalize_units_comprehensive` for convenience
- Implement new `extract_model_number(text: str) -> Optional[str]` (see task 3)
- Export all functions in module docstring and `__all__` if present
- Update function documentation to cross-reference aliases

### 6. Update Matching Configuration Integration
**Goal:** Ensure matching_config.py correctly leverages enhanced normalization

- Review `NORMALIZATION_CONFIG` in `apps/matching_config.py` (lines 49-75):
  - Verify `use_advanced_normalization: True` enables new features
  - Check `normalization_mode: 'fuzzy'` uses aggressive normalization
  - Confirm `remove_promotional_text: True` flag exists
- Add new config flags if needed:
  - `normalize_thai_chars: True` (new feature toggle)
  - `extract_model_separately: True` (for model extraction)
- No changes needed to `product_matcher.py` - already uses `normalize_product_name()`
- Update config documentation to mention new normalization capabilities

### 7. Add Comprehensive Test Cases
**Goal:** Validate all enhancements with test coverage

- Add tests to `tests/unit/test_text_normalizer.py`:
  - **Enhanced promotional removal** (class `TestEnhancedPromotionalText`):
    - Test "ของแท้", "ส่งไว", "ฟรี", "จัดส่งฟรี"
    - Test combined patterns: "สินค้า ของแท้ ส่งไว ฟรี"
  - **Thai character normalization** (class `TestThaiCharNormalization`):
    - Test tone mark variations: "ล๊อค" → "ล็อก"
    - Test vowel mark variations
    - Test Unicode NFC/NFD equivalents
  - **Enhanced model extraction** (class `TestEnhancedModelExtraction`):
    - Test "877", "877-", "877C-", "877 CP" → all extract consistently
    - Test model number variations with suffixes
  - **Unit spacing normalization** (class `TestUnitSpacingNormalization`):
    - Test "5 กก.", "5กก", "5 kg", "5kg" → all to "5kg"
    - Test dimension separators preserved: "40mm x 50cm"
- Run tests: `pytest tests/unit/test_text_normalizer.py -v`
- Ensure all existing tests still pass (regression check)

### 8. Validate End-to-End Impact
**Goal:** Verify improvements achieve 80% → 90%+ recall target

- Run matching with enhanced normalization on test dataset
- Commands:
  ```bash
  # Test with ground truth validation
  python3 apps/product_matcher.py --verbose --max-products 100

  # Or use E2E matcher if available
  ./adws/adw_e2e_auto_matcher.py --max-products 100
  ```
- Compare recall metrics before/after changes
- Analyze false negatives to identify remaining gaps
- Document improvements in test results
- Expected results:
  - Recall: 80% → 90%+
  - False negatives reduced by ~50% (formatting-related misses)
  - No significant impact on precision (promotional text removal is conservative)

## Validation Commands

Execute these commands to validate the chore is complete:

1. **Python syntax validation:**
   ```bash
   python3 -m py_compile apps/text_normalizer.py
   python3 -m py_compile apps/matching_config.py
   ```

2. **Run unit tests:**
   ```bash
   # Run all text normalizer tests
   pytest tests/unit/test_text_normalizer.py -v

   # Run with coverage
   pytest tests/unit/test_text_normalizer.py --cov=apps.text_normalizer --cov-report=term
   ```

3. **Test specific new features:**
   ```bash
   # Test enhanced promotional removal
   python3 -c "from apps.text_normalizer import remove_promotional_text; print(remove_promotional_text('สินค้า ของแท้ ส่งไว ฟรี รุ่น ABC'))"

   # Test Thai char normalization (after implementation)
   python3 -c "from apps.text_normalizer import normalize_thai_chars; print(normalize_thai_chars('ล๊อค'))"

   # Test unit spacing
   python3 -c "from apps.text_normalizer import normalize_units_comprehensive; print(normalize_units_comprehensive('5 กก.'))"

   # Test model extraction
   python3 -c "from apps.text_normalizer import extract_model_number; print(extract_model_number('ISON 877 CP 40MM'))"
   ```

4. **Integration test with product matcher:**
   ```bash
   # Run small-scale matching test
   python3 apps/product_matcher.py --max-products 50 --verbose
   ```

5. **Validate configuration:**
   ```bash
   # Verify matching_config.py is valid Python
   python3 apps/matching_config.py
   ```

6. **Check for regressions:**
   ```bash
   # Run full test suite
   pytest tests/ -v -k "not slow"
   ```

## Notes

### Implementation Strategy

1. **Incremental enhancement**: Most functionality already exists, focus on enhancement not rewrite
2. **Backward compatibility**: Maintain existing function signatures and behavior
3. **Testing first**: Add test cases before implementation to validate requirements

### Key Design Decisions

- **Thai char normalization**: Use Unicode NFC as foundation + custom mappings for Thai-specific issues
- **Model extraction**: Prioritize specificity (longer matches) over generic patterns
- **Unit spacing**: Standardize to no-space format (40mm not 40 mm) for consistency
- **Promotional keywords**: Conservative removal to avoid false positives (only clear promotional terms)

### Performance Considerations

- Thai char normalization adds Unicode operations (minimal overhead <1ms per product)
- Model extraction uses regex (already optimized in existing code)
- Unit normalization already well-optimized (compiled regex patterns)
- Expected total overhead: <5ms per product (acceptable for 10K+ products)

### Edge Cases to Handle

1. **Ambiguous characters**: Some Thai characters have multiple valid forms (choose most common)
2. **Model numbers as dimensions**: "877" could be model or size - use context (รุ่น marker)
3. **Unit abbreviations**: Single letters (M, L, W) need word boundary checks
4. **Mixed promotional text**: "สินค้า (1แถม1) ของแท้" - remove both patterns

### Success Criteria

- All unit tests pass (100% existing tests + new tests)
- Recall improvement: 80% → 90%+ on test dataset
- No precision degradation (false positives remain <5%)
- Code is well-documented with examples
- Configuration changes are backward compatible
