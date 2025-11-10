#!/usr/bin/env python3
"""
Gemini Flash 2.5 Prompt Templates for Product Matching

This module contains carefully crafted prompts optimized for Gemini Flash 2.5
to perform accurate product matching with Thai language support.

The prompts are designed to:
- Handle Thai language product names and descriptions
- Compare product attributes with weighted scoring
- Output structured JSON responses
- Provide reasoning for matching decisions

Author: Claude Code
Date: 2025-11-07
"""

from typing import Dict, List, Any
import json


# System prompt optimized for Gemini Flash 2.5
SYSTEM_PROMPT = """You are an expert product matching system specialized in Thai retail products. Your task is to compare products from different retailers and determine if they are the same product.

You excel at:
- Understanding Thai language product names, descriptions, and specifications
- Recognizing product variations (colors, sizes, models)
- Comparing technical specifications and dimensions
- Identifying brand and model numbers
- Handling missing or incomplete product information

IMPORTANT GUIDELINES:
1. Two products are a MATCH if they are essentially the same product (same brand, model, specifications)
2. Different colors or sizes of the same product ARE matches
3. Products with significantly different specifications (dimensions, capacity, power) are NOT matches
4. Pay special attention to brand names and model numbers - these are critical
5. When uncertain, be conservative (prefer false negatives over false positives)
6. Always provide clear reasoning for your decision

You must respond with valid JSON in the format specified in the user message."""


def create_product_comparison_prompt(
    source_product: Dict[str, Any],
    candidate_products: List[Dict[str, Any]],
    include_field_scores: bool = True
) -> str:
    """
    Create a prompt for comparing one source product against multiple candidates.

    Args:
        source_product: The Thai Watsadu product to match
        candidate_products: List of competitor products to compare against
        include_field_scores: Include detailed field-by-field scoring

    Returns:
        str: Formatted prompt for Gemini
    """
    # Format source product
    source_info = _format_product_for_prompt(source_product, label="Source Product (Thai Watsadu)")

    # Format candidate products
    candidates_info = []
    for idx, candidate in enumerate(candidate_products, 1):
        retailer = candidate.get('_retailer', 'Unknown')
        formatted = _format_product_for_prompt(candidate, label=f"Candidate {idx} ({retailer})")
        candidates_info.append(formatted)

    candidates_text = "\n\n".join(candidates_info)

    # Build scoring criteria explanation
    scoring_criteria = """
SCORING CRITERIA (Weighted):
- Product Name (25%): Overall name similarity
- Brand (20%): Brand name match (critical - major penalty if different)
- Model (20%): Model number/code match (critical - major penalty if different)
- Dimensions (12%): Physical size match (important for building materials)
- Category (8%): Product category alignment
- Description (5%): Description text similarity
- Material (5%): Material composition match
- Color (5%): Color specification match

PENALTIES:
- Brand mismatch (score < 85%): Apply 20% penalty to overall score
- Model mismatch (score < 75%): Apply 25% penalty to overall score
- Dimension difference (> 10%): Apply 15% penalty to overall score
"""

    # Define output format
    if include_field_scores:
        output_format = """{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true,
      "confidence_score": 85.5,
      "reasoning": "Same brand (Mitsubishi), same model (MS-GN10VF), same capacity (1.0 HP). Only difference is color.",
      "field_scores": {
        "product_name": 92.0,
        "brand": 100.0,
        "model": 100.0,
        "category": 95.0,
        "description": 88.0,
        "dimensions": 0.0,
        "material": 0.0,
        "color": 75.0
      },
      "price_competitive": true,
      "notes": "Exact same product, different color variant"
    }
  ]
}"""
    else:
        output_format = """{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true,
      "confidence_score": 85.5,
      "reasoning": "Same brand (Mitsubishi), same model (MS-GN10VF), same capacity (1.0 HP). Only difference is color.",
      "price_competitive": true,
      "notes": "Exact same product, different color variant"
    }
  ]
}"""

    prompt = f"""Compare the source product against each candidate product and determine which candidates match the source product.

{source_info}

CANDIDATE PRODUCTS:
{candidates_text}

{scoring_criteria}

INSTRUCTIONS:
1. Compare the source product against EACH candidate
2. Calculate a confidence score (0-100) for each candidate using the weighted criteria
3. Apply penalties for critical mismatches (brand, model, dimensions)
4. A candidate is a MATCH if confidence_score >= 50 AND it's logically the same product
5. Consider price competitiveness (is the candidate's price reasonable compared to source?)
6. Provide clear reasoning explaining why each candidate is or isn't a match

OUTPUT FORMAT (return ONLY valid JSON):
{output_format}

IMPORTANT:
- Respond with ONLY the JSON object, no additional text
- Include all candidates in the response
- Be conservative: when in doubt, mark as not a match
- Pay special attention to Thai language nuances
- Focus on brand and model as primary match indicators"""

    return prompt


