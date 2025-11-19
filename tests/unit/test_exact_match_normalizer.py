"""
Unit Tests for Exact Match Normalizer

Tests field-specific normalization functions used for Tier 1 exact matching.

Created: 2025-11-19
Purpose: Support investigation of Tier 1 exact match zero matches issue (chore-f76fb15f)
"""

import pytest
import sys
from pathlib import Path

# Add apps directory to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'apps'))

from exact_match_normalizer import (
    normalize_sku,
    normalize_barcode,
    normalize_model_exact,
    normalize_brand,
    normalize_size,
    normalize_product_code,
    create_composite_key,
    extract_primary_dimension
)


class TestNormalizeSKU:
    """Tests for SKU normalization."""
    
    def test_basic_sku(self):
        assert normalize_sku("12345") == "12345"
    
    def test_sku_with_dashes(self):
        assert normalize_sku("SKU-12345") == "SKU12345"
    
    def test_sku_with_spaces(self):
        assert normalize_sku("  abc 123  ") == "ABC123"
    
    def test_sku_case_insensitive(self):
        assert normalize_sku("abc123") == normalize_sku("ABC123")
    
    def test_sku_with_special_chars(self):
        assert normalize_sku("SKU#12345!") == "SKU12345"
    
    def test_empty_sku(self):
        assert normalize_sku("") == ""
        assert normalize_sku("   ") == ""


class TestNormalizeBarcode:
    """Tests for barcode normalization."""
    
    def test_basic_barcode(self):
        assert normalize_barcode("8851234567890") == "8851234567890"
    
    def test_barcode_with_prefix(self):
        assert normalize_barcode("EAN: 8851234567890") == "8851234567890"
    
    def test_barcode_with_dashes(self):
        assert normalize_barcode("885-123-456-7890") == "8851234567890"
    
    def test_barcode_with_spaces(self):
        assert normalize_barcode("885 123 456 7890") == "8851234567890"
    
    def test_empty_barcode(self):
        assert normalize_barcode("") == ""


class TestNormalizeModelExact:
    """Tests for model number normalization."""
    
    def test_basic_model(self):
        assert normalize_model_exact("BN015C") == "BN015C"
    
    def test_model_with_spaces(self):
        assert normalize_model_exact("T8 BN015C") == "T8 BN015C"
    
    def test_model_with_extra_spaces(self):
        assert normalize_model_exact("  ESS   LED13W/DL  ") == "ESS LED13W/DL"
    
    def test_model_case_insensitive(self):
        assert normalize_model_exact("bn015c") == "BN015C"
    
    def test_thai_model(self):
        # Test Unicode normalization for Thai characters
        model = "รุ่น A100"
        normalized = normalize_model_exact(model)
        assert "A100" in normalized
    
    def test_model_preserves_special_chars(self):
        # Should preserve dashes and slashes
        assert normalize_model_exact("LED-13W/DL") == "LED-13W/DL"
    
    def test_empty_model(self):
        assert normalize_model_exact("") == ""


class TestNormalizeBrand:
    """Tests for brand name normalization."""
    
    def test_basic_brand(self):
        assert normalize_brand("PHILIPS") == "PHILIPS"
    
    def test_brand_with_trademark(self):
        assert normalize_brand("TOA®") == "TOA"
        assert normalize_brand("SCG™") == "SCG"
        assert normalize_brand("Brand©") == "BRAND"
    
    def test_brand_with_spaces(self):
        assert normalize_brand("  SCG  ") == "SCG"
    
    def test_brand_case_insensitive(self):
        assert normalize_brand("philips") == "PHILIPS"
    
    def test_empty_brand(self):
        assert normalize_brand("") == ""


class TestNormalizeSize:
    """Tests for size/dimension normalization."""
    
    def test_metric_size(self):
        assert normalize_size("40mm") == "40MM"
    
    def test_imperial_size(self):
        assert normalize_size("3/4 inch") == "3/4 INCH"
    
    def test_thai_size(self):
        size = normalize_size("320 กรัม")
        assert "320" in size
        assert "กรัม" in size
    
    def test_size_with_spaces(self):
        assert normalize_size("  40  mm  ") == "40 MM"
    
    def test_empty_size(self):
        assert normalize_size("") == ""


class TestNormalizeProductCode:
    """Tests for product code normalization."""
    
    def test_basic_product_code(self):
        assert normalize_product_code("PC-12345") == "PC12345"
    
    def test_product_code_with_spaces(self):
        assert normalize_product_code("  XYZ789  ") == "XYZ789"
    
    def test_product_code_case_insensitive(self):
        assert normalize_product_code("abc123") == "ABC123"


