"""
Unit Tests for Text Normalization Module

Tests all text normalization functions in apps/text_normalizer.py
to ensure they properly handle promotional text, units, model numbers,
and other formatting variations.
"""

import pytest
from apps.text_normalizer import (
    remove_promotional_text,
    normalize_units_comprehensive,
    normalize_model_number,
    extract_brand_model_specs,
    remove_color_descriptors,
    standardize_formatting,
    normalize_product_name,
    extract_tokens,
    extract_model_number_patterns,
    extract_dimensions,
    normalize_brand_name,
    extract_unit_specifications,
    normalize_thai_chars,
    extract_model_number,
    remove_promo_text,
    normalize_units,
)


class TestRemovePromotionalText:
    """Test promotional text removal"""

    def test_remove_thai_promotions(self):
        """Test removal of Thai promotional keywords"""
        assert remove_promotional_text("สินค้า (1แถม1) รุ่น ABC") == "สินค้า  รุ่น ABC"
        assert remove_promotional_text("สินค้า (2แถม1) รุ่น ABC") == "สินค้า  รุ่น ABC"
        assert remove_promotional_text("สินค้า ซื้อ 1 แถม 1 รุ่น ABC") == "สินค้า  รุ่น ABC"
        assert remove_promotional_text("สินค้า โปรโมชั่น รุ่น ABC") == "สินค้า  รุ่น ABC"

    def test_remove_english_promotions(self):
        """Test removal of English promotional keywords"""
        assert remove_promotional_text("Product BUY1GET1 Model XYZ") == "Product  Model XYZ"
        assert remove_promotional_text("Product BUY 1 GET 1 Model XYZ") == "Product  Model XYZ"
        assert remove_promotional_text("Product PROMOTION Model XYZ") == "Product  Model XYZ"
        assert remove_promotional_text("Product SPECIAL Model XYZ") == "Product  Model XYZ"

    def test_preserve_non_promotional(self):
        """Test that non-promotional text is preserved"""
        text = "กุญแจลูกปืน ISON รุ่น 877"
        assert remove_promotional_text(text) == text

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert remove_promotional_text(None) is None
        assert remove_promotional_text("") == ""


class TestNormalizeUnitsComprehensive:
    """Test comprehensive unit normalization"""

    def test_normalize_thai_length_units(self):
        """Test Thai length unit normalization"""
        assert "40 mm" in normalize_units_comprehensive("40 มม")
        assert "40 mm" in normalize_units_comprehensive("40 มิลลิเมตร")
        assert "50 cm" in normalize_units_comprehensive("50 ซม")
        assert "50 cm" in normalize_units_comprehensive("50 เซนติเมตร")
        assert "1.5 m" in normalize_units_comprehensive("1.5 เมตร")
        assert "10 inch" in normalize_units_comprehensive("10 นิ้ว")

    def test_normalize_weight_units(self):
        """Test weight unit normalization"""
        assert "5 kg" in normalize_units_comprehensive("5 กก")
        assert "5 kg" in normalize_units_comprehensive("5 กิโลกรัม")
        assert "100 g" in normalize_units_comprehensive("100 กรัม")

    def test_normalize_volume_units(self):
        """Test volume unit normalization"""
        assert "2 L" in normalize_units_comprehensive("2 ลิตร")
        assert "500 ml" in normalize_units_comprehensive("500 มล")

    def test_multiple_units(self):
        """Test normalization of multiple units in same text"""
        result = normalize_units_comprehensive("ขนาด 40 มม x 50 ซม")
        assert "40 mm" in result
        assert "50 cm" in result

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert normalize_units_comprehensive(None) is None
        assert normalize_units_comprehensive("") == ""


class TestNormalizeModelNumber:
    """Test model number normalization"""

    def test_normalize_spacing(self):
        """Test spacing normalization in model numbers"""
        assert "877CP40MM" in normalize_model_number("877 CP 40MM")
        assert "ABC123" in normalize_model_number("ABC 123")

    def test_remove_parentheses(self):
        """Test parentheses removal"""
        assert "877CP40MM" in normalize_model_number("877 (CP) 40mm")
        assert "MODEL123" in normalize_model_number("MODEL (123)")

    def test_uppercase_conversion(self):
        """Test conversion to uppercase"""
        assert "877CP40MM" in normalize_model_number("877 cp 40mm")
        assert "ABC123XYZ" in normalize_model_number("abc 123 xyz")

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert normalize_model_number(None) is None
        assert normalize_model_number("") == ""


class TestExtractBrandModelSpecs:
    """Test core attribute extraction"""

    def test_extract_from_complex_name(self):
        """Test extraction from complex product name (FALSE NEGATIVE CASE)"""
        text = "กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม."
        result = extract_brand_model_specs(text)

        # Should extract brand
        assert result['brand'] == 'ISON'

        # Should extract model (normalized)
        assert result['model'] is not None
        assert '877' in result['model']

        # Should extract dimensions
        assert result['dimensions'] is not None
        assert '40' in result['dimensions']

    def test_extract_brand(self):
        """Test brand extraction"""
        result = extract_brand_model_specs("NIPPON PAINT สีทาบ้าน")
        assert result['brand'] in ['NIPPON', 'NIPPON PAINT']

    def test_extract_model_with_marker(self):
        """Test model extraction with Thai marker"""
        result = extract_brand_model_specs("สินค้า รุ่น ABC123")
        assert result['model'] == 'ABC123'

    def test_extract_dimensions(self):
        """Test dimension extraction"""
        result = extract_brand_model_specs("ท่อ ขนาด 40 mm x 50 cm")
        assert result['dimensions'] is not None
        assert '40mm' in result['dimensions'] or '50cm' in result['dimensions']

    def test_none_input(self):
        """Test None input handling"""
        result = extract_brand_model_specs(None)
        assert result['brand'] is None
        assert result['model'] is None


