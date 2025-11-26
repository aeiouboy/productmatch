"""
Unit tests for specification_matcher module.

Tests specification extraction, comparison, and validation logic.
"""

import pytest
from apps.specification_matcher import (
    extract_size_specs,
    extract_pipe_class,
    extract_voltage_specs,
    compare_specifications,
    check_specification_compatibility,
    normalize_dimension_unit,
    get_critical_spec_categories,
)


class TestExtractSizeSpecs:
    """Test specification extraction from product names."""

    def test_extract_mm_dimensions(self):
        """Test extraction of millimeter dimensions."""
        specs = extract_size_specs("ISON 877 CP 40MM")
        assert 'dimensions' in specs
        assert 40.0 in specs['dimensions']
        assert 'MM' in specs.get('units', [])

    def test_extract_thai_mm_dimensions(self):
        """Test extraction of Thai millimeter dimensions."""
        specs = extract_size_specs("ISON 877 CP 40 มม")
        assert 'dimensions' in specs
        assert 40.0 in specs['dimensions']

    def test_extract_inch_dimensions(self):
        """Test extraction of inch dimensions."""
        specs = extract_size_specs("คีมล๊อคปากตรง 10 นิ้ว")
        assert 'dimensions' in specs
        assert 10.0 in specs['dimensions']

    def test_extract_english_inch(self):
        """Test extraction of English inch notation."""
        specs = extract_size_specs("SOLO NO.2000 10 INCH")
        assert 'dimensions' in specs
        assert 10.0 in specs['dimensions']

    def test_extract_multiple_dimensions(self):
        """Test extraction of multiple dimensions (e.g., 10x20x30)."""
        specs = extract_size_specs("กล่อง 10x20x30 CM")
        assert 'dimensions' in specs
        assert len(specs['dimensions']) >= 2  # At least two dimensions

    def test_extract_volume_liters(self):
        """Test extraction of volume in liters."""
        specs = extract_size_specs("สีทาอะครีลิค 5 ลิตร")
        assert 'volume' in specs
        assert specs['volume'] == 5.0
        assert specs.get('volume_unit') == 'L'

    def test_extract_volume_english(self):
        """Test extraction of volume in English notation."""
        specs = extract_size_specs("Paint 17.5 L")
        assert 'volume' in specs
        assert specs['volume'] == 17.5

    def test_extract_voltage(self):
        """Test extraction of voltage specifications."""
        specs = extract_size_specs("สว่านไฟฟ้า 220V")
        assert 'voltage' in specs
        assert specs['voltage'] == '220V'

    def test_extract_voltage_range(self):
        """Test extraction of voltage range."""
        specs = extract_size_specs("Adapter 110-240V")
        assert 'voltage' in specs
        assert specs['voltage'] == '110-240V'
        assert 'voltage_range' in specs
        assert specs['voltage_range'] == (110, 240)

    def test_extract_power(self):
        """Test extraction of power ratings."""
        specs = extract_size_specs("Motor 1500W")
        assert 'power' in specs
        assert '1500W' in specs['power']

    def test_no_specs_found(self):
        """Test products with no extractable specifications."""
        specs = extract_size_specs("Generic Product Name")
        # Should return empty dict or dict with no critical specs
        assert 'dimensions' not in specs or len(specs.get('dimensions', [])) == 0


class TestExtractPipeClass:
    """Test pipe class/grade extraction."""

    def test_extract_class_number(self):
        """Test extraction of pipe class number."""
        class_str = extract_pipe_class("SCG ท่อ PVC Class 5")
        assert class_str == "CLASS 5"

    def test_extract_class_decimal(self):
        """Test extraction of pipe class with decimal."""
        class_str = extract_pipe_class("SCG ท่อ PVC Class 13.5")
        assert class_str == "CLASS 13.5"

    def test_extract_grade(self):
        """Test extraction of grade classification."""
        grade_str = extract_pipe_class("ท่อ GRADE A")
        assert grade_str == "GRADE A"

    def test_extract_type(self):
        """Test extraction of type classification."""
        type_str = extract_pipe_class("Pipe Type II")
        assert type_str == "TYPE II"

    def test_no_class_found(self):
        """Test products without class/grade."""
        class_str = extract_pipe_class("Regular pipe product")
        assert class_str is None


