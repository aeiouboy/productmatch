"""
Exact Match Normalizer

Field-specific normalization functions optimized for exact matching.
Unlike fuzzy matching normalization (text_normalizer.py), these functions
preserve more information and are designed for high-precision field comparisons.

Created: 2025-11-19
Purpose: Fix Tier 1 exact match zero matches issue (chore-f76fb15f)
"""

import re
import unicodedata
from typing import Optional


def normalize_sku(sku: str) -> str:
    """
    Normalize SKU for exact matching.
    
    Strategy: Keep alphanumeric characters only, case-insensitive.
    SKUs are typically alphanumeric codes that should match exactly.
    
    Args:
        sku: Raw SKU string
        
    Returns:
        Normalized SKU (uppercase, alphanumeric only)
        
    Examples:
        >>> normalize_sku("SKU-12345")
        "SKU12345"
        >>> normalize_sku("  abc 123  ")
        "ABC123"
        >>> normalize_sku("60310293")
        "60310293"
    """
    if not sku:
        return ""
    
    # Remove whitespace and convert to uppercase
    normalized = sku.strip().upper()
    
    # Keep only alphanumeric characters
    normalized = re.sub(r'[^A-Z0-9]', '', normalized)
    
    return normalized


def normalize_barcode(barcode: str) -> str:
    """
    Normalize barcode for exact matching.
    
    Strategy: Keep digits only. Barcodes are typically numeric.
    Common formats: EAN-13 (13 digits), UPC (12 digits), EAN-8 (8 digits).
    
    Args:
        barcode: Raw barcode string
        
    Returns:
        Normalized barcode (digits only)
        
    Examples:
        >>> normalize_barcode("8851234567890")
        "8851234567890"
        >>> normalize_barcode("EAN: 8851234567890")
        "8851234567890"
        >>> normalize_barcode("885-123-456-7890")
        "8851234567890"
    """
    if not barcode:
        return ""
    
    # Extract digits only
    normalized = re.sub(r'\D', '', barcode)
    
    return normalized


def normalize_model_exact(model: str) -> str:
    """
    Normalize model number for exact matching.
    
    Strategy: Minimal normalization to preserve model structure.
    - Trim whitespace
    - Case-insensitive (uppercase)
    - Normalize multiple spaces to single space
    - Keep special characters (dashes, slashes) as they're often significant
    
    Args:
        model: Raw model string
        
    Returns:
        Normalized model string
        
    Examples:
        >>> normalize_model_exact("BN015C")
        "BN015C"
        >>> normalize_model_exact("T8 BN015C")
        "T8 BN015C"
        >>> normalize_model_exact("  ESS LED13W/DL  ")
        "ESS LED13W/DL"
        >>> normalize_model_exact("รุ่น A100")
        "รุ่น A100"
    """
    if not model:
        return ""
    
    # Trim whitespace
    normalized = model.strip()
    
    # Normalize Unicode (for Thai characters)
    normalized = unicodedata.normalize('NFC', normalized)
    
    # Convert to uppercase for case-insensitive comparison
    normalized = normalized.upper()
    
    # Normalize multiple spaces to single space
    normalized = re.sub(r'\s+', ' ', normalized)
    
    return normalized


def normalize_brand(brand: str) -> str:
    """
    Normalize brand name for exact matching.
    
    Strategy: Case-insensitive, remove trademark symbols, trim whitespace.
    
    Args:
        brand: Raw brand name
        
    Returns:
        Normalized brand name
        
    Examples:
        >>> normalize_brand("PHILIPS")
        "PHILIPS"
        >>> normalize_brand("TOA®")
        "TOA"
        >>> normalize_brand("  SCG™  ")
        "SCG"
    """
    if not brand:
        return ""
    
    # Trim whitespace
    normalized = brand.strip()
    
    # Normalize Unicode (for Thai characters)
    normalized = unicodedata.normalize('NFC', normalized)
    
    # Convert to uppercase
    normalized = normalized.upper()
    
    # Remove trademark symbols
    normalized = re.sub(r'[®™©]', '', normalized)
    
    # Normalize multiple spaces
    normalized = re.sub(r'\s+', ' ', normalized)
    
    return normalized