class TestRemoveColorDescriptors:
    """Test color descriptor removal"""

    def test_remove_non_critical_colors(self):
        """Test removal of non-critical finishes"""
        assert "กุญแจ" in remove_color_descriptors("กุญแจ สีโครม", keep_critical=True)
        assert "สีโครม" not in remove_color_descriptors("กุญแจ สีโครม", keep_critical=True)

    def test_keep_critical_colors(self):
        """Test that critical colors are kept"""
        text = "เสื้อ สีดำ"
        result = remove_color_descriptors(text, keep_critical=True)
        assert "สีดำ" in result  # Black should be kept

    def test_remove_all_colors(self):
        """Test removal of all colors including critical"""
        result = remove_color_descriptors("เสื้อ สีดำ", keep_critical=False)
        assert "สีดำ" not in result

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert remove_color_descriptors(None) is None
        assert remove_color_descriptors("") == ""


class TestStandardizeFormatting:
    """Test formatting standardization"""

    def test_remove_parentheses(self):
        """Test parentheses removal"""
        assert "Product Model 123" in standardize_formatting("Product (Model) 123")

    def test_normalize_whitespace(self):
        """Test whitespace normalization"""
        assert "สินค้า รุ่น ABC" == standardize_formatting("สินค้า   รุ่น   ABC")

    def test_trim_whitespace(self):
        """Test leading/trailing whitespace removal"""
        assert "Product" == standardize_formatting("  Product  ")

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert standardize_formatting(None) is None
        assert standardize_formatting("") == ""


class TestNormalizeProductName:
    """Test master normalization function"""

    def test_false_negative_case(self):
        """Test the specific false negative case from requirements"""
        # Thai Watsadu product
        tw_name = "กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม."
        # HomePro product
        hp_name = "กุญแจลูกปืน ISON 877 (CP) 40 มม. สีโครม"

        # Normalize both
        tw_normalized = normalize_product_name(tw_name, mode='fuzzy')
        hp_normalized = normalize_product_name(hp_name, mode='fuzzy')

        # Should remove promotional text
        assert "1แถม1" not in tw_normalized
        assert "BUY1GET1" not in tw_normalized

        # Should normalize units
        assert "mm" in tw_normalized.lower()

        # Should preserve brand
        assert "ISON" in tw_normalized.upper()

        # Should normalize model numbers (spaces removed, uppercase)
        assert "877" in tw_normalized

    def test_fuzzy_mode(self):
        """Test fuzzy mode (aggressive normalization)"""
        text = "สินค้า (1แถม1) รุ่น ABC 40 มม สีโครม"
        result = normalize_product_name(text, mode='fuzzy')

        # Should remove promotions
        assert "1แถม1" not in result

        # Should normalize units
        assert "mm" in result.lower()

        # Should remove non-critical colors
        assert "สีโครม" not in result

    def test_minimal_mode(self):
        """Test minimal mode (units only)"""
        text = "สินค้า (1แถม1) รุ่น ABC 40 มม"
        result = normalize_product_name(text, mode='minimal')

        # Should normalize units
        assert "mm" in result.lower()

        # Should NOT remove promotional text in minimal mode
        # (promotional removal happens before mode check)

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert normalize_product_name(None) is None
        assert normalize_product_name("") == ""


class TestExtractTokens:
    """Test token extraction"""

    def test_extract_basic_tokens(self):
        """Test basic token extraction"""
        tokens = extract_tokens("กุญแจลูกปืน ISON 877CP40MM")
        assert "กุญแจลูกปืน" in tokens
        assert "ISON" in tokens
        assert "877CP40MM" in tokens

    def test_filter_short_tokens(self):
        """Test that very short tokens are filtered"""
        tokens = extract_tokens("A B CD EFG")
        # "A" and "B" should be filtered (< 2 chars)
        assert "A" not in tokens
        assert "B" not in tokens
        assert "CD" in tokens
        assert "EFG" in tokens

    def test_keep_unit_tokens(self):
        """Test that unit tokens are kept even if short"""
        tokens = extract_tokens("40 mm 50 cm")
        assert "mm" in tokens
        assert "cm" in tokens

    def test_empty_input(self):
        """Test empty input"""
        assert extract_tokens(None) == []
        assert extract_tokens("") == []


class TestExtractModelNumberPatterns:
    """Test model number extraction"""

    def test_extract_number_letter_number_pattern(self):
        """Test extraction of number-letter-number patterns"""
        models = extract_model_number_patterns("ISON 877 CP 40MM")
        assert any("877" in m for m in models)

    def test_extract_with_model_marker(self):
        """Test extraction with model markers"""
        models = extract_model_number_patterns("สินค้า รุ่น ABC123")
        assert "ABC123" in models

    def test_normalize_extracted_models(self):
        """Test that extracted models are normalized"""
        models = extract_model_number_patterns("877 (CP) 40MM")
        # Should normalize to uppercase, no spaces
        assert any("877" in m.upper() for m in models)

    def test_empty_input(self):
        """Test empty input"""
        assert extract_model_number_patterns(None) == []
        assert extract_model_number_patterns("") == []


class TestExtractDimensions:
    """Test dimension extraction"""

    def test_extract_single_dimension(self):
        """Test extraction of single dimension"""
        dims = extract_dimensions("40 mm")
        assert len(dims) > 0
        assert dims[0][0] == 40.0
        assert dims[0][1] == 'mm'

    def test_extract_multiple_dimensions(self):
        """Test extraction of multiple dimensions"""
        dims = extract_dimensions("40 mm x 50 cm")
        assert len(dims) >= 2
        values = [d[0] for d in dims]
        assert 40.0 in values
        assert 50.0 in values

    def test_extract_with_thai_units(self):
        """Test extraction with Thai units (after normalization)"""
        # Note: This assumes units are normalized first
        text_normalized = normalize_units_comprehensive("ขนาด 40 มม x 50 ซม")
        dims = extract_dimensions(text_normalized)
        assert len(dims) >= 2

    def test_empty_input(self):
        """Test empty input"""
        assert extract_dimensions(None) == []
        assert extract_dimensions("") == []


