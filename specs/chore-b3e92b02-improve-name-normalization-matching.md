# Chore: Improve Product Matching Accuracy to 90%+ Recall via Enhanced Name Normalization

## Metadata
adw_id: `b3e92b02`
prompt: `Improve product matching accuracy to achieve 90%+ recall by implementing comprehensive name normalization, promotional text removal, and enhanced fuzzy matching logic. The system currently achieves 60-75% recall but misses matches due to: 1) Promotional text like '1แถม1', 'BUY1GET1', 'โปรโมชั่น' in product names, 2) Different text formatting between retailers (คล้องคอสั้น vs no description), 3) Unit variations (มม. vs mm vs นิ้ว vs inch), 4) Model number formatting (877 CP 40MM vs 877 (CP) 40mm), 5) Color/finish variations in names (สีโครม vs สีสเตนเลส). Implement pre-processing normalization functions that: strip promotional keywords, normalize Thai/English units, extract core product attributes (brand + model + key specs), standardize spacing and punctuation, remove color/finish descriptors when they're not critical. Also improve fuzzy matching by: implementing token-based matching to handle word reordering, adding model number extraction and exact matching, implementing size/dimension aware matching (40mm should strongly match 40 มม.), brand name normalization (NIPPON PAINT = NIPPON). The solution should be added to the existing matching pipeline without breaking current functionality. Test with the known false negative case: Thai Watsadu 'กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม.' should match HomePro 'กุญแจลูกปืน ISON 877 (CP) 40 มม. สีโครม' (product key c8be805c5d73).`

## Chore Description

Improve product matching recall from current 60-75% to 90%+ by implementing comprehensive text normalization and enhanced fuzzy matching logic. The system currently misses many valid matches due to:

1. **Promotional Text Noise**: Product names contain promotional keywords like "1แถม1", "BUY1GET1", "โปรโมชั่น", "ซื้อ 1 แถม 1" that prevent matches
2. **Formatting Inconsistencies**: Different retailers use different formatting (parentheses, dashes, spacing) for the same model numbers
3. **Unit Representation Variance**: Same units written differently (มม. vs mm vs มิลลิเมตร)
4. **Descriptive Text Variations**: Optional descriptive text (คล้องคอสั้น vs none) causes mismatches
5. **Color/Finish Variations**: Non-critical color differences (สีโครม vs สีสเตนเลส) reduce scores

The solution will create a new normalization module that pre-processes product names before fuzzy matching, extracting core identifying attributes (brand, model, dimensions) while removing noise. This will be integrated into the existing `product_matcher.py` pipeline without breaking current functionality.

**Target**: Achieve 90%+ recall on test case: Thai Watsadu `กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม.` should match HomePro `กุญแจลูกปืน ISON 877 (CP) 40 มม. สีโครม` (product key c8be805c5d73).

## Relevant Files

### Existing Files to Modify

- **`apps/product_matcher.py`** - Main matching engine
  - Currently has basic `normalize_text()` at line 346-406
  - Needs integration with new advanced normalization functions
  - `calculate_match_score()` at line 519-643 needs enhanced logic
  - `fuzzy_match()` at line 480-517 needs token-based matching

- **`apps/matching_config.py`** - Configuration and weights
  - Contains unit normalization patterns at lines 369-397 (basic Thai units)
  - Needs promotional keyword list configuration
  - Needs enhanced normalization settings
  - Already has retailer-specific config (lines 168-249) which we can leverage

- **`apps/attribute_extractor.py`** - Attribute extraction (existing, can reuse)
  - Has comprehensive unit conversion logic (lines 26-55)
  - Has model number extraction patterns (lines 164-167)
  - Has dimension extraction (lines 156-158)
  - Can be leveraged for extracting core attributes

### New Files to Create

- **`apps/text_normalizer.py`** - Advanced text normalization module
  - Promotional keyword removal
  - Enhanced unit normalization (building on attribute_extractor patterns)
  - Model number extraction and standardization
  - Core attribute extraction (brand + model + specs)
  - Color/finish descriptor removal
  - Standardize spacing, punctuation, parentheses

- **`tests/unit/test_text_normalizer.py`** - Unit tests for normalizer
  - Test promotional text removal
  - Test unit normalization
  - Test model number standardization
  - Test the specific false negative case
  - Test edge cases (empty strings, None, special characters)

## Step by Step Tasks

### 1. Create Text Normalization Module