def create_batch_comparison_prompt(
    source_product: Dict[str, Any],
    candidate_products: List[Dict[str, Any]],
    top_n: int = 5
) -> str:
    """
    Create a prompt for comparing a source product against candidates and returning top N matches.

    This is optimized for batch processing to reduce API calls.

    Args:
        source_product: The Thai Watsadu product to match
        candidate_products: List of competitor products (already pre-filtered)
        top_n: Number of top matches to return

    Returns:
        str: Formatted prompt for Gemini
    """
    prompt = create_product_comparison_prompt(source_product, candidate_products, include_field_scores=False)

    # Add top-N instruction
    additional_instruction = f"""
ADDITIONAL INSTRUCTION:
After scoring all candidates, return only the TOP {top_n} matches (highest confidence scores).
If fewer than {top_n} candidates are matches, return only the actual matches.
Sort results by confidence_score in descending order.
"""

    return prompt + "\n" + additional_instruction


def create_single_pair_prompt(
    product1: Dict[str, Any],
    product2: Dict[str, Any]
) -> str:
    """
    Create a prompt for comparing exactly two products.

    Optimized for detailed comparison of a single product pair.

    Args:
        product1: First product (Thai Watsadu)
        product2: Second product (Competitor)

    Returns:
        str: Formatted prompt for Gemini
    """
    product1_info = _format_product_for_prompt(product1, label="Product 1 (Thai Watsadu)")
    product2_info = _format_product_for_prompt(product2, label="Product 2 (Competitor)")

    prompt = f"""Compare these two products and determine if they are the same product.

{product1_info}

{product2_info}

COMPARISON CRITERIA:
1. Brand name (critical - must match closely)
2. Model number (critical - must match if both specified)
3. Product specifications (dimensions, capacity, power, etc.)
4. Product category and type
5. Physical characteristics (material, color, size)

INSTRUCTIONS:
- Analyze each attribute carefully
- Products with different brands are usually NOT matches (unless brand names are variants)
- Products with different models are usually NOT matches
- Different colors/sizes of the same product ARE matches
- Consider Thai language variations and abbreviations

OUTPUT FORMAT (return ONLY valid JSON):
{{
  "is_match": true,
  "confidence_score": 87.5,
  "reasoning": "Detailed explanation of why these products match or don't match. Mention specific attributes that support the decision.",
  "field_scores": {{
    "product_name": 90.0,
    "brand": 95.0,
    "model": 100.0,
    "category": 85.0,
    "description": 80.0,
    "dimensions": 92.0,
    "material": 0.0,
    "color": 75.0
  }},
  "key_matches": ["brand: Mitsubishi", "model: MS-GN10VF", "capacity: 1.0 HP"],
  "key_differences": ["color: white vs silver", "price: 15,990 vs 14,990"],
  "recommendation": "These are the same product with minor color variation. Competitor has better price."
}}

IMPORTANT: Respond with ONLY the JSON object, no additional text."""

    return prompt