class TestNormalizeBrandName:
    """Test brand name normalization"""

    def test_remove_paint_suffix(self):
        """Test removal of PAINT suffix"""
        assert normalize_brand_name("NIPPON PAINT") == "NIPPON"
        assert normalize_brand_name("DULUX PAINT") == "DULUX"

    def test_remove_company_suffixes(self):
        """Test removal of company suffixes"""
        assert normalize_brand_name("SONY CO.") == "SONY"
        assert normalize_brand_name("ABC LTD") == "ABC"
        assert normalize_brand_name("XYZ INC.") == "XYZ"

    def test_uppercase_conversion(self):
        """Test uppercase conversion"""
        assert normalize_brand_name("nippon paint") == "NIPPON"

    def test_preserve_simple_brand(self):
        """Test that simple brands are preserved"""
        assert normalize_brand_name("ISON") == "ISON"

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert normalize_brand_name(None) is None
        assert normalize_brand_name("") == ""


class TestEdgeCases:
    """Test edge cases and error handling"""

    def test_special_characters_only(self):
        """Test text with only special characters"""
        result = normalize_product_name("!@#$%^&*()", mode='fuzzy')
        # Should not crash, return empty or cleaned string
        assert result is not None

    def test_very_long_text(self):
        """Test very long product names"""
        long_text = "กุญแจลูกปืน " * 100
        result = normalize_product_name(long_text, mode='fuzzy')
        # Should not crash
        assert result is not None

    def test_mixed_thai_english(self):
        """Test mixed Thai and English text"""
        text = "กุญแจ ISON Model 877 ขนาด 40MM"
        result = normalize_product_name(text, mode='fuzzy')
        assert "ISON" in result
        assert "877" in result

    def test_unicode_edge_cases(self):
        """Test Unicode edge cases"""
        # Thai tone marks, vowels
        text = "ก้อน กิ่ง ก็"
        result = normalize_product_name(text, mode='fuzzy')
        # Should handle Thai characters properly
        assert result is not None


class TestIntegrationScenarios:
    """Test realistic integration scenarios"""

    def test_similar_products_different_retailers(self):
        """Test that similar products from different retailers normalize similarly"""
        tw_product = "กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม."
        hp_product = "กุญแจลูกปืน ISON 877 (CP) 40 มม. สีโครม"

        tw_norm = normalize_product_name(tw_product, mode='fuzzy')
        hp_norm = normalize_product_name(hp_product, mode='fuzzy')

        # Both should contain core identifiers
        for norm in [tw_norm, hp_norm]:
            assert "ISON" in norm.upper()
            assert "877" in norm
            # Units should be normalized
            assert "mm" in norm.lower() or "MM" in norm

    def test_different_unit_representations_match(self):
        """Test that different unit representations normalize to same form"""
        text1 = "สินค้า 40 มม"
        text2 = "สินค้า 40 mm"
        text3 = "สินค้า 40 มิลลิเมตร"

        norm1 = normalize_product_name(text1, mode='fuzzy')
        norm2 = normalize_product_name(text2, mode='fuzzy')
        norm3 = normalize_product_name(text3, mode='fuzzy')

        # All should contain normalized "mm"
        assert "mm" in norm1.lower()
        assert "mm" in norm2.lower()
        assert "mm" in norm3.lower()

    def test_promotional_variations(self):
        """Test various promotional text patterns"""
        promotions = [
            "สินค้า (1แถม1) รุ่น ABC",
            "สินค้า BUY1GET1 รุ่น ABC",
            "สินค้า ซื้อ 1 แถม 1 รุ่น ABC",
            "สินค้า โปรโมชั่น รุ่น ABC",
        ]

        results = [normalize_product_name(p, mode='fuzzy') for p in promotions]

        # All should have promotional text removed
        for result in results:
            assert "1แถม1" not in result
            assert "BUY1GET1" not in result.upper()
            assert "ABC" in result  # Core model should remain