class TestExtractVoltageSpecs:
    """Test voltage specification extraction."""

    def test_extract_standard_voltage(self):
        """Test extraction of standard voltage."""
        voltage = extract_voltage_specs("สว่านไฟฟ้า 220V")
        assert voltage == '220V'

    def test_extract_voltage_range(self):
        """Test extraction of voltage range."""
        voltage = extract_voltage_specs("Adapter 110-240V")
        assert voltage == '110-240V'

    def test_no_voltage_found(self):
        """Test products without voltage specs."""
        voltage = extract_voltage_specs("Hammer")
        assert voltage is None


class TestNormalizeDimensionUnit:
    """Test dimension unit normalization."""

    def test_normalize_mm_to_mm(self):
        """Test MM to MM (no change)."""
        value, unit = normalize_dimension_unit(40, 'MM')
        assert value == 40.0
        assert unit == 'MM'

    def test_normalize_cm_to_mm(self):
        """Test CM to MM conversion."""
        value, unit = normalize_dimension_unit(5, 'CM')
        assert value == 50.0
        assert unit == 'MM'

    def test_normalize_m_to_mm(self):
        """Test M to MM conversion."""
        value, unit = normalize_dimension_unit(1, 'M')
        assert value == 1000.0
        assert unit == 'MM'

    def test_normalize_inch_to_mm(self):
        """Test INCH to MM conversion."""
        value, unit = normalize_dimension_unit(1, 'INCH')
        assert value == 25.4
        assert unit == 'MM'


class TestCompareSpecifications:
    """Test specification comparison logic."""

    def test_same_size_compatible(self):
        """Test that same sizes are compatible."""
        spec1 = extract_size_specs("ISON 877 CP 40MM")
        spec2 = extract_size_specs("ISON 877 CP 40MM")
        spec1['_original_name'] = "ISON 877 CP 40MM"
        spec2['_original_name'] = "ISON 877 CP 40MM"

        compatible, score, reason = compare_specifications(spec1, spec2, 'locks')
        assert compatible is True
        assert score == 1.0
        assert reason == ''

    def test_different_size_incompatible(self):
        """Test that different sizes are incompatible for strict categories."""
        spec1 = extract_size_specs("ISON 877 CP 40MM")
        spec2 = extract_size_specs("ISON 877 CP 50MM")
        spec1['_original_name'] = "ISON 877 CP 40MM"
        spec2['_original_name'] = "ISON 877 CP 50MM"

        compatible, score, reason = compare_specifications(spec1, spec2, 'locks')
        assert compatible is False
        assert score == 0.0
        assert 'Different dimensions' in reason

    def test_thai_english_unit_compatible(self):
        """Test that Thai and English units are normalized and compatible."""
        spec1 = extract_size_specs("คีมล๊อคปากตรง 10 นิ้ว")
        spec2 = extract_size_specs("คีมล็อกปากตรง 10 INCH")
        spec1['_original_name'] = "คีมล๊อคปากตรง 10 นิ้ว"
        spec2['_original_name'] = "คีมล็อกปากตรง 10 INCH"

        compatible, score, reason = compare_specifications(spec1, spec2, 'tools')
        assert compatible is True
        assert score >= 0.9

    def test_different_volumes_incompatible(self):
        """Test that different volumes are incompatible."""
        spec1 = extract_size_specs("สีทาอะครีลิค 5 ลิตร")
        spec2 = extract_size_specs("สีทาอะครีลิค 17.5 ลิตร")
        spec1['_original_name'] = "สีทาอะครีลิค 5 ลิตร"
        spec2['_original_name'] = "สีทาอะครีลิค 17.5 ลิตร"

        compatible, score, reason = compare_specifications(spec1, spec2, 'paint')
        # Paint has 10% tolerance, but 5L vs 17.5L is > 10%
        assert compatible is False
        assert 'Different volumes' in reason

    def test_different_voltage_incompatible(self):
        """Test that different voltages are incompatible."""
        spec1 = extract_size_specs("Motor 220V")
        spec2 = extract_size_specs("Motor 110V")
        spec1['_original_name'] = "Motor 220V"
        spec2['_original_name'] = "Motor 110V"

        compatible, score, reason = compare_specifications(spec1, spec2, 'electronics')
        assert compatible is False
        assert 'voltage' in reason.lower()

    def test_voltage_range_compatible(self):
        """Test that voltage range includes specific voltage."""
        spec1 = extract_size_specs("Adapter 110-240V")
        spec2 = extract_size_specs("Adapter 220V")
        spec1['_original_name'] = "Adapter 110-240V"
        spec2['_original_name'] = "Adapter 220V"

        compatible, score, reason = compare_specifications(spec1, spec2, 'electronics')
        assert compatible is True  # 220V is within 110-240V range

    def test_missing_specs_compatible(self):
        """Test that missing specs are considered compatible (fail-safe)."""
        spec1 = {}
        spec2 = {}
        spec1['_original_name'] = "Product A"
        spec2['_original_name'] = "Product B"

        compatible, score, reason = compare_specifications(spec1, spec2, 'tools')
        assert compatible is True  # No mismatch if no specs
        assert score >= 0.8


