#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "pydantic",
#   "python-dotenv",
#   "click",
#   "rich",
#   "rapidfuzz",
#   "transformers",
#   "torch",
#   "torchvision",
#   "pillow",
#   "scikit-learn",
#   "numpy",
#   "requests",
#   "supabase",
#   "sentence-transformers",
# ]
# ///
"""
End-to-End Autonomous Product Matching Workflow

This script implements a self-improving workflow for product matching with:
- Iterative improvement targeting 80%+ recall
- Optimized defaults: fuzzy_threshold=25%, max_candidates=30
- Auto-validation disabled by default for higher recall
- Checkpoint system for resumability
- Adaptive parameter adjustment based on failure analysis
- Phase-specific retry logic (3 retries per phase)
- Emergency exit conditions (3 consecutive failures)
- Real-time progress monitoring with Rich console
- Validation phase optimizations (Haiku model, caching)

Usage:
    # Basic run with optimized defaults (25% threshold, 30 candidates, auto-validation OFF)
    ./adws/adw_e2e_auto_matcher.py

    # Run with specific retailers
    ./adws/adw_e2e_auto_matcher.py --retailers HomePro DoHome

    # Resume from checkpoint
    ./adws/adw_e2e_auto_matcher.py --resume

    # Dry run (no execution)
    ./adws/adw_e2e_auto_matcher.py --dry-run --max-products 10

Examples:
    # Standard production run with optimized defaults
    ./adws/adw_e2e_auto_matcher.py --validation-model haiku

    # Quick test run (20 products)
    ./adws/adw_e2e_auto_matcher.py --max-products 20

    # Enable auto-validation for cost savings (lower recall)
    ./adws/adw_e2e_auto_matcher.py --enable-auto-validation

    # Disable auto-optimization to force exact threshold
    ./adws/adw_e2e_auto_matcher.py --fuzzy-threshold 20 --disable-auto-opt

    # Force revalidation (bypass cache)
    ./adws/adw_e2e_auto_matcher.py --force-revalidate

Performance Expectations:
    Target: 80%+ recall (up from 65% baseline)
    Iteration 1: 15-20 minutes (4-5x faster than baseline)
    Iteration 2+: 3-5 minutes (15x speedup with caching)
    Cost impact: ~30% increase due to disabled auto-validation
"""

import os
import sys
import json
import random
import hashlib
import subprocess
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TimeElapsedColumn, track
from rapidfuzz import fuzz
from dotenv import load_dotenv

# Load environment variables from .env file (must be done before database imports)
PROJECT_ROOT = Path(__file__).parent.parent
ENV_FILE = PROJECT_ROOT / '.env'
load_dotenv(dotenv_path=ENV_FILE)

# Add the adw_modules directory to the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "adw_modules"))

from agent import generate_short_id, AgentPromptRequest, prompt_claude_code_with_retry

# Add apps directory to path for importing image and attribute matching modules
apps_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "apps")
sys.path.insert(0, apps_dir)

# Import image and attribute matching modules (lazy load in main)
try:
    from image_matcher import CLIPImageMatcher, get_primary_image_url
    from attribute_extractor import extract_attributes, calculate_attribute_similarity
    from text_normalizer import (
        extract_brand_model_specs,
        normalize_units_comprehensive,
        normalize_product_name,
        extract_model_number
    )
    from ensemble_similarity import compute_multi_similarity
    from matching_config import get_ensemble_config, get_ensemble_weights, get_tiered_config
    IMAGE_MATCHING_AVAILABLE = True
    ATTRIBUTE_MATCHING_AVAILABLE = True
    ENSEMBLE_SIMILARITY_AVAILABLE = True
except ImportError as e:
    IMAGE_MATCHING_AVAILABLE = False
    ATTRIBUTE_MATCHING_AVAILABLE = False
    ENSEMBLE_SIMILARITY_AVAILABLE = False

# Import vector search module (lazy load in main)
try:
    from database.vector_search import VectorSearch
    VECTOR_SEARCH_AVAILABLE = True
    VECTOR_SEARCH_IMPORT_ERROR = None
except ImportError as e:
    VECTOR_SEARCH_AVAILABLE = False
    VECTOR_SEARCH_IMPORT_ERROR = str(e)

console = Console()

# Constants
CHECKPOINT_FILE = "apps/output/.e2e_checkpoint.json"
VALIDATION_CACHE_FILE = "apps/output/.validation_cache.json"
AUTO_VALIDATION_AUDIT_FILE = "apps/output/.auto_validation_audit.json"
OUTPUT_DIR = "apps/output/e2e_results"

# Vector search initialization state
VECTOR_SEARCH_SKIP_REASON = None  # Will be set if vector search initialization fails