class TestComprehensiveUnitNormalization:
    """Comprehensive unit normalization tests covering 50+ test cases"""

    # ========================================================================
    # LENGTH UNITS (10 tests)
    # ========================================================================

    def test_thai_millimeters(self):
        """Test Thai millimeter variations"""
        assert "40mm" in normalize_units_comprehensive("40มม")
        assert "40mm" in normalize_units_comprehensive("40มม.")
        assert "40mm" in normalize_units_comprehensive("40 มม")
        assert "40mm" in normalize_units_comprehensive("40 มม.")
        assert "40mm" in normalize_units_comprehensive("40มิลลิเมตร")

    def test_english_millimeters(self):
        """Test English millimeter variations"""
        assert "40mm" in normalize_units_comprehensive("40MM")
        assert "40mm" in normalize_units_comprehensive("40MM.")
        assert "40mm" in normalize_units_comprehensive("40Mm")
        assert "40mm" in normalize_units_comprehensive("40 mm")
        assert "40mm" in normalize_units_comprehensive("40 MM.")

    def test_thai_centimeters(self):
        """Test Thai centimeter variations"""
        assert "50cm" in normalize_units_comprehensive("50ซม")
        assert "50cm" in normalize_units_comprehensive("50ซม.")
        assert "50cm" in normalize_units_comprehensive("50 ซม")
        assert "50cm" in normalize_units_comprehensive("50เซนติเมตร")

    def test_english_centimeters(self):
        """Test English centimeter variations"""
        assert "50cm" in normalize_units_comprehensive("50CM")
        assert "50cm" in normalize_units_comprehensive("50CM.")
        assert "50cm" in normalize_units_comprehensive("50Cm")
        assert "50cm" in normalize_units_comprehensive("50 cm")

    def test_thai_meters(self):
        """Test Thai meter variations"""
        assert "1.5 m" in normalize_units_comprehensive("1.5เมตร")
        assert "1.5 m" in normalize_units_comprehensive("1.5 เมตร")
        assert "1.5 m" in normalize_units_comprehensive("1.5ม")
        assert "1.5 m" in normalize_units_comprehensive("1.5ม.")
        assert "1.5 m" in normalize_units_comprehensive("1.5เม")

    def test_english_meters(self):
        """Test English meter variations"""
        # Note: Single 'M' can be ambiguous, testing with context
        result = normalize_units_comprehensive("1.5 M")
        assert "m" in result.lower()

    def test_thai_inches(self):
        """Test Thai inch variations"""
        assert "10 inch" in normalize_units_comprehensive("10นิ้ว")
        assert "10 inch" in normalize_units_comprehensive("10 นิ้ว")

    def test_english_inches(self):
        """Test English inch variations"""
        assert "10 inch" in normalize_units_comprehensive("10inch")
        assert "10 inch" in normalize_units_comprehensive("10 inch")
        assert "10 inch" in normalize_units_comprehensive("10IN")
        assert "10 inch" in normalize_units_comprehensive("10 IN")
        assert '10 inch' in normalize_units_comprehensive('10"')

    def test_feet(self):
        """Test feet variations"""
        assert "6 ft" in normalize_units_comprehensive("6ฟุต")
        assert "6 ft" in normalize_units_comprehensive("6 ฟุต")
        assert "6 ft" in normalize_units_comprehensive("6feet")
        assert "6 ft" in normalize_units_comprehensive("6FT")
        assert "6 ft" in normalize_units_comprehensive("6 ft")

    def test_mixed_length_units(self):
        """Test mixed Thai/English length units"""
        result = normalize_units_comprehensive("40 มม. / 1.5 inch")
        assert "mm" in result
        assert "inch" in result

    # ========================================================================
    # WEIGHT UNITS (8 tests)
    # ========================================================================

    def test_thai_kilograms(self):
        """Test Thai kilogram variations"""
        assert "5 kg" in normalize_units_comprehensive("5กก")
        assert "5 kg" in normalize_units_comprehensive("5กก.")
        assert "5 kg" in normalize_units_comprehensive("5 กก")
        assert "5 kg" in normalize_units_comprehensive("5กิโลกรัม")

    def test_english_kilograms(self):
        """Test English kilogram variations"""
        assert "5 kg" in normalize_units_comprehensive("5KG")
        assert "5 kg" in normalize_units_comprehensive("5Kg")
        assert "5 kg" in normalize_units_comprehensive("5kG")
        assert "5 kg" in normalize_units_comprehensive("5 kg")

    def test_thai_grams(self):
        """Test Thai gram variations"""
        assert "100g" in normalize_units_comprehensive("100กรัม")
        assert "100g" in normalize_units_comprehensive("100กร")
        assert "100g" in normalize_units_comprehensive("100ก.")

    def test_english_grams(self):
        """Test English gram variations"""
        result = normalize_units_comprehensive("100G")
        assert "g" in result.lower()
        assert "100g" in normalize_units_comprehensive("100gr")
        assert "100g" in normalize_units_comprehensive("100GR")

    def test_tons(self):
        """Test ton variations"""
        assert "2 ton" in normalize_units_comprehensive("2ตัน")
        assert "2 ton" in normalize_units_comprehensive("2TON")
        assert "2 ton" in normalize_units_comprehensive("2Ton")

    def test_decimal_weights(self):
        """Test decimal weight values"""
        assert "2.5 kg" in normalize_units_comprehensive("2.5กก")
        assert "150.5g" in normalize_units_comprehensive("150.5กรัม")

    def test_weight_with_dots(self):
        """Test weights with dots"""
        assert "5 kg" in normalize_units_comprehensive("5กก.")
        assert "100g" in normalize_units_comprehensive("100กร.")

    def test_mixed_weight_units(self):
        """Test mixed weight units"""
        result = normalize_units_comprehensive("5 kg / 100 กรัม")
        assert "kg" in result
        assert "g" in result

    # ========================================================================
    # VOLUME UNITS (10 tests)
    # ========================================================================

    def test_thai_liters(self):
        """Test Thai liter variations"""
        assert "2 L" in normalize_units_comprehensive("2ลิตร")
        assert "2 L" in normalize_units_comprehensive("2 ลิตร")
        assert "2 L" in normalize_units_comprehensive("2ล")
        assert "2 L" in normalize_units_comprehensive("2ล.")

    def test_english_liters(self):
        """Test English liter variations"""
        result = normalize_units_comprehensive("2L")
        assert "L" in result
        assert "2 L" in normalize_units_comprehensive("2 litre")
        assert "2 L" in normalize_units_comprehensive("2liter")

    def test_thai_milliliters(self):
        """Test Thai milliliter variations"""
        assert "500ml" in normalize_units_comprehensive("500มล")
        assert "500ml" in normalize_units_comprehensive("500มล.")
        assert "500ml" in normalize_units_comprehensive("500 มล")
        assert "500ml" in normalize_units_comprehensive("500มิลลิลิตร")

    def test_english_milliliters(self):
        """Test English milliliter variations"""
        assert "500ml" in normalize_units_comprehensive("500ML")
        assert "500ml" in normalize_units_comprehensive("500Ml")
        assert "500ml" in normalize_units_comprehensive("500mL")
        assert "500ml" in normalize_units_comprehensive("500 ml")

    def test_thai_gallons(self):
        """Test Thai gallon variations"""
        assert "1gal" in normalize_units_comprehensive("1แกลลอน")
        assert "1gal" in normalize_units_comprehensive("1 แกลลอน")
        assert "1gal" in normalize_units_comprehensive("1แกลอน")

    def test_english_gallons(self):
        """Test English gallon variations"""
        assert "1gal" in normalize_units_comprehensive("1gallon")
        assert "1gal" in normalize_units_comprehensive("1GAL")
        assert "1gal" in normalize_units_comprehensive("1Gal")

    def test_cubic_centimeters(self):
        """Test cubic centimeter (cc) variations"""
        assert "250cc" in normalize_units_comprehensive("250ซีซี")
        assert "250cc" in normalize_units_comprehensive("250CC")
        assert "250cc" in normalize_units_comprehensive("250Cc")

    def test_decimal_volumes(self):
        """Test decimal volume values"""
        assert "2.75 L" in normalize_units_comprehensive("2.75ลิตร")
        assert "750.5ml" in normalize_units_comprehensive("750.5มล")

    def test_volume_with_dots(self):
        """Test volumes with dots"""
        assert "500ml" in normalize_units_comprehensive("500มล.")
        assert "2 L" in normalize_units_comprehensive("2ล.")

    def test_mixed_volume_units(self):
        """Test mixed volume units"""
        result = normalize_units_comprehensive("2 L / 500 มล")
        assert "L" in result
        assert "ml" in result

    # ========================================================================
    # ELECTRICAL UNITS (12 tests)
    # ========================================================================

    def test_thai_watts(self):
        """Test Thai watt variations"""
        assert "1000W" in normalize_units_comprehensive("1000วัตต์")
        assert "1000W" in normalize_units_comprehensive("1000 วัตต์")

    def test_english_watts(self):
        """Test English watt variations"""
        result = normalize_units_comprehensive("1000W")
        assert "W" in result
        assert "1000W" in normalize_units_comprehensive("1000watt")
        assert "1000W" in normalize_units_comprehensive("1000WATT")
        assert "1000W" in normalize_units_comprehensive("1000Watt")

    def test_kilowatts(self):
        """Test kilowatt variations"""
        assert "2kW" in normalize_units_comprehensive("2กิโลวัตต์")
        assert "2kW" in normalize_units_comprehensive("2KW")
        assert "2kW" in normalize_units_comprehensive("2kw")
        assert "2kW" in normalize_units_comprehensive("2Kw")

    def test_thai_volts(self):
        """Test Thai volt variations"""
        assert "220V" in normalize_units_comprehensive("220โวลต์")
        assert "220V" in normalize_units_comprehensive("220 โวลต์")

    def test_english_volts(self):
        """Test English volt variations"""
        result = normalize_units_comprehensive("220V")
        assert "V" in result
        assert "220V" in normalize_units_comprehensive("220volt")
        assert "220V" in normalize_units_comprehensive("220VOLT")

    def test_thai_amperes(self):
        """Test Thai ampere variations"""
        assert "10A" in normalize_units_comprehensive("10แอมป์")
        assert "10A" in normalize_units_comprehensive("10 แอมป์")

    def test_english_amperes(self):
        """Test English ampere variations"""
        result = normalize_units_comprehensive("10A")
        assert "A" in result
        assert "10A" in normalize_units_comprehensive("10amp")
        assert "10A" in normalize_units_comprehensive("10AMP")

    def test_ampere_hours(self):
        """Test ampere-hour variations"""
        assert "10A" in normalize_units_comprehensive("10Ah")
        assert "10A" in normalize_units_comprehensive("10AH")
        assert "10A" in normalize_units_comprehensive("10ah")

    def test_btu(self):
        """Test BTU variations"""
        assert "12000BTU" in normalize_units_comprehensive("12000บีทียู")
        assert "12000BTU" in normalize_units_comprehensive("12000BTU")
        assert "12000BTU" in normalize_units_comprehensive("12000btu")
        assert "12000BTU" in normalize_units_comprehensive("12000Btu")

    def test_lumens(self):
        """Test lumen variations"""
        assert "800lm" in normalize_units_comprehensive("800ลูเมน")
        assert "800lm" in normalize_units_comprehensive("800lumen")
        assert "800lm" in normalize_units_comprehensive("800LM")

    def test_hertz(self):
        """Test hertz variations"""
        assert "50Hz" in normalize_units_comprehensive("50เฮิร์ตซ์")
        assert "50Hz" in normalize_units_comprehensive("50HZ")
        assert "50Hz" in normalize_units_comprehensive("50hz")

    def test_mixed_electrical_units(self):
        """Test mixed electrical units"""
        result = normalize_units_comprehensive("220 โวลต์ 1000 วัตต์")
        assert "V" in result
        assert "W" in result

    # ========================================================================
    # OTHER UNITS (10 tests)
    # ========================================================================

    def test_horsepower(self):
        """Test horsepower variations"""
        assert "2HP" in normalize_units_comprehensive("2แรงม้า")
        assert "2HP" in normalize_units_comprehensive("2HP")
        assert "2HP" in normalize_units_comprehensive("2hp")
        assert "2HP" in normalize_units_comprehensive("2Hp")
        assert "2HP" in normalize_units_comprehensive("2horsepower")

    def test_temperature(self):
        """Test temperature (Celsius) variations"""
        assert "25C" in normalize_units_comprehensive("25องศา")
        assert "25C" in normalize_units_comprehensive("25องศาเซลเซียส")
        assert "25C" in normalize_units_comprehensive("25°C")
        assert "25C" in normalize_units_comprehensive("25celsius")

    def test_pressure_bar(self):
        """Test bar (pressure) variations"""
        assert "5bar" in normalize_units_comprehensive("5บาร์")
        assert "5bar" in normalize_units_comprehensive("5BAR")
        assert "5bar" in normalize_units_comprehensive("5Bar")

    def test_gsm(self):
        """Test GSM (paper/fabric density) variations"""
        assert "80GSM" in normalize_units_comprehensive("80GSM")
        assert "80GSM" in normalize_units_comprehensive("80gsm")
        assert "80GSM" in normalize_units_comprehensive("80Gsm")

    def test_square_millimeters(self):
        """Test square millimeter variations"""
        assert "sqmm" in normalize_units_comprehensive("2.5ตร.มม")
        assert "sqmm" in normalize_units_comprehensive("2.5Sqmm")
        assert "sqmm" in normalize_units_comprehensive("2.5sqmm")
        assert "sqmm" in normalize_units_comprehensive("2.5sq.mm")

    def test_dimension_separator_x(self):
        """Test dimension separator 'x' normalization"""
        result = normalize_units_comprehensive("40mmx50cm")
        assert "40mm x 50cm" in result or ("40mm" in result and "50cm" in result and " x " in result)

    def test_dimension_separator_multiply(self):
        """Test dimension separator '×' normalization"""
        result = normalize_units_comprehensive("40mm×50cm")
        assert "40mm" in result and "50cm" in result

    def test_dimension_separator_asterisk(self):
        """Test dimension separator '*' normalization"""
        result = normalize_units_comprehensive("40mm*50cm")
        assert "40mm" in result and "50cm" in result

    def test_dimension_separator_capital_x(self):
        """Test dimension separator 'X' normalization"""
        result = normalize_units_comprehensive("40mmX50cm")
        assert "40mm" in result and "50cm" in result

    def test_no_units(self):
        """Test text with no units"""
        text = "กุญแจลูกปืน ISON Model ABC"
        result = normalize_units_comprehensive(text)
        # Should preserve original text
        assert "ISON" in result

    # ========================================================================
    # EDGE CASES (10+ tests)
    # ========================================================================

    def test_multiple_units_same_text(self):
        """Test multiple units in same text"""
        result = normalize_units_comprehensive("40mm x 50cm x 1.5m")
        assert "mm" in result
        assert "cm" in result
        assert "m" in result

    def test_no_spaces_between_units(self):
        """Test units without spaces"""
        result = normalize_units_comprehensive("40มม.x50ซม.")
        assert "mm" in result
        assert "cm" in result

    def test_decimal_values(self):
        """Test decimal numeric values"""
        assert "1.5m" in normalize_units_comprehensive("1.5เมตร")
        assert "2.75 L" in normalize_units_comprehensive("2.75ลิตร")
        assert "150.5g" in normalize_units_comprehensive("150.5กรัม")

    def test_mixed_thai_english(self):
        """Test mixed Thai/English units"""
        result = normalize_units_comprehensive("40 มม. / 1.5 inch")
        assert "mm" in result
        assert "inch" in result

    def test_case_variations(self):
        """Test various case combinations"""
        assert "mm" in normalize_units_comprehensive("40MM").lower()
        assert "mm" in normalize_units_comprehensive("40mm").lower()
        assert "mm" in normalize_units_comprehensive("40Mm").lower()

    def test_dots_presence_absence(self):
        """Test with and without dots"""
        assert "mm" in normalize_units_comprehensive("40มม")
        assert "mm" in normalize_units_comprehensive("40มม.")
        assert "mm" in normalize_units_comprehensive("40mm")
        assert "mm" in normalize_units_comprehensive("40mm.")

    def test_separators_with_units(self):
        """Test dimension separators with different units"""
        result = normalize_units_comprehensive("100mm*200mm")
        assert "100mm" in result and "200mm" in result
        result = normalize_units_comprehensive("40mm x 50cm")
        assert "40mm" in result and "50cm" in result

    def test_empty_string(self):
        """Test empty string handling"""
        assert normalize_units_comprehensive("") == ""

    def test_none_input(self):
        """Test None input handling"""
        assert normalize_units_comprehensive(None) is None

    def test_real_product_name(self):
        """Test with real product name from requirements"""
        # ISON 877 40มม. vs ISON 877 40 มม. vs ISON 877 40MM
        text1 = "ISON 877 40มม."
        text2 = "ISON 877 40 มม."
        text3 = "ISON 877 40MM"

        norm1 = normalize_units_comprehensive(text1)
        norm2 = normalize_units_comprehensive(text2)
        norm3 = normalize_units_comprehensive(text3)

        # All should have 'mm' in normalized form
        for norm in [norm1, norm2, norm3]:
            assert "mm" in norm.lower()


