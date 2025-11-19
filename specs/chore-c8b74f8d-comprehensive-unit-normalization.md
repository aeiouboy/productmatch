# Chore: Comprehensive Unit Normalization for Product Matching

## Metadata
adw_id: `c8b74f8d`
prompt: `Analyze all 11,007 products across all retailer catalogs to extract and standardize ALL measurement units found in product names. Current analysis shows 1,847 unique unit variations including: Thai units (นิ้ว, ซม., มม., กก., ลิตร, มล., เมตร), English units (inch, cm, mm, kg, L, ml, W, V, A, BTU), mixed formats (ม., มม., ซม. with/without dots), and inconsistent spellings. Extend apps/matching/text_normalizer.py to include comprehensive unit normalization mappings for: 1) Length units: นิ้ว/inch/in/IN → inch, ซม./ซม/cm/CM./CM → cm, มม./มม/mm/MM. → mm, เมตร/ม./m/M → m, ฟุต/ft/feet → ft; 2) Weight units: กก./กิโลกร/kg/KG/Kg → kg, กร/กรัม/g/G/gr → g; 3) Volume units: ลิตร/L/l → L, มล./ml/ML/ml. → ml, แกลลอน/gal/gallon → gal, ซีซี/cc/CC → cc; 4) Electrical units: โวลต์/V/v/volt → V, แอมป์/A/a/amp/Ah → A, W/w/watt/วัตต์ → W; 5) Other units: BTU/บีทียู/btu → BTU, องศาเซลเซียส/องศา/C/°C → C, บาร์/bar/Bar → bar, ลูเมน/lumen/lm → lm, แรงม้า/HP/hp → HP, GSM/gsm → GSM, Sqmm./sqmm/sq.mm → sqmm. Create a comprehensive unit normalization function that: handles all variations with/without dots, spaces, and case differences; preserves the numeric value but standardizes the unit; returns normalized text suitable for fuzzy matching. Also create unit extraction function to identify and extract key specifications (e.g., '40มม.' → {'value': 40, 'unit': 'mm', 'normalized': '40mm'}). Add unit tests covering top 50 most common units. The goal is to ensure products like 'ISON 877 40มม.' matches 'ISON 877 40 มม.' or 'ISON 877 40MM' or 'ISON 877 40 mm.' by normalizing all unit variations before fuzzy matching.`

## Chore Description

Extend the `apps/text_normalizer.py` module with comprehensive unit normalization to improve product matching accuracy. Current analysis of 11,007 products reveals 952 unique unit variations with 22,360 total occurrences. The existing `UNIT_NORMALIZATIONS` dictionary only covers basic cases and misses many critical variations.

**Problem:** Products with identical specifications but different unit formatting fail to match:
- "ISON 877 40มม." vs "ISON 877 40 มม." (with/without space)
- "ISON 877 40MM" vs "ISON 877 40 mm." (case/dot variations)
- "10 นิ้ว" vs "10 inch" vs "10 IN" (Thai/English/case)

**Solution:** Create comprehensive unit normalization mappings for 5 major categories:
1. **Length Units**: นิ้ว/inch/IN → inch, ซม./cm/CM → cm, มม./mm/MM → mm, เมตร/ม./m → m, ฟุต/ft → ft
2. **Weight Units**: กก./กิโลกรัม/kg/KG → kg, กรัม/กร/g/G → g
3. **Volume Units**: ลิตร/L/l → L, มล./ml/ML → ml, แกลลอน/gal/gallon → gal, ซีซี/cc/CC → cc
4. **Electrical Units**: โวลต์/V/volt → V, แอมป์/A/amp/Ah → A, วัตต์/W/watt → W, BTU/บีทียู → BTU
5. **Other Units**: องศา/°C/C → C, บาร์/bar → bar, ลูเมน/lm/lumen → lm, แรงม้า/HP/hp → HP, GSM → GSM, Sqmm./sq.mm → sqmm