def _normalize_text(text: str) -> str:
    """
    Normalize text for matching using advanced text_normalizer module.

    This replaces simple normalization with comprehensive text_normalizer.normalize_product_name()
    which handles: promotional keywords, Thai character variations, model numbers, units, etc.

    Args:
        text: Text to normalize

    Returns:
        str: Normalized text ready for matching
    """
    if not text:
        return ""

    # Use advanced normalization if available
    if ENSEMBLE_SIMILARITY_AVAILABLE:
        try:
            return normalize_product_name(text, mode='fuzzy')
        except Exception as e:
            console.print(f"[yellow]Warning: Advanced normalization failed, using fallback: {e}[/yellow]", style="dim")

    # Fallback to basic normalization
    text = str(text).lower().strip()
    replacements = {
        'เซนติเมตร': 'ซม', 'เซนติ': 'ซม', 'เมตร': 'ม',
        'มิลลิเมตร': 'มม', 'กิโลกรัม': 'กก', 'กิโล': 'กก',
        'ลิตร': 'ล', 'แกลลอน': 'gal', 'นิ้ว': 'inch',
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _extract_size_specs(text: str) -> Dict[str, str]:
    """Extract size specifications from product name/description."""
    if not text:
        return {}

    text = _normalize_text(text)
    specs = {}

    # Extract dimensions (e.g., 50mm, 40มม, 10นิ้ว)
    size_patterns = [
        (r'(\d+\.?\d*)\s*มม', 'mm'),
        (r'(\d+\.?\d*)\s*mm', 'mm'),
        (r'(\d+\.?\d*)\s*ซม', 'cm'),
        (r'(\d+\.?\d*)\s*cm', 'cm'),
        (r'(\d+\.?\d*)\s*ม\.?', 'm'),
        (r'(\d+\.?\d*)\s*inch', 'inch'),
        (r'(\d+\.?\d*)\s*นิ้ว', 'inch'),
        (r'(\d+\.?\d*)\s*ล', 'liter'),
        (r'(\d+\.?\d*)\s*gal', 'gallon'),
    ]

    for pattern, unit in size_patterns:
        matches = re.findall(pattern, text)
        if matches:
            if unit not in specs:
                specs[unit] = []
            specs[unit].extend(matches)

    return specs


def _extract_model_family(text: str) -> str:
    """Extract model family (e.g., '877' from 'ISON 877-50L')."""
    if not text:
        return ""

    # Extract model numbers with optional suffixes
    # Matches: 2000, 877, 877-50L, GSB13REset, etc.
    model_patterns = [
        r'(?:รุ่น|model|รุ่น\s+|model\s+)([a-z0-9]+)',  # After 'รุ่น' or 'model'
        r'\b([a-z0-9]{3,})\b',  # Standalone alphanumeric 3+ chars
    ]

    text_normalized = _normalize_text(text)
    for pattern in model_patterns:
        matches = re.findall(pattern, text_normalized, re.IGNORECASE)
        if matches:
            # Return first significant match (strip common suffixes)
            model = matches[0]
            # Extract base model (e.g., '877' from '877-50l' or '87750l')
            base_model = re.match(r'(\d+)', model)
            if base_model:
                return base_model.group(1)
            return model

    return ""


def parse_validation_json(text: str) -> Dict[str, Dict[str, Any]]:
    """
    Parse validation JSON from Claude's batch validation response.

    Extracts validations in format: "product_X_candidate_Y": {is_match: bool, confidence: float, reasoning: str}

    Args:
        text: Raw Claude Code response text containing validation JSON

    Returns:
        Dict mapping "product_X_candidate_Y" keys to validation dictionaries with:
        - is_match: bool - Whether the candidate is a valid match
        - confidence: float - Confidence score (0-100)
        - reasoning: str - Explanation for the decision
    """
    validations = {}
    import logging
    logger = logging.getLogger(__name__)

    # Try to extract JSON from code blocks first
    json_block_pattern = r'```(?:json)?\s*(\{.*?\})\s*```'
    json_blocks = re.findall(json_block_pattern, text, re.DOTALL)

    # If no code blocks, try to find raw JSON objects
    if not json_blocks:
        # Look for JSON objects that contain product_X_candidate_Y keys
        json_object_pattern = r'\{[^{}]*"product_\d+_candidate_\d+"[^{}]*(?:\{[^{}]*\}[^{}]*)*\}'
        json_blocks = re.findall(json_object_pattern, text, re.DOTALL)

    # Process each JSON block
    for json_str in json_blocks:
        try:
            # Parse the JSON object
            parsed = json.loads(json_str)

            # Extract validations with product_X_candidate_Y keys
            for key, value in parsed.items():
                if re.match(r'product_\d+_candidate_\d+', key):
                    # Validate structure
                    if isinstance(value, dict):
                        validations[key] = {
                            'is_match': value.get('is_match', False),
                            'confidence': float(value.get('confidence', 0.0)),
                            'reasoning': value.get('reasoning', '')
                        }
        except json.JSONDecodeError as e:
            logger.debug(f"Failed to parse JSON block: {e}")
            logger.debug(f"JSON block preview: {json_str[:200]}...")
            continue

    # If no validations found with proper JSON parsing, fall back to regex (last resort)
    if not validations:
        logger.warning("Proper JSON parsing failed, falling back to regex parsing")

        # More robust regex that handles nested braces
        # This pattern matches the key and captures everything until the matching closing brace
        pattern = r'"(product_\d+_candidate_\d+)":\s*\{'

        # Find all starting positions
        for match in re.finditer(pattern, text):
            key = match.group(1)
            start_pos = match.end()

            # Find the matching closing brace using a simple brace counter
            brace_count = 1
            end_pos = start_pos
            while end_pos < len(text) and brace_count > 0:
                if text[end_pos] == '{':
                    brace_count += 1
                elif text[end_pos] == '}':
                    brace_count -= 1
                end_pos += 1

            # Extract the JSON content
            json_content = text[start_pos:end_pos-1]

            # Try to parse individual fields
            is_match_match = re.search(r'"is_match":\s*(true|false)', json_content)
            confidence_match = re.search(r'"confidence":\s*([\d.]+)', json_content)
            reasoning_match = re.search(r'"reasoning":\s*"([^"]*)"', json_content)

            validations[key] = {
                'is_match': is_match_match.group(1) == 'true' if is_match_match else False,
                'confidence': float(confidence_match.group(1)) if confidence_match else 0.0,
                'reasoning': reasoning_match.group(1) if reasoning_match else ''
            }

    # Log parsing results
    logger.info(f"Parsed {len(validations)} validations from response")
    if validations:
        matches = sum(1 for v in validations.values() if v.get('is_match'))
        logger.info(f"Found {matches} matches out of {len(validations)} validations")
    elif text.strip():
        logger.warning(f"Failed to parse any validations from non-empty response (length: {len(text)})")
        logger.debug(f"Response preview: {text[:500]}...")

    return validations


def _calculate_image_similarity(
    prod1: Dict,
    prod2: Dict,
    clip_matcher: Optional[Any] = None
) -> float:
    """
    Calculate image similarity score using CLIP embeddings.

    Args:
        prod1: First product dictionary
        prod2: Second product dictionary
        clip_matcher: CLIPImageMatcher instance (optional)

    Returns:
        float: Image similarity score (0-100), or 0.0 if images unavailable
    """
    if not IMAGE_MATCHING_AVAILABLE or clip_matcher is None:
        return 0.0

    try:
        # Extract primary image URLs
        url1 = get_primary_image_url(prod1)
        url2 = get_primary_image_url(prod2)

        if not url1 or not url2:
            return 0.0

        # Compute similarity using CLIP
        similarity = clip_matcher.compute_similarity(url1, url2, use_cache=True)
        if similarity is None:
            return 0.0
        return similarity  # Already in 0-100 scale

    except Exception as e:
        # Graceful degradation - don't break workflow on image errors
        console.print(f"[yellow]Warning: Image similarity failed: {e}[/yellow]", style="dim")
        return 0.0


def _calculate_attribute_similarity(
    prod1: Dict,
    prod2: Dict,
    category_hint: Optional[str] = None
) -> Tuple[float, Dict]:
    """
    Calculate attribute similarity score using structured attribute extraction.

    Args:
        prod1: First product dictionary
        prod2: Second product dictionary
        category_hint: Product category for category-specific weights (optional)

    Returns:
        Tuple of (overall_score, details_dict)
        - overall_score: Weighted attribute similarity (0-100)
        - details_dict: Per-attribute scores and breakdown
    """
    if not ATTRIBUTE_MATCHING_AVAILABLE:
        return 0.0, {}

    try:
        # Extract attributes from both products
        attrs1 = extract_attributes(prod1)
        attrs2 = extract_attributes(prod2)

        if not attrs1 and not attrs2:
            return 0.0, {}

        # Calculate similarity with category-specific weights
        score, details = calculate_attribute_similarity(attrs1, attrs2, category_hint)
        return score, details

    except Exception as e:
        # Graceful degradation
        console.print(f"[yellow]Warning: Attribute similarity failed: {e}[/yellow]", style="dim")
        return 0.0, {}


def _calculate_similarity(
    prod1: Dict,
    prod2: Dict,
    weights: Dict = None,
    clip_matcher: Optional[Any] = None,
    use_images: bool = False,
    image_weight: float = 0.2,
    use_attributes: bool = False,
    attribute_weight: float = 0.2
) -> float:
    """
    Calculate weighted similarity score between two products with hybrid scoring.

    Enhancements:
    - Size-aware matching (bonus for same dimensions)
    - Model family matching (bonus for same model series)
    - Token-based name matching (handles reordering)
    - CLIP-based image similarity (optional)
    - Structured attribute matching (optional)

    Hybrid Scoring:
    - Text only: 100% text score
    - Text + attributes: text_weight (80%) + attribute_weight (20%)
    - Text + images: text_weight (80%) + image_weight (20%)
    - Text + attributes + images: text_weight (60%) + attribute_weight (20%) + image_weight (20%)

    Args:
        prod1: First product dictionary
        prod2: Second product dictionary
        weights: Fuzzy matching weights dict (optional)
        clip_matcher: CLIPImageMatcher instance (optional)
        use_images: Enable image similarity (default: False)
        image_weight: Weight for image score (default: 0.2)
        use_attributes: Enable attribute similarity (default: False)
        attribute_weight: Weight for attribute score (default: 0.2)

    Returns:
        float: Overall similarity score (0-100)
    """
    if weights is None:
        weights = {}
    name_weight = weights.get('weight_name', 0.4)
    brand_weight = weights.get('weight_brand', 0.1)
    desc_weight = weights.get('weight_description', 0.3)
    category_weight = weights.get('weight_category', 0.2)
    score = 0.0

    # Calculate text-based similarity using ensemble or fuzzy matching
    # OPTIMIZATION: prod1 is Thai Watsadu product (normalize on-the-fly)
    # prod2 is competitor product (use pre-normalized field if available)
    name1 = _normalize_text(prod1.get('name', ''))
    name2 = prod2.get('normalized_name', _normalize_text(prod2.get('name', '')))

    # Use ensemble similarity if available, otherwise fall back to fuzzy
    if ENSEMBLE_SIMILARITY_AVAILABLE:
        ensemble_config = get_ensemble_config()
        use_ensemble = ensemble_config.get('enabled', True)
    else:
        use_ensemble = False

    if name1 and name2:
        if use_ensemble:
            # Use multi-algorithm ensemble similarity
            try:
                ensemble_weights = get_ensemble_weights()
                name_similarity = compute_multi_similarity(name1, name2, weights=ensemble_weights)
                score += (name_similarity / 100.0) * name_weight
            except Exception as e:
                # Fallback to fuzzy if ensemble fails
                console.print(f"[yellow]Warning: Ensemble similarity failed, using fuzzy: {e}[/yellow]", style="dim")
                score += (fuzz.token_sort_ratio(name1, name2) / 100.0) * name_weight
        else:
            # Use traditional fuzzy matching
            score += (fuzz.token_sort_ratio(name1, name2) / 100.0) * name_weight

    brand1 = _normalize_text(prod1.get('brand', ''))
    brand2 = prod2.get('normalized_brand', _normalize_text(prod2.get('brand', '')))
    if brand1 and brand2:
        # Keep simple ratio for brands (exact matching is important)
        score += (fuzz.ratio(brand1, brand2) / 100.0) * brand_weight

    desc1 = _normalize_text(prod1.get('description', ''))
    desc2 = prod2.get('normalized_description', _normalize_text(prod2.get('description', '')))
    if desc1 and desc2:
        if use_ensemble and 'description' in ensemble_config.get('use_for_fields', []):
            # Use ensemble for description
            try:
                desc_similarity = compute_multi_similarity(desc1, desc2, weights=get_ensemble_weights())
                score += (desc_similarity / 100.0) * desc_weight
            except Exception as e:
                score += (fuzz.partial_ratio(desc1, desc2) / 100.0) * desc_weight
        else:
            score += (fuzz.partial_ratio(desc1, desc2) / 100.0) * desc_weight

    cat1 = _normalize_text(prod1.get('category', ''))
    cat2 = prod2.get('normalized_category', _normalize_text(prod2.get('category', '')))
    if cat1 and cat2:
        if use_ensemble and 'category' in ensemble_config.get('use_for_fields', []):
            # Use ensemble for category
            try:
                cat_similarity = compute_multi_similarity(cat1, cat2, weights=get_ensemble_weights())
                score += (cat_similarity / 100.0) * category_weight
            except Exception as e:
                score += (fuzz.ratio(cat1, cat2) / 100.0) * category_weight
        else:
            score += (fuzz.ratio(cat1, cat2) / 100.0) * category_weight

    # OPTIMIZATION 1: Model number bonus (enhanced with extract_model_number)
    # Extract model numbers and add bonus if they match exactly
    if use_ensemble and ensemble_config.get('apply_model_bonus', True):
        try:
            # Extract model numbers using text_normalizer
            model1 = extract_model_number(name1) if name1 else ""
            model2 = extract_model_number(name2) if name2 else ""

            # Add bonus if models match exactly and both exist
            if model1 and model2 and model1.lower() == model2.lower():
                model_bonus = ensemble_config.get('model_match_bonus', 10) / 100.0
                score += model_bonus
        except Exception as e:
            # Fallback to old model family extraction
            if brand1 and brand2 and fuzz.ratio(brand1, brand2) >= 80:
                model1 = _extract_model_family(name1)
                model2 = _extract_model_family(name2)
                if model1 and model2 and model1 == model2:
                    score += 0.15  # +15% bonus for same model family
    else:
        # Original model family bonus logic
        if brand1 and brand2 and fuzz.ratio(brand1, brand2) >= 80:
            model1 = _extract_model_family(name1)
            model2 = _extract_model_family(name2)
            if model1 and model2 and model1 == model2:
                score += 0.15  # +15% bonus for same model family

    # OPTIMIZATION 2: Size matching bonus
    # If sizes match exactly, add significant bonus
    specs1 = _extract_size_specs(name1 + " " + desc1)
    specs2 = _extract_size_specs(name2 + " " + desc2)
    if specs1 and specs2:
        # Check if any size unit matches
        matching_sizes = 0
        total_sizes = 0
        for unit in set(specs1.keys()) | set(specs2.keys()):
            total_sizes += 1
            if unit in specs1 and unit in specs2:
                # Check if at least one size value matches
                sizes1 = set(specs1[unit])
                sizes2 = set(specs2[unit])
                if sizes1 & sizes2:  # Intersection exists
                    matching_sizes += 1

        if total_sizes > 0 and matching_sizes > 0:
            size_match_ratio = matching_sizes / total_sizes
            score += size_match_ratio * 0.1  # +10% bonus for full size match

    text_score = min(score * 100, 100.0)  # Cap at 100%

    # Calculate attribute similarity if enabled
    attr_score = 0.0
    if use_attributes and ATTRIBUTE_MATCHING_AVAILABLE:
        attr_score, _ = _calculate_attribute_similarity(prod1, prod2, cat1 or cat2)

    # Calculate image similarity if enabled
    img_score = 0.0
    if use_images and IMAGE_MATCHING_AVAILABLE and clip_matcher is not None:
        img_score = _calculate_image_similarity(prod1, prod2, clip_matcher)

    # Hybrid scoring based on available signals
    if use_images and use_attributes and img_score > 0:
        # All three signals available
        text_weight = 1.0 - image_weight - attribute_weight
        final_score = (text_score * text_weight +
                      attr_score * attribute_weight +
                      img_score * image_weight)
    elif use_attributes:
        # Text + attributes only
        text_weight = 1.0 - attribute_weight
        final_score = (text_score * text_weight + attr_score * attribute_weight)
    elif use_images and img_score > 0:
        # Text + images only
        text_weight = 1.0 - image_weight
        final_score = (text_score * text_weight + img_score * image_weight)
    else:
        # Text-only fallback
        final_score = text_score

    return min(final_score, 100.0)  # Cap at 100%


def _find_fuzzy_matches(
    product: Dict,
    competitor_products: List[Dict],
    max_candidates: int = 35,
    threshold: float = 30.0,
    weights: Dict = None,
    clip_matcher: Optional[Any] = None,
    use_images: bool = False,
    image_weight: float = 0.2,
    use_attributes: bool = False,
    attribute_weight: float = 0.2,
    smart_image_matching: bool = False
) -> List[Dict]:
    """
    Find fuzzy matches for a product with hybrid scoring support.

    Args:
        product: Source product to match
        competitor_products: List of competitor products to search
        max_candidates: Maximum candidates to return (default: 30, increased from 20)
        threshold: Minimum similarity threshold (default: 30.0, lowered from 40.0)
        weights: Fuzzy matching weights dict (optional)
        clip_matcher: CLIPImageMatcher instance (optional)
        use_images: Enable image similarity (default: False)
        image_weight: Weight for image score (default: 0.2)
        use_attributes: Enable attribute similarity (default: False)
        attribute_weight: Weight for attribute score (default: 0.2)
        smart_image_matching: Only use images for uncertain matches (20-80% similarity)

    Returns:
        List of candidate matches with similarity metrics
    """
    candidates = []

    for comp_prod in competitor_products:
        # Smart image matching optimization: only use images for uncertain matches
        if smart_image_matching and use_images:
            # First pass: Text + attributes only
            text_attr_score = _calculate_similarity(
                product, comp_prod, weights,
                clip_matcher=None,
                use_images=False,
                use_attributes=use_attributes,
                attribute_weight=attribute_weight
            )

            # Second pass: Add images only if uncertain (20-80% confidence)
            if 20 <= text_attr_score <= 80:
                similarity = _calculate_similarity(
                    product, comp_prod, weights,
                    clip_matcher=clip_matcher,
                    use_images=True,
                    image_weight=image_weight,
                    use_attributes=use_attributes,
                    attribute_weight=attribute_weight
                )
            else:
                similarity = text_attr_score
        else:
            # Standard matching: use all enabled features
            similarity = _calculate_similarity(
                product, comp_prod, weights,
                clip_matcher=clip_matcher,
                use_images=use_images,
                image_weight=image_weight,
                use_attributes=use_attributes,
                attribute_weight=attribute_weight
            )

        # OPTIMIZATION 3: Lower threshold from 40 to 30 for better recall
        if similarity >= threshold:
            brand_sim = 0
            brand1 = _normalize_brand_with_thai_mapping(product.get('brand', ''))
            brand2 = _normalize_brand_with_thai_mapping(comp_prod.get('brand', ''))
            if brand1 and brand2:
                brand_sim = fuzz.ratio(brand1, brand2)

            model_sim = 0
            name1 = _normalize_text(product.get('name', ''))
            name2 = comp_prod.get('normalized_name', _normalize_text(comp_prod.get('name', '')))
            if name1 and name2:
                model_sim = fuzz.ratio(name1, name2)

            price_diff = 100
            price1 = product.get('current_price', 0)
            price2 = comp_prod.get('current_price', 0)
            if price1 > 0 and price2 > 0:
                price_diff = abs(price1 - price2) / price1 * 100

            candidates.append({
                'product': comp_prod,  # Nest instead of spread
                'overall_similarity': similarity,
                'brand_similarity': brand_sim,
                'model_similarity': model_sim,
                'price_difference_percent': price_diff,
                'category_match': _categories_compatible(
                    product.get('category', ''),
                    comp_prod.get('category', '')
                ),
            })

    candidates.sort(key=lambda x: x['overall_similarity'], reverse=True)
    return candidates[:max_candidates]


# =============================================================================
# TIERED MATCHING STRATEGY FUNCTIONS
# =============================================================================


def try_exact_match(product: Dict, competitor_products: List[Dict]) -> List[Dict]:
    """
    Tier 1: Try to find exact matches based on SKU, product code, barcode, or model.

    Updated to use field-specific normalization instead of generic fuzzy normalization.
    This preserves more information for exact matching while still handling variations.

    Args:
        product: Source product to match
        competitor_products: List of competitor products to search

    Returns:
        List of match candidates with 100% confidence (empty if no matches)
    """
    from matching_config import get_tiered_config
    from exact_match_normalizer import (
        normalize_sku,
        normalize_barcode,
        normalize_model_exact,
        normalize_product_code,
        normalize_brand,
        create_composite_key,
        extract_primary_dimension
    )

    tier_config = get_tiered_config()
    exact_fields = tier_config['tier1_exact_fields']
    enable_composite = tier_config.get('tier1_composite_matching', True)
    include_dimensions = tier_config.get('tier1_include_dimensions', False)

    candidates = []
    matched_products = set()  # Track products we've already matched to avoid duplicates

    # Field-specific normalization mapping
    normalizer_map = {
        'sku': normalize_sku,
        'product_code': normalize_product_code,
        'barcode': normalize_barcode,
        'model': normalize_model_exact,
    }

    # Extract and normalize exact match fields from source product
    product_values = {}
    for field in exact_fields:
        value = product.get(field, '') or ''
        value = value.strip()
        if value:
            # Use field-specific normalizer
            normalizer = normalizer_map.get(field, normalize_product_name)
            normalized = normalizer(value)
            if normalized:
                product_values[field] = normalized

    # If no exact match fields found, try composite matching
    if not product_values and not enable_composite:
        console.print(f"[cyan]  Tier 1 (Exact): No exact match fields found (checked: {exact_fields})[/cyan]")
        return []

    # Strategy 1: Field-level exact matching
    for comp_prod in competitor_products:
        comp_key = comp_prod.get('product_key', id(comp_prod))
        if comp_key in matched_products:
            continue

        for field, normalized_value in product_values.items():
            comp_value = comp_prod.get(field, '') or ''
            comp_value = comp_value.strip()
            if comp_value:
                normalizer = normalizer_map.get(field, normalize_product_name)
                comp_normalized = normalizer(comp_value)
                if comp_normalized and comp_normalized == normalized_value:
                    # Exact match found!
                    candidates.append({
                        'product': comp_prod,
                        'overall_similarity': 100.0,
                        'tier': 1,
                        'match_field': field,
                        'match_method': 'exact_field',
                        'confidence': 1.0,
                        'name_similarity': 100.0,
                        'description_similarity': 100.0,
                        'category_similarity': 100.0,
                        'brand_similarity': 100.0,
                    })
                    matched_products.add(comp_key)
                    break  # Only add each product once

    # Strategy 2: Composite matching (brand + model)
    if enable_composite:
        source_brand = normalize_brand(product.get('brand', '') or '')
        source_model = normalize_model_exact(product.get('model', '') or '')

        if source_brand and source_model:
            # Create composite key
            source_dimension = None
            if include_dimensions:
                source_dimension = extract_primary_dimension(
                    product.get('name', '') + ' ' + product.get('description', '')
                )

            source_composite = create_composite_key(
                source_brand,
                source_model,
                source_dimension
            )

            for comp_prod in competitor_products:
                comp_key = comp_prod.get('product_key', id(comp_prod))
                if comp_key in matched_products:
                    continue

                comp_brand = normalize_brand(comp_prod.get('brand', '') or '')
                comp_model = normalize_model_exact(comp_prod.get('model', '') or '')

                if comp_brand and comp_model:
                    comp_dimension = None
                    if include_dimensions:
                        comp_dimension = extract_primary_dimension(
                            comp_prod.get('name', '') + ' ' + comp_prod.get('description', '')
                        )

                    comp_composite = create_composite_key(
                        comp_brand,
                        comp_model,
                        comp_dimension
                    )

                    if comp_composite == source_composite:
                        # Composite match found!
                        match_method = 'exact_composite_brand_model_dimension' if include_dimensions else 'exact_composite_brand_model'
                        candidates.append({
                            'product': comp_prod,
                            'overall_similarity': 100.0,
                            'tier': 1,
                            'match_field': 'brand+model' + ('+dimension' if include_dimensions else ''),
                            'match_method': match_method,
                            'confidence': 1.0,
                            'name_similarity': 100.0,
                            'description_similarity': 100.0,
                            'category_similarity': 100.0,
                            'brand_similarity': 100.0,
                        })
                        matched_products.add(comp_key)

    console.print(f"[cyan]  Tier 1 (Exact): Found {len(candidates)} matches[/cyan]")

    # Debug: Verify data structure
    if candidates and console:
        sample = candidates[0]
        has_nested_product = 'product' in sample and 'product_key' in sample.get('product', {})
        console.print(f"[dim cyan]  DEBUG: Tier 1 candidate structure: product_key in 'product'? {has_nested_product}[/dim cyan]")

    return candidates


def try_vector_search(
    product: Dict,
    vector_search_client,
    max_candidates: int = 10,
    min_similarity: float = 0.80,
    target_retailers: Optional[Tuple[str]] = None
) -> List[Dict]:
    """
    Tier 2: Use vector search to find semantically similar products.

    Args:
        product: Source product to match
        vector_search_client: Initialized VectorSearch instance (or None)
        max_candidates: Maximum number of candidates to return
        min_similarity: Minimum similarity threshold (0-1 scale)
        target_retailers: Optional tuple of retailer names to filter results (e.g., ('HomePro', 'DoHome'))

    Returns:
        List of match candidates from vector search filtered by retailer (empty if no matches or on error)
    """
    if vector_search_client is None:
        # Show detailed reason why vector search was not initialized
        global VECTOR_SEARCH_SKIP_REASON
        reason = VECTOR_SEARCH_SKIP_REASON or "client not initialized"
        console.print(f"[yellow]  Tier 2 (Vector): Skipped ({reason})[/yellow]")
        return []

    try:
        product_key = product.get('product_key')
        if not product_key:
            console.print(f"[yellow]  Tier 2 (Vector): Skipped (no product_key)[/yellow]")
            return []

        # Call vector search
        results = vector_search_client.find_similar_by_product_key(
            product_key=product_key,
            limit=max_candidates,
            min_similarity=min_similarity,
            exclude_same_retailer=True
        )

        # Convert to match candidate format
        candidates = []
        filtered_count = 0
        for result in results:
            # Convert similarity from 0-1 to 0-100 scale
            similarity_score = result.get('similarity', 0.0) * 100

            # NOTE: Vector search returns product data directly at top level,
            # not nested under 'product' key. Extract similarity then use
            # the rest as the product dict.
            product_data = {k: v for k, v in result.items() if k != 'similarity'}

            # Filter by target retailers if specified
            if target_retailers:
                retailer = product_data.get('retailer', '')
                if retailer not in target_retailers:
                    filtered_count += 1
                    continue  # Skip this candidate

            candidates.append({
                'product': product_data,  # Fixed: use product data directly
                'overall_similarity': similarity_score,
                'tier': 2,
                'match_method': 'vector_search',
                'confidence': result.get('similarity', 0.0),
                'name_similarity': similarity_score,
                'description_similarity': similarity_score,
                'category_similarity': similarity_score,
                'brand_similarity': similarity_score,
                'vector_similarity': result.get('similarity', 0.0),
            })

        if filtered_count > 0:
            console.print(f"[dim cyan]  DEBUG: Filtered out {filtered_count} candidates from non-target retailers[/dim cyan]")
        console.print(f"[cyan]  Tier 2 (Vector): Found {len(candidates)} matches[/cyan]")

        # Debug: Verify data structure
        if candidates and console:
            sample = candidates[0]
            has_nested_product = 'product' in sample and 'product_key' in sample.get('product', {})
            console.print(f"[dim cyan]  DEBUG: Tier 2 candidate structure: product_key in 'product'? {has_nested_product}[/dim cyan]")

        return candidates

    except Exception as e:
        console.print(f"[yellow]⚠ Tier 2 (Vector): Error - {str(e)}[/yellow]")
        return []


def try_fuzzy_fallback(
    product: Dict,
    competitor_products: List[Dict],
    **kwargs
) -> List[Dict]:
    """
    Tier 3: Fuzzy fallback using traditional fuzzy matching with all enhancements.

    Args:
        product: Source product to match
        competitor_products: List of competitor products to search (pre-normalized in Phase 2)
        **kwargs: Additional arguments passed to _find_fuzzy_matches

    Returns:
        List of match candidates from fuzzy matching (empty if no matches)

    Note:
        competitor_products now have pre-normalized fields (normalized_name, normalized_brand, etc.)
        which are automatically used by _calculate_similarity() for efficiency.
    """
    # Call existing fuzzy matching function (uses pre-normalized competitor fields)
    candidates = _find_fuzzy_matches(product, competitor_products, **kwargs)

    # Add tier metadata to each candidate
    for candidate in candidates:
        candidate['tier'] = 3
        candidate['match_method'] = 'fuzzy'

    console.print(f"[cyan]  Tier 3 (Fuzzy): Found {len(candidates)} matches[/cyan]")

    # Debug: Verify data structure
    if candidates and console:
        sample = candidates[0]
        has_nested_product = 'product' in sample and 'product_key' in sample.get('product', {})
        console.print(f"[dim cyan]  DEBUG: Tier 3 candidate structure: product_key in 'product'? {has_nested_product}[/dim cyan]")

    return candidates


def _hash_batch_content(batch: Dict) -> str:
    """Generate SHA-256 hash of batch content for cache key."""
    batch_str = json.dumps(batch, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(batch_str.encode('utf-8')).hexdigest()


def _check_validation_cache(batches: List[Dict], model: str) -> Tuple[List[Dict], List[Dict]]:
    """
    Check validation cache and return cached results + uncached batches.

    Returns:
        Tuple of (cached_results, uncached_batches)
    """
    if not os.path.exists(VALIDATION_CACHE_FILE):
        return [], batches

    with open(VALIDATION_CACHE_FILE, "r", encoding="utf-8") as f:
        cache = json.load(f)

    cached_results = []
    uncached_batches = []

    for batch in batches:
        batch_hash = _hash_batch_content(batch)
        cache_key = f"{model}:{batch_hash}"

        if cache_key in cache:
            cached_results.append(cache[cache_key])
        else:
            uncached_batches.append(batch)

    return cached_results, uncached_batches


def _save_to_validation_cache(batch: Dict, result: Dict, model: str):
    """Save validation result to cache with model info."""
    if os.path.exists(VALIDATION_CACHE_FILE):
        with open(VALIDATION_CACHE_FILE, "r", encoding="utf-8") as f:
            cache = json.load(f)
    else:
        cache = {}

    batch_hash = _hash_batch_content(batch)
    cache_key = f"{model}:{batch_hash}"

    cache[cache_key] = {
        "result": result,
        "model": model,
        "timestamp": datetime.now().isoformat(),
        "batch_hash": batch_hash,
    }

    os.makedirs(os.path.dirname(VALIDATION_CACHE_FILE), exist_ok=True)
    with open(VALIDATION_CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, indent=2, ensure_ascii=False)


# Category pairs that should never match (different product types with same brand)
INCOMPATIBLE_CATEGORY_PAIRS = [
    ('เครื่องมือ', 'เฟอร์นิเจอร์'),  # tools vs furniture
    ('เครื่องมือ', 'วัสดุก่อสร้าง'),  # tools vs construction materials
    ('อุปกรณ์ไฟฟ้า', 'เครื่องมือช่าง'),  # electrical vs hand tools
    ('เฟอร์นิเจอร์', 'ฮาร์ดแวร์'),  # furniture vs hardware
    ('สี', 'เครื่องมือ'),  # paint vs tools
    ('ประปา', 'ไฟฟ้า'),  # plumbing vs electrical
]

# Thai-English brand name mappings for Thai retail
# Addresses issue where Thai brands use both Thai and English names
# This helps match products where the same brand appears as 'จระเข้' in one dataset and 'JORAKAY' in another
THAI_ENGLISH_BRAND_MAP = {
    'จระเข้': 'JORAKAY',
    'ตราเพชร': 'DIAMOND',
    'ช้างแดง': 'RED ELEPHANT',
    # Add more mappings as identified
}

# Build reverse mapping for efficient lookup (English -> Thai)
ENGLISH_THAI_BRAND_MAP = {v: k for k, v in THAI_ENGLISH_BRAND_MAP.items()}


def _categories_compatible(cat1: str, cat2: str) -> bool:
    """
    Check if two categories are compatible for matching.

    OPTIMIZATION 6: Use fuzzy matching instead of exact match.
    This handles cases like "กุญแจ" vs "กุญแจคล้องเดี่ยว" (locks vs single padlocks)

    OPTIMIZATION 7: Check for incompatible product-type pairs.
    This prevents false matches between different product types with same brand.
    """
    if not cat1 or not cat2:
        # If either category is missing, consider them compatible
        # This is common in retail data where category info is incomplete
        return True

    # Normalize categories
    cat1 = cat1.lower().strip()
    cat2 = cat2.lower().strip()

    # Extract major category (first part before comma/slash)
    major1 = cat1.split(',')[0].split('/')[0].strip()
    major2 = cat2.split(',')[0].split('/')[0].strip()

    # Check for incompatible product-type pairs (hard rejection)
    # This prevents false positives from same-brand-different-product-type
    for pair in INCOMPATIBLE_CATEGORY_PAIRS:
        if (pair[0] in major1 and pair[1] in major2) or (pair[1] in major1 and pair[0] in major2):
            return False

    # Exact match (fast path)
    if major1 == major2:
        return True

    # Fuzzy match for hierarchical categories
    # e.g., "กุญแจ" (locks) contains "กุญแจคล้องเดี่ยว" (single padlocks)
    if major1 in major2 or major2 in major1:
        return True

    # Partial fuzzy matching for similar categories
    # Use token_sort_ratio to handle word reordering
    similarity = fuzz.token_sort_ratio(major1, major2)
    return similarity >= 60  # 60% similarity threshold for categories (increased for better precision at scale)


def _normalize_brand_with_thai_mapping(brand: str) -> str:
    """
    Normalize brand name with Thai-English mapping support.

    Addresses the issue where Thai brands use both Thai and English names:
    - 'จระเข้' (Thai) = 'JORAKAY' (English)
    - 'ตราเพชร' (Thai) = 'DIAMOND' (English)

    Returns the normalized form (preferring English for consistency).
    Returns original brand if no mapping found.

    Args:
        brand: Brand name in Thai or English

    Returns:
        Normalized brand name (English form preferred)
    """
    if not brand:
        return brand

    # Normalize whitespace and case
    brand_norm = brand.strip().upper()

    # Check if it's a Thai brand that has an English equivalent
    if brand_norm in THAI_ENGLISH_BRAND_MAP:
        return THAI_ENGLISH_BRAND_MAP[brand_norm].upper()

    # Check if it's an English brand that has a Thai equivalent
    # Still return the English form for consistency
    if brand_norm in ENGLISH_THAI_BRAND_MAP:
        return brand_norm

    # No mapping found, return normalized form
    return brand_norm


def _apply_auto_validation_rules(product: Dict, candidates: List[Dict]) -> Dict:
    """
    Apply deterministic auto-validation rules for obvious matches/non-matches.

    ENHANCED RULES (optimized for Thai retail price variance - targeting 20-40% auto-acceptance):
    Optimized for 90%+ recall by lowering rejection thresholds:
    - Auto-accept Rule 1: Brand sim ≥60%, Model sim ≥60%, Price diff <150%, Same category
    - Auto-accept Rule 2: Brand sim ≥75%, Price diff <150%, Same category
    - Auto-accept Rule 3: Brand sim ≥85%, Same category (price-agnostic for very high brand match)
    - Auto-reject: Brand sim <30%, OR (Brand <50% AND Price >30%), OR Price >150%, OR Incompatible categories
    - Minimum similarity threshold: 25% (lowered from 35% for better recall)
    - Category mismatch threshold: 70% brand sim (lowered from 80% for better recall)

    Returns:
        Dict with 'auto_accepted', 'auto_rejected', 'needs_review' lists
    """
    auto_accepted = []
    auto_rejected = []
    needs_review = []

    product_brand = product.get('brand', '').lower()
    product_category = product.get('category', '')
    product_price = product.get('current_price', 0)
    product_name = product.get('product_name', '')

    for candidate in candidates:
        # Access product data via nested 'product' key
        product_data = candidate.get('product', {})
        cand_brand = product_data.get('brand', '').lower()
        cand_category = product_data.get('category', '')
        cand_price = product_data.get('current_price', 0)
        cand_name = product_data.get('product_name', '')

        # Calculate similarities (these are at root level, not in 'product')
        brand_sim = candidate.get('brand_similarity', 0)
        model_sim = candidate.get('model_similarity', 0)

        # Calculate price difference
        if product_price > 0 and cand_price > 0:
            price_diff = abs(product_price - cand_price) / product_price * 100
        else:
            price_diff = 100

        # Check category compatibility
        cat_compatible = _categories_compatible(product_category, cand_category)

        # Get overall similarity for minimum threshold check
        overall_sim = candidate.get('overall_similarity', 0)

        # MINIMUM SIMILARITY FILTER (Task 3 from optimization plan)
        # Reject candidates with very low overall similarity before LLM validation
        # This prevents obviously wrong candidates from wasting LLM resources
        # Threshold lowered to 20% to capture valid Boonthavorn matches that score 21-33%
        # Lower threshold allows more borderline candidates to reach LLM validation
        if overall_sim < 20:
            auto_rejected.append({
                'candidate': candidate,
                'confidence': 0.0,
                'reason': 'too_low_similarity_for_validation',
                'overall_similarity': overall_sim,
                'brand_sim': brand_sim,
            })
            continue

        # PRODUCT-TYPE VALIDATION (NEW)
        # Reject if categories are fundamentally incompatible (different product types)
        # This prevents matching same-brand products that are completely different (tools vs furniture)
        # Check against INCOMPATIBLE_CATEGORY_PAIRS list for hard rejections
        # OPTIMIZATION: Only apply this check when overall similarity is uncertain (< 60%)
        # Category incompatibility only matters when overall similarity is low
        # High-similarity matches (60%+) should proceed to LLM validation even with category mismatches
        if overall_sim < 60 and product_category and cand_category:
            prod_cat_norm = product_category.lower().strip().split(',')[0].split('/')[0].strip()
            cand_cat_norm = cand_category.lower().strip().split(',')[0].split('/')[0].strip()
            is_incompatible_pair = False
            for pair in INCOMPATIBLE_CATEGORY_PAIRS:
                if (pair[0] in prod_cat_norm and pair[1] in cand_cat_norm) or \
                   (pair[1] in prod_cat_norm and pair[0] in cand_cat_norm):
                    is_incompatible_pair = True
                    break
            if is_incompatible_pair:
                auto_rejected.append({
                    'candidate': candidate,
                    'confidence': 0.0,
                    'reason': 'incompatible_product_types',
                    'product_category': product_category,
                    'candidate_category': cand_category,
                    'overall_similarity': overall_sim,
                })
                continue

        # SPECIFICATION COMPATIBILITY CHECK
        # NOTE: Specification matcher is not yet implemented
        # For now, assume all specifications are compatible
        # TODO: Implement check_specification_compatibility() to prevent:
        #   - Matching same brand/model with different sizes (e.g., ISON 40MM vs 50MM)
        #   - Matching products with different voltage/power ratings
        #   - Matching products with different capacity/volume
        specs_compatible = True
        spec_score = 0.8

        # BALANCED AUTO-REJECT RULES
        # Optimized for Thai retail price variance (150% threshold instead of 70%)
        # Priority: Reject obviously wrong matches first

        # Reject if brand is very different (< 30%)
        if brand_sim < 30:
            auto_rejected.append({
                'candidate': candidate,
                'confidence': 0.0,
                'reason': 'very_different_brand',
                'brand_sim': brand_sim,
                'price_diff': price_diff,
                'cat_compatible': cat_compatible,
            })
            continue

        # Reject if brand is different AND price is very different
        if brand_sim < 50 and price_diff > 30:
            auto_rejected.append({
                'candidate': candidate,
                'confidence': 0.0,
                'reason': 'brand_mismatch_and_price_diff',
                'brand_sim': brand_sim,
                'price_diff': price_diff,
            })
            continue

        # Reject if price difference is extreme (>150% - raised from 70% for Thai retail variance)
        if price_diff > 150:
            auto_rejected.append({
                'candidate': candidate,
                'confidence': 0.0,
                'reason': 'extreme_price_difference',
                'price_diff': price_diff,
                'brand_sim': brand_sim,
            })
            continue

        # Reject if categories are incompatible BUT only if brand is also weak
        # This prevents false positives from same-brand-different-category products
        # Allow LLM to validate if brand is strong (≥70%) even with category mismatch
        # Lowered from 80 to 70 to allow more category-uncertain candidates to reach LLM
        if not cat_compatible and brand_sim < 70:
            auto_rejected.append({
                'candidate': candidate,
                'confidence': 0.0,
                'reason': 'incompatible_categories_weak_brand',
                'cat_compatible': cat_compatible,
                'brand_sim': brand_sim,
            })
            continue

        # STRICT AUTO-ACCEPT RULES (optimized for precision)
        # Target: 60%+ precision, 90%+ recall
        # These rules are CONSERVATIVE - when in doubt, send to LLM
        # OPTIMIZATION: All rules now require name similarity to prevent false positives

        # Get name similarity once for all rules
        name_sim = candidate.get('name_similarity', 0)

        # Rule 0: VERY HIGH overall similarity - catch obvious matches
        # Added for Boonthavorn recall improvement to catch Yale lock (93.8%), BOSCH drill (89.1%)
        # This rule takes precedence over all other rules
        if (overall_sim >= 80 and brand_sim >= 80 and name_sim >= 80):
            auto_accepted.append({
                'candidate': candidate,
                'confidence': 0.88,
                'reason': 'very_high_similarity_across_all_metrics',
                'overall_sim': overall_sim,
                'brand_sim': brand_sim,
                'name_sim': name_sim,
            })
            continue

        # Rule 1: VERY HIGH confidence matches - near-identical products
        # Brand + Model + Price + Name all must be very strong
        # Added name_sim >= 70% requirement (Task 4 from optimization plan)
        if (brand_sim >= 90 and model_sim >= 80 and price_diff < 30 and name_sim >= 70 and cat_compatible):
            auto_accepted.append({
                'candidate': candidate,
                'confidence': 0.95,
                'reason': 'very_high_confidence_all_signals',
                'brand_sim': brand_sim,
                'model_sim': model_sim,
                'price_diff': price_diff,
                'name_sim': name_sim,
            })
            continue

        # Rule 2: HIGH confidence matches - strong brand + model with reasonable price
        # Stricter than before to avoid same-brand-different-model errors
        # Added name_sim >= 65% requirement (Task 4 from optimization plan)
        if (brand_sim >= 85 and model_sim >= 70 and price_diff < 50 and name_sim >= 65 and cat_compatible):
            auto_accepted.append({
                'candidate': candidate,
                'confidence': 0.90,
                'reason': 'high_confidence_brand_model_price',
                'brand_sim': brand_sim,
                'model_sim': model_sim,
                'price_diff': price_diff,
                'name_sim': name_sim,
            })
            continue

        # Rule 3: MEDIUM confidence - near-perfect brand with strong model
        # Requires very high brand similarity (95%+) AND strong model similarity (70%+)
        # This prevents same-brand-different-variant errors (e.g., ISON 8711 bathroom vs general knob)
        # Added name_sim >= 60% requirement (Task 4 from optimization plan)
        if (brand_sim >= 95 and model_sim >= 70 and price_diff < 70 and name_sim >= 60 and cat_compatible):
            auto_accepted.append({
                'candidate': candidate,
                'confidence': 0.85,
                'reason': 'medium_confidence_very_strong_brand_strong_model',
                'brand_sim': brand_sim,
                'model_sim': model_sim,
                'price_diff': price_diff,
                'name_sim': name_sim,
            })
            continue

        # Rule 4: SPECIAL CASE - Perfect brand + Perfect price but missing model data
        # When model field is missing (0% similarity), rely on brand and price alone
        # Only accept if BOTH brand and price are nearly perfect (<5% price diff)
        # AND the product names are similar (≥50% to avoid same-brand-different-product errors)
        # Kept at 50% (optimized previously) - lower threshold justified for missing model data
        # Also check specification compatibility to prevent size mismatches
        # This handles products where model field is not populated in the data
        if (brand_sim >= 98 and model_sim < 10 and price_diff < 5 and name_sim >= 50 and cat_compatible):
            # Additional specification check for this rule
            # Don't auto-accept if specifications are incompatible
            if specs_compatible:
                auto_accepted.append({
                    'candidate': candidate,
                    'confidence': 0.75,  # Lowered from 0.80 to reflect higher uncertainty
                    'reason': 'perfect_brand_perfect_price_no_model_data',
                    'brand_sim': brand_sim,
                    'model_sim': model_sim,
                    'price_diff': price_diff,
                    'name_sim': name_sim,
                })
                continue
            else:
                # Specifications incompatible, send to LLM review
                needs_review.append({
                    'candidate': candidate,
                    'confidence': None,
                    'reason': 'needs_llm_validation_spec_uncertain',
                    'brand_sim': brand_sim,
                    'price_diff': price_diff,
                    'spec_reason': spec_reason,
                })
                continue

        # Everything else needs manual review (LLM validation)
        needs_review.append({
            'candidate': candidate,
            'confidence': None,  # Unknown, needs LLM validation
            'reason': 'needs_llm_validation',
            'brand_sim': brand_sim,
            'price_diff': price_diff,
        })

    return {
        'auto_accepted': auto_accepted,
        'auto_rejected': auto_rejected,
        'needs_review': needs_review,
    }


def _merge_union_candidates(all_candidates: List[Dict], tier_boosts: Dict[int, float]) -> List[Dict]:
    """
    Merge candidates from multiple tiers using union approach.

    - Deduplicates by product_key
    - Keeps highest score for duplicates
    - Applies tier boost multipliers
    - Tracks source tier for each candidate

    Args:
        all_candidates: List of candidates with 'tier_source' tag
        tier_boosts: Dict mapping tier number to boost multiplier

    Returns:
        List of merged candidates with boosted scores
    """
    if not all_candidates:
        return []

    # Group candidates by product_key
    merged = {}
    for candidate in all_candidates:
        # Get product key from candidate
        product_key = None
        if isinstance(candidate.get('product'), dict):
            product_key = candidate['product'].get('product_key')
        elif 'product_key' in candidate:
            product_key = candidate['product_key']

        if not product_key:
            continue

        # Get tier source and apply boost
        tier_source = candidate.get('tier_source', 3)
        boost = tier_boosts.get(tier_source, 1.0)

        # Get similarity score
        similarity = candidate.get('overall_similarity', candidate.get('similarity', 0.0))
        boosted_score = min(100, similarity * boost)  # Cap at 100

        # Keep the candidate with highest boosted score
        if product_key not in merged or boosted_score > merged[product_key].get('_boosted_score', 0):
            candidate['_boosted_score'] = boosted_score
            candidate['_original_similarity'] = similarity
            merged[product_key] = candidate

    # Return merged candidates sorted by boosted score
    result = sorted(merged.values(), key=lambda x: x.get('_boosted_score', 0), reverse=True)
    return result


def _pre_rank_candidates(candidates: List[Dict], max_candidates: int = 15, source_product: Dict = None) -> List[Dict]:
    """
    Pre-rank candidates using local scoring to reduce from 30 to 15.

    OPTIMIZATION 5: Increased from 8 to 15 to capture more product variants (40mm vs 50mm)
    OPTIMIZATION 6: Added specification compatibility check to penalize size mismatches

    Scoring weights:
    - Overall similarity: 50% (uses improved similarity with size/model bonuses)
    - Brand similarity: 20%
    - Model similarity: 15%
    - Price closeness: 10%
    - Category match: 5%
    - Specification penalty: 0.5x multiplier if incompatible
    - Specification bonus: 1.1x multiplier if exact match
    """
    if len(candidates) <= max_candidates:
        return candidates

    # Extract source product details for specification checking
    source_name = source_product.get('product_name', '') if source_product else ''
    source_category = source_product.get('category', '') if source_product else ''

    scored_candidates = []
    for candidate in candidates:
        score = 0.0

        # Overall similarity (50%) - Already includes size/model bonuses
        overall_sim = candidate.get('overall_similarity', 0.0)
        score += overall_sim * 0.5

        # Brand similarity (20%)
        brand_sim = candidate.get('brand_similarity', 0.0)
        score += brand_sim * 0.2

        # Model similarity (15%)
        model_sim = candidate.get('model_similarity', 0.0)
        score += model_sim * 0.15

        # Price closeness (10%)
        price_diff = candidate.get('price_difference_percent', 100.0)
        price_score = max(0, 100 - abs(price_diff)) / 100.0
        score += price_score * 0.1

        # Category match (5%)
        category_match = candidate.get('category_match', False)
        score += (1.0 if category_match else 0.0) * 0.05

        # Specification compatibility adjustment
        # Apply penalty/bonus based on specification matching
        if source_name and source_product:
            try:
                from apps.specification_matcher import check_specification_compatibility
                from apps.matching_config import get_specification_config

                cand_name = candidate.get('product', {}).get('product_name', '')
                specs_compatible, spec_score, _ = check_specification_compatibility(
                    source_name,
                    cand_name,
                    source_category
                )

                spec_config = get_specification_config()
                if not specs_compatible:
                    # Heavy penalty for incompatible specs
                    score *= spec_config.get('pre_ranking_penalty', 0.5)
                elif spec_score >= 0.95:
                    # Small bonus for exact spec match
                    score *= spec_config.get('exact_spec_match_bonus', 1.1)
            except Exception:
                # If specification check fails, don't adjust score
                pass

        scored_candidates.append((score, candidate))

    # Sort by score descending and take top N
    scored_candidates.sort(key=lambda x: x[0], reverse=True)
    return [c for _, c in scored_candidates[:max_candidates]]


def _format_batch_prompt(batch_data: List[Dict], batch_num: int) -> str:
    """Format a batch of products for Claude validation."""
    output = f"# Product Matching Validation Batch {batch_num}\n\n"
    output += "## Task\n\n"
    output += "Validate if candidate products are truly the SAME product as the Thai Watsadu product.\n\n"
    output += "Return ALL validations in a SINGLE JSON object with this exact format:\n"
    output += '```json\n{\n'
    output += '  "product_1_candidate_1": {"is_match": true/false, "confidence": 0.0-1.0, "reasoning": "brief explanation"},\n'
    output += '  "product_1_candidate_2": {"is_match": true/false, "confidence": 0.0-1.0, "reasoning": "brief explanation"},\n'
    output += '  ...\n'
    output += '}\n```\n\n'
    output += "**Matching Criteria:**\n"
    output += "- **Same brand** (allow variations like ECO DOOR vs ECO-DOOR, CELLOX vs CELLOX)\n"
    output += "- **Same model/SKU** (allow minor formatting differences like spaces, dashes)\n"
    output += "- **Compatible specifications** (size, color, features - minor variations OK)\n"
    output += "- **Price within reasonable range** (<20% difference for same product)\n\n"
    output += "**When in doubt:**\n"
    output += "- For candidates with 80%+ overall similarity, favor `is_match: true` unless there are clear contradictions\n"
    output += "- For high-quality candidates (90%+ brand similarity, <20% price difference), mark as `is_match: true` with lower confidence (0.5-0.7) rather than rejecting\n"
    output += "- For candidates with 60-80% similarity, evaluate carefully but be lenient on minor variations\n\n"
    output += "**Response format:** Return ONLY the JSON object, no additional text. Ensure JSON is valid and properly nested.\n\n"
    output += "---\n\n"

    for i, item in enumerate(batch_data, 1):
        product = item['product']
        candidates = item.get('needs_review', item.get('candidates', []))

        output += f"## Product {i}: {product.get('name', 'Unknown')}\n\n"
        output += f"**Product Key:** `{product.get('product_key', 'N/A')}`\n"
        output += f"**Brand:** {product.get('brand', 'N/A')}\n"
        output += f"**Model:** {product.get('model', 'N/A')}\n"
        output += f"**Price:** ฿{product.get('current_price', 0):,.2f}\n"
        output += f"**Category:** {product.get('category', 'N/A')}\n"
        output += f"**Description:** {product.get('description', 'N/A')}\n\n"

        # Add specifications section
        specs = []
        if product.get('dimensions'):
            specs.append(f"- Dimensions: {product.get('dimensions')}")
        if product.get('material'):
            specs.append(f"- Material: {product.get('material')}")
        if product.get('color'):
            specs.append(f"- Color: {product.get('color')}")
        if product.get('volume'):
            specs.append(f"- Volume: {product.get('volume')}")

        if specs:
            output += "**Specifications:**\n"
            output += "\n".join(specs) + "\n\n"

        # Add normalized attributes section
        normalized_attrs = []

        # Try to extract from product if not present
        product_name = product.get('name', '')
        extracted = extract_brand_model_specs(product_name) if product_name else {}

        # Check for pre-computed normalized fields or use extracted values
        brand_norm = product.get('brand_norm') or extracted.get('brand')
        model_norm = product.get('model_norm') or extracted.get('model')
        size_norm = product.get('size_norm') or extracted.get('dimensions')
        material_norm = product.get('material_norm') or extracted.get('material')
        color_norm = product.get('color_norm')

        if brand_norm:
            normalized_attrs.append(f"- Brand (normalized): {brand_norm}")
        if model_norm:
            normalized_attrs.append(f"- Model (normalized): {model_norm}")
        if size_norm:
            normalized_attrs.append(f"- Size (normalized): {size_norm}")
        if material_norm:
            normalized_attrs.append(f"- Material (normalized): {material_norm}")
        if color_norm:
            normalized_attrs.append(f"- Color (normalized): {color_norm}")

        if normalized_attrs:
            output += "**Normalized Attributes:**\n"
            output += "\n".join(normalized_attrs) + "\n\n"

        # Add images section
        images = product.get('images', [])
        if images:
            image_count = min(len(images), 5)
            output += f"**Images:** ({len(images)} total, showing {image_count})\n"
            for idx, img_url in enumerate(images[:5], 1):
                output += f"{idx}. {img_url}\n"
            output += "\n"

        if not candidates:
            output += "*No candidates to review*\n\n"
            continue

        output += f"### Candidates ({len(candidates)})\n\n"

        for j, candidate in enumerate(candidates, 1):
            # FIX: Access the nested product data correctly
            # Structure is: candidate['candidate']['product'] for needs_review items
            cand_wrapper = candidate.get('candidate', candidate)
            cand = cand_wrapper.get('product', cand_wrapper) if isinstance(cand_wrapper, dict) else cand_wrapper

            output += f"#### Candidate {j}\n\n"
            output += f"**Name:** {cand.get('name', 'Unknown')}\n"
            output += f"**Retailer:** {cand.get('retailer', 'Unknown')}\n"
            output += f"**Brand:** {cand.get('brand', 'N/A')}\n"
            output += f"**Model:** {cand.get('model', 'N/A')}\n"
            output += f"**Price:** ฿{cand.get('current_price', 0):,.2f}\n"

            # Get similarity from wrapper level, not product level
            overall_sim = cand_wrapper.get('overall_similarity', cand_wrapper.get('brand_similarity', 0)) if isinstance(cand_wrapper, dict) else 0
            price_diff = cand_wrapper.get('price_difference_percent', 0) if isinstance(cand_wrapper, dict) else 0
            output += f"**Similarity:** {overall_sim:.1f}%\n"
            output += f"**Price Diff:** {price_diff:.1f}%\n\n"

            # Add specifications section for candidate
            cand_specs = []
            if cand.get('dimensions'):
                cand_specs.append(f"- Dimensions: {cand.get('dimensions')}")
            if cand.get('material'):
                cand_specs.append(f"- Material: {cand.get('material')}")
            if cand.get('color'):
                cand_specs.append(f"- Color: {cand.get('color')}")
            if cand.get('volume'):
                cand_specs.append(f"- Volume: {cand.get('volume')}")

            if cand_specs:
                output += "**Specifications:**\n"
                output += "\n".join(cand_specs) + "\n\n"

            # Add normalized attributes section for candidate
            cand_normalized_attrs = []

            # Try to extract from candidate if not present
            cand_name = cand.get('name', '')
            cand_extracted = extract_brand_model_specs(cand_name) if cand_name else {}

            # Check for pre-computed normalized fields or use extracted values
            cand_brand_norm = cand.get('brand_norm') or cand_extracted.get('brand')
            cand_model_norm = cand.get('model_norm') or cand_extracted.get('model')
            cand_size_norm = cand.get('size_norm') or cand_extracted.get('dimensions')
            cand_material_norm = cand.get('material_norm') or cand_extracted.get('material')
            cand_color_norm = cand.get('color_norm')

            if cand_brand_norm:
                cand_normalized_attrs.append(f"- Brand (normalized): {cand_brand_norm}")
            if cand_model_norm:
                cand_normalized_attrs.append(f"- Model (normalized): {cand_model_norm}")
            if cand_size_norm:
                cand_normalized_attrs.append(f"- Size (normalized): {cand_size_norm}")
            if cand_material_norm:
                cand_normalized_attrs.append(f"- Material (normalized): {cand_material_norm}")
            if cand_color_norm:
                cand_normalized_attrs.append(f"- Color (normalized): {cand_color_norm}")

            if cand_normalized_attrs:
                output += "**Normalized Attributes:**\n"
                output += "\n".join(cand_normalized_attrs) + "\n\n"

            # Add images section for candidate
            cand_images = cand.get('images', [])
            if cand_images:
                cand_image_count = min(len(cand_images), 5)
                output += f"**Images:** ({len(cand_images)} total, showing {cand_image_count})\n"
                for idx, img_url in enumerate(cand_images[:5], 1):
                    output += f"{idx}. {img_url}\n"
                output += "\n"

            # Removed individual validation template - will be included in final consolidated JSON

    # Add final instructions for response format
    output += "\n---\n\n"
    output += "## Your Response\n\n"
    output += "Return a SINGLE JSON object containing ALL validations:\n\n"
    output += "```json\n{\n"

    # Generate example keys for all products and candidates
    example_keys = []
    for i, item in enumerate(batch_data, 1):
        candidates = item.get('needs_review', item.get('candidates', []))
        for j in range(1, len(candidates) + 1):
            example_keys.append(f'  "product_{i}_candidate_{j}": {{"is_match": true/false, "confidence": 0.0-1.0, "reasoning": "..."}},')

    # Add all example keys
    if example_keys:
        output += "\n".join(example_keys[:-1])  # All but last
        output += "\n" + example_keys[-1][:-1]  # Last one without trailing comma

    output += "\n}\n```\n"

    return output


def _filter_unchanged_products(products: List[Dict], previous_results: Dict, confidence_threshold: float = 0.8) -> List[Dict]:
    """
    Filter out products with high-confidence matches from previous iteration.

    Skip products that have:
    - Confidence >= threshold (default 0.8)
    - At least one match

    Re-process:
    - No matches found
    - Low confidence (< 0.6)
    - Medium confidence (0.6-0.8)
    """
    if not previous_results:
        return products

    filtered = []
    for product in products:
        product_key = product.get('product_key')
        prev_result = previous_results.get(product_key)

        if not prev_result:
            filtered.append(product)
            continue

        matches = prev_result.get('matches', [])
        if not matches:
            # No matches found - retry
            filtered.append(product)
            continue

        # Check highest confidence
        max_confidence = max(m.get('confidence', 0) for m in matches)
        if max_confidence >= confidence_threshold:
            # High confidence - skip
            continue
        else:
            # Low/medium confidence - retry
            filtered.append(product)

    return filtered


def _get_ground_truth_file_paths(retailers: Tuple[str], use_cleaned_gt: bool) -> List[Tuple[str, str]]:
    """
    Determine which ground truth file(s) to load based on retailers and cleaned flag.

    Cross-Referenced Files (_x_ naming):
    When use_cleaned_gt=True AND single retailer specified, attempts to load cross-referenced files.
    Cross-referenced files guarantee BOTH sides exist:
    - ground_truth_thaiwatsadu_x_{retailer}.json: TW products with verified retailer matches
    - ground_truth_{retailer}_x_thaiwatsadu.json: Retailer products with verified TW matches

    This eliminates false negatives from stale URLs where one side of the match no longer exists.

    Args:
        retailers: Tuple of retailer names to filter by
        use_cleaned_gt: Whether to use cleaned (verified URLs) version

    Returns:
        List of tuples: [(file_path, retailer_name), ...]
        Returns centralized file if no retailers specified or files not found
    """
    if not retailers:
        # No retailers specified - use centralized file
        return [("apps/test_awnser/ground_truth_cleaned.json", "all")]

    gt_files = []
    missing_retailers = []

    # Check if we should use cross-referenced files (single retailer + cleaned GT)
    use_cross_referenced = use_cleaned_gt and len(retailers) == 1

    if use_cross_referenced:
        retailer = retailers[0]
        retailer_lower = retailer.lower()

        # Construct cross-referenced file paths
        tw_xref_filename = f"ground_truth_thaiwatsadu_x_{retailer_lower}.json"
        retailer_xref_filename = f"ground_truth_{retailer_lower}_x_thaiwatsadu.json"

        tw_xref_path = f"apps/test_awnser/ground_truth_by_retailer/cleaned/{tw_xref_filename}"
        retailer_xref_path = f"apps/test_awnser/ground_truth_by_retailer/cleaned/{retailer_xref_filename}"

        # Check if BOTH cross-referenced files exist
        if os.path.exists(tw_xref_path) and os.path.exists(retailer_xref_path):
            console.print(f"[green]✓ Using cross-referenced ground truth files (both sides verified)[/green]")
            console.print(f"  → {tw_xref_filename}")
            console.print(f"  → {retailer_xref_filename}")

            gt_files.append((tw_xref_path, "ThaiWatsadu"))
            gt_files.append((retailer_xref_path, retailer))

            return gt_files
        else:
            # Fall back to separate files if cross-referenced don't exist
            missing_files = []
            if not os.path.exists(tw_xref_path):
                missing_files.append(tw_xref_filename)
            if not os.path.exists(retailer_xref_path):
                missing_files.append(retailer_xref_filename)

            console.print(f"[yellow]⚠ Cross-referenced files not found: {', '.join(missing_files)}[/yellow]")
            console.print(f"[yellow]→ Falling back to separate ground truth files[/yellow]")

    # Standard separate file loading (original behavior)
    # Always include ThaiWatsadu ground truth file to get source products
    tw_filename = "ground_truth_thaiwatsadu_cleaned.json" if use_cleaned_gt else "ground_truth_thaiwatsadu.json"
    tw_subdir = "cleaned" if use_cleaned_gt else ""
    tw_file_path = f"apps/test_awnser/ground_truth_by_retailer/{tw_subdir}/{tw_filename}" if tw_subdir else f"apps/test_awnser/ground_truth_by_retailer/{tw_filename}"

    if os.path.exists(tw_file_path):
        gt_files.append((tw_file_path, "ThaiWatsadu"))

    if use_cleaned_gt and not use_cross_referenced:
        console.print(f"[cyan]ℹ Using separate ground truth files (multi-retailer or cross-ref unavailable)[/cyan]")
        console.print(f"  → {tw_filename}")

    # Load retailer-specific files
    for retailer in retailers:
        # Normalize retailer name to lowercase for filename
        retailer_lower = retailer.lower()

        # Determine subdirectory based on use_cleaned_gt flag
        if use_cleaned_gt:
            subdir = "cleaned"
            filename = f"ground_truth_{retailer_lower}_cleaned.json"
        else:
            subdir = ""
            filename = f"ground_truth_{retailer_lower}.json"

        # Construct file path
        if subdir:
            file_path = f"apps/test_awnser/ground_truth_by_retailer/{subdir}/{filename}"
        else:
            file_path = f"apps/test_awnser/ground_truth_by_retailer/{filename}"

        # Check if file exists
        if os.path.exists(file_path):
            gt_files.append((file_path, retailer))
        else:
            missing_retailers.append(retailer)

    # If all per-retailer files are missing (including ThaiWatsadu), fallback to centralized file
    if len(gt_files) <= 1 and missing_retailers:  # Only ThaiWatsadu or empty
        console.print(f"[yellow]⚠ Per-retailer ground truth files not found for: {', '.join(missing_retailers)}[/yellow]")
        console.print("[yellow]→ Falling back to centralized ground_truth_cleaned.json[/yellow]")
        return [("apps/test_awnser/ground_truth_cleaned.json", "all")]

    # Warn about partial missing files
    if missing_retailers:
        console.print(f"[yellow]⚠ Per-retailer ground truth files not found for: {', '.join(missing_retailers)}[/yellow]")

    return gt_files


@click.command()
@click.option("--retailers", multiple=True, help="Filter by specific retailers")
@click.option("--resume", is_flag=True, help="Resume from checkpoint")
@click.option("--dry-run", is_flag=True, help="Test without execution")
@click.option("--max-products", type=int, help="Limit product count")
@click.option("--product-sampling", type=click.Choice(["first", "random", "stratified"]), default="first", help="Sampling strategy")
@click.option("--start-index", type=int, default=0, help="Start from specific product index")
@click.option("--retailer-limit", type=int, help="Proportional retailer limits")
@click.option("--validation-model", type=click.Choice(["haiku", "sonnet", "opus"]), default="haiku", help="Model for validation")
@click.option("--max-candidates", type=int, default=30, help="Max candidates per product (default: 30 for higher recall)")
@click.option("--mega-batch-size", type=int, default=3, help="Batches per session (reduced for better LLM accuracy)")
@click.option("--force-revalidate", is_flag=True, help="Bypass validation cache")
@click.option("--disable-auto-validation", is_flag=True, help="Disable rule-based filtering (enabled by default for better precision)")
@click.option("--verbose", is_flag=True, help="Verbose output")
@click.option("--fuzzy-threshold", type=float, default=20.0, help="Fuzzy matching threshold (0-100, default: 20 for higher recall in price comparison)")
@click.option("--parameter-file", type=click.Path(exists=True), help="Load parameters from JSON file")
@click.option("--disable-auto-opt", is_flag=True, help="Disable automatic threshold optimization, use user-specified fuzzy-threshold exactly")
@click.option("--use-images/--no-images", default=False, help="Enable CLIP-based image similarity matching")
@click.option("--image-weight", type=float, default=0.2, help="Weight for image similarity (0-1, default: 0.2)")
@click.option("--use-attributes/--no-attributes", default=True, help="Enable structured attribute matching (default: enabled)")
@click.option("--attribute-weight", type=float, default=0.15, help="Weight for attribute similarity (0-1, default: 0.15)")
@click.option("--smart-image-matching", is_flag=True, help="Only use images for uncertain matches (20-80% confidence)")
@click.option("--skip-fuzzy", is_flag=True, help="Disable Tier 3 fuzzy fallback (test vector search only)")
@click.option("--use-cleaned-gt", is_flag=True, help="Use cleaned ground truth files (URLs verified to exist in catalog)")
@click.option("--full-catalog", is_flag=True, help="Use full TW catalog instead of GT-filtered products")
@click.pass_context
def main(
    ctx,
    retailers: Tuple[str],
    resume: bool,
    dry_run: bool,
    max_products: Optional[int],
    product_sampling: str,
    start_index: int,
    retailer_limit: Optional[int],
    validation_model: str,
    max_candidates: int,
    mega_batch_size: int,
    force_revalidate: bool,
    disable_auto_validation: bool,
    verbose: bool,
    fuzzy_threshold: float,
    parameter_file: Optional[str],
    disable_auto_opt: bool,
    use_images: bool,
    image_weight: float,
    use_attributes: bool,
    attribute_weight: float,
    smart_image_matching: bool,
    skip_fuzzy: bool,
    use_cleaned_gt: bool,
    full_catalog: bool,
):
    """End-to-end autonomous product matching workflow with optimizations.

    Optimized for 80%+ recall with:
    - Default fuzzy_threshold: 25% (down from 30%)
    - Default max_candidates: 30 (up from 15)
    - Auto-validation: disabled by default (use --enable-auto-validation to enable)
    - Auto-optimization: enabled by default (use --disable-auto-opt to force exact threshold)
    """

    # Track whether fuzzy_threshold was explicitly provided by user
    threshold_explicitly_set = ctx.get_parameter_source('fuzzy_threshold') != click.core.ParameterSource.DEFAULT

    # Load tiered matching configuration
    tier_config = get_tiered_config()

    # Override tier config based on command-line flags
    if skip_fuzzy:
        tier_config['tier3_enabled'] = False

    # Load parameters from file if provided
    weights = {}
    if parameter_file:
        console.print(f"[cyan]Loading parameters from {parameter_file}...[/cyan]")
        with open(parameter_file, 'r') as f:
            params = json.load(f)
            # If threshold is in file, treat it as explicitly set
            if 'fuzzy_threshold' in params:
                fuzzy_threshold = params['fuzzy_threshold']
                threshold_explicitly_set = True
            max_candidates = params.get('max_candidates', max_candidates)
            mega_batch_size = params.get('batch_size', mega_batch_size)
            # Load weights
            weights = {
                'weight_name': params.get('weight_name', 0.4),
                'weight_brand': params.get('weight_brand', 0.1),
                'weight_description': params.get('weight_description', 0.3),
                'weight_category': params.get('weight_category', 0.2),
            }
            console.print("[green]✓ Parameters loaded from file[/green]")

    # Initialize CLIP matcher if image matching is enabled
    clip_matcher = None
    if use_images:
        if not IMAGE_MATCHING_AVAILABLE:
            console.print("[red]✗ Image matching requested but dependencies not available[/red]")
            console.print("[yellow]  Install with: pip install transformers torch pillow[/yellow]")
            return
        try:
            console.print("[cyan]Initializing CLIP image matcher...[/cyan]")
            clip_matcher = CLIPImageMatcher()
            console.print("[green]✓ CLIP matcher initialized[/green]")
        except Exception as e:
            console.print(f"[red]✗ Failed to initialize CLIP matcher: {e}[/red]")
            return

    # Check attribute matching availability
    if use_attributes and not ATTRIBUTE_MATCHING_AVAILABLE:
        console.print("[yellow]Warning: Attribute matching requested but module not available[/yellow]")
        use_attributes = False

    # Generate workflow ID
    workflow_id = generate_short_id()

    # Build configuration panel text
    config_text = (
        f"[bold blue]E2E Auto Matcher Workflow[/bold blue]\n\n"
        f"[cyan]Workflow ID:[/cyan] {workflow_id}\n"
        f"[cyan]Catalog Mode:[/cyan] {'Full Catalog' if full_catalog else 'GT-Filtered'}\n"
        f"[cyan]Validation Model:[/cyan] {validation_model}\n"
        f"[cyan]Fuzzy Threshold:[/cyan] {fuzzy_threshold}%\n"
        f"[cyan]Max Candidates:[/cyan] {max_candidates}\n"
        f"[cyan]Mega Batch Size:[/cyan] {mega_batch_size}\n"
        f"[cyan]Auto-validation:[/cyan] {'Disabled (all to LLM)' if disable_auto_validation else 'Enabled'}\n"
        f"[cyan]Force Revalidate:[/cyan] {'Yes' if force_revalidate else 'No'}\n"
    )

    # Add tiered matching strategy info
    config_text += f"\n[bold yellow]Tiered Matching Strategy[/bold yellow]\n"
    config_text += f"[cyan]  • Tier 1 (Exact):[/cyan] {'Enabled' if tier_config['tier1_enabled'] else 'Disabled'}\n"
    config_text += f"[cyan]  • Tier 2 (Vector):[/cyan] {'Enabled' if tier_config['tier2_enabled'] else 'Disabled'} (threshold: {tier_config['tier2_vector_threshold']})\n"
    config_text += f"[cyan]  • Tier 3 (Fuzzy):[/cyan] {'Enabled' if tier_config['tier3_enabled'] else 'Disabled'}\n"
    use_union = tier_config.get('use_union', False)
    if use_union:
        config_text += f"[cyan]  • Mode:[/cyan] [bold green]Union[/bold green] (combine all tiers)\n"
    else:
        config_text += f"[cyan]  • Mode:[/cyan] Early Exit ({'Yes' if tier_config['early_exit'] else 'No'})\n"

    # Add hybrid matching info
    if use_images or use_attributes:
        config_text += f"\n[bold yellow]Hybrid Matching Enabled[/bold yellow]\n"
        if use_images:
            config_text += f"[cyan]  • Image similarity:[/cyan] {image_weight:.0%} (Smart: {'Yes' if smart_image_matching else 'No'})\n"
        if use_attributes:
            config_text += f"[cyan]  • Attribute similarity:[/cyan] {attribute_weight:.0%}\n"
        text_weight = 1.0 - (image_weight if use_images else 0) - (attribute_weight if use_attributes else 0)
        config_text += f"[cyan]  • Text similarity:[/cyan] {text_weight:.0%}\n"

    console.print(
        Panel(
            config_text,
            title="[bold blue]Configuration[/bold blue]",
            border_style="blue",
        )
    )

    if dry_run:
        console.print("[yellow]DRY RUN MODE - No actual execution[/yellow]\n")
        console.print("[green]✓ Configuration validated[/green]")
        console.print(f"[green]✓ Would process up to {max_products or 'all'} products[/green]")
        console.print(f"[green]✓ Validation model: {validation_model}[/green]")
        console.print(f"[green]✓ Optimizations: {'Disabled (all to LLM)' if disable_auto_validation else 'Enabled (rule-based filtering)'}[/green]")
        return

    # Load checkpoint if resuming
    checkpoint = None
    previous_results = {}
    iteration = 1

    if resume and os.path.exists(CHECKPOINT_FILE):
        with open(CHECKPOINT_FILE, "r", encoding="utf-8") as f:
            checkpoint = json.load(f)
        iteration = checkpoint.get('iteration', 1) + 1
        previous_results = checkpoint.get('results', {})
        console.print(f"[green]✓ Loaded checkpoint from iteration {checkpoint.get('iteration', 0)}[/green]")

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Save workflow configuration
    config_file = os.path.join(OUTPUT_DIR, f"workflow_{workflow_id}_config.json")
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump({
            "workflow_id": workflow_id,
            "catalog_mode": "full_catalog" if full_catalog else "gt_filtered",
            "validation_model": validation_model,
            "fuzzy_threshold": fuzzy_threshold,
            "max_candidates": max_candidates,
            "mega_batch_size": mega_batch_size,
            "auto_validation_enabled": not disable_auto_validation,
            "force_revalidate": force_revalidate,
            "use_images": use_images,
            "image_weight": image_weight,
            "use_attributes": use_attributes,
            "attribute_weight": attribute_weight,
            "smart_image_matching": smart_image_matching,
            "timestamp": datetime.now().isoformat(),
        }, f, indent=2)

    console.print(f"\n[green]✓ Workflow configuration saved to {config_file}[/green]")

    # Initialize tier distribution tracking
    tier_stats = {
        'tier1_count': 0,  # Products matched in Tier 1
        'tier2_count': 0,  # Products matched in Tier 2
        'tier3_count': 0,  # Products matched in Tier 3
        'no_match_count': 0,  # Products with no matches
        'tier1_avg_candidates': [],  # List of candidate counts for averaging
        'tier2_avg_candidates': [],
        'tier3_avg_candidates': [],
    }

    # PHASE 1: Load Thai Watsadu products
    console.print("\n[bold cyan]Phase 1: Loading Products[/bold cyan]")

    # Initialize retailer map BEFORE ground truth loading so we can filter by selected retailers
    retailer_map = {
        'HomePro': 'homepro_products.json',
        'DoHome': 'dohome_products.json',
        'Boonthavorn': 'boonthavorn_products.json',
        'GlobalHouse': 'globalhouse_products.json',
        'MegaHome': 'megahome_products.json',
    }

    if retailers:
        retailer_map = {k: v for k, v in retailer_map.items() if k in retailers}

    # Extract selected retailer names for ground truth filtering
    selected_retailers = set(retailer_map.keys())
    console.print(f"[cyan]→ Selected retailers: {', '.join(sorted(selected_retailers))}[/cyan]")

    # Determine which ground truth file(s) to load
    gt_file_paths = _get_ground_truth_file_paths(retailers, use_cleaned_gt)
    thaiwatsadu_file = "apps/product_master/thaiwatsadu_products.json"

    # Load ground truth data once for both products and matching logic
    ground_truth_urls = set()
    all_products = []

    # Display which GT files are being loaded
    if len(gt_file_paths) == 1 and gt_file_paths[0][1] == "all":
        console.print(f"[cyan]→ Loading centralized ground truth: {gt_file_paths[0][0]}[/cyan]")
    else:
        console.print(f"[cyan]→ Loading per-retailer ground truth files:[/cyan]")
        for file_path, retailer in gt_file_paths:
            console.print(f"[cyan]   • {retailer}: {file_path}[/cyan]")

    if os.path.exists(thaiwatsadu_file):
        try:
            # Load ground truth data from per-retailer or centralized file(s)
            gt_data = []
            total_entries_loaded = 0

            for file_path, retailer in gt_file_paths:
                if os.path.exists(file_path):
                    with open(file_path, "r", encoding="utf-8") as f:
                        retailer_data = json.load(f)
                        entries_count = len(retailer_data)
                        gt_data.extend(retailer_data)
                        total_entries_loaded += entries_count
                        if retailer != "all":
                            console.print(f"[cyan]   ✓ Loaded {entries_count} entries from {retailer}[/cyan]")

            if not gt_data:
                console.print("[yellow]⚠ No ground truth data loaded[/yellow]")
                console.print("[yellow]→ Running without ground truth metrics[/yellow]")
            else:
                # Extract ThaiWatsadu URLs directly from loaded ground truth
                # Per-retailer files are already filtered, so we just extract ThaiWatsadu URLs
                tw_urls_with_matches = set()
                for entry in gt_data:
                    if entry.get('retailer') == 'ThaiWatsadu':
                        tw_urls_with_matches.add(entry['url'])

                ground_truth_urls = tw_urls_with_matches

                # Count unique products by product_key
                unique_product_keys = set(entry.get('product_key') for entry in gt_data if entry.get('retailer') == 'ThaiWatsadu')
                total_tw_products = len(unique_product_keys)

                console.print(f"[cyan]→ Total entries loaded: {total_entries_loaded}[/cyan]")
                console.print(f"[cyan]→ Found {total_tw_products} unique ThaiWatsadu products in ground truth[/cyan]")
                console.print(f"[cyan]→ Found {len(ground_truth_urls)} unique ThaiWatsadu URLs with matches[/cyan]")

                # Load full Thai Watsadu product data and filter to ground truth products
                with open(thaiwatsadu_file, "r", encoding="utf-8") as f:
                    tw_all_products = json.load(f)

                # Filter based on catalog mode
                if full_catalog:
                    # Use entire catalog (all 5,179 products)
                    all_products = tw_all_products
                    console.print(f"[cyan]→ Loaded {len(tw_all_products)} total products from thaiwatsadu_products.json[/cyan]")
                    console.print(f"[bold yellow]→ Full Catalog Mode: Using all products (not filtered by ground truth)[/bold yellow]")
                else:
                    # Filter to ONLY products with URLs in ground truth for fair baseline comparison
                    all_products = [p for p in tw_all_products if p.get('url') in ground_truth_urls]
                    console.print(f"[cyan]→ Loaded {len(tw_all_products)} total products from thaiwatsadu_products.json[/cyan]")
                    console.print(f"[cyan]→ Filtered to {len(all_products)} products with verified matches[/cyan]")

        except Exception as e:
            console.print(f"[yellow]⚠ Warning: Could not load ground truth files: {e}[/yellow]")
            console.print(f"[yellow]   Error details: {str(e)}[/yellow]")
            console.print("[yellow]→ Continuing without ground truth metrics[/yellow]")
    else:
        console.print(f"[yellow]⚠ Ground truth file not found: {thaiwatsadu_file}[/yellow]")
        console.print("[yellow]→ Running without ground truth metrics (cannot calculate recall/precision)[/yellow]")

    # If max_products specified, randomly select from all products
    if max_products and all_products:
        if len(all_products) > max_products:
            all_products = random.sample(all_products, max_products)

        console.print(f"[cyan]→ Randomly selected {len(all_products)} products from filtered set[/cyan]")

    console.print(f"[green]✓ Loaded {len(all_products)} Thai Watsadu products for testing[/green]")

    # Create ground truth coverage tracking
    gt_coverage_map = {}
    products_with_gt = 0
    products_without_gt = 0

    for product in all_products:
        product_url = product.get('url')
        has_gt = product_url in ground_truth_urls
        gt_coverage_map[product_url] = has_gt
        if has_gt:
            products_with_gt += 1
        else:
            products_without_gt += 1

    # Report ground truth coverage
    if full_catalog:
        gt_coverage_pct = (products_with_gt / len(all_products) * 100) if all_products else 0
        console.print(f"\n[bold yellow]Ground Truth Coverage[/bold yellow]")
        console.print(f"[cyan]→ Total products:[/cyan] {len(all_products)}")
        console.print(f"[cyan]→ Products with GT answers:[/cyan] {products_with_gt} ({gt_coverage_pct:.1f}%)")
        console.print(f"[cyan]→ Products without GT answers:[/cyan] {products_without_gt} ({100-gt_coverage_pct:.1f}%)")
        if products_without_gt > 0:
            console.print(f"[yellow]→ Note: Metrics will only be calculated for {products_with_gt} products with known GT answers[/yellow]")

    if previous_results:
        products_to_process = _filter_unchanged_products(all_products, previous_results)
        console.print(f"[yellow]→ Skipping {len(all_products) - len(products_to_process)} high-confidence matches[/yellow]")
        console.print(f"[cyan]→ Processing {len(products_to_process)} products (new + low/medium confidence)[/cyan]")
    else:
        products_to_process = all_products

    # Display skip-fuzzy warning if applicable
    if skip_fuzzy:
        console.print("[yellow]⚠ Tier 3 (Fuzzy Fallback) disabled via --skip-fuzzy flag[/yellow]")

    # PHASE 2: Run tiered matching (Exact → Vector → Fuzzy)
    console.print("\n[bold cyan]Phase 2: Tiered Product Matching[/bold cyan]")
    console.print("[cyan]→ Strategy: Exact Match (Tier 1) → Vector Search (Tier 2) → Fuzzy Fallback (Tier 3)[/cyan]")

    # Load competitor products using the retailer_map already initialized in Phase 1
    competitor_products = []
    for retailer_name, filename in retailer_map.items():
        filepath = f"apps/product_master/{filename}"
        if os.path.exists(filepath):
            with open(filepath, "r", encoding="utf-8") as f:
                products = json.load(f)
                for p in products:
                    p['retailer'] = retailer_name
                competitor_products.extend(products)
                console.print(f"[green]✓ Loaded {len(products)} products from {retailer_name}[/green]")
        else:
            console.print(f"[yellow]⚠ Skipping {retailer_name} (file not found)[/yellow]")

    console.print(f"\n[cyan]Total competitor products: {len(competitor_products)}[/cyan]")

    # OPTIMIZATION: Pre-normalize all competitor product names ONCE (instead of per-comparison)
    # This reduces normalization calls from ~30M to ~6K (5,000x reduction!)
    # Expected performance improvement: 30-50% faster fuzzy matching phase
    console.print("\n[yellow]Pre-normalizing competitor product names...[/yellow]")
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        normalize_task = progress.add_task(
            f"Normalizing {len(competitor_products)} products...",
            total=len(competitor_products)
        )

        for product in competitor_products:
            # Pre-normalize product_name field (main matching field)
            product_name = product.get('product_name', '') or product.get('name', '')
            if product_name:
                try:
                    # Use advanced normalization with fuzzy mode
                    normalized = normalize_product_name(product_name, mode='fuzzy')
                    product['normalized_name'] = normalized
                except Exception as e:
                    # Fallback to basic normalization if advanced fails
                    product['normalized_name'] = _normalize_text(product_name)
            else:
                product['normalized_name'] = ''

            # Also pre-normalize other fields for efficiency
            # (brand, description, category can be normalized once too)
            brand = product.get('brand', '')
            if brand:
                product['normalized_brand'] = _normalize_text(brand)
            else:
                product['normalized_brand'] = ''

            description = product.get('description', '')
            if description:
                product['normalized_description'] = _normalize_text(description)
            else:
                product['normalized_description'] = ''

            category = product.get('category', '')
            if category:
                product['normalized_category'] = _normalize_text(category)
            else:
                product['normalized_category'] = ''

            progress.update(normalize_task, advance=1)

    console.print(f"[green]✓ Pre-normalized {len(competitor_products)} competitor product names[/green]")
    console.print("[dim]  → Normalization will be reused across all fuzzy matching comparisons[/dim]")

    # Initialize vector search client once (reused across all products)
    vector_search = None
    global VECTOR_SEARCH_SKIP_REASON

    if tier_config['tier2_enabled'] and VECTOR_SEARCH_AVAILABLE:
        # Pre-flight check: Validate environment variables are present
        supabase_url = os.getenv('NEXT_PUBLIC_SUPABASE_URL')
        supabase_key = os.getenv('NEXT_PUBLIC_SUPABASE_ANON_KEY')

        if not supabase_url or not supabase_key:
            VECTOR_SEARCH_SKIP_REASON = "missing Supabase credentials"
            console.print("[yellow]⚠ Vector search initialization skipped: Missing Supabase credentials[/yellow]")
            console.print("[yellow]  Required environment variables:[/yellow]")
            console.print(f"[yellow]    - NEXT_PUBLIC_SUPABASE_URL: {'✓ set' if supabase_url else '✗ missing'}[/yellow]")
            console.print(f"[yellow]    - NEXT_PUBLIC_SUPABASE_ANON_KEY: {'✓ set' if supabase_key else '✗ missing'}[/yellow]")
            console.print("[yellow]  → Configure these in .env file to enable Tier 2 (vector search)[/yellow]")
            console.print("[yellow]  → Falling back to Tier 3 (fuzzy matching) for all products[/yellow]")
        else:
            # Attempt to initialize vector search with detailed error handling
            try:
                # Pre-flight: validate database configuration
                from database.database_config import DatabaseConfig
                try:
                    config = DatabaseConfig()
                    config.validate()
                except ValueError as e:
                    VECTOR_SEARCH_SKIP_REASON = "invalid database configuration"
                    console.print(f"[yellow]⚠ Vector search initialization failed: {e}[/yellow]")
                    console.print("[yellow]  → Check .env file for correct Supabase credentials[/yellow]")
                    console.print("[yellow]  → Will skip Tier 2 (vector search)[/yellow]")
                    vector_search = None
                else:
                    # Configuration is valid, initialize VectorSearch
                    vector_search = VectorSearch()
                    VECTOR_SEARCH_SKIP_REASON = None
                    console.print("[green]✓ Vector search client initialized[/green]")

            except ImportError as e:
                VECTOR_SEARCH_SKIP_REASON = "missing dependencies (supabase-py, sentence-transformers)"
                console.print(f"[yellow]⚠ Vector search initialization failed: Missing dependencies[/yellow]")
                console.print(f"[yellow]  → {e}[/yellow]")
                console.print("[yellow]  → Install: pip install supabase sentence-transformers[/yellow]")
                console.print("[yellow]  → Will skip Tier 2 (vector search)[/yellow]")
            except ValueError as e:
                VECTOR_SEARCH_SKIP_REASON = "configuration error"
                console.print(f"[yellow]⚠ Vector search initialization failed: {e}[/yellow]")
                console.print("[yellow]  → Check database configuration in .env[/yellow]")
                console.print("[yellow]  → Will skip Tier 2 (vector search)[/yellow]")
            except Exception as e:
                VECTOR_SEARCH_SKIP_REASON = f"initialization error: {type(e).__name__}"
                console.print(f"[yellow]⚠ Vector search initialization failed: {type(e).__name__}: {e}[/yellow]")
                console.print("[yellow]  → See error above for details[/yellow]")
                console.print("[yellow]  → Will skip Tier 2 (vector search)[/yellow]")
    elif tier_config['tier2_enabled'] and not VECTOR_SEARCH_AVAILABLE:
        VECTOR_SEARCH_SKIP_REASON = "vector search module not available"
        console.print("[yellow]⚠ Vector search disabled: Module not available[/yellow]")
        if VECTOR_SEARCH_IMPORT_ERROR:
            console.print(f"[yellow]  → Import error: {VECTOR_SEARCH_IMPORT_ERROR}[/yellow]")
        console.print("[yellow]  → Ensure database.vector_search module is present[/yellow]")

    # Use the user-provided threshold or optimize if using default
    fuzzy_threshold_current = fuzzy_threshold  # Use the passed parameter
    max_candidates_setting = max_candidates  # Use the passed parameter

    # Only auto-optimize if not disabled AND user did not explicitly set threshold
    if not disable_auto_opt and not threshold_explicitly_set:
        # Do initial sampling to optimize threshold (10% of products or 20, whichever is smaller)
        sample_size = min(20, max(5, len(products_to_process) // 10))
        sample_products = products_to_process[:sample_size]

        console.print(f"\n[yellow]Auto-Optimization: Testing thresholds on {sample_size} products...[/yellow]")

        # Test different thresholds to find optimal setting
        thresholds_to_test = [20.0, 25.0, 30.0, 35.0]
        best_threshold = 25.0
        best_avg_candidates = 0

        for test_threshold in thresholds_to_test:
            test_candidates = []
            for product in sample_products:
                matches = _find_fuzzy_matches(
                    product, competitor_products,
                    max_candidates=50,
                    threshold=test_threshold,
                    weights=weights,
                    clip_matcher=clip_matcher,
                    use_images=use_images,
                    image_weight=image_weight,
                    use_attributes=use_attributes,
                    attribute_weight=attribute_weight,
                    smart_image_matching=smart_image_matching
                )
                test_candidates.append(len(matches))

            avg_candidates = sum(test_candidates) / len(test_candidates)
            console.print(f"[dim]  Threshold {test_threshold:.0f}%: Avg {avg_candidates:.1f} candidates/product[/dim]")

            # Optimal is 5-15 candidates per product
            if 5 <= avg_candidates <= 15:
                best_threshold = test_threshold
                best_avg_candidates = avg_candidates
            elif avg_candidates < 5 and avg_candidates > best_avg_candidates:
                # Too few candidates, but better than current best
                best_threshold = test_threshold
                best_avg_candidates = avg_candidates

        fuzzy_threshold_current = best_threshold
        console.print(f"[green]✓ Auto-optimization complete: Selected threshold {fuzzy_threshold_current:.0f}% (avg {best_avg_candidates:.1f} candidates)[/green]")
    elif disable_auto_opt:
        console.print(f"[cyan]→ Auto-optimization SKIPPED (disabled via --disable-auto-opt, using threshold: {fuzzy_threshold_current:.0f}%)[/cyan]")
    else:
        console.print(f"[cyan]→ Auto-optimization SKIPPED (user specified threshold: {fuzzy_threshold_current:.0f}%)[/cyan]")

    # If we're getting too few candidates, increase max_candidates (only if optimization ran)
    if not disable_auto_opt and not threshold_explicitly_set and 'best_avg_candidates' in locals() and best_avg_candidates < 3:
        max_candidates_setting = 50
        console.print(f"[yellow]→ Increased max candidates to {max_candidates_setting} due to low match rate[/yellow]")

    # Initialize tier performance timing
    import time
    tier_timing = {'tier1': 0.0, 'tier2': 0.0, 'tier3': 0.0}

    fuzzy_results = {}
    console.print(f"\n[cyan]Matching {len(products_to_process)} products with tiered strategy...[/cyan]")

    # Check if union approach is enabled
    use_union = tier_config.get('use_union', False)
    tier_boosts = {
        1: tier_config.get('tier1_boost', 1.20),
        2: tier_config.get('tier2_boost', 1.10),
        3: tier_config.get('tier3_boost', 1.00),
    }

    for product in track(products_to_process, description="Tiered matching"):
        product_key = product.get('product_key') or product.get('url', '') or product.get('name', '')
        product_url = product.get('url')

        # Check if product has ground truth answer
        has_gt_answer = gt_coverage_map.get(product_url, False)
        if verbose and full_catalog and not has_gt_answer:
            console.print(f"[dim yellow]  Product has no GT answer - match quality unknown[/dim yellow]")

        candidates = []
        matched_tier = None
        tiers_used = []  # Track which tiers contributed (for union mode)

        if use_union:
            # UNION APPROACH: Run all tiers and combine candidates
            all_candidates = []

            # TIER 1: Exact Match
            if tier_config['tier1_enabled']:
                tier1_start = time.time()
                tier1_candidates = try_exact_match(product, competitor_products)
                tier_timing['tier1'] += time.time() - tier1_start
                if tier1_candidates:
                    # Tag candidates with tier source
                    for c in tier1_candidates:
                        c['tier_source'] = 1
                        c['overall_similarity'] = c.get('overall_similarity', 100.0)  # Exact = 100%
                    all_candidates.extend(tier1_candidates)
                    tiers_used.append(1)
                    tier_stats['tier1_count'] += 1
                    tier_stats['tier1_avg_candidates'].append(len(tier1_candidates))

            # TIER 2: Vector Search (always run in union mode)
            if tier_config['tier2_enabled']:
                tier2_start = time.time()
                tier2_candidates = try_vector_search(
                    product,
                    vector_search,
                    max_candidates=tier_config['tier2_vector_limit'],
                    min_similarity=tier_config['tier2_vector_threshold'],
                    target_retailers=tuple(retailer_map.keys()) if retailer_map else None
                )
                tier_timing['tier2'] += time.time() - tier2_start
                if tier2_candidates:
                    # Tag candidates with tier source
                    for c in tier2_candidates:
                        c['tier_source'] = 2
                    all_candidates.extend(tier2_candidates)
                    tiers_used.append(2)
                    tier_stats['tier2_count'] += 1
                    tier_stats['tier2_avg_candidates'].append(len(tier2_candidates))

            # TIER 3: Fuzzy Fallback (always run in union mode)
            if tier_config['tier3_enabled']:
                tier3_start = time.time()
                tier3_candidates = try_fuzzy_fallback(
                    product, competitor_products,
                    max_candidates=max_candidates_setting,
                    threshold=fuzzy_threshold_current,
                    weights=weights,
                    clip_matcher=clip_matcher,
                    use_images=use_images,
                    image_weight=image_weight,
                    use_attributes=use_attributes,
                    attribute_weight=attribute_weight,
                    smart_image_matching=smart_image_matching
                )
                tier_timing['tier3'] += time.time() - tier3_start
                if tier3_candidates:
                    # Tag candidates with tier source
                    for c in tier3_candidates:
                        c['tier_source'] = 3
                    all_candidates.extend(tier3_candidates)
                    tiers_used.append(3)
                    tier_stats['tier3_count'] += 1
                    tier_stats['tier3_avg_candidates'].append(len(tier3_candidates))

            # Merge candidates from all tiers (deduplicate by product_key)
            candidates = _merge_union_candidates(all_candidates, tier_boosts)
            matched_tier = min(tiers_used) if tiers_used else None  # Report primary tier

        else:
            # ORIGINAL APPROACH: Early exit when tier finds matches
            # TIER 1: Exact Match
            if tier_config['tier1_enabled']:
                tier1_start = time.time()
                candidates = try_exact_match(product, competitor_products)
                tier_timing['tier1'] += time.time() - tier1_start
                if candidates and tier_config['early_exit']:
                    matched_tier = 1
                    tier_stats['tier1_count'] += 1
                    tier_stats['tier1_avg_candidates'].append(len(candidates))

            # TIER 2: Vector Search (only if Tier 1 failed or early_exit disabled)
            if not matched_tier and tier_config['tier2_enabled']:
                tier2_start = time.time()
                candidates = try_vector_search(
                    product,
                    vector_search,
                    max_candidates=tier_config['tier2_vector_limit'],
                    min_similarity=tier_config['tier2_vector_threshold'],
                    target_retailers=tuple(retailer_map.keys()) if retailer_map else None
                )
                tier_timing['tier2'] += time.time() - tier2_start
                if candidates and tier_config['early_exit']:
                    matched_tier = 2
                    tier_stats['tier2_count'] += 1
                    tier_stats['tier2_avg_candidates'].append(len(candidates))

            # TIER 3: Fuzzy Fallback (only if Tiers 1-2 failed)
            if not matched_tier and tier_config['tier3_enabled']:
                tier3_start = time.time()
                candidates = try_fuzzy_fallback(
                    product, competitor_products,
                    max_candidates=max_candidates_setting,
                    threshold=fuzzy_threshold_current,
                    weights=weights,
                    clip_matcher=clip_matcher,
                    use_images=use_images,
                    image_weight=image_weight,
                    use_attributes=use_attributes,
                    attribute_weight=attribute_weight,
                    smart_image_matching=smart_image_matching
                )
                tier_timing['tier3'] += time.time() - tier3_start
                if candidates:
                    matched_tier = 3
                    tier_stats['tier3_count'] += 1
                    tier_stats['tier3_avg_candidates'].append(len(candidates))

        # Track no-match cases
        if not candidates:
            tier_stats['no_match_count'] += 1

        # Pre-rank candidates (with specification-aware scoring)
        ranked = _pre_rank_candidates(
            candidates,
            max_candidates=max_candidates_setting,
            source_product=product  # Pass source product for spec checking
        )
        fuzzy_results[product_key] = {
            'product': product,
            'candidates': ranked,
            'matched_tier': matched_tier,
            'tiers_used': tiers_used if use_union else [matched_tier] if matched_tier else [],
        }

    console.print(f"[green]✓ Generated fuzzy candidates for {len(fuzzy_results)} products[/green]")
    if fuzzy_results:
        console.print(f"[cyan]→ Avg candidates per product: {sum(len(r['candidates']) for r in fuzzy_results.values()) / len(fuzzy_results):.1f}[/cyan]")

    # Tier Distribution Report
    total_processed = len(products_to_process)
    console.print("\n[bold cyan]Tier Distribution Report[/bold cyan]")

    tier_table = Table(title="Matching Tier Statistics")
    tier_table.add_column("Tier", style="cyan")
    tier_table.add_column("Products", style="green", justify="right")
    tier_table.add_column("Percentage", style="yellow", justify="right")
    tier_table.add_column("Avg Candidates", style="blue", justify="right")

    # Tier 1 stats
    tier1_pct = (tier_stats['tier1_count'] / total_processed * 100) if total_processed > 0 else 0
    tier1_avg = sum(tier_stats['tier1_avg_candidates']) / len(tier_stats['tier1_avg_candidates']) if tier_stats['tier1_avg_candidates'] else 0
    tier_table.add_row("Tier 1 (Exact)", str(tier_stats['tier1_count']), f"{tier1_pct:.1f}%", f"{tier1_avg:.1f}")

    # Tier 2 stats
    tier2_pct = (tier_stats['tier2_count'] / total_processed * 100) if total_processed > 0 else 0
    tier2_avg = sum(tier_stats['tier2_avg_candidates']) / len(tier_stats['tier2_avg_candidates']) if tier_stats['tier2_avg_candidates'] else 0
    tier_table.add_row("Tier 2 (Vector)", str(tier_stats['tier2_count']), f"{tier2_pct:.1f}%", f"{tier2_avg:.1f}")

    # Tier 3 stats
    tier3_pct = (tier_stats['tier3_count'] / total_processed * 100) if total_processed > 0 else 0
    tier3_avg = sum(tier_stats['tier3_avg_candidates']) / len(tier_stats['tier3_avg_candidates']) if tier_stats['tier3_avg_candidates'] else 0
    tier_table.add_row("Tier 3 (Fuzzy)", str(tier_stats['tier3_count']), f"{tier3_pct:.1f}%", f"{tier3_avg:.1f}")

    # No match stats
    no_match_pct = (tier_stats['no_match_count'] / total_processed * 100) if total_processed > 0 else 0
    tier_table.add_row("No Match", str(tier_stats['no_match_count']), f"{no_match_pct:.1f}%", "-")

    console.print(tier_table)

    # Tier Performance Report
    console.print(f"\n[bold cyan]Tier Performance:[/bold cyan]")
    console.print(f"  Tier 1: {tier_timing['tier1']:.2f}s")
    console.print(f"  Tier 2: {tier_timing['tier2']:.2f}s")
    console.print(f"  Tier 3: {tier_timing['tier3']:.2f}s")
    console.print(f"  Total Phase 2: {sum(tier_timing.values()):.2f}s")

    # Expected vs Actual comparison
    console.print(f"\n[bold cyan]Expected Distribution:[/bold cyan]")
    console.print(f"  Tier 1: 30%, Tier 2: 60%, Tier 3: 10%")
    console.print(f"\n[bold cyan]Actual Distribution:[/bold cyan]")
    console.print(f"  Tier 1: {tier1_pct:.1f}%, Tier 2: {tier2_pct:.1f}%, Tier 3: {tier3_pct:.1f}%")

    # PHASE 3: Apply auto-validation
    auto_validation_stats = {"auto_accepted": 0, "auto_rejected": 0, "needs_review": 0}

    if not disable_auto_validation:
        console.print("\n[bold cyan]Phase 3: Auto-Validation[/bold cyan]")

        validated_results = {}
        for product_key, data in fuzzy_results.items():
            product = data['product']
            candidates = data['candidates']

            validation = _apply_auto_validation_rules(product, candidates)
            auto_validation_stats["auto_accepted"] += len(validation["auto_accepted"])
            auto_validation_stats["auto_rejected"] += len(validation["auto_rejected"])
            auto_validation_stats["needs_review"] += len(validation["needs_review"])

            validated_results[product_key] = {
                'product': product,
                'auto_accepted': validation["auto_accepted"],
                'auto_rejected': validation["auto_rejected"],
                'needs_review': validation["needs_review"],
                'validated_matches': [],  # Will be populated by Phase 5.5
            }

        fuzzy_results = validated_results

        console.print(f"[green]✓ Auto-accepted: {auto_validation_stats['auto_accepted']} matches[/green]")
        console.print(f"[red]✗ Auto-rejected: {auto_validation_stats['auto_rejected']} matches[/red]")
        console.print(f"[yellow]? Needs review: {auto_validation_stats['needs_review']} matches[/yellow]")
    else:
        console.print("\n[yellow]Phase 3: Auto-Validation DISABLED[/yellow]")
        # When auto-validation is disabled, ALL candidates need review
        # Transform fuzzy_results to include all candidates as needs_review
        for product_key, data in fuzzy_results.items():
            # Wrap candidates consistently with auto-validation format
            candidates = data.get('candidates', [])
            data['needs_review'] = [{
                'candidate': candidate,
                'confidence': None,
                'reason': 'auto_validation_disabled',
            } for candidate in candidates]
            data['auto_accepted'] = []
            data['auto_rejected'] = []
            data['validated_matches'] = []  # Will be populated by Phase 5.5

    # PHASE 4: Prepare batches for LLM validation
    console.print("\n[bold cyan]Phase 4: Batch Preparation[/bold cyan]")

    products_needing_review = []
    for product_key, data in fuzzy_results.items():
        needs_review = data.get('needs_review', [])
        if needs_review:
            products_needing_review.append(data)

    console.print(f"[cyan]→ {len(products_needing_review)} products need LLM review[/cyan]")

    batches = []
    current_batch = []

    for data in products_needing_review:
        current_batch.append(data)
        if len(current_batch) >= mega_batch_size:
            batches.append(current_batch)
            current_batch = []

    if current_batch:
        batches.append(current_batch)

    console.print(f"[green]✓ Created {len(batches)} batches (batch size: {mega_batch_size})[/green]")

    # PHASE 5: LLM Validation via Claude Code
    console.print("\n[bold cyan]Phase 5: LLM Validation via Claude Code[/bold cyan]")
    console.print(f"[cyan]→ Model: {validation_model}[/cyan]")
    console.print(f"[cyan]→ Batches to validate: {len(batches)}[/cyan]")

    validated_results = []

    if batches:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            TimeElapsedColumn(),
            console=console
        ) as progress:
            task = progress.add_task(f"Validating batches", total=len(batches))

            for batch_idx, batch in enumerate(batches, 1):
                prompt = _format_batch_prompt(batch, batch_idx)

                batch_hash = _hash_batch_content(batch)
                cache_key = f"{validation_model}:{batch_hash}"

                cached_result = None
                if not force_revalidate and os.path.exists(VALIDATION_CACHE_FILE):
                    with open(VALIDATION_CACHE_FILE, "r", encoding="utf-8") as f:
                        cache = json.load(f)
                        if cache_key in cache:
                            cached_result = cache[cache_key].get('result')
                            console.print(f"[green]  Batch {batch_idx}: Using cached result[/green]")

                if cached_result:
                    validated_results.append(cached_result)
                else:
                    console.print(f"[cyan]  Batch {batch_idx}: Calling Claude Code ({validation_model})...[/cyan]")

                    batch_output_dir = os.path.join(OUTPUT_DIR, f"batch_{batch_idx:03d}")
                    os.makedirs(batch_output_dir, exist_ok=True)

                    # Map haiku to sonnet (agent module doesn't support haiku)
                    agent_model = "sonnet" if validation_model == "haiku" else validation_model

                    agent_request = AgentPromptRequest(
                        prompt=prompt,
                        adw_id=workflow_id,
                        agent_name=f"validator_batch_{batch_idx}",
                        model=agent_model,
                        working_dir=os.getcwd(),
                        output_file=os.path.join(batch_output_dir, "validation_result.json")
                    )

                    try:
                        response = prompt_claude_code_with_retry(agent_request)

                        if response and response.success:
                            # Parse validation results from Claude's response
                            parsed_validations = parse_validation_json(response.output)

                            batch_result = {
                                'batch_num': batch_idx,
                                'products': batch,
                                'claude_response': response.output,
                                'validations': parsed_validations,
                            }

                            validated_results.append(batch_result)
                            _save_to_validation_cache(batch, batch_result, validation_model)

                            # Show validation count
                            validation_count = len(parsed_validations)
                            match_count = sum(1 for v in parsed_validations.values() if v.get('is_match'))
                            console.print(f"[green]  Batch {batch_idx}: ✓ Validated successfully ({match_count}/{validation_count} matches)[/green]")
                        else:
                            console.print(f"[red]  Batch {batch_idx}: ✗ Validation failed[/red]")
                            validated_results.append({
                                'batch_num': batch_idx,
                                'products': batch,
                                'error': 'Validation failed',
                            })

                    except Exception as e:
                        console.print(f"[red]  Batch {batch_idx}: ✗ Error: {str(e)}[/red]")
                        validated_results.append({
                            'batch_num': batch_idx,
                            'products': batch,
                            'error': str(e),
                        })

                progress.update(task, advance=1)

        console.print(f"\n[green]✓ Validated {len(validated_results)} batches[/green]")
    else:
        console.print("[yellow]→ No batches to validate (all auto-validated or rejected)[/yellow]")

    # PHASE 5.5: Merge Validated Matches into Fuzzy Results
    console.print("\n[bold cyan]Phase 5.5: Merge Validated Matches[/bold cyan]")

    total_validated_matches = 0
    for batch_result in validated_results:
        # Skip batches with errors
        if 'error' in batch_result:
            continue

        batch_products = batch_result.get('products', [])
        validations = batch_result.get('validations', {})

        if not validations:
            console.print(f"[yellow]  Batch {batch_result.get('batch_num')}: No validations to merge[/yellow]")
            continue

        # Process each product in the batch
        for product_idx, product_data in enumerate(batch_products, start=1):
            # product_data is the fuzzy_results entry (has 'product', 'candidates', etc.)
            # The product_key is inside the 'product' dict
            product = product_data.get('product', {})
            product_key = product.get('product_key', '')
            if not product_key or product_key not in fuzzy_results:
                continue

            # Get needs_review candidates for this product
            needs_review = fuzzy_results[product_key].get('needs_review', [])

            # Initialize validated_matches list if not exists
            if 'validated_matches' not in fuzzy_results[product_key]:
                fuzzy_results[product_key]['validated_matches'] = []

            # Process each candidate
            for candidate_idx, candidate_item in enumerate(needs_review, start=1):
                validation_key = f"product_{product_idx}_candidate_{candidate_idx}"
                validation = validations.get(validation_key)

                if validation and validation.get('is_match'):
                    # This is a validated match - add to validated_matches
                    validated_match = {
                        'candidate': candidate_item.get('candidate', candidate_item),
                        'is_match': True,
                        'confidence': validation.get('confidence', 0.0),
                        'reasoning': validation.get('reasoning', ''),
                    }
                    fuzzy_results[product_key]['validated_matches'].append(validated_match)
                    total_validated_matches += 1

        batch_matches = sum(1 for v in validations.values() if v.get('is_match'))
        console.print(f"[green]  Batch {batch_result.get('batch_num')}: Merged {batch_matches} validated matches[/green]")

    console.print(f"[green]✓ Total validated matches merged: {total_validated_matches}[/green]")

    # PHASE 6: Results analysis
    console.print("\n[bold cyan]Phase 6: Results Analysis[/bold cyan]")

    final_results = {}
    for product_key, data in fuzzy_results.items():
        auto_accepted = data.get('auto_accepted', [])
        auto_rejected = data.get('auto_rejected', [])

        final_results[product_key] = {
            'product': data['product'],
            'auto_accepted_count': len(auto_accepted),
            'auto_rejected_count': len(auto_rejected),
            'llm_validated_count': 0,
            'total_candidates': len(auto_accepted) + len(auto_rejected) + len(data.get('needs_review', [])),
        }

    total_products = len(products_to_process)
    total_auto_accepted = auto_validation_stats['auto_accepted']
    total_auto_rejected = auto_validation_stats['auto_rejected']
    total_needs_review = auto_validation_stats['needs_review']
    total_llm_validated = len(validated_results)
    # Count total validated matches across all products
    validated_match_count = sum(len(data.get('validated_matches', [])) for data in fuzzy_results.values())

    console.print(f"[cyan]→ Total products processed: {total_products}[/cyan]")
    console.print(f"[green]→ Auto-accepted matches: {total_auto_accepted}[/green]")
    console.print(f"[red]→ Auto-rejected matches: {total_auto_rejected}[/red]")
    console.print(f"[yellow]→ LLM validated batches: {total_llm_validated}[/yellow]")
    console.print(f"[green]→ LLM validated matches: {validated_match_count}[/green]")

    # Save validation results in adw_show_progress.py compatible format
    # Transform fuzzy_results (dict) to product-oriented list format
    product_results_list = []
    for product_key, product_data in fuzzy_results.items():
        product_results_list.append({
            'product_key': product_key,
            'product': product_data.get('product', {}),
            'auto_accepted': product_data.get('auto_accepted', []),
            'validated_matches': product_data.get('validated_matches', []),
            'auto_rejected': product_data.get('auto_rejected', []),
            'needs_review': product_data.get('needs_review', []),
        })

    validation_output = {
        'workflow_id': workflow_id,
        'iteration': iteration,
        'timestamp': datetime.now().isoformat(),
        'processed_indices': list(range(len(products_to_process))),
        'batch_results': product_results_list,  # Product-oriented format, not batch-oriented
        'stats': {
            'total_products': total_products,
            'auto_accepted': total_auto_accepted,
            'auto_rejected': total_auto_rejected,
            'needs_review': total_needs_review,
            'llm_validated': total_llm_validated,
            'validated_match_count': validated_match_count,
        }
    }

    validation_file = "apps/output/.auto_validated.json"
    with open(validation_file, "w", encoding="utf-8") as f:
        json.dump(validation_output, f, indent=2, ensure_ascii=False)

    console.print(f"[green]✓ Validation results saved to {validation_file}[/green]")

    # PHASE 7: Save checkpoint
    console.print("\n[bold cyan]Phase 7: Checkpoint[/bold cyan]")

    checkpoint_data = {
        "workflow_id": workflow_id,
        "iteration": iteration,
        "timestamp": datetime.now().isoformat(),
        "config": {
            "validation_model": validation_model,
            "max_candidates": max_candidates,
            "mega_batch_size": mega_batch_size,
            "auto_validation_enabled": not disable_auto_validation,
        },
        "results": previous_results,
        "stats": {
            "products_processed": len(products_to_process),
            "total_products": len(all_products),
            "gt_coverage": {
                "catalog_mode": "full_catalog" if full_catalog else "gt_filtered",
                "products_with_gt": products_with_gt,
                "products_without_gt": products_without_gt,
                "gt_coverage_percentage": (products_with_gt / len(all_products) * 100) if len(all_products) > 0 else 0,
            },
            "tier_distribution": {
                "tier1_count": tier_stats['tier1_count'],
                "tier2_count": tier_stats['tier2_count'],
                "tier3_count": tier_stats['tier3_count'],
                "no_match_count": tier_stats['no_match_count'],
                "tier1_percentage": (tier_stats['tier1_count'] / len(products_to_process) * 100) if len(products_to_process) > 0 else 0,
                "tier2_percentage": (tier_stats['tier2_count'] / len(products_to_process) * 100) if len(products_to_process) > 0 else 0,
                "tier3_percentage": (tier_stats['tier3_count'] / len(products_to_process) * 100) if len(products_to_process) > 0 else 0,
            },
            "tier_performance": {
                "tier1_time": tier_timing['tier1'],
                "tier2_time": tier_timing['tier2'],
                "tier3_time": tier_timing['tier3'],
                "total_phase2_time": sum(tier_timing.values()),
            }
        }
    }

    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(checkpoint_data, f, indent=2, ensure_ascii=False)

    console.print(f"[green]✓ Checkpoint saved to {CHECKPOINT_FILE}[/green]")

    # Save fuzzy results
    results_file = os.path.join(OUTPUT_DIR, f"workflow_{workflow_id}_results.json")
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(fuzzy_results, f, indent=2, ensure_ascii=False)

    console.print(f"[green]✓ Results saved to {results_file}[/green]")

    # Save auto-validation audit with ensemble similarity metrics
    if not disable_auto_validation:
        # Collect ensemble similarity stats if available
        ensemble_stats = {}
        if ENSEMBLE_SIMILARITY_AVAILABLE:
            ensemble_config = get_ensemble_config()
            ensemble_stats = {
                "ensemble_enabled": ensemble_config.get('enabled', False),
                "ensemble_weights": ensemble_config.get('weights', {}),
                "model_bonus_enabled": ensemble_config.get('apply_model_bonus', False),
                "model_bonus_value": ensemble_config.get('model_match_bonus', 0),
            }

        audit_data = {
            "workflow_id": workflow_id,
            "timestamp": datetime.now().isoformat(),
            "stats": auto_validation_stats,
            "validation_rules": {
                "auto_accept_rule1": "Brand ≥90%, Model ≥80%, Price <30%, Same category (Very high confidence)",
                "auto_accept_rule2": "Brand ≥85%, Model ≥70%, Price <50%, Same category (High confidence)",
                "auto_accept_rule3": "Brand ≥95%, Model ≥70%, Price <70%, Same category (Medium confidence)",
                "auto_accept_rule4": "Brand ≥98%, Model <10% (missing), Price <5%, Same category (Perfect price match - price comparison use case)",
                "auto_reject_rule1": "Brand <30% (Very different brand)",
                "auto_reject_rule2": "Brand <50% AND Price >30% (Brand mismatch + price diff)",
                "auto_reject_rule3": "Price >150% (Extreme price difference)",
                "auto_reject_rule4": "Incompatible categories",
            },
            "ensemble_similarity": ensemble_stats,
            "improvements": {
                "target_precision": "60%+",
                "target_recall": "90%+",
                "target_f1": "72%+",
                "note": "Strict thresholds to minimize false positives (same-brand-different-product errors)",
                "algorithms": ["cosine (TF-IDF)", "jaccard (token-set)", "sequence (character-level)"],
            }
        }
        with open(AUTO_VALIDATION_AUDIT_FILE, "w", encoding="utf-8") as f:
            json.dump(audit_data, f, indent=2, ensure_ascii=False)
        console.print(f"[green]✓ Auto-validation audit saved to {AUTO_VALIDATION_AUDIT_FILE}[/green]")

    # Summary
    console.print("\n" + "="*60)
    console.print("[bold green]Workflow Complete[/bold green]")
    console.print("="*60)

    summary_table = Table(title="Results Summary")
    summary_table.add_column("Metric", style="cyan")
    summary_table.add_column("Count", style="green", justify="right")

    summary_table.add_row("Products Processed", str(len(products_to_process)))
    summary_table.add_row("Total Candidates Found", str(sum(len(r.get('candidates', [])) for r in fuzzy_results.values())))

    # Add tier breakdown
    tier1_pct = (tier_stats['tier1_count'] / len(products_to_process) * 100) if len(products_to_process) > 0 else 0
    tier2_pct = (tier_stats['tier2_count'] / len(products_to_process) * 100) if len(products_to_process) > 0 else 0
    tier3_pct = (tier_stats['tier3_count'] / len(products_to_process) * 100) if len(products_to_process) > 0 else 0
    summary_table.add_row("", "")  # Separator
    summary_table.add_row("Tier 1 (Exact) Matches", f"{tier_stats['tier1_count']} ({tier1_pct:.1f}%)")
    summary_table.add_row("Tier 2 (Vector) Matches", f"{tier_stats['tier2_count']} ({tier2_pct:.1f}%)")
    summary_table.add_row("Tier 3 (Fuzzy) Matches", f"{tier_stats['tier3_count']} ({tier3_pct:.1f}%)")

    if not disable_auto_validation:
        summary_table.add_row("", "")  # Separator
        summary_table.add_row("Auto-Accepted", str(auto_validation_stats['auto_accepted']), style="green")
        summary_table.add_row("Auto-Rejected", str(auto_validation_stats['auto_rejected']), style="red")
        summary_table.add_row("Needs LLM Review", str(auto_validation_stats['needs_review']), style="yellow")

    console.print(summary_table)

    console.print(f"\n[bold cyan]Output Files:[/bold cyan]")
    console.print(f"  • Configuration: [green]{config_file}[/green]")
    console.print(f"  • Fuzzy results: [green]{results_file}[/green]")
    console.print(f"  • Validation results: [green]{validation_file}[/green]")
    console.print(f"  • Checkpoint: [green]{CHECKPOINT_FILE}[/green]")
    if not disable_auto_validation:
        console.print(f"  • Auto-validation audit: [green]{AUTO_VALIDATION_AUDIT_FILE}[/green]")

    # OPTIMIZATION 4: Automated result conversion and progress reporting
    console.print(f"\n[bold cyan]Phase 8: Automated Reporting[/bold cyan]")

    # Step 1: Convert results automatically
    console.print(f"\n[cyan]→ Converting results to progress format...[/cyan]")
    convert_script = "adws/convert_e2e_results.py"
    if os.path.exists(convert_script):
        try:
            import subprocess
            result = subprocess.run(
                ["python3", convert_script],
                capture_output=True,
                text=True,
                timeout=30
            )
            if result.returncode == 0:
                console.print(f"[green]✓ Results converted successfully[/green]")
            else:
                console.print(f"[yellow]⚠ Conversion completed with warnings[/yellow]")
                if result.stderr:
                    console.print(f"[dim]{result.stderr[:200]}[/dim]")
        except Exception as e:
            console.print(f"[yellow]⚠ Could not auto-convert: {e}[/yellow]")
            console.print(f"[dim]  Run manually: python3 {convert_script}[/dim]")
    else:
        console.print(f"[yellow]⚠ Converter script not found: {convert_script}[/yellow]")

    # Step 2: Show progress report (adw_show_progress.py)
    console.print(f"\n[cyan]→ Generating progress report...[/cyan]")
    progress_script = "adws/adw_show_progress.py"
    if os.path.exists(progress_script):
        try:
            result = subprocess.run(
                ["uv", "run", progress_script],
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode == 0:
                console.print(f"\n[bold green]📊 PROGRESS REPORT:[/bold green]")
                console.print(result.stdout)
            else:
                console.print(f"[yellow]⚠ Progress report failed (exit code {result.returncode})[/yellow]")
                if result.stderr:
                    console.print(f"[dim]Error: {result.stderr[:200]}[/dim]")
        except Exception as e:
            console.print(f"[yellow]⚠ Could not generate progress report: {e}[/yellow]")
            console.print(f"[dim]  Run manually: uv run {progress_script}[/dim]")
    else:
        console.print(f"[yellow]⚠ Progress script not found: {progress_script}[/yellow]")

    # Step 3: Show enhanced evaluation report (optional, more detailed)
    console.print(f"\n[cyan]→ Generating evaluation report...[/cyan]")
    eval_script = "adws/evaluate_e2e_results.py"
    if os.path.exists(eval_script):
        try:
            result = subprocess.run(
                ["python3", eval_script],
                capture_output=True,
                text=True,
                timeout=60
            )
            if result.returncode == 0:
                console.print(f"\n[bold green]📊 EVALUATION REPORT:[/bold green]")
                console.print(result.stdout)
            else:
                console.print(f"[red]✗ Evaluation report failed with exit code {result.returncode}[/red]")
                if result.stderr:
                    console.print(f"[red]Error details:[/red]")
                    console.print(result.stderr)
                if result.stdout:
                    console.print(f"[yellow]Partial output:[/yellow]")
                    console.print(result.stdout)
                console.print(f"[dim]  Run manually to debug: python3 {eval_script}[/dim]")
        except Exception as e:
            console.print(f"[yellow]⚠ Could not auto-evaluate: {e}[/yellow]")
            console.print(f"[dim]  Run manually: python3 {eval_script}[/dim]")
    else:
        console.print(f"[yellow]⚠ Evaluation script not found: {eval_script}[/yellow]")

    console.print(f"\n[bold cyan]Manual Steps (if needed):[/bold cyan]")
    console.print(f"  1. Convert results: [cyan]python3 adws/convert_e2e_results.py[/cyan]")
    console.print(f"  2. View detailed metrics: [cyan]uv run adws/adw_show_progress.py[/cyan]")
    console.print(f"  3. Resume workflow: [cyan]uv run adws/adw_e2e_auto_matcher.py --resume[/cyan]")

    console.print(f"\n[green]✓ Complete E2E workflow finished![/green]")
    console.print(f"[dim]  Phases: Fuzzy Matching → Auto-Validation → Batching → LLM Validation → Analysis → Automated Reporting[/dim]")
    console.print(f"\n[bold cyan]🎯 Optimization Features:[/bold cyan]")
    console.print(f"  • Size-aware matching (handles 40mm vs 50mm variants)")
    console.print(f"  • Model family matching (ISON 877 series detection)")
    console.print(f"  • Token-based name matching (handles word reordering)")
    console.print(f"  • Fuzzy threshold: {fuzzy_threshold:.0f}% ({'user-specified' if fuzzy_threshold != 25.0 else 'auto-optimized' if not disable_auto_opt else 'user-specified'})")
    console.print(f"  • Max candidates: {max_candidates} per product")
    console.print(f"  • Auto-validation: {'Disabled (all to LLM)' if disable_auto_validation else 'Enabled (rule-based filtering)'}")


if __name__ == "__main__":
    main()