class TestExtractUnitSpecifications:
    """Test unit extraction function"""

    def test_single_unit_extraction(self):
        """Test extracting a single unit"""
        specs = extract_unit_specifications("ISON 877 40มม.")
        assert len(specs) >= 1
        # Find the mm spec
        mm_specs = [s for s in specs if s['unit'] == 'mm']
        assert len(mm_specs) == 1
        assert mm_specs[0]['value'] == 40.0
        assert mm_specs[0]['category'] == 'length'

    def test_multiple_units_extraction(self):
        """Test extracting multiple units"""
        specs = extract_unit_specifications("40mm x 50cm x 1.5m")
        assert len(specs) == 3
        # Check units are extracted
        units = [s['unit'] for s in specs]
        assert 'mm' in units
        assert 'cm' in units
        assert 'm' in units

    def test_thai_units_extraction(self):
        """Test extracting Thai units"""
        specs = extract_unit_specifications("10 นิ้ว")
        assert len(specs) >= 1
        inch_specs = [s for s in specs if s['unit'] == 'inch']
        assert len(inch_specs) == 1
        assert inch_specs[0]['value'] == 10.0
        assert inch_specs[0]['original_unit'] == 'นิ้ว'

    def test_units_without_spaces(self):
        """Test units without spaces"""
        specs = extract_unit_specifications("40มม.")
        assert len(specs) >= 1
        mm_specs = [s for s in specs if s['unit'] == 'mm']
        assert len(mm_specs) == 1
        assert mm_specs[0]['value'] == 40.0

    def test_decimal_values_extraction(self):
        """Test extracting decimal values"""
        specs = extract_unit_specifications("1.5m")
        assert len(specs) >= 1
        m_specs = [s for s in specs if s['unit'] == 'm']
        assert len(m_specs) == 1
        assert m_specs[0]['value'] == 1.5

    def test_empty_string(self):
        """Test empty string returns empty list"""
        specs = extract_unit_specifications("")
        assert specs == []

    def test_none_input(self):
        """Test None input returns empty list"""
        specs = extract_unit_specifications(None)
        assert specs == []

    def test_no_units(self):
        """Test text with no units"""
        specs = extract_unit_specifications("Product Name ABC")
        # Might extract model numbers as units, so just check it doesn't crash
        assert isinstance(specs, list)

    def test_category_assignment(self):
        """Test category is correctly assigned"""
        specs = extract_unit_specifications("40mm 5kg 2L 220V")
        categories = {s['unit']: s['category'] for s in specs}
        if 'mm' in categories:
            assert categories['mm'] == 'length'
        if 'kg' in categories:
            assert categories['kg'] == 'weight'
        if 'L' in categories:
            assert categories['L'] == 'volume'
        if 'V' in categories:
            assert categories['V'] == 'electrical'

    def test_position_tracking(self):
        """Test position is tracked correctly"""
        specs = extract_unit_specifications("Product 40mm name")
        assert len(specs) >= 1
        # Position should be > 0 (after "Product ")
        mm_specs = [s for s in specs if s['unit'] == 'mm']
        if mm_specs:
            assert mm_specs[0]['position'] > 0

    def test_normalized_format(self):
        """Test normalized field format"""
        specs = extract_unit_specifications("40มม.")
        mm_specs = [s for s in specs if s['unit'] == 'mm']
        if mm_specs:
            assert mm_specs[0]['normalized'] == '40mm'