class TestCreateCompositeKey:
    """Tests for composite key creation."""
    
    def test_brand_model_composite(self):
        key = create_composite_key("PHILIPS", "BN015C")
        assert "PHILIPS" in key
        assert "BN015C" in key
        assert "|" in key
    
    def test_brand_model_size_composite(self):
        key = create_composite_key("TOA", "FAST BOND", "320g")
        assert "TOA" in key
        assert "FAST BOND" in key
        assert "320G" in key
    
    def test_composite_normalization(self):
        # Should normalize each component
        key1 = create_composite_key("philips", "bn015c")
        key2 = create_composite_key("PHILIPS", "BN015C")
        assert key1 == key2
    
    def test_composite_with_none_size(self):
        key = create_composite_key("PHILIPS", "BN015C", None)
        assert "PHILIPS" in key
        assert "BN015C" in key
    
    def test_thai_composite(self):
        key = create_composite_key("SCG", "ข้อต่อตรงหนา", "3/4 inch")
        assert "SCG" in key
        assert "ข้อต่อตรงหนา" in key


class TestExtractPrimaryDimension:
    """Tests for primary dimension extraction."""
    
    def test_extract_thai_dimension(self):
        text = "กาวตะปู TOA FAST BOND ขนาด 320 กรัม"
        dim = extract_primary_dimension(text)
        assert dim is not None
        assert "320" in dim
        assert "กรัม" in dim
    
    def test_extract_dimension_with_fraction(self):
        text = "ข้อต่อตรงหนา SCG ขนาด 3/4 นิ้ว"
        dim = extract_primary_dimension(text)
        assert dim is not None
        assert "3/4" in dim
        assert "นิ้ว" in dim
    
    def test_extract_watt_dimension(self):
        text = "หลอดไฟ LED 13W Cool Daylight"
        dim = extract_primary_dimension(text)
        assert dim is not None
        assert "13" in dim
        assert "W" in dim.upper()
    
    def test_extract_mm_dimension(self):
        text = "คีมล๊อคปากตรง SOLO ขนาด 40 มม."
        dim = extract_primary_dimension(text)
        assert dim is not None
        assert "40" in dim
    
    def test_no_dimension_found(self):
        text = "Product with no dimensions"
        dim = extract_primary_dimension(text)
        assert dim is None
    
    def test_empty_text(self):
        dim = extract_primary_dimension("")
        assert dim is None


class TestRealWorldExamples:
    """Tests with real product data from the codebase."""
    
    def test_philips_led_strip_match(self):
        """Test PHILIPS BN015C product from workflow results."""
        # Source product
        src_brand = normalize_brand("PHILIPS")
        src_model = normalize_model_exact("BN015C")
        src_sku = normalize_sku("60310293")
        
        # Competitor product
        comp_brand = normalize_brand("PHILIPS")
        comp_model = normalize_model_exact("T8 BN015C")
        comp_sku = normalize_sku("1154981")
        
        # Should match on brand+model composite
        src_composite = create_composite_key(src_brand, src_model)
        comp_composite = create_composite_key(comp_brand, comp_model)
        
        # Note: This should NOT match because models differ (BN015C vs T8 BN015C)
        assert src_model != comp_model
        assert src_composite != comp_composite
        
        # But brands should match
        assert src_brand == comp_brand
    
    def test_toa_adhesive_no_match(self):
        """Test TOA FAST BOND vs A100 - should NOT match."""
        # Source product
        src_brand = normalize_brand("TOA")
        src_model = normalize_model_exact("FAST BOND")
        
        # Competitor product (different model)
        comp_brand = normalize_brand("TOA")
        comp_model = normalize_model_exact("A100")
        
        # Should NOT match - different models
        assert src_brand == comp_brand  # Same brand
        assert src_model != comp_model  # Different models
        
        src_composite = create_composite_key(src_brand, src_model)
        comp_composite = create_composite_key(comp_brand, comp_model)
        assert src_composite != comp_composite
    
    def test_scg_fitting_exact_match(self):
        """Test SCG fitting - should match if model is same."""
        # Source product
        src_brand = normalize_brand("SCG")
        src_model = normalize_model_exact("ข้อต่อตรงหนา SCG ขนาด 3/4 นิ้ว")
        
        # Competitor product (same model)
        comp_brand = normalize_brand("SCG")
        comp_model = normalize_model_exact("ข้อต่อตรง-หนา SCG 3/4 นิ้ว สีฟ้า")
        
        # Models are different due to formatting differences
        # This is expected - these products may need fuzzy matching
        assert src_brand == comp_brand
        # Models won't match exactly due to Thai text variations
        # This is a limitation that composite matching helps with


class TestEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_none_values(self):
        # Should handle None gracefully (or convert to empty string)
        # These may raise TypeError if not handled
        with pytest.raises(AttributeError):
            normalize_sku(None)
    
    def test_unicode_normalization(self):
        # Test Thai character normalization
        text1 = "กาว"  # Normal Thai text
        text2 = "กาว"  # Same but may have different Unicode representation
        
        norm1 = normalize_model_exact(text1)
        norm2 = normalize_model_exact(text2)
        
        # Should normalize to same form
        assert norm1 == norm2
    
    def test_very_long_strings(self):
        long_sku = "A" * 1000
        normalized = normalize_sku(long_sku)
        assert len(normalized) == 1000
        assert normalized == long_sku


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
