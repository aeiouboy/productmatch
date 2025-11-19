"""
Attribute Extractor for Product Matching

Extracts structured attributes from product names and descriptions including:
- Color, size, dimensions, voltage, material, capacity, model number
- Handles unit conversions (Thai and English units)
- Normalizes synonyms for better matching
- Category-specific attribute importance weights

Usage:
    from apps.attribute_extractor import extract_attributes, calculate_attribute_similarity

    attrs1 = extract_attributes(product1)
    attrs2 = extract_attributes(product2)
    score, details = calculate_attribute_similarity(attrs1, attrs2, category="electronics")
"""

import re
from typing import Dict, List, Tuple, Optional, Any
import logging

logger = logging.getLogger(__name__)


# Unit conversion rules
UNIT_CONVERSIONS = {
    # Length conversions to cm
    "length": {
        "inches": 2.54, "in": 2.54, '"': 2.54, "นิ้ว": 2.54,
        "feet": 30.48, "ft": 30.48, "'": 30.48, "ฟุต": 30.48,
        "meter": 100.0, "m": 100.0, "เมตร": 100.0, "ม": 100.0,
        "mm": 0.1, "มม": 0.1, "มิลลิเมตร": 0.1,
        "cm": 1.0, "ซม": 1.0, "เซนติเมตร": 1.0,
    },
    # Weight conversions to kg
    "weight": {
        "pounds": 0.453592, "lb": 0.453592, "lbs": 0.453592, "ปอนด์": 0.453592,
        "ounces": 0.0283495, "oz": 0.0283495, "ออนซ์": 0.0283495,
        "kg": 1.0, "kilogram": 1.0, "กก": 1.0, "กิโลกรัม": 1.0,
        "g": 0.001, "gram": 0.001, "กรัม": 0.001, "ก": 0.001,
    },
    # Volume conversions to liters
    "volume": {
        "liters": 1.0, "liter": 1.0, "l": 1.0, "ลิตร": 1.0,
        "ml": 0.001, "milliliter": 0.001, "มล": 0.001, "มิลลิลิตร": 0.001,
        "gallons": 3.78541, "gal": 3.78541, "แกลลอน": 3.78541,
        "cc": 0.001, "ซีซี": 0.001,
    },
    # Power conversions to watts
    "power": {
        "watts": 1.0, "w": 1.0, "watt": 1.0, "วัตต์": 1.0,
        "kw": 1000.0, "kilowatt": 1000.0, "กิโลวัตต์": 1000.0,
        "hp": 745.7, "horsepower": 745.7, "แรงม้า": 745.7,
    },
}

# Attribute synonym mappings
ATTRIBUTE_SYNONYMS = {
    "color": {
        # Reds
        "crimson": "red", "scarlet": "red", "burgundy": "red", "maroon": "red",
        "แดง": "red", "แดงเข้ม": "dark red", "แดงอ่อน": "light red",
        # Blues
        "navy": "dark blue", "azure": "blue", "cyan": "light blue",
        "น้ำเงิน": "blue", "ฟ้า": "light blue", "คราม": "indigo",
        # Neutrals
        "grey": "gray", "silver": "gray", "เทา": "gray", "เงิน": "silver",
        "ดำ": "black", "ขาว": "white", "ครีม": "cream",
        # Others
        "เหลือง": "yellow", "เขียว": "green", "ส้ม": "orange",
        "ชมพู": "pink", "ม่วง": "purple", "น้ำตาล": "brown",
    },
    "material": {
        # Metals
        "ss": "stainless steel", "s.s.": "stainless steel",
        "stainless": "stainless steel", "สแตนเลส": "stainless steel",
        "เหล็ก": "steel", "อลูมิเนียม": "aluminum", "ทองเหลือง": "brass",
        # Plastics
        "pvc": "polyvinyl chloride", "พีวีซี": "pvc",
        "abs": "abs plastic", "เอบีเอส": "abs",
        "pp": "polypropylene", "pe": "polyethylene",
        # Wood
        "ไม้": "wood", "ไม้จริง": "real wood", "ไม้อัด": "plywood",
        # Others
        "แก้ว": "glass", "เซรามิค": "ceramic", "ยาง": "rubber",
    },
    "size": {
        # Size classifications
        "xs": "extra small", "s": "small", "m": "medium",
        "l": "large", "xl": "extra large", "xxl": "2xl",
        # Thai sizes
        "เล็ก": "small", "กลาง": "medium", "ใหญ่": "large",
        "พิเศษใหญ่": "extra large",
    },
}