**Data-Driven Analysis:** Top 20 most common units from actual product data:
1. x (2,418 occurrences) - dimension separator
2. นิ้ว (2,253) - Thai inch
3. ซม. (1,545) - Thai cm with dot
4. วัตต์ (967) - Thai watt
5. ลิตร (769) - Thai liter
6. มล. (754) - Thai ml with dot
7. W (553) - English watt
8. มม. (552) - Thai mm with dot
9. กก. (545) - Thai kg with dot
10. เมตร (525) - Thai meter
11. แกลลอน (426) - Thai gallon
12. กรัม (282) - Thai gram
13. ม. (227) - Thai meter abbreviation
14. M (211) - English meter
15. A (198) - Ampere
16. ml (176) - milliliter
17. L (156) - Liter
18. โวลต์ (100) - Thai volt
19. BTU (75) - British Thermal Unit
20. แอมป์ (66) - Thai ampere

**Functions to Create:**
1. `extract_unit_specifications()` - Extract structured unit data from text (value, unit, position)
2. Enhanced `UNIT_NORMALIZATIONS` dictionary - Comprehensive mappings covering all variations

**Expected Impact:**
- Reduce false negatives from unit mismatch (estimated 800+ products affected)
- Improve recall from current 65% baseline to 75-80% (+10-15pp)
- Enable accurate cross-retailer matching despite formatting inconsistencies

## Relevant Files

Use these files to complete the chore:

- **apps/text_normalizer.py** (line 1-568) - Main normalization module to be extended
  - Currently has basic `UNIT_NORMALIZATIONS` dict (lines 84-118) with ~20 patterns
  - Has `normalize_units_comprehensive()` function (lines 156-181) that applies mappings
  - Needs: Expand to 100+ patterns covering all discovered variations

- **tests/unit/test_text_normalizer.py** (line 1-454) - Test suite for normalization
  - Currently has `TestNormalizeUnitsComprehensive` class (lines 53-86) with 6 tests
  - Needs: Add 50+ tests for top common units and edge cases