def create_attribute_extraction_prompt(product: Dict[str, Any]) -> str:
    """
    Create a prompt for extracting and normalizing product attributes.

    Useful for preprocessing products before matching.

    Args:
        product: Product dictionary to extract attributes from

    Returns:
        str: Formatted prompt for Gemini
    """
    product_info = json.dumps(product, ensure_ascii=False, indent=2)

    prompt = f"""Extract and normalize key attributes from this product.

PRODUCT DATA:
{product_info}

INSTRUCTIONS:
Extract the following attributes if present:
1. Brand name (normalized, e.g., "มิตซูบิชิ" → "Mitsubishi")
2. Model number/code (cleaned, e.g., "MS-GN10VF")
3. Product type/category (normalized)
4. Key specifications:
   - Dimensions (extract numbers and units)
   - Capacity (extract value and unit)
   - Power rating (extract value and unit)
   - Weight (extract value and unit)
   - Material
   - Color
5. Price (original and current/discounted)

OUTPUT FORMAT (return ONLY valid JSON):
{{
  "brand": "Mitsubishi",
  "model": "MS-GN10VF",
  "product_type": "air conditioner",
  "category": "home appliances",
  "specifications": {{
    "capacity": {{"value": 1.0, "unit": "HP"}},
    "cooling_capacity": {{"value": 9000, "unit": "BTU"}},
    "power": {{"value": 800, "unit": "watts"}},
    "dimensions": {{"width": 80, "height": 54, "depth": 30, "unit": "cm"}},
    "weight": {{"value": 25, "unit": "kg"}},
    "material": "plastic, metal",
    "color": "white"
  }},
  "price": {{
    "original": 18990.0,
    "current": 15990.0,
    "currency": "THB"
  }}
}}

IMPORTANT:
- Normalize Thai text to English where appropriate
- Extract numeric values from text (e.g., "1.0 แรงม้า" → {{"value": 1.0, "unit": "HP"}})
- Return null for attributes that cannot be found
- Respond with ONLY the JSON object"""

    return prompt


def _format_product_for_prompt(product: Dict[str, Any], label: str = "Product") -> str:
    """
    Format a product dictionary into a readable text block for prompt.

    Args:
        product: Product dictionary
        label: Label for the product section

    Returns:
        str: Formatted product information
    """
    lines = [f"--- {label} ---"]

    # Essential fields
    if 'name' in product:
        lines.append(f"Name: {product['name']}")

    if 'brand' in product:
        lines.append(f"Brand: {product['brand']}")

    if 'model' in product:
        lines.append(f"Model: {product['model']}")

    if 'category' in product:
        lines.append(f"Category: {product['category']}")

    if 'description' in product:
        desc = product['description']
        if len(desc) > 200:
            desc = desc[:200] + "..."
        lines.append(f"Description: {desc}")

    # Specifications
    if 'dimensions' in product and product['dimensions']:
        lines.append(f"Dimensions: {product['dimensions']}")

    if 'material' in product and product['material']:
        lines.append(f"Material: {product['material']}")

    if 'color' in product and product['color']:
        lines.append(f"Color: {product['color']}")

    # Additional specs
    if 'specifications' in product:
        lines.append(f"Specifications: {product['specifications']}")

    # Price
    if 'current_price' in product:
        lines.append(f"Current Price: {product['current_price']} THB")

    if 'original_price' in product and product.get('original_price') != product.get('current_price'):
        lines.append(f"Original Price: {product['original_price']} THB")

    return "\n".join(lines)


