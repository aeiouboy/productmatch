"""
Specification-aware matching module for comparing product specifications.

This module extracts critical specifications (dimensions, voltage, capacity, class/grade)
from product names and compares them with category-aware tolerance rules to prevent
matching products with the same brand/model but different sizes or specifications.

Examples of prevented false positives:
- STANLEY 40mm wrench vs STANLEY 50mm wrench
- SCG Class 5 pipe vs SCG Class 13.5 pipe
- ISON 40MM lock vs ISON 50MM lock
- Paint 5L vs Paint 17.5L

Design Principle: Use exact comparison (not fuzzy normalization) to preserve
discriminative information needed to distinguish different specifications.
"""

import re
from typing import Dict, List, Optional, Tuple


def extract_size_specs(product_name: str) -> Dict[str, any]:
    """
    Extract size/dimension specifications from product name.

    Supports both Thai and English units:
    - Length: mm, มม, cm, ซม, m, เมตร, inch, นิ้ว
    - Volume: L, ลิตร, ml, มล
    - Weight: kg, กก, g, กรัม
    - Area: sqm, ตร.ม.

    Args:
        product_name: Product name to extract specifications from

    Returns:
        Dict with extracted specifications:
        {
            'dimensions': [40, 50],  # List of dimension values
            'units': ['mm', 'mm'],   # Corresponding units
            'volume': 5.0,           # Volume value
            'volume_unit': 'L',      # Volume unit
            'voltage': '220V',       # Voltage rating
            'power': '1500W',        # Power rating
            'class': '5',            # Class/grade
            'range': (110, 240)      # Range specifications (min, max)
        }

    Examples:
        >>> extract_size_specs("ISON 877 CP 40MM")
        {'dimensions': [40], 'units': ['mm']}

        >>> extract_size_specs("คีมล๊อคปากตรง 10 นิ้ว")
        {'dimensions': [10], 'units': ['inch']}

        >>> extract_size_specs("สีทาอะครีลิค 5 ลิตร")
        {'volume': 5.0, 'volume_unit': 'L'}
    """
    specs = {}
    product_name = product_name.upper()

    # Normalize Thai units to English
    thai_to_english = {
        'มม': 'MM',
        'ซม': 'CM',
        'เมตร': 'M',
        'นิ้ว': 'INCH',
        'ลิตร': 'L',
        'มล': 'ML',
        'กก': 'KG',
        'กรัม': 'G',
        'ตร.ม.': 'SQM',
        'ตารางเมตร': 'SQM'
    }

    normalized_name = product_name
    for thai, english in thai_to_english.items():
        normalized_name = normalized_name.replace(thai.upper(), english)

    # Extract dimensions (single or multiple values)
    # Patterns: 40MM, 40 MM, 10นิ้ว, 10x20x30, 50cm
    dimension_pattern = r'(\d+(?:\.\d+)?)\s*(?:X\s*)?(?:MM|CM|M|INCH|IN|นิ้ว|มม|ซม|เมตร)'
    dimension_matches = re.findall(dimension_pattern, normalized_name, re.IGNORECASE)

    if dimension_matches:
        specs['dimensions'] = [float(d) for d in dimension_matches]

        # Extract corresponding units
        unit_pattern = r'\d+(?:\.\d+)?\s*(?:X\s*)?(MM|CM|M|INCH|IN)'
        unit_matches = re.findall(unit_pattern, normalized_name, re.IGNORECASE)
        specs['units'] = [u.upper() for u in unit_matches]

    # Extract volume (L, ml)
    volume_pattern = r'(\d+(?:\.\d+)?)\s*(?:L|ML|ลิตร|มล)(?:\s|$|[^\w])'
    volume_match = re.search(volume_pattern, normalized_name, re.IGNORECASE)
    if volume_match:
        value = float(volume_match.group(1))
        unit = re.search(r'(L|ML)', normalized_name[volume_match.start():volume_match.end()], re.IGNORECASE)
        if unit:
            unit_str = unit.group(1).upper()
            specs['volume'] = value
            specs['volume_unit'] = unit_str

    # Extract voltage (220V, 110-240V)
    voltage_pattern = r'(\d+(?:-\d+)?)\s*V(?:\s|$|[^\w])'
    voltage_match = re.search(voltage_pattern, normalized_name, re.IGNORECASE)
    if voltage_match:
        specs['voltage'] = voltage_match.group(1) + 'V'
        # Handle range
        if '-' in voltage_match.group(1):
            range_vals = voltage_match.group(1).split('-')
            specs['voltage_range'] = (int(range_vals[0]), int(range_vals[1]))

    # Extract power (1500W, 1.5KW)
    power_pattern = r'(\d+(?:\.\d+)?)\s*(?:W|KW|วัตต์)(?:\s|$|[^\w])'
    power_match = re.search(power_pattern, normalized_name, re.IGNORECASE)
    if power_match:
        value = float(power_match.group(1))
        unit = re.search(r'(W|KW)', normalized_name[power_match.start():power_match.end()], re.IGNORECASE)
        if unit:
            unit_str = unit.group(1).upper()
            specs['power'] = f"{value}{unit_str}"

    # Extract weight (5kg, 500g)
    weight_pattern = r'(\d+(?:\.\d+)?)\s*(?:KG|G|กก|กรัม)(?:\s|$|[^\w])'
    weight_match = re.search(weight_pattern, normalized_name, re.IGNORECASE)
    if weight_match:
        value = float(weight_match.group(1))
        unit = re.search(r'(KG|G)', normalized_name[weight_match.start():weight_match.end()], re.IGNORECASE)
        if unit:
            unit_str = unit.group(1).upper()
            specs['weight'] = value
            specs['weight_unit'] = unit_str

    return specs