# Category-specific attribute weights
CATEGORY_ATTRIBUTE_WEIGHTS = {
    "electronics": {
        "voltage": 0.25,
        "power": 0.20,
        "dimensions": 0.15,
        "model": 0.20,
        "color": 0.10,
        "material": 0.10,
    },
    "construction": {
        "dimensions": 0.30,
        "material": 0.25,
        "capacity": 0.15,
        "size": 0.15,
        "color": 0.10,
        "model": 0.05,
    },
    "tools": {
        "dimensions": 0.20,
        "material": 0.20,
        "power": 0.15,
        "voltage": 0.15,
        "model": 0.15,
        "capacity": 0.15,
    },
    "furniture": {
        "dimensions": 0.35,
        "material": 0.25,
        "color": 0.20,
        "size": 0.15,
        "model": 0.05,
    },
    "default": {
        "dimensions": 0.20,
        "material": 0.15,
        "color": 0.15,
        "size": 0.15,
        "capacity": 0.10,
        "voltage": 0.10,
        "power": 0.10,
        "model": 0.05,
    },
}

# Extraction patterns
ATTRIBUTE_PATTERNS = {
    # Voltage: 220V, 110-240V, 12V DC
    "voltage": [
        r'(\d+)(?:-(\d+))?\s*(?:v|volt|volts|โวลต์|V)',
        r'(\d+)(?:-(\d+))?\s*V\s*(?:AC|DC)',
    ],
    # Power: 1000W, 1.5HP, 2000 วัตต์
    "power": [
        r'(\d+(?:\.\d+)?)\s*(?:w|watt|watts|วัตต์|W)',
        r'(\d+(?:\.\d+)?)\s*(?:hp|horsepower|แรงม้า|HP)',
        r'(\d+(?:\.\d+)?)\s*(?:kw|kilowatt|กิโลวัตต์|KW)',
    ],
    # Dimensions: 10x20x30 cm, 5" x 7", 100x200 มม
    "dimensions": [
        r'(\d+(?:\.\d+)?)\s*[xXxร—×]\s*(\d+(?:\.\d+)?)\s*(?:[xXxร—×]\s*(\d+(?:\.\d+)?))?\s*(cm|mm|m|in|inches|ft|feet|เมตร|ซม|มม|นิ้ว|ฟุต|ม|"|\')?',
    ],
    # Capacity: 5L, 500ml, 10 แกลลอน
    "capacity": [
        r'(\d+(?:\.\d+)?)\s*(?:l|liter|liters|ลิตร|ml|milliliter|มล|gal|gallons|แกลลอน|cc|ซีซี)',
    ],
    # Model number: ABC-123, XYZ 456
    "model": [
        r'\b([A-Z]{2,}[- ]?\d{2,})\b',
        r'\b((?:[A-Z]\d+)|(?:\d+[A-Z]+))\b',
    ],
    # Color words
    "color": [
        r'\b(red|blue|green|yellow|black|white|gray|grey|silver|gold|brown|orange|pink|purple|crimson|navy|maroon)\b',
        r'\b(แดง|น้ำเงิน|เขียว|เหลือง|ดำ|ขาว|เทา|เงิน|ทอง|น้ำตาล|ส้ม|ชมพู|ม่วง|ฟ้า|คราม)\b',
    ],
    # Material words
    "material": [
        r'\b(steel|stainless|iron|aluminum|brass|copper|plastic|pvc|abs|wood|glass|ceramic|rubber)\b',
        r'\b(เหล็ก|สแตนเลส|อลูมิเนียม|ทองเหลือง|พลาสติก|พีวีซี|เอบีเอส|ไม้|แก้ว|เซรามิค|ยาง)\b',
    ],
    # Size words
    "size": [
        r'\b(xs|s|m|l|xl|xxl|small|medium|large|extra large)\b',
        r'\b(เล็ก|กลาง|ใหญ่|พิเศษใหญ่)\b',
    ],
}