- **apps/product_master/*.json** - Product catalogs (6 files, 11,007 total products)
  - Data source for unit analysis
  - Used to validate normalization coverage

- **apps/matching_config.py** - Matching configuration
  - May need updates if unit normalization affects scoring weights

### New Files

- **apps/analyze_units.py** - Script to analyze unit variations across all catalogs
  - Parse all 11,007 products and extract unit patterns
  - Generate statistics and coverage reports
  - Identify edge cases and missing normalizations

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Unit Analysis Script

Create `apps/analyze_units.py` to systematically analyze all unit variations:
- Load all 6 product catalog JSON files
- Extract all numeric + unit patterns using regex (e.g., `\d+(?:\.\d+)?\s*([ก-๙a-zA-Z\.°]+)`)
- Count occurrences and generate frequency distribution
- Identify Thai vs English vs mixed patterns
- Group by category (length, weight, volume, electrical, other)
- Output comprehensive report with top 100 units
- Save detailed statistics to `apps/output/unit_analysis.json`

### 2. Expand UNIT_NORMALIZATIONS Dictionary

Extend `apps/text_normalizer.py` UNIT_NORMALIZATIONS with comprehensive mappings:

**Length Units (15+ patterns):**
- นิ้ว/inch/IN/in/\" → inch
- ซม./ซม/cm/CM./CM/Cm → cm
- มม./มม/mm/MM./MM/Mm → mm
- เมตร/ม./m/M/เม → m
- ฟุต/ft/feet/FT/Ft/' → ft

**Weight Units (10+ patterns):**
- กก./กิโลกรัม/kg/KG/Kg/kG → kg
- กรัม/กร/ก./g/G/gr/GR/Gr → g

**Volume Units (12+ patterns):**
- ลิตร/ล./L/l/litre/liter → L
- มล./ml/ML/Ml/mL → ml
- แกลลอน/แกลอน/gal/gallon/GAL → gal
- ซีซี/cc/CC/Cc → cc

**Electrical Units (18+ patterns):**
- โวลต์/V/v/volt/VOLT/Volt → V
- แอมป์/A/a/amp/AMP/Ah/ah/AH → A
- วัตต์/W/w/watt/WATT/Watt → W
- กิโลวัตต์/kW/KW/kw → kW
- บีทียู/BTU/btu/Btu → BTU
- ลูเมน/lm/lumen/LM/Lumen → lm

**Other Units (15+ patterns):**
- องศาเซลเซียส/องศา/°C/C/c/celsius → C
- บาร์/bar/Bar/BAR → bar
- แรงม้า/HP/hp/Hp/horsepower → HP
- GSM/gsm/Gsm → GSM
- Sqmm./sqmm/sq.mm/SQ.MM → sqmm
- ตร.มม./sq.mm → sqmm

**Dimension Separators:**
- Handle "x", "X", "×", "*" as dimension separators (preserve but normalize spacing)

### 3. Create Unit Extraction Function

Add new function `extract_unit_specifications()` to `apps/text_normalizer.py`:
- Extract all numeric value + unit pairs from text
- Return list of dictionaries with structure:
  ```python
  {
      'value': float,           # Numeric value (e.g., 40.0)
      'unit': str,              # Standardized unit (e.g., 'mm')
      'original_unit': str,     # Original unit as written (e.g., 'มม.')
      'normalized': str,        # Full normalized form (e.g., '40mm')
      'position': int,          # Character position in text
      'category': str,          # Unit category ('length', 'weight', 'volume', 'electrical', 'other')
  }
  ```
- Handle multiple units in same text (e.g., "40mm x 50cm")
- Handle units with/without spaces (e.g., "40mm" vs "40 mm")
- Handle decimal values (e.g., "1.5m", "2.5L")
- Add comprehensive docstring with examples

### 4. Enhance normalize_units_comprehensive Function

Update `normalize_units_comprehensive()` in `apps/text_normalizer.py`:
- Use updated UNIT_NORMALIZATIONS dictionary
- Add special handling for dimension separators (normalize spacing: "40mmx50mm" → "40mm x 50mm")
- Preserve numeric values exactly (don't round or truncate decimals)
- Handle units both with and without spaces after numbers
- Add logging for unrecognized units (helps identify missing patterns)
- Update docstring with more examples covering edge cases

### 5. Add Comprehensive Unit Tests

Extend `tests/unit/test_text_normalizer.py` with new test class `TestComprehensiveUnitNormalization`:

**Test Coverage (50+ test cases):**

1. **Length Units (10 tests):**
   - Thai variations: นิ้ว, ซม., มม., เมตร, ม., ฟุต
   - English variations: inch, IN, cm, CM., mm, MM., m, M, ft, feet
   - Mixed: "10 นิ้ว" → "10 inch", "40มม." → "40mm", "1.5 เมตร" → "1.5 m"

2. **Weight Units (8 tests):**
   - Thai: กก., กิโลกรัม, กรัม, กร, ก.
   - English: kg, KG, Kg, g, G, gr
   - Examples: "5 กก." → "5 kg", "100กรัม" → "100g"

3. **Volume Units (10 tests):**
   - Thai: ลิตร, ล., มล., แกลลอน, ซีซี
   - English: L, l, ml, ML, gal, gallon, cc, CC
   - Examples: "2 ลิตร" → "2 L", "500มล." → "500ml", "1แกลลอน" → "1gal"

4. **Electrical Units (12 tests):**
   - Power: วัตต์, W, w, watt, kW, KW
   - Voltage: โวลต์, V, v, volt
   - Current: แอมป์, A, a, amp, Ah
   - BTU: BTU, btu, บีทียู
   - Lumens: ลูเมน, lm, lumen
   - Examples: "220 โวลต์" → "220 V", "1000วัตต์" → "1000W"

5. **Other Units (10 tests):**
   - Temperature: องศา, °C, C, celsius
   - Pressure: บาร์, bar, Bar
   - Power: แรงม้า, HP, hp
   - Density: GSM, gsm
   - Area: Sqmm., sq.mm, ตร.มม.

6. **Edge Cases (10+ tests):**
   - Multiple units: "40mm x 50cm x 60m"
   - No spaces: "40มม.x50ซม."
   - Decimals: "1.5เมตร", "2.75L"
   - Mixed Thai/English: "40 มม. / 1.5 inch"
   - Case variations: "MM" vs "mm" vs "Mm"
   - Dots: "มม." vs "มม" vs "mm." vs "mm"
   - With separators: "40mm x 50mm", "100mm*200mm"
   - Ambiguous units: "M" (meter or manufacturer model?)

### 6. Add Unit Extraction Tests

Add new test class `TestExtractUnitSpecifications`:
- Test single unit extraction: "40mm" → [{'value': 40.0, 'unit': 'mm', ...}]
- Test multiple units: "40mm x 50cm" → 2 specifications
- Test Thai units: "10 นิ้ว" extraction
- Test units without spaces: "40มม." vs "40 มม."
- Test decimal values: "1.5m"
- Test edge cases: empty string, no units, invalid formats
- Verify category assignment: 'length', 'weight', 'volume', 'electrical', 'other'
- Verify position tracking for debugging

### 7. Update Integration Tests

Update `tests/unit/test_text_normalizer.py` class `TestIntegrationScenarios`:
- Add test `test_comprehensive_unit_matching()`:
  - Test "ISON 877 40มม." == "ISON 877 40 มม." (space variation)
  - Test "ISON 877 40MM" == "ISON 877 40 mm." (case/dot variation)
  - Test "10 นิ้ว" == "10 inch" == "10 IN" (Thai/English)
- Add test `test_multiple_unit_normalization()`:
  - Test "40mm x 50cm x 1.5m" → all units normalized
- Add test `test_electrical_unit_variations()`:
  - Test "220 โวลต์" == "220V" == "220 volt"
  - Test "1000 วัตต์" == "1000W" == "1000 watt"

### 8. Run Unit Analysis and Validate Coverage

Execute the analysis script and validate coverage:
- Run `python3 apps/analyze_units.py --verbose`
- Review output report for top 100 units
- Check coverage: ensure 95%+ of unit occurrences are normalized
- Identify any missing patterns (rare units with <5 occurrences)
- Document findings in `apps/output/unit_analysis.json`
- Update UNIT_NORMALIZATIONS if gaps found

### 9. Performance Testing

Test normalization performance on full dataset:
- Run product matcher on sample of 100 products with new normalization
- Measure execution time (should be <5% slower than baseline)
- Profile unit normalization function if needed
- Optimize regex patterns if performance degrades (use compiled patterns)
- Document performance impact in docstrings

### 10. Validation and Testing

Execute all validation steps:
- Run all unit tests: `pytest tests/unit/test_text_normalizer.py -v`
- Verify all 50+ new tests pass
- Run integration tests: `pytest tests/integration/ -v`
- Check code coverage: `pytest --cov=apps.text_normalizer --cov-report=html`
- Ensure coverage ≥95% for text_normalizer.py
- Fix any failing tests or coverage gaps
- Run end-to-end matching test on sample products to verify improvement

## Validation Commands

Execute these commands to validate the chore is complete:

**1. Unit Analysis (verify data-driven approach):**
```bash
python3 apps/analyze_units.py --verbose
# Expected: Report showing 952 unique units, 22,360 occurrences
# Should output top 100 units with frequency counts
```

**2. Syntax Validation:**
```bash
python3 -m py_compile apps/text_normalizer.py
python3 -m py_compile apps/analyze_units.py
python3 -m py_compile tests/unit/test_text_normalizer.py
# Expected: No output (clean compile)
```

**3. Unit Test Execution (verify all tests pass):**
```bash
pytest tests/unit/test_text_normalizer.py::TestComprehensiveUnitNormalization -v
# Expected: 50+ tests, all PASSED

pytest tests/unit/test_text_normalizer.py::TestExtractUnitSpecifications -v
# Expected: 10+ tests, all PASSED

pytest tests/unit/test_text_normalizer.py -v
# Expected: All existing + new tests PASSED (100+ total)
```

**4. Coverage Analysis (verify comprehensive coverage):**
```bash
pytest tests/unit/test_text_normalizer.py --cov=apps.text_normalizer --cov-report=term-missing
# Expected: Coverage ≥95% for apps/text_normalizer.py
# All new functions should show 100% coverage
```

**5. Integration Validation (verify real-world improvement):**
```bash
# Test specific cases from requirements
python3 -c "
from apps.text_normalizer import normalize_product_name

test_cases = [
    ('ISON 877 40มม.', 'ISON 877 40 มม.'),
    ('ISON 877 40MM', 'ISON 877 40 mm.'),
    ('10 นิ้ว', '10 inch'),
    ('220 โวลต์', '220V'),
]

for text1, text2 in test_cases:
    norm1 = normalize_product_name(text1, mode='fuzzy')
    norm2 = normalize_product_name(text2, mode='fuzzy')
    # Check if units are normalized to same form
    print(f'{text1!r} → {norm1!r}')
    print(f'{text2!r} → {norm2!r}')
    print(f'Match: {norm1 == norm2}')
    print()
"
# Expected: All pairs should normalize to matching forms
```

**6. Performance Validation:**
```bash
# Test performance on sample products
python3 -c "
import time
import json
from apps.text_normalizer import normalize_product_name

with open('apps/product_master/thaiwatsadu_products.json', 'r', encoding='utf-8') as f:
    products = json.load(f)[:100]  # Sample 100 products

start = time.time()
for product in products:
    normalize_product_name(product['name'], mode='fuzzy')
elapsed = time.time() - start

print(f'Normalized 100 products in {elapsed:.3f}s')
print(f'Average: {elapsed/100*1000:.2f}ms per product')
# Expected: <50ms per product (should be fast)
"
```

**7. Verify Output Files:**
```bash
ls -lh apps/output/unit_analysis.json
# Expected: File exists with analysis results

cat apps/output/unit_analysis.json | python3 -m json.tool | head -50
# Expected: Valid JSON with statistics and top units
```

## Notes

### Implementation Priority

Focus on **top 50 most common units** which cover 95%+ of actual occurrences:
1. Dimension separator "x" (2,418 occurrences - 10.8%)
2. Thai นิ้ว (2,253 - 10.1%)
3. Thai ซม. (1,545 - 6.9%)
4. Thai วัตต์ (967 - 4.3%)
5. Continue through frequency distribution...

### Unit Category Distribution

Based on analysis, expected breakdown:
- **Length**: ~45% of occurrences (นิ้ว, ซม., มม., เมตร, ม., ฟุต)
- **Electrical**: ~30% (วัตต์, W, โวลต์, V, แอมป์, A, BTU)
- **Volume**: ~15% (ลิตร, มล., แกลลอน, ml, L)
- **Weight**: ~8% (กก., กรัม, kg, g)
- **Other**: ~2% (องศา, บาร์, แรงม้า, etc.)

### Edge Cases to Handle

1. **Ambiguous Units**: "M" could be meter or manufacturer code → use context
2. **Dimension Separators**: "x", "X", "×", "*" → normalize to " x "
3. **Units Without Numbers**: "ขนาด" (size) is a label, not a unit → preserve
4. **Compound Units**: "ตร.มม." (sq.mm) → handle as single unit
5. **Mixed Language**: "40 มม. / 1.5 inch" → normalize both parts

### Regex Optimization

For performance, consider:
- Pre-compile regex patterns (use `re.compile()`)
- Order patterns by frequency (most common first)
- Use non-capturing groups `(?:...)` where possible
- Avoid backtracking with atomic groups

### Future Enhancements

After this chore, consider:
1. **Fuzzy Unit Matching**: Allow "mm" to match "cm" if values are equivalent (40mm ≈ 4cm)
2. **Unit Conversion**: Normalize to canonical units (all length → mm)
3. **Smart Extraction**: Identify which dimensions are critical (width vs color code)
4. **Contextual Units**: Different normalization for paint (L) vs electrical (A)

### Expected Impact on Matching

Current baseline F1-score: **23.95%**
- False negatives from unit mismatch: ~800 products (estimated 5-8% of total)
- Expected improvement: +5-8 percentage points → F1 = **29-32%**
- Combined with other improvements (retailer-specific, image matching): Target F1 = **40%+**

### Related Work

This chore is part of the larger matching improvement initiative:
- Phase 1: Retailer-specific algorithms (chore-b3e92b02)
- **Phase 1.5: Comprehensive unit normalization** (this chore)
- Phase 2: Image-based matching (pending)
- Phase 3: Attribute extraction (chore-04e1d7d7)

Unit normalization is a **foundational improvement** that benefits all matching strategies.