class TestCheckSpecificationCompatibility:
    """Test high-level specification compatibility checking."""

    def test_ison_locks_different_sizes_incompatible(self):
        """Test ISON locks with different sizes are incompatible."""
        compatible, score, reason = check_specification_compatibility(
            "ISON 877 CP 40MM",
            "ISON 877 CP 50MM",
            "locks"
        )
        assert compatible is False
        assert '40' in reason and '50' in reason

    def test_ison_locks_same_size_compatible(self):
        """Test ISON locks with same size are compatible."""
        compatible, score, reason = check_specification_compatibility(
            "ISON 877 CP 40MM",
            "ISON 877 CP 40 มม",
            "locks"
        )
        assert compatible is True
        assert score >= 0.9

    def test_scg_pipes_different_classes_incompatible(self):
        """Test SCG pipes with different classes are incompatible."""
        compatible, score, reason = check_specification_compatibility(
            "SCG ท่อ PVC Class 5",
            "SCG ท่อ PVC Class 13.5",
            "pipes"
        )
        assert compatible is False
        assert 'class' in reason.lower()

    def test_paint_different_volumes_incompatible(self):
        """Test paint with significantly different volumes are incompatible."""
        compatible, score, reason = check_specification_compatibility(
            "สีทาอะครีลิค 5 ลิตร",
            "สีทาอะครีลิค 17.5 ลิตร",
            "paint"
        )
        assert compatible is False
        assert 'volume' in reason.lower()

    def test_pliers_same_size_compatible(self):
        """Test pliers with same size in different languages are compatible."""
        compatible, score, reason = check_specification_compatibility(
            "คีมล๊อคปากตรง SOLO รุ่น 2000 ขนาด 10 นิ้ว",
            "คีมล็อกปากตรง SOLO NO.2000 10 INCH",
            "tools"
        )
        assert compatible is True

    def test_no_specs_compatible(self):
        """Test products without specs are compatible (fail-safe)."""
        compatible, score, reason = check_specification_compatibility(
            "Generic Product A",
            "Generic Product B",
            "tools"
        )
        assert compatible is True


class TestGetCriticalSpecCategories:
    """Test critical spec categories list."""

    def test_returns_list(self):
        """Test that it returns a list."""
        categories = get_critical_spec_categories()
        assert isinstance(categories, list)

    def test_includes_tools(self):
        """Test that critical categories include tools."""
        categories = get_critical_spec_categories()
        assert 'tools' in categories

    def test_includes_pipes(self):
        """Test that critical categories include pipes."""
        categories = get_critical_spec_categories()
        assert 'pipes' in categories

    def test_includes_locks(self):
        """Test that critical categories include locks."""
        categories = get_critical_spec_categories()
        assert 'locks' in categories


# Integration-style tests (testing multiple components together)

class TestSpecificationMatchingIntegration:
    """Integration tests for specification matching workflow."""

    def test_stanley_wrenches_different_sizes(self):
        """Test that STANLEY wrenches of different sizes don't match."""
        # This is the real-world example from the spec
        compatible, score, reason = check_specification_compatibility(
            "ประแจปากตาย STANLEY 40MM",
            "ประแจปากตาย STANLEY 50MM",
            "tools"
        )
        assert compatible is False
        assert '40' in reason
        assert '50' in reason

    def test_tolerance_categories(self):
        """Test that tolerant categories allow small differences."""
        # Furniture with ±5% tolerance
        compatible, score, reason = check_specification_compatibility(
            "โต๊ะ 100 CM",
            "โต๊ะ 102 CM",  # 2% difference
            "furniture"
        )
        # Should be compatible (within 5% tolerance)
        assert compatible is True

    def test_strict_categories_no_tolerance(self):
        """Test that strict categories require exact match."""
        # Tools require exact match
        compatible, score, reason = check_specification_compatibility(
            "สว่าน 40MM",
            "สว่าน 42MM",  # 5% difference
            "tools"
        )
        # Should be incompatible (strict category, no tolerance)
        assert compatible is False


if __name__ == '__main__':
    # Run tests with pytest
    pytest.main([__file__, '-v'])