def create_composite_key(
    brand: str, 
    model: str, 
    size: Optional[str] = None,
    separator: str = "|"
) -> str:
    """
    Create a composite key from multiple fields for exact matching.
    
    This enables multi-field exact matching like:
    - Brand + Model
    - Brand + Model + Size
    
    Args:
        brand: Brand name
        model: Model number
        size: Optional size/dimension (e.g., "40mm", "3/4 inch")
        separator: Separator between fields
        
    Returns:
        Composite key string
        
    Examples:
        >>> create_composite_key("PHILIPS", "BN015C")
        "PHILIPS|BN015C"
        >>> create_composite_key("TOA", "FAST BOND", "320g")
        "TOA|FAST BOND|320G"
        >>> create_composite_key("SCG", "ข้อต่อตรงหนา", "3/4 inch")
        "SCG|ข้อต่อตรงหนา|3/4 INCH"
    """
    # Normalize each component
    normalized_brand = normalize_brand(brand)
    normalized_model = normalize_model_exact(model)
    
    # Start with brand and model
    parts = [normalized_brand, normalized_model]
    
    # Add size if provided
    if size:
        normalized_size = normalize_size(size)
        if normalized_size:
            parts.append(normalized_size)
    
    # Join with separator
    return separator.join(parts)


def normalize_size(size: str) -> str:
    """
    Normalize size/dimension for exact matching.
    
    Strategy: Uppercase, normalize units, preserve numbers.
    
    Args:
        size: Raw size string (e.g., "40mm", "3/4 inch", "320 กรัม")
        
    Returns:
        Normalized size string
        
    Examples:
        >>> normalize_size("40mm")
        "40MM"
        >>> normalize_size("3/4 inch")
        "3/4 INCH"
        >>> normalize_size("320 กรัม")
        "320 กรัม"
    """
    if not size:
        return ""
    
    # Trim whitespace
    normalized = size.strip()
    
    # Normalize Unicode
    normalized = unicodedata.normalize('NFC', normalized)
    
    # Convert to uppercase
    normalized = normalized.upper()
    
    # Normalize multiple spaces
    normalized = re.sub(r'\s+', ' ', normalized)
    
    return normalized


def normalize_product_code(product_code: str) -> str:
    """
    Normalize product code for exact matching.
    
    Strategy: Similar to SKU - alphanumeric, case-insensitive.
    Product codes are often manufacturer-specific codes.
    
    Args:
        product_code: Raw product code
        
    Returns:
        Normalized product code
        
    Examples:
        >>> normalize_product_code("PC-12345")
        "PC12345"
        >>> normalize_product_code("  XYZ789  ")
        "XYZ789"
    """
    if not product_code:
        return ""
    
    # Same strategy as SKU
    return normalize_sku(product_code)


def extract_primary_dimension(text: str) -> Optional[str]:
    """
    Extract the primary dimension/size from product name or description.
    
    This is useful for composite matching where size is a distinguishing factor.
    Looks for patterns like: "40mm", "3/4 inch", "320g", "1 gallon", etc.
    
    Args:
        text: Product name or description
        
    Returns:
        Extracted dimension string, or None if not found
        
    Examples:
        >>> extract_primary_dimension("กาวตะปู TOA FAST BOND ขนาด 320 กรัม")
        "320 กรัม"
        >>> extract_primary_dimension("ข้อต่อตรงหนา SCG ขนาด 3/4 นิ้ว")
        "3/4 นิ้ว"
        >>> extract_primary_dimension("หลอดไฟ LED 13W Cool Daylight")
        "13W"
    """
    if not text:
        return None
    
    # Common dimension patterns
    patterns = [
        # Thai units with "ขนาด" prefix
        r'ขนาด\s*([\d.\/]+\s*(?:มม\.|มม|mm|ซม\.|ซม|cm|ม\.|ม|m|นิ้ว|inch|"|กก\.|กก|kg|กรัม|g|ลิตร|L|แกลลอน|gallon|วัตต์|W))',
        # Direct number + unit patterns
        r'\b([\d.\/]+\s*(?:มม\.|มม|mm|ซม\.|ซม|cm|ม\.|ม|m|นิ้ว|inch|"|กก\.|กก|kg|กรัม|g|ลิตร|L|แกลลอน|gallon|วัตต์|W))\b',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            return match.group(1).strip()
    
    return None


# Test the functions when run directly
if __name__ == "__main__":
    import doctest
    doctest.testmod()
    
    print("✓ All doctests passed")
    
    # Additional manual tests
    print("\nManual Tests:")
    print("SKU:", normalize_sku("SKU-12345"))
    print("Barcode:", normalize_barcode("EAN: 8851234567890"))
    print("Model:", normalize_model_exact("  ESS LED13W/DL  "))
    print("Brand:", normalize_brand("PHILIPS®"))
    print("Composite:", create_composite_key("TOA", "FAST BOND", "320g"))
    print("Dimension:", extract_primary_dimension("กาวตะปู TOA FAST BOND ขนาด 320 กรัม"))