def normalize_units(value: float, unit: str, attribute_type: str) -> Tuple[float, str]:
    """
    Convert units to standard format.

    Args:
        value: Numeric value to convert
        unit: Unit string (e.g., "inches", "pounds")
        attribute_type: Type of attribute ("length", "weight", "volume", "power")

    Returns:
        Tuple of (converted_value, standard_unit)

    Examples:
        >>> normalize_units(10, "inches", "length")
        (25.4, "cm")
        >>> normalize_units(5, "pounds", "weight")
        (2.268, "kg")
    """
    if attribute_type not in UNIT_CONVERSIONS:
        return value, unit

    unit_lower = unit.lower().strip()
    conversion_table = UNIT_CONVERSIONS[attribute_type]

    if unit_lower in conversion_table:
        multiplier = conversion_table[unit_lower]
        # Determine standard unit
        standard_units = {
            "length": "cm",
            "weight": "kg",
            "volume": "l",
            "power": "w",
        }
        standard_unit = standard_units.get(attribute_type, unit)
        return round(value * multiplier, 2), standard_unit

    return value, unit


def normalize_synonyms(value: str, attribute_type: str) -> str:
    """
    Normalize attribute values using synonym mappings.

    Args:
        value: Attribute value to normalize
        attribute_type: Type of attribute ("color", "material", "size")

    Returns:
        Normalized value

    Examples:
        >>> normalize_synonyms("crimson", "color")
        "red"
        >>> normalize_synonyms("ss", "material")
        "stainless steel"
    """
    if attribute_type not in ATTRIBUTE_SYNONYMS:
        return value.lower()

    value_lower = value.lower().strip()
    synonym_map = ATTRIBUTE_SYNONYMS[attribute_type]

    return synonym_map.get(value_lower, value_lower)