- Create `apps/text_normalizer.py` with the following functions:
  - `remove_promotional_text(text: str) -> str` - Strip promotional keywords (1แถม1, BUY1GET1, โปรโมชั่น, ซื้อ X แถม X, etc.)
  - `normalize_units_comprehensive(text: str) -> str` - Normalize Thai/English units (มม → mm, นิ้ว → inch, เมตร → m, มิลลิเมตร → mm)
  - `extract_brand_model_specs(text: str) -> dict` - Extract core attributes (brand, model, dimensions, material)
  - `normalize_model_number(text: str) -> str` - Standardize model formatting (remove parentheses, normalize spacing, uppercase)
  - `remove_color_descriptors(text: str, keep_critical: bool = True) -> str` - Remove non-critical color/finish terms
  - `standardize_formatting(text: str) -> str` - Normalize whitespace, punctuation, parentheses
  - `normalize_product_name(text: str, mode: str = 'fuzzy') -> str` - Master function that applies all normalizations
- Add comprehensive Thai promotional keyword list
- Add color/finish keyword mappings (critical vs non-critical)
- Leverage `UNIT_CONVERSIONS` from `attribute_extractor.py` for unit normalization
- Leverage `ATTRIBUTE_PATTERNS` from `attribute_extractor.py` for extraction

### 2. Integrate Normalization into Matching Pipeline

- Modify `apps/product_matcher.py`:
  - Import new normalization functions from `text_normalizer`
  - Update `normalize_text()` method (line 346) to optionally use advanced normalization
  - Add new method `normalize_product_name_advanced(text: str) -> str` that calls `text_normalizer.normalize_product_name()`
  - Modify `fuzzy_match()` method (line 480) to use advanced normalization for name fields
  - Add new method `extract_and_match_model_numbers()` for exact model matching
- Modify `MinimalMatcher` class in worker function (line 75) to include advanced normalization
- Ensure backward compatibility: add config flag `USE_ADVANCED_NORMALIZATION` to enable/disable

### 3. Enhance Fuzzy Matching Logic

- Modify `apps/product_matcher.py`:
  - Update `fuzzy_match()` (line 480) to support token-based matching for reordered words
  - Add dimension-aware matching: extracted dimensions (40mm) should strongly match (40 มม)
  - Implement brand name normalization: strip common suffixes (NIPPON PAINT → NIPPON)
  - Add model number extraction and exact matching with bonus scoring
- Update `calculate_match_score()` (line 519):
  - Add bonus scoring for exact model number matches (+10-15 points)
  - Add dimension matching bonus for exact dimension matches (+5-10 points)
  - Adjust penalties to account for normalized text (may need to relax penalties since normalization handles many cases)

### 4. Update Configuration

- Modify `apps/matching_config.py`:
  - Add `NORMALIZATION_CONFIG` dictionary with settings:
    - `use_advanced_normalization`: True/False toggle
    - `remove_promotional_text`: True/False
    - `normalize_model_numbers`: True/False
    - `remove_colors`: 'none' | 'non_critical' | 'all'
    - `model_match_bonus`: 15 (bonus points for exact model match)
    - `dimension_match_bonus`: 10 (bonus points for exact dimension match)
  - Add `PROMOTIONAL_KEYWORDS` list (Thai and English)
  - Add `COLOR_DESCRIPTORS` dictionary (critical vs non-critical)
  - Document the new normalization settings

### 5. Create Comprehensive Unit Tests

- Create `tests/unit/test_text_normalizer.py`:
  - Test promotional text removal:
    - "สินค้า (1แถม1) รุ่น ABC" → "สินค้า รุ่น ABC"
    - "Product BUY1GET1 Model XYZ" → "Product Model XYZ"
  - Test unit normalization:
    - "40 มม" → "40 mm"
    - "10 นิ้ว" → "10 inch"
    - "1.5 เมตร" → "1.5 m"
  - Test model number standardization:
    - "877 CP 40MM" → "877CP40MM"
    - "877 (CP) 40mm" → "877CP40MM"
  - Test core attribute extraction:
    - Extract brand, model, dimensions from complex names
  - Test the FALSE NEGATIVE case:
    - Input: "กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม."
    - Output: Should extract brand="ISON", model="877CP40MM", dimension="40mm"
  - Test edge cases: None, empty string, special characters only

### 6. Create Integration Test

- Create `tests/integration/test_enhanced_matching.py`:
  - Test end-to-end matching with new normalization
  - Load the specific false negative products from JSON
  - Run matching with `USE_ADVANCED_NORMALIZATION=True`
  - Assert that the match is found with confidence ≥ 70%
  - Test that existing good matches still work (no regression)
  - Compare recall before/after normalization

### 7. Validate with Real Data

- Run matcher on test case products:
  - Load Thai Watsadu product: "กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม."
  - Load HomePro competitor product key c8be805c5d73
  - Run matching with new normalization enabled
  - Verify match is found with high confidence (target ≥ 80%)
  - Generate before/after comparison report
- Run full matching on small dataset (50-100 products) to measure recall improvement
- Document recall improvement metrics (before vs after)

## Validation Commands

Execute these commands to validate the chore is complete:

### 1. Python Syntax Check
```bash
python3 -m py_compile apps/text_normalizer.py
python3 -m py_compile apps/product_matcher.py
python3 -m py_compile apps/matching_config.py
```