def extract_pipe_class(product_name: str) -> Optional[str]:
    """
    Extract pipe class/grade from product name.

    Examples: Class 5, Class 13.5, Grade A, C8, Type II

    Args:
        product_name: Product name to extract class from

    Returns:
        Class/grade string or None if not found

    Examples:
        >>> extract_pipe_class("SCG ท่อ PVC Class 5")
        'CLASS 5'

        >>> extract_pipe_class("ท่อ GRADE A")
        'GRADE A'
    """
    product_name = product_name.upper()

    # Pattern: CLASS 5, CLASS 13.5, ชั้น 5
    class_pattern = r'(?:CLASS|ชั้น)\s*(\d+(?:\.\d+)?)'
    class_match = re.search(class_pattern, product_name, re.IGNORECASE)
    if class_match:
        return f"CLASS {class_match.group(1)}"

    # Pattern: GRADE A, GRADE B
    grade_pattern = r'GRADE\s*([A-Z])'
    grade_match = re.search(grade_pattern, product_name, re.IGNORECASE)
    if grade_match:
        return f"GRADE {grade_match.group(1)}"

    # Pattern: C8, C16 (common pipe classifications)
    c_class_pattern = r'\bC(\d+)\b'
    c_match = re.search(c_class_pattern, product_name)
    if c_match:
        return f"C{c_match.group(1)}"

    # Pattern: Type I, Type II
    type_pattern = r'TYPE\s*([IVX]+|\d+)'
    type_match = re.search(type_pattern, product_name, re.IGNORECASE)
    if type_match:
        return f"TYPE {type_match.group(1)}"

    return None


def extract_voltage_specs(product_name: str) -> Optional[str]:
    """
    Extract voltage ratings from product name.

    Args:
        product_name: Product name to extract voltage from

    Returns:
        Voltage string or None if not found

    Examples:
        >>> extract_voltage_specs("สว่านไฟฟ้า 220V")
        '220V'

        >>> extract_voltage_specs("Adapter 110-240V")
        '110-240V'
    """
    specs = extract_size_specs(product_name)
    return specs.get('voltage')


def get_critical_spec_categories() -> List[str]:
    """
    Return categories requiring exact specification match.

    These categories have products where size/specification differences
    are critical and should not be matched (e.g., 40mm wrench ≠ 50mm wrench).

    Returns:
        List of category names requiring exact spec match
    """
    return [
        'tools',
        'hand_tools',
        'power_tools',
        'pipes',
        'fittings',
        'locks',
        'fasteners',
        'electrical_components',
        'plumbing',
        'hardware'
    ]


def normalize_dimension_unit(value: float, unit: str) -> Tuple[float, str]:
    """
    Normalize dimension to standard unit for comparison.

    Converts all length measurements to mm for consistent comparison.

    Args:
        value: Dimension value
        unit: Unit string (MM, CM, M, INCH, IN)

    Returns:
        Tuple of (normalized_value, standard_unit)

    Examples:
        >>> normalize_dimension_unit(5, 'CM')
        (50.0, 'MM')

        >>> normalize_dimension_unit(1, 'INCH')
        (25.4, 'MM')
    """
    unit = unit.upper()

    # Convert to mm
    conversions = {
        'MM': 1.0,
        'CM': 10.0,
        'M': 1000.0,
        'INCH': 25.4,
        'IN': 25.4,
    }

    if unit in conversions:
        return value * conversions[unit], 'MM'

    return value, unit