def extract_attributes(product: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extract structured attributes from product data.

    Args:
        product: Product dictionary with 'name', 'description', 'category' fields

    Returns:
        Dictionary of extracted attributes with normalized values

    Example:
        >>> product = {
        ...     "name": "คีมล๊อค 10 นิ้ว สแตนเลส 220V",
        ...     "description": "คีมล๊อคปากตรง ขนาด 10 นิ้ว วัสดุสแตนเลส",
        ...     "category": "tools"
        ... }
        >>> attrs = extract_attributes(product)
        >>> attrs["dimensions"]
        {"length": 25.4, "unit": "cm"}
        >>> attrs["material"]
        ["stainless steel"]
    """
    attributes = {}

    # Combine name and description for extraction
    text = f"{product.get('name', '')} {product.get('description', '')}".lower()

    # Extract voltage
    for pattern in ATTRIBUTE_PATTERNS["voltage"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            # Handle range (e.g., 110-240V)
            match = matches[0]
            if isinstance(match, tuple):
                if match[1]:  # Range
                    attributes["voltage"] = {"min": int(match[0]), "max": int(match[1]), "unit": "V"}
                else:  # Single value
                    attributes["voltage"] = {"value": int(match[0]), "unit": "V"}
            break

    # Extract power
    for pattern in ATTRIBUTE_PATTERNS["power"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            match = matches[0]
            # Determine unit type
            if any(x in text[text.find(str(match)):text.find(str(match))+20].lower() for x in ["hp", "แรงม้า"]):
                value, unit = normalize_units(float(match), "hp", "power")
            elif any(x in text[text.find(str(match)):text.find(str(match))+20].lower() for x in ["kw", "กิโลวัตต์"]):
                value, unit = normalize_units(float(match), "kw", "power")
            else:
                value, unit = normalize_units(float(match), "w", "power")
            attributes["power"] = {"value": value, "unit": unit}
            break

    # Extract dimensions
    for pattern in ATTRIBUTE_PATTERNS["dimensions"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            match = matches[0]
            if isinstance(match, tuple) and len(match) >= 2:
                unit = match[3] if len(match) > 3 and match[3] else "cm"
                dims = []
                for i in range(3):
                    if i < len(match) and match[i]:
                        try:
                            val = float(match[i])
                            normalized_val, normalized_unit = normalize_units(val, unit, "length")
                            dims.append(normalized_val)
                        except (ValueError, IndexError):
                            continue

                if len(dims) >= 2:
                    dim_dict = {"width": dims[0], "height": dims[1], "unit": "cm"}
                    if len(dims) >= 3:
                        dim_dict["depth"] = dims[2]
                    attributes["dimensions"] = dim_dict
                    break

    # Extract capacity
    for pattern in ATTRIBUTE_PATTERNS["capacity"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            match = matches[0]
            # Find unit in context
            match_pos = text.find(str(match))
            context = text[match_pos:match_pos+20]

            # Determine unit
            if any(x in context for x in ["ml", "มล", "milliliter"]):
                value, unit = normalize_units(float(match), "ml", "volume")
            elif any(x in context for x in ["gal", "gallons", "แกลลอน"]):
                value, unit = normalize_units(float(match), "gal", "volume")
            elif any(x in context for x in ["cc", "ซีซี"]):
                value, unit = normalize_units(float(match), "cc", "volume")
            else:
                value, unit = normalize_units(float(match), "l", "volume")

            attributes["capacity"] = {"value": value, "unit": unit}
            break

    # Extract model number
    for pattern in ATTRIBUTE_PATTERNS["model"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            attributes["model"] = matches[0].upper()
            break

    # Extract colors
    colors = []
    for pattern in ATTRIBUTE_PATTERNS["color"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            normalized = normalize_synonyms(match, "color")
            if normalized not in colors:
                colors.append(normalized)
    if colors:
        attributes["color"] = colors

    # Extract materials
    materials = []
    for pattern in ATTRIBUTE_PATTERNS["material"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            normalized = normalize_synonyms(match, "material")
            if normalized not in materials:
                materials.append(normalized)
    if materials:
        attributes["material"] = materials

    # Extract sizes
    sizes = []
    for pattern in ATTRIBUTE_PATTERNS["size"]:
        matches = re.findall(pattern, text, re.IGNORECASE)
        for match in matches:
            normalized = normalize_synonyms(match, "size")
            if normalized not in sizes:
                sizes.append(normalized)
    if sizes:
        attributes["size"] = sizes

    return attributes


def calculate_single_attribute_similarity(
    value1: Any,
    value2: Any,
    attribute_type: str
) -> float:
    """
    Calculate similarity score for a single attribute.

    Args:
        value1: First attribute value
        value2: Second attribute value
        attribute_type: Type of attribute

    Returns:
        Similarity score between 0.0 and 1.0
    """
    if value1 is None or value2 is None:
        return 0.0

    # Handle dictionaries (voltage, power, dimensions, capacity)
    if isinstance(value1, dict) and isinstance(value2, dict):
        # For ranges (voltage)
        if "min" in value1 and "min" in value2:
            # Check if ranges overlap
            overlap = not (value1["max"] < value2["min"] or value2["max"] < value1["min"])
            return 1.0 if overlap else 0.0

        # For single values with units
        if "value" in value1 and "value" in value2:
            v1, v2 = value1["value"], value2["value"]
            # Calculate percentage difference
            diff = abs(v1 - v2) / max(v1, v2) if max(v1, v2) > 0 else 0
            return max(0.0, 1.0 - diff)

        # For dimensions
        if "width" in value1 and "width" in value2:
            dims1 = [value1.get("width", 0), value1.get("height", 0), value1.get("depth", 0)]
            dims2 = [value2.get("width", 0), value2.get("height", 0), value2.get("depth", 0)]

            # Calculate average percentage difference
            diffs = []
            for d1, d2 in zip(dims1, dims2):
                if d1 > 0 and d2 > 0:
                    diff = abs(d1 - d2) / max(d1, d2)
                    diffs.append(diff)

            if diffs:
                avg_diff = sum(diffs) / len(diffs)
                return max(0.0, 1.0 - avg_diff)
            return 0.0

    # Handle lists (color, material, size)
    if isinstance(value1, list) and isinstance(value2, list):
        if not value1 or not value2:
            return 0.0
        # Calculate Jaccard similarity
        set1, set2 = set(value1), set(value2)
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        return intersection / union if union > 0 else 0.0

    # Handle strings (model)
    if isinstance(value1, str) and isinstance(value2, str):
        return 1.0 if value1.lower() == value2.lower() else 0.0

    return 0.0


def calculate_attribute_similarity(
    attrs1: Dict[str, Any],
    attrs2: Dict[str, Any],
    category: Optional[str] = None
) -> Tuple[float, Dict[str, Any]]:
    """
    Calculate overall attribute similarity score between two products.

    Args:
        attrs1: First product's attributes
        attrs2: Second product's attributes
        category: Product category for category-specific weights (optional)

    Returns:
        Tuple of (overall_score, details_dict)
        - overall_score: Weighted average similarity (0-100)
        - details_dict: Per-attribute scores and weights

    Example:
        >>> attrs1 = {"color": ["red"], "dimensions": {"width": 10, "height": 20, "unit": "cm"}}
        >>> attrs2 = {"color": ["red"], "dimensions": {"width": 10, "height": 20, "unit": "cm"}}
        >>> score, details = calculate_attribute_similarity(attrs1, attrs2, "tools")
        >>> score
        100.0
    """
    # Get category-specific weights or default
    weights = CATEGORY_ATTRIBUTE_WEIGHTS.get(category, CATEGORY_ATTRIBUTE_WEIGHTS["default"])

    # Calculate per-attribute scores
    attribute_scores = {}
    total_weight = 0.0
    weighted_sum = 0.0

    for attr_type, weight in weights.items():
        if attr_type in attrs1 or attr_type in attrs2:
            value1 = attrs1.get(attr_type)
            value2 = attrs2.get(attr_type)

            score = calculate_single_attribute_similarity(value1, value2, attr_type)
            attribute_scores[attr_type] = {
                "score": score,
                "weight": weight,
                "value1": value1,
                "value2": value2,
            }

            total_weight += weight
            weighted_sum += score * weight

    # Calculate overall score
    overall_score = (weighted_sum / total_weight * 100.0) if total_weight > 0 else 0.0

    details = {
        "overall_score": round(overall_score, 2),
        "total_weight": round(total_weight, 2),
        "attribute_scores": attribute_scores,
        "category": category or "default",
    }

    return overall_score, details


def main():
    """Test attribute extraction and similarity calculation."""
    # Test products
    test_products = [
        {
            "name": "คีมล๊อค 10 นิ้ว สแตนเลส 220V",
            "description": "คีมล๊อคปากตรง ขนาด 10 นิ้ว วัสดุสแตนเลส แรงดัน 220V",
            "category": "tools"
        },
        {
            "name": "Locking Pliers 10\" Stainless Steel 220V",
            "description": "Locking pliers straight jaw 10 inches stainless steel material 220V",
            "category": "tools"
        },
        {
            "name": "สว่านไฟฟ้า 500W 220V สีแดง",
            "description": "สว่านไฟฟ้า กำลัง 500 วัตต์ แรงดัน 220V สีแดง ขนาด 20x15x30 ซม",
            "category": "tools"
        },
    ]

    print("=" * 80)
    print("ATTRIBUTE EXTRACTION TEST")
    print("=" * 80)

    for i, product in enumerate(test_products, 1):
        print(f"\nProduct {i}: {product['name']}")
        print("-" * 80)

        attrs = extract_attributes(product)

        for attr_type, value in attrs.items():
            print(f"  {attr_type}: {value}")

    print("\n" + "=" * 80)
    print("ATTRIBUTE SIMILARITY TEST")
    print("=" * 80)

    # Compare products 1 and 2
    attrs1 = extract_attributes(test_products[0])
    attrs2 = extract_attributes(test_products[1])

    score, details = calculate_attribute_similarity(attrs1, attrs2, test_products[0].get("category"))

    print(f"\nComparing:")
    print(f"  Product 1: {test_products[0]['name']}")
    print(f"  Product 2: {test_products[1]['name']}")
    print(f"\nOverall Similarity: {score:.2f}%")
    print(f"Category: {details['category']}")
    print("\nPer-Attribute Scores:")

    for attr_type, data in details["attribute_scores"].items():
        print(f"  {attr_type}:")
        print(f"    Score: {data['score']:.2f}")
        print(f"    Weight: {data['weight']:.2f}")
        print(f"    Value1: {data['value1']}")
        print(f"    Value2: {data['value2']}")

    print("\n" + "=" * 80)


if __name__ == "__main__":
    import sys

    if "--test" in sys.argv:
        main()
    else:
        print("Usage: python3 apps/attribute_extractor.py --test")
        print("\nThis module provides attribute extraction and similarity calculation for product matching.")
        print("Import and use the following functions:")
        print("  - extract_attributes(product)")
        print("  - calculate_attribute_similarity(attrs1, attrs2, category)")
        print("  - normalize_units(value, unit, attribute_type)")
        print("  - normalize_synonyms(value, attribute_type)")