class TestIntegrationScenariosExtended:
    """Extended integration tests for comprehensive unit normalization"""

    def test_comprehensive_unit_matching(self):
        """Test ISON 877 variations normalize to same form"""
        test_cases = [
            "ISON 877 40มม.",
            "ISON 877 40 มม.",
            "ISON 877 40MM",
            "ISON 877 40 mm.",
        ]

        results = [normalize_units_comprehensive(text) for text in test_cases]

        # All should contain 'mm' (case-insensitive)
        for result in results:
            assert "mm" in result.lower()

    def test_multiple_unit_normalization(self):
        """Test multiple units normalize correctly"""
        text = "40mm x 50cm x 1.5m"
        result = normalize_units_comprehensive(text)

        # All units should be present
        assert "mm" in result.lower()
        assert "cm" in result.lower()
        assert "m" in result.lower()

    def test_electrical_unit_variations(self):
        """Test electrical unit variations normalize correctly"""
        test_cases = [
            ("220 โวลต์", "V"),
            ("220V", "V"),
            ("220 volt", "V"),
            ("1000 วัตต์", "W"),
            ("1000W", "W"),
            ("1000 watt", "W"),
        ]

        for text, expected_unit in test_cases:
            result = normalize_units_comprehensive(text)
            assert expected_unit in result