def compare_specifications(spec1: Dict, spec2: Dict, category: str = '') -> Tuple[bool, float, str]:
    """
    Compare two specification dictionaries with category-aware tolerance.

    Args:
        spec1: First product specifications (from extract_size_specs)
        spec2: Second product specifications
        category: Product category for tolerance rules

    Returns:
        Tuple of (is_compatible, similarity_score, mismatch_reason)
        - is_compatible: True if specs are compatible (can be matched)
        - similarity_score: 0.0-1.0 similarity score (1.0 = exact match)
        - mismatch_reason: Human-readable reason for mismatch (empty if compatible)

    Examples:
        >>> s1 = extract_size_specs("ISON 877 CP 40MM")
        >>> s2 = extract_size_specs("ISON 877 CP 50MM")
        >>> compare_specifications(s1, s2, 'locks')
        (False, 0.0, 'Different dimensions: 40.0mm vs 50.0mm')

        >>> s1 = extract_size_specs("คีม 10 นิ้ว")
        >>> s2 = extract_size_specs("คีม 10 INCH")
        >>> compare_specifications(s1, s2, 'tools')
        (True, 1.0, '')
    """
    # If both specs are empty, assume compatible (no mismatch)
    if not spec1 and not spec2:
        return True, 1.0, ''

    # If one is empty, assume compatible (fail-safe)
    if not spec1 or not spec2:
        return True, 0.8, ''

    # Get tolerance based on category
    from apps.matching_config import SPECIFICATION_MATCHING_CONFIG

    tolerance_percent = 0  # Default: exact match
    if category in SPECIFICATION_MATCHING_CONFIG.get('tolerant_categories', []):
        category_tolerance = SPECIFICATION_MATCHING_CONFIG.get('tolerance_percent', {})
        tolerance_percent = category_tolerance.get('moderate', 5)

    is_strict_category = category in get_critical_spec_categories()
    if is_strict_category:
        tolerance_percent = 0  # Force exact match for critical categories

    similarity_scores = []

    # Compare dimensions
    if 'dimensions' in spec1 and 'dimensions' in spec2:
        dims1 = spec1['dimensions']
        dims2 = spec2['dimensions']
        units1 = spec1.get('units', ['MM'] * len(dims1))
        units2 = spec2.get('units', ['MM'] * len(dims2))

        # Normalize all dimensions to mm
        norm_dims1 = [normalize_dimension_unit(d, u) for d, u in zip(dims1, units1)]
        norm_dims2 = [normalize_dimension_unit(d, u) for d, u in zip(dims2, units2)]

        # Compare primary dimension (first one)
        if norm_dims1 and norm_dims2:
            val1, unit1 = norm_dims1[0]
            val2, unit2 = norm_dims2[0]

            # Check if within tolerance
            diff_percent = abs(val1 - val2) / max(val1, val2) * 100 if max(val1, val2) > 0 else 0

            if diff_percent > tolerance_percent:
                return False, 0.0, f"Different dimensions: {val1}{unit1} vs {val2}{unit2}"

            # Calculate similarity score
            if val1 == val2:
                similarity_scores.append(1.0)
            else:
                similarity_scores.append(1.0 - (diff_percent / 100.0))

    # Compare volume
    if 'volume' in spec1 and 'volume' in spec2:
        vol1 = spec1['volume']
        vol2 = spec2['volume']

        # Use higher tolerance for volume (10%)
        vol_tolerance = max(tolerance_percent, 10)
        diff_percent = abs(vol1 - vol2) / max(vol1, vol2) * 100 if max(vol1, vol2) > 0 else 0

        if diff_percent > vol_tolerance:
            return False, 0.0, f"Different volumes: {vol1}{spec1.get('volume_unit', 'L')} vs {vol2}{spec2.get('volume_unit', 'L')}"

        similarity_scores.append(1.0 - (diff_percent / 100.0))

    # Compare voltage (exact match required)
    if 'voltage' in spec1 and 'voltage' in spec2:
        if spec1['voltage'] != spec2['voltage']:
            # Check if one is a range that includes the other
            if 'voltage_range' in spec1:
                vmin, vmax = spec1['voltage_range']
                v2 = int(re.search(r'\d+', spec2['voltage']).group())
                if vmin <= v2 <= vmax:
                    similarity_scores.append(0.9)
                else:
                    return False, 0.0, f"Incompatible voltage: {spec1['voltage']} vs {spec2['voltage']}"
            elif 'voltage_range' in spec2:
                vmin, vmax = spec2['voltage_range']
                v1 = int(re.search(r'\d+', spec1['voltage']).group())
                if vmin <= v1 <= vmax:
                    similarity_scores.append(0.9)
                else:
                    return False, 0.0, f"Incompatible voltage: {spec1['voltage']} vs {spec2['voltage']}"
            else:
                return False, 0.0, f"Different voltage: {spec1['voltage']} vs {spec2['voltage']}"
        else:
            similarity_scores.append(1.0)

    # Compare power (allow 10% tolerance)
    if 'power' in spec1 and 'power' in spec2:
        p1_val = float(re.search(r'[\d.]+', spec1['power']).group())
        p2_val = float(re.search(r'[\d.]+', spec2['power']).group())

        diff_percent = abs(p1_val - p2_val) / max(p1_val, p2_val) * 100 if max(p1_val, p2_val) > 0 else 0

        if diff_percent > 10:
            return False, 0.0, f"Different power: {spec1['power']} vs {spec2['power']}"

        similarity_scores.append(1.0 - (diff_percent / 100.0))

    # Compare pipe class (exact match required)
    class1 = extract_pipe_class(spec1.get('_original_name', ''))
    class2 = extract_pipe_class(spec2.get('_original_name', ''))

    if class1 and class2:
        if class1 != class2:
            return False, 0.0, f"Different class/grade: {class1} vs {class2}"
        similarity_scores.append(1.0)

    # Calculate overall similarity
    if similarity_scores:
        avg_similarity = sum(similarity_scores) / len(similarity_scores)
        return True, avg_similarity, ''

    # No comparable specs found, assume compatible
    return True, 0.8, ''