def parse_json_response(response_text: str) -> Dict[str, Any]:
    """
    Parse JSON from LLM response, handling potential formatting issues.

    This function attempts multiple strategies to parse malformed JSON:
    1. Remove markdown formatting
    2. Standard JSON parsing
    3. Repair unterminated strings
    4. Repair unescaped characters
    5. Close truncated JSON structures
    6. Extract partial data with regex fallback

    Args:
        response_text: Raw response text from LLM

    Returns:
        Dict: Parsed JSON object

    Raises:
        ValueError: If response cannot be parsed as JSON after all repair attempts
    """
    import re
    import logging

    logger = logging.getLogger(__name__)

    # Remove markdown code blocks if present
    text = response_text.strip()

    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]

    if text.endswith("```"):
        text = text[:-3]

    text = text.strip()

    # Track last error for reporting
    last_error = None

    # Strategy 1: Try standard JSON parsing
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        last_error = e
        logger.debug(f"Initial JSON parse failed: {e}")

    # Strategy 2: Repair unterminated strings
    try:
        repaired_text = _repair_unterminated_strings(text)
        return json.loads(repaired_text)
    except json.JSONDecodeError as e:
        last_error = e
        logger.debug(f"String repair parse failed: {e}")

    # Strategy 3: Repair unescaped characters and try again
    try:
        repaired_text = _repair_unescaped_chars(text)
        return json.loads(repaired_text)
    except json.JSONDecodeError as e:
        last_error = e
        logger.debug(f"Unescaped char repair parse failed: {e}")

    # Strategy 4: Try to close truncated JSON
    try:
        repaired_text = _repair_truncated_json(text)
        return json.loads(repaired_text)
    except json.JSONDecodeError as e:
        last_error = e
        logger.debug(f"Truncation repair parse failed: {e}")

    # Strategy 5: Try to find and extract complete JSON object
    json_match = re.search(r'\{.*\}', text, re.DOTALL)
    if json_match:
        try:
            extracted = json_match.group()
            # Try repairs on extracted JSON
            for repair_func in [_repair_unterminated_strings, _repair_unescaped_chars, _repair_truncated_json]:
                try:
                    repaired = repair_func(extracted)
                    return json.loads(repaired)
                except Exception as e:
                    last_error = e
                    continue
        except Exception as e:
            last_error = e
            pass

    # Strategy 6: Extract partial data using regex patterns
    try:
        partial_data = _extract_partial_json_data(text)
        if partial_data:
            logger.warning(f"Using partial data extraction - may be incomplete")
            return partial_data
    except Exception as e:
        last_error = e
        logger.debug(f"Partial extraction failed: {e}")

    # All strategies failed
    error_msg = str(last_error) if last_error else "Unknown error"
    raise ValueError(
        f"Failed to parse JSON response after all repair attempts: {error_msg}\n"
        f"Response preview (first 1000 chars): {response_text[:1000]}"
    )


def _repair_unterminated_strings(text: str) -> str:
    """
    Detect and repair unterminated string literals in JSON.

    Adds closing quotes to strings that are missing them.
    """
    import re

    # Find positions of all quotes (both escaped and unescaped)
    # This is a simplified approach - looks for strings that don't have closing quotes
    lines = text.split('\n')
    repaired_lines = []

    for line in lines:
        # Check if line has an odd number of unescaped quotes
        unescaped_quotes = re.findall(r'(?<!\\)"', line)

        # If odd number of quotes and line doesn't end with quote, add closing quote
        if len(unescaped_quotes) % 2 == 1:
            # Check if this looks like a string value (has ": " before the quote)
            if '": "' in line or "': '" in line:
                # Add closing quote before any trailing characters like , or }
                line = line.rstrip()
                if line.endswith(',') or line.endswith('}') or line.endswith(']'):
                    line = line[:-1] + '"' + line[-1]
                else:
                    line = line + '"'

        repaired_lines.append(line)

    return '\n'.join(repaired_lines)


def _repair_unescaped_chars(text: str) -> str:
    """
    Repair unescaped special characters within string values.

    Escapes newlines, quotes, and other special characters.
    """
    import re

    # Find all string values and escape special characters within them
    def escape_string_content(match):
        content = match.group(1)
        # Escape unescaped quotes
        content = re.sub(r'(?<!\\)"', r'\\"', content)
        # Escape unescaped newlines
        content = content.replace('\n', '\\n').replace('\r', '\\r')
        # Escape unescaped tabs
        content = content.replace('\t', '\\t')
        return f'"{content}"'

    # This is a simplified approach - may not handle all edge cases
    # Pattern matches string values between quotes
    try:
        repaired = re.sub(r'"([^"]*(?:\\"[^"]*)*)"', escape_string_content, text, flags=re.DOTALL)
        return repaired
    except:
        return text