class TestEnhancedPromotionalText:
    """Test enhanced promotional text removal with new keywords"""

    def test_remove_thai_authentic_keyword(self):
        """Test removal of ของแท้ (authentic) keyword"""
        assert remove_promotional_text("สินค้า ของแท้ รุ่น ABC") == "สินค้า  รุ่น ABC"
        assert remove_promotional_text("คีม ของแท้ ISON") == "คีม  ISON"

    def test_remove_thai_fast_shipping(self):
        """Test removal of ส่งไว (fast shipping) keyword"""
        assert remove_promotional_text("สินค้า ส่งไว รุ่น ABC") == "สินค้า  รุ่น ABC"
        assert remove_promotional_text("คีม ส่งไว 24 ชม.") == "คีม  24 ชม."

    def test_remove_thai_free_keyword(self):
        """Test removal of ฟรี (free) keyword"""
        assert remove_promotional_text("สินค้า ฟรี รุ่น ABC") == "สินค้า  รุ่น ABC"
        assert remove_promotional_text("จัดส่งฟรี รุ่น 877") == " รุ่น 877"

    def test_remove_thai_free_shipping(self):
        """Test removal of จัดส่งฟรี (free shipping) keyword"""
        assert remove_promotional_text("สินค้า จัดส่งฟรี รุ่น ABC") == "สินค้า  รุ่น ABC"

    def test_remove_english_authentic(self):
        """Test removal of AUTHENTIC and GENUINE keywords"""
        assert remove_promotional_text("Product AUTHENTIC Model XYZ") == "Product  Model XYZ"
        assert remove_promotional_text("Product GENUINE Model XYZ") == "Product  Model XYZ"

    def test_remove_english_shipping_keywords(self):
        """Test removal of English shipping keywords"""
        assert remove_promotional_text("Product FREE SHIPPING Model XYZ") == "Product  Model XYZ"
        assert remove_promotional_text("Product FAST SHIPPING Model XYZ") == "Product  Model XYZ"

    def test_combined_promotional_keywords(self):
        """Test removal of multiple promotional keywords together"""
        assert remove_promotional_text("สินค้า ของแท้ ส่งไว ฟรี รุ่น ABC") == "สินค้า    รุ่น ABC"
        assert remove_promotional_text("Product AUTHENTIC FREE SHIPPING Model XYZ") == "Product   Model XYZ"