def check_specification_compatibility(product1_name: str, product2_name: str, category: str = '') -> Tuple[bool, float, str]:
    """
    High-level function to check if two products have compatible specifications.

    This is the main entry point for specification matching in auto-validation.

    Args:
        product1_name: First product name
        product2_name: Second product name
        category: Product category for tolerance rules

    Returns:
        Tuple of (is_compatible, similarity_score, mismatch_reason)

    Examples:
        >>> check_specification_compatibility(
        ...     "ISON 877 CP 40MM",
        ...     "ISON 877 CP 50MM",
        ...     "locks"
        ... )
        (False, 0.0, 'Different dimensions: 40.0MM vs 50.0MM')

        >>> check_specification_compatibility(
        ...     "คีมล๊อคปากตรง 10 นิ้ว",
        ...     "คีมล็อกปากตรง 10 INCH",
        ...     "tools"
        ... )
        (True, 1.0, '')
    """
    # Extract specifications
    spec1 = extract_size_specs(product1_name)
    spec2 = extract_size_specs(product2_name)

    # Store original names for pipe class extraction
    spec1['_original_name'] = product1_name
    spec2['_original_name'] = product2_name

    # Compare specifications
    return compare_specifications(spec1, spec2, category)


if __name__ == '__main__':
    # Test examples
    print("Testing specification extraction and comparison:")
    print()

    # Test 1: Different sizes (should be incompatible)
    print("Test 1: ISON locks with different sizes")
    name1 = "ISON 877 CP 40MM"
    name2 = "ISON 877 CP 50MM"
    compatible, score, reason = check_specification_compatibility(name1, name2, 'locks')
    print(f"  Product 1: {name1}")
    print(f"  Product 2: {name2}")
    print(f"  Compatible: {compatible}, Score: {score:.2f}, Reason: {reason}")
    print()

    # Test 2: Same size, different units (should be compatible)
    print("Test 2: Same size with Thai/English units")
    name1 = "คีมล๊อคปากตรง 10 นิ้ว"
    name2 = "คีมล็อกปากตรง 10 INCH"
    compatible, score, reason = check_specification_compatibility(name1, name2, 'tools')
    print(f"  Product 1: {name1}")
    print(f"  Product 2: {name2}")
    print(f"  Compatible: {compatible}, Score: {score:.2f}, Reason: {reason}")
    print()

    # Test 3: Different pipe classes (should be incompatible)
    print("Test 3: SCG pipes with different classes")
    name1 = "SCG ท่อ PVC Class 5"
    name2 = "SCG ท่อ PVC Class 13.5"
    compatible, score, reason = check_specification_compatibility(name1, name2, 'pipes')
    print(f"  Product 1: {name1}")
    print(f"  Product 2: {name2}")
    print(f"  Compatible: {compatible}, Score: {score:.2f}, Reason: {reason}")
    print()

    # Test 4: Different volumes (should be incompatible)
    print("Test 4: Paint with different volumes")
    name1 = "สีทาอะครีลิค 5 ลิตร"
    name2 = "สีทาอะครีลิค 17.5 ลิตร"
    compatible, score, reason = check_specification_compatibility(name1, name2, 'paint')
    print(f"  Product 1: {name1}")
    print(f"  Product 2: {name2}")
    print(f"  Compatible: {compatible}, Score: {score:.2f}, Reason: {reason}")