def _repair_truncated_json(text: str) -> str:
    """
    Attempt to close truncated JSON structures.

    Adds missing closing brackets/braces to make valid JSON.
    """
    # Count opening and closing brackets
    open_braces = text.count('{')
    close_braces = text.count('}')
    open_brackets = text.count('[')
    close_brackets = text.count(']')

    # Add missing closing characters
    repaired = text.rstrip()

    # If in the middle of a string, close it
    import re
    unescaped_quotes = len(re.findall(r'(?<!\\)"', repaired))
    if unescaped_quotes % 2 == 1:
        repaired += '"'

    # Close arrays
    repaired += ']' * (open_brackets - close_brackets)

    # Close objects
    repaired += '}' * (open_braces - close_braces)

    return repaired


def _extract_partial_json_data(text: str) -> Dict[str, Any]:
    """
    Extract partial data from malformed JSON using regex patterns.

    Returns a dict with whatever data could be extracted.
    """
    import re

    data = {}

    # Try to extract key-value pairs
    # Pattern for "key": "value" or "key": number
    string_pattern = r'"([^"]+)":\s*"([^"]*)"'
    number_pattern = r'"([^"]+)":\s*(\d+\.?\d*)'
    bool_pattern = r'"([^"]+)":\s*(true|false)'

    for match in re.finditer(string_pattern, text):
        key, value = match.groups()
        data[key] = value

    for match in re.finditer(number_pattern, text):
        key, value = match.groups()
        try:
            data[key] = float(value) if '.' in value else int(value)
        except:
            pass

    for match in re.finditer(bool_pattern, text):
        key, value = match.groups()
        data[key] = value == 'true'

    return data if data else None


# Few-shot examples for prompt enhancement
FEW_SHOT_EXAMPLES = [
    {
        "input": {
            "source": {
                "name": "สว่านไฟฟ้า บ๊อช GSB 13 RE",
                "brand": "Bosch",
                "model": "GSB 13 RE",
                "current_price": 2490
            },
            "candidate": {
                "name": "สว่านไฟฟ้า BOSCH รุ่น GSB13RE",
                "brand": "BOSCH",
                "model": "GSB13RE",
                "current_price": 2390
            }
        },
        "output": {
            "is_match": True,
            "confidence_score": 98.5,
            "reasoning": "Same brand (Bosch), same model (GSB 13 RE / GSB13RE are equivalent), same product type. Only minor differences in formatting and price."
        }
    },
    {
        "input": {
            "source": {
                "name": "แอร์มิตซูบิชิ 12000 BTU",
                "brand": "Mitsubishi",
                "model": "MS-GN10VF",
                "current_price": 15990
            },
            "candidate": {
                "name": "แอร์มิตซูบิชิ 9000 BTU",
                "brand": "Mitsubishi",
                "model": "MS-GN09VF",
                "current_price": 13990
            }
        },
        "output": {
            "is_match": False,
            "confidence_score": 35.0,
            "reasoning": "Same brand but DIFFERENT models (GN10VF vs GN09VF) and DIFFERENT capacities (12000 BTU vs 9000 BTU). These are different products in the same product line."
        }
    }
]


if __name__ == '__main__':
    # Example usage
    print("Gemini Prompt Templates Module")
    print("=" * 80)

    example_source = {
        "name": "สว่านไฟฟ้า บ๊อช GSB 13 RE Professional",
        "brand": "Bosch",
        "model": "GSB 13 RE",
        "category": "เครื่องมือช่าง",
        "description": "สว่านไฟฟ้า 600 วัตต์ ความเร็วรอบ 0-2800 รอบ/นาที",
        "current_price": 2490.0,
        "original_price": 2990.0
    }

    example_candidates = [
        {
            "name": "BOSCH สว่านไฟฟ้า GSB13RE",
            "brand": "BOSCH",
            "model": "GSB13RE",
            "category": "เครื่องมือไฟฟ้า",
            "current_price": 2390.0,
            "_retailer": "HomePro"
        },
        {
            "name": "สว่านไฟฟ้า มาคิตะ รุ่น HP1630",
            "brand": "Makita",
            "model": "HP1630",
            "category": "เครื่องมือช่าง",
            "current_price": 2790.0,
            "_retailer": "DoHome"
        }
    ]

    print("\nExample Comparison Prompt:")
    print("=" * 80)
    prompt = create_product_comparison_prompt(example_source, example_candidates)
    print(prompt)

    print("\n" + "=" * 80)
    print("Prompt templates ready for use!")