### 2. Run Unit Tests
```bash
# Test text normalizer
pytest tests/unit/test_text_normalizer.py -v

# Ensure existing tests still pass (no regression)
pytest tests/unit/ -v
```

### 3. Run Integration Test
```bash
# Test enhanced matching end-to-end
pytest tests/integration/test_enhanced_matching.py -v

# Run all integration tests
pytest tests/integration/ -v
```

### 4. Validate False Negative Fix
```bash
# Run matcher on specific test case
python3 -c "
from apps.product_matcher import ProductMatcher
from apps.matching_config import NORMALIZATION_CONFIG

# Enable advanced normalization
NORMALIZATION_CONFIG['use_advanced_normalization'] = True

matcher = ProductMatcher(confidence_threshold=50.0, verbose=True)
matcher.load_products()

# Find the specific product
tw_product = next(p for p in matcher.thaiwatsadu_products if 'กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON' in p['name'])
homepro_product = next(p for p in matcher.competitor_products['HomePro'] if p.get('product_key') == 'c8be805c5d73')

score, _ = matcher.calculate_match_score(tw_product, homepro_product, 'HomePro')
print(f'Match score: {score:.2f}%')
assert score >= 70.0, f'Expected score ≥ 70%, got {score:.2f}%'
print('✓ False negative case FIXED!')
"
```

### 5. Measure Recall Improvement
```bash
# Run matching on test dataset before/after
python3 apps/product_matcher.py --max-products 100 --verbose --output-dir apps/output/before_normalization/
# (manually disable advanced normalization in config first)

# Enable advanced normalization and run again
python3 apps/product_matcher.py --max-products 100 --verbose --output-dir apps/output/after_normalization/

# Compare results
python3 -c "
import json

# Load before/after results
with open('apps/output/before_normalization/product_matches.json') as f:
    before = json.load(f)
with open('apps/output/after_normalization/product_matches.json') as f:
    after = json.load(f)

# Count matches
before_matches = len(before)
after_matches = len(after)
improvement = ((after_matches - before_matches) / before_matches * 100) if before_matches > 0 else 0

print(f'Before: {before_matches} matches')
print(f'After: {after_matches} matches')
print(f'Improvement: +{improvement:.1f}%')
print(f'Target: ≥90% recall (validate with ground truth)')
"
```

### 6. Code Quality Checks
```bash
# Type checking (if mypy configured)
mypy apps/text_normalizer.py

# Linting
flake8 apps/text_normalizer.py apps/product_matcher.py
```

## Notes

### Design Decisions

1. **Modular Architecture**: Created separate `text_normalizer.py` module instead of adding to `product_matcher.py` for:
   - Better separation of concerns
   - Easier testing and maintenance
   - Reusability across other matchers (LLM matcher, vector matcher)

2. **Backward Compatibility**: Used feature flag `USE_ADVANCED_NORMALIZATION` to allow:
   - A/B testing of old vs new normalization
   - Gradual rollout
   - Easy rollback if issues occur

3. **Leverage Existing Code**: Reuse patterns from `attribute_extractor.py`:
   - `UNIT_CONVERSIONS` for comprehensive unit handling
   - `ATTRIBUTE_PATTERNS` for model/dimension extraction
   - Proven regex patterns for Thai language support

4. **Two-Stage Normalization**:
   - Stage 1: Remove noise (promotions, formatting)
   - Stage 2: Extract and normalize core attributes (brand, model, specs)
   - This allows different normalization modes for different use cases

### Performance Considerations

- Normalization adds ~10-20ms per product comparison
- Mitigated by caching normalized text in `match_cache`
- Parallel processing (already enabled) will absorb the overhead
- Trade-off: Slightly slower processing for significantly better recall

### Thai Language Specifics

- Promotional keywords are both Thai and English: "1แถม1", "BUY1GET1", "โปรโมชั่น", "ซื้อ 1 แถม 1"
- Unit normalization handles Thai units: มม, นิ้ว, เมตร, ซม
- Model extraction must handle Thai markers: "รุ่น", "ขนาด", "สี"
- Whitespace normalization must preserve Thai character boundaries

### Testing Strategy

1. **Unit Tests**: Test each normalization function independently
2. **Integration Tests**: Test end-to-end matching with normalization
3. **Validation Test**: Test specific false negative case
4. **Regression Tests**: Ensure existing matches still work
5. **Performance Tests**: Measure processing time impact

### Success Metrics

- **Primary**: Fix false negative case (Thai Watsadu ISON 877 → HomePro ISON 877)
- **Secondary**: Achieve ≥90% recall on test dataset (vs current 60-75%)
- **Tertiary**: Maintain or improve precision (avoid introducing false positives)
- **Quaternary**: Processing time increase ≤ 30% vs current baseline