class TestThaiCharNormalization:
    """Test Thai character normalization"""

    def test_normalize_lock_variations(self):
        """Test normalization of ล๊อค → ล็อก variations"""
        assert normalize_thai_chars("ล๊อค") == "ล็อก"
        assert normalize_thai_chars("ล๊อก") == "ล็อก"
        assert normalize_thai_chars("คีมล๊อคปากตรง") == "คีมล็อกปากตรง"

    def test_unicode_nfc_normalization(self):
        """Test Unicode NFC normalization"""
        # Test that Unicode combining characters are normalized
        text = "test"  # Normal text
        result = normalize_thai_chars(text)
        assert result == text

    def test_preserve_normal_thai_text(self):
        """Test that normal Thai text is preserved"""
        texts = [
            "คีมปากตรง",
            "กุญแจลูกปืน",
            "สินค้า รุ่น ABC",
            "ISON 877 CP 40MM",
        ]
        for text in texts:
            # Should normalize but preserve the text (except for known variations)
            result = normalize_thai_chars(text)
            assert len(result) > 0

    def test_none_and_empty(self):
        """Test None and empty string handling"""
        assert normalize_thai_chars(None) is None
        assert normalize_thai_chars("") == ""

    def test_integration_with_product_name_normalization(self):
        """Test that Thai char normalization is integrated into normalize_product_name"""
        result = normalize_product_name("คีมล๊อคปากตรง ISON")
        # Should normalize the Thai characters
        assert "ล็อก" in result or "ล๊อค" not in result


class TestEnhancedModelExtraction:
    """Test enhanced model number extraction and normalization"""

    def test_normalize_trailing_dashes(self):
        """Test removal of trailing dashes from model numbers"""
        assert normalize_model_number("877-") == "877"
        assert normalize_model_number("877C-") == "877C"
        assert normalize_model_number("877--") == "877"

    def test_normalize_model_with_space(self):
        """Test normalization of model numbers with spaces"""
        assert normalize_model_number("877 C") == "877C"
        assert normalize_model_number("877 CP") == "877CP"
        assert normalize_model_number("877 CP 40") == "877CP40"

    def test_extract_model_variations(self):
        """Test extraction of model number variations"""
        # Should extract "877" from all these variations
        test_cases = [
            "ISON 877",
            "ISON 877-",
            "ISON 877C-",
            "ISON 877 CP",
        ]
        for text in test_cases:
            models = extract_model_number_patterns(text)
            assert len(models) > 0
            # Should have "877" or a variation in the extracted models
            assert any("877" in m for m in models)

    def test_extract_best_model_number(self):
        """Test extraction of single best model number"""
        # Test with Thai marker
        assert extract_model_number("ISON รุ่น 877") == "877"
        assert extract_model_number("ISON รุ่น 877-") == "877"
        assert extract_model_number("ISON รุ่น 877 CP") == "877CP"

        # Test with English marker
        assert extract_model_number("ISON Model 877") == "877"
        assert extract_model_number("ISON model 877 CP") == "877CP"

        # Test without marker (should return longest/most specific)
        result = extract_model_number("ISON 877 CP 40MM")
        assert result is not None
        assert "877" in result

    def test_extract_model_number_returns_none(self):
        """Test that extract_model_number returns None when no model found"""
        assert extract_model_number("Just some text") is None
        assert extract_model_number("No model here") is None
        assert extract_model_number("") is None
        assert extract_model_number(None) is None


class TestUnitSpacingNormalization:
    """Test unit spacing and period normalization"""

    def test_normalize_thai_unit_spacing(self):
        """Test normalization of Thai units with various spacing"""
        test_cases = [
            ("5 กก.", "5kg"),
            ("5กก", "5kg"),
            ("5 กก", "5kg"),
            ("5กก.", "5kg"),
        ]
        for text, expected in test_cases:
            result = normalize_units_comprehensive(text)
            assert expected in result

    def test_normalize_english_unit_spacing(self):
        """Test normalization of English units with various spacing"""
        test_cases = [
            ("40 mm", "40mm"),
            ("40mm", "40mm"),
            ("40 MM", "40mm"),
            ("40MM", "40mm"),
        ]
        for text, expected in test_cases:
            result = normalize_units_comprehensive(text)
            assert expected.lower() in result.lower()

    def test_normalize_mixed_units_spacing(self):
        """Test normalization of mixed Thai and English units"""
        test_cases = [
            ("5 กก. 40 มม.", "5kg 40mm"),
            ("5กก 40มม", "5kg 40mm"),
            ("5 kg 40 mm", "5kg 40mm"),
        ]
        for text, expected in test_cases:
            result = normalize_units_comprehensive(text)
            # Check both units are present without spaces between number and unit
            assert "kg" in result and "mm" in result

    def test_dimension_separator_spacing_preserved(self):
        """Test that dimension separators maintain proper spacing"""
        test_cases = [
            ("40mmx50cm", "40mm x 50cm"),
            ("40mm×50cm", "40mm x 50cm"),
            ("40mm*50cm", "40mm x 50cm"),
            ("40mm x 50cm", "40mm x 50cm"),
        ]
        for text, expected in test_cases:
            result = normalize_units_comprehensive(text)
            assert " x " in result

    def test_no_space_between_number_and_unit(self):
        """Test that final output has no space between number and unit"""
        inputs = ["5 กก.", "40 mm", "220 V", "1000 W"]
        for text in inputs:
            result = normalize_units_comprehensive(text)
            # Check no pattern like "digit space unit" exists
            import re
            # After normalization, should have patterns like "5kg", "40mm", not "5 kg", "40 mm"
            assert not re.search(r'\d\s+(?:kg|mm|cm|m|V|W|A)\b', result)


class TestConvenienceAliases:
    """Test convenience function aliases"""

    def test_remove_promo_text_alias(self):
        """Test that remove_promo_text is an alias for remove_promotional_text"""
        text = "สินค้า (1แถม1) รุ่น ABC"
        assert remove_promo_text(text) == remove_promotional_text(text)

    def test_normalize_units_alias(self):
        """Test that normalize_units is an alias for normalize_units_comprehensive"""
        text = "40 มม. x 50 ซม."
        assert normalize_units(text) == normalize_units_comprehensive(text)

    def test_aliases_are_functions(self):
        """Test that aliases are callable functions"""
        assert callable(remove_promo_text)
        assert callable(normalize_units)
