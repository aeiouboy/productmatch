#!/usr/bin/env python3
"""
Product Matching Script for Thai Watsadu vs Competitors

This script compares Thai Watsadu products against competitor retailers to identify
similar products and analyze price differences using weighted fuzzy matching.

Usage:
    python3 apps/product_matcher.py [options]

Examples:
    # Run with default settings
    python3 apps/product_matcher.py

    # Run with custom confidence threshold
    python3 apps/product_matcher.py --threshold 70

    # Run for specific retailers only
    python3 apps/product_matcher.py --retailers HomePro DoHome

    # Run with verbose output
    python3 apps/product_matcher.py --verbose

Author: Claude Code
Date: 2025-11-07
"""

import json
import os
import re
import argparse
import sys
from typing import Dict, List, Tuple, Any, Optional
from datetime import datetime
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial

try:
    from rapidfuzz import fuzz, process
except ImportError:
    print("Error: rapidfuzz library not found. Installing...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "rapidfuzz"])
    from rapidfuzz import fuzz, process

# Import configuration
import matching_config as config
from matching_state import StateManager, MatchingState
from text_normalizer import (
    normalize_product_name,
    extract_brand_model_specs,
    extract_model_number_patterns,
    extract_dimensions,
    normalize_brand_name,
    extract_tokens,
)


def _process_single_product_worker(args: Tuple) -> Optional[Tuple[Optional[Dict], str]]:
    """
    Wrapper function for parallel processing.
    This function unpacks arguments and calls the actual processing logic.

    Args:
        args: Tuple containing (tw_product, competitor_products, threshold, config_dict, product_id)

    Returns:
        Optional[Tuple]: (Product result with matches or None, product_id)
    """
    # Handle both old (4-arg) and new (5-arg) calling conventions
    if len(args) == 5:
        tw_product, competitor_products, threshold, config_dict, product_id = args
    else:
        tw_product, competitor_products, threshold, config_dict = args
        product_id = tw_product.get('product_id') or tw_product.get('name', 'unknown')

    # Import here to avoid pickling issues
    import matching_config as config
    from rapidfuzz import fuzz
    from text_normalizer import normalize_product_name, extract_model_number_patterns, extract_dimensions, normalize_brand_name

    # Create a minimal matcher-like object with just the methods we need
    class MinimalMatcher:
        def __init__(self, threshold, retailer_name=None):
            self.threshold = threshold
            self.retailer_name = retailer_name

        def normalize_text(self, text):
            if text is None:
                return ""
            text = str(text)

            # Use advanced normalization if enabled
            if config.NORMALIZATION_CONFIG.get('use_advanced_normalization', False):
                mode = config.NORMALIZATION_CONFIG.get('normalization_mode', 'fuzzy')
                return normalize_product_name(text, mode=mode)

            # Fallback to basic normalization
            if config.NORMALIZATION['trim_whitespace']:
                text = text.strip()
            if config.NORMALIZATION['case_sensitive'] is False:
                text = text.lower()

            # Normalize Thai units
            thai_unit_normalizations = {
                r'เซนติเมตร': 'ซม', r'เซนติ': 'ซม', r'เมตร': 'ม',
                r'มิลลิเมตร': 'มม', r'มิลลิ': 'มม', r'นิ้ว': 'นิ้ว', r'ฟุต': 'ฟุต',
                r'ลิตร': 'ลิตร', r'แกลลอน': 'แกลลอน', r'ซีซี': 'cc',
                r'กิโลกรัม': 'กก', r'กิโล': 'กก', r'กรัม': 'กรัม',
                r'วัตต์': 'วัตต์', r'แรงม้า': 'hp', r'เอชพี': 'hp',
            }
            for pattern, replacement in thai_unit_normalizations.items():
                text = re.sub(pattern, replacement, text)

            if config.NORMALIZATION['normalize_whitespace']:
                text = re.sub(r'\s+', ' ', text)
            if config.NORMALIZATION['remove_special_chars']:
                text = re.sub(r'[^\u0E00-\u0E7Fa-zA-Z0-9\s\-\.]', '', text)
            return text.strip()

        def extract_numbers(self, text):
            if not text:
                return []
            normalized = self.normalize_text(text)
            numbers = re.findall(r'\d+\.?\d*', str(normalized))
            return [float(n) for n in numbers]

        def compare_dimensions(self, dim1, dim2):
            if not dim1 or not dim2:
                return 0.0
            nums1 = self.extract_numbers(str(dim1))
            nums2 = self.extract_numbers(str(dim2))
            if not nums1 or not nums2:
                return fuzz.ratio(self.normalize_text(dim1), self.normalize_text(dim2))
            if len(nums1) != len(nums2):
                fuzzy_score = fuzz.ratio(self.normalize_text(dim1), self.normalize_text(dim2))
                return fuzzy_score * 0.5
            tolerance = config.DIMENSION_MATCHING['tolerance_percent'] / 100.0
            matches = 0
            total_diff = 0
            for n1, n2 in zip(sorted(nums1), sorted(nums2)):
                if n2 == 0:
                    continue
                diff_percent = abs(n1 - n2) / max(n1, n2)
                total_diff += diff_percent
                if diff_percent <= tolerance:
                    matches += 1
            if len(nums1) == 0:
                return 0.0
            match_ratio = matches / len(nums1)
            avg_diff = total_diff / len(nums1)
            score = match_ratio * (1 - avg_diff) * 100
            return max(0.0, min(100.0, score))

        def fuzzy_match(self, text1, text2, field_type='name'):
            norm1 = self.normalize_text(text1)
            norm2 = self.normalize_text(text2)
            if not norm1 or not norm2:
                return 0.0
            algorithm = config.FUZZY_MATCHING['algorithm']
            if algorithm == 'token_sort_ratio':
                score = fuzz.token_sort_ratio(norm1, norm2)
            elif algorithm == 'partial_ratio':
                score = fuzz.partial_ratio(norm1, norm2)
            else:
                score = fuzz.ratio(norm1, norm2)
            return float(score)

        def calculate_match_score(self, product1, product2):
            field_scores = {}
            field_scores['product_name'] = self.fuzzy_match(product1.get('name', ''), product2.get('name', ''), 'name')
            field_scores['brand'] = self.fuzzy_match(product1.get('brand', ''), product2.get('brand', ''), 'brand')
            field_scores['model'] = self.fuzzy_match(product1.get('model', ''), product2.get('model', ''), 'model')
            field_scores['category'] = self.fuzzy_match(product1.get('category', ''), product2.get('category', ''), 'category')
            field_scores['description'] = self.fuzzy_match(product1.get('description', ''), product2.get('description', ''), 'description')
            field_scores['dimensions'] = self.compare_dimensions(product1.get('dimensions', ''), product2.get('dimensions', ''))
            field_scores['material'] = self.fuzzy_match(product1.get('material', ''), product2.get('material', ''), 'material')
            field_scores['color'] = self.fuzzy_match(product1.get('color', ''), product2.get('color', ''), 'color')

            # Use retailer-specific weights if available
            overall_score = 0.0
            for field, score in field_scores.items():
                weight = config.get_weight_for_retailer(field, self.retailer_name)
                overall_score += (score * weight / 100.0)

            # Apply penalties using retailer-specific thresholds
            brand_threshold = config.get_fuzzy_threshold('brand', self.retailer_name)
            brand1 = self.normalize_text(product1.get('brand', ''))
            brand2 = self.normalize_text(product2.get('brand', ''))
            if brand1 and brand2 and field_scores['brand'] < brand_threshold:
                overall_score *= 0.80

            model_threshold = config.get_fuzzy_threshold('model', self.retailer_name)
            model1 = self.normalize_text(product1.get('model', ''))
            model2 = self.normalize_text(product2.get('model', ''))
            if model1 and model2 and len(model1) > 2 and len(model2) > 2:
                if field_scores['model'] < model_threshold:
                    overall_score *= 0.75

            dim1 = product1.get('dimensions', '')
            dim2 = product2.get('dimensions', '')
            if dim1 and dim2:
                nums1 = self.extract_numbers(str(dim1))
                nums2 = self.extract_numbers(str(dim2))
                if nums1 and nums2 and len(nums1) == len(nums2):
                    for n1, n2 in zip(sorted(nums1), sorted(nums2)):
                        if n2 > 0:
                            diff_percent = abs(n1 - n2) / max(n1, n2)
                            if diff_percent > 0.10:
                                overall_score *= 0.85
                                break

            return overall_score, field_scores

    product_result = {
        'thaiwatsadu_product': tw_product,
        'matches': []
    }

    # Compare against each retailer
    for retailer, competitor_prods in competitor_products.items():
        # Create retailer-specific matcher
        matcher = MinimalMatcher(threshold, retailer_name=retailer)

        for comp_product in competitor_prods:
            overall_score, field_scores = matcher.calculate_match_score(tw_product, comp_product)

            if overall_score >= threshold:
                tw_price = tw_product.get('current_price', 0) if config_dict['use_current_price'] else tw_product.get('original_price', 0)
                comp_price = comp_product.get('current_price', 0) if config_dict['use_current_price'] else comp_product.get('original_price', 0)

                price_diff = None
                price_diff_percent = None
                cheaper = None

                if tw_price and comp_price:
                    price_diff = tw_price - comp_price
                    price_diff_percent = (price_diff / comp_price) * 100
                    cheaper = 'thaiwatsadu' if price_diff < 0 else 'competitor'

                match = {
                    'retailer': retailer,
                    'product': comp_product,
                    'confidence_score': round(overall_score, 2),
                    'price_comparison': {
                        'thaiwatsadu_price': tw_price,
                        'competitor_price': comp_price,
                        'price_difference': price_diff,
                        'price_difference_percent': round(price_diff_percent, 2) if price_diff_percent else None,
                        'cheaper': cheaper
                    }
                }

                if config_dict['include_score_breakdown']:
                    match['field_scores'] = {k: round(v, 2) for k, v in field_scores.items()}

                product_result['matches'].append(match)

    if config_dict['sort_by_confidence']:
        product_result['matches'].sort(key=lambda x: x['confidence_score'], reverse=True)

    product_result['matches'] = product_result['matches'][:config_dict['max_matches_per_product']]

    return (product_result if product_result['matches'] else None, product_id)


class ProductMatcher:
    """
    Main product matching class that compares Thai Watsadu products
    against competitor retailers using weighted fuzzy matching.
    """

    def __init__(self, confidence_threshold: Optional[float] = None,
                 retailers: Optional[List[str]] = None,
                 verbose: bool = False,
                 enable_resume: bool = True,
                 force_resume: bool = False):
        """
        Initialize the ProductMatcher.

        Args:
            confidence_threshold: Minimum confidence score for matches (0-100)
            retailers: List of retailer names to compare against (None = all)
            verbose: Enable verbose logging
            enable_resume: Enable checkpoint/resume functionality
            force_resume: Force resume from saved state (skip prompt)
        """
        self.threshold = confidence_threshold or config.MINIMUM_CONFIDENCE_THRESHOLD
        self.retailers = retailers or config.RETAILERS
        self.verbose = verbose
        self.match_cache = {} if config.PERFORMANCE['enable_caching'] else None
        self.enable_resume = enable_resume and config.STATE_CONFIG['enabled']
        self.force_resume = force_resume

        # Initialize state manager
        self.state_manager = None
        if self.enable_resume:
            state_dir = config.STATE_CONFIG['state_dir']
            self.state_manager = StateManager(state_dir=state_dir, mode='fuzzy')

        # Load product data
        self.thaiwatsadu_products = []
        self.competitor_products = {}

        self._log(f"Initialized ProductMatcher with threshold={self.threshold}%")
        if self.enable_resume:
            self._log(f"Resume functionality: ENABLED")

    def _log(self, message: str, level: str = "INFO"):
        """Log a message if verbose mode is enabled."""
        if self.verbose or level in ["ERROR", "WARNING"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {level}: {message}")

    def load_products(self, max_products: Optional[int] = None) -> bool:
        """
        Load product data from JSON files.

        Args:
            max_products: Maximum number of products to load from Thai Watsadu (for testing)

        Returns:
            bool: True if loading was successful, False otherwise
        """
        try:
            # Load Thai Watsadu products
            self._log("Loading Thai Watsadu products...")
            with open(config.FILE_PATHS['thaiwatsadu'], 'r', encoding='utf-8') as f:
                all_products = json.load(f)
                if max_products:
                    self.thaiwatsadu_products = all_products[:max_products]
                    self._log(f"Loaded {len(self.thaiwatsadu_products)} Thai Watsadu products (limited to {max_products})")
                else:
                    self.thaiwatsadu_products = all_products
                    self._log(f"Loaded {len(self.thaiwatsadu_products)} Thai Watsadu products")

            # Load competitor products
            for retailer in self.retailers:
                retailer_key = retailer.lower().replace(' ', '')
                if retailer_key in config.FILE_PATHS:
                    self._log(f"Loading {retailer} products...")
                    with open(config.FILE_PATHS[retailer_key], 'r', encoding='utf-8') as f:
                        products = json.load(f)
                        self.competitor_products[retailer] = products
                        self._log(f"Loaded {len(products)} {retailer} products")
                else:
                    self._log(f"Warning: No file path configured for {retailer}", "WARNING")

            return True

        except FileNotFoundError as e:
            self._log(f"Error: Product file not found: {e}", "ERROR")
            return False
        except json.JSONDecodeError as e:
            self._log(f"Error: Invalid JSON in product file: {e}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Error loading products: {e}", "ERROR")
            return False

    def normalize_text(self, text: Any) -> str:
        """
        Normalize text for comparison with enhanced Thai language support.

        Uses advanced normalization via text_normalizer.py if enabled in config.

        Args:
            text: Text to normalize (can be None, str, or other types)

        Returns:
            str: Normalized text
        """
        if text is None:
            return ""

        text = str(text)

        # Use advanced normalization if enabled
        if config.NORMALIZATION_CONFIG.get('use_advanced_normalization', False):
            mode = config.NORMALIZATION_CONFIG.get('normalization_mode', 'fuzzy')
            return normalize_product_name(text, mode=mode)

        # Fallback to basic normalization
        if config.NORMALIZATION['trim_whitespace']:
            text = text.strip()

        if config.NORMALIZATION['case_sensitive'] is False:
            text = text.lower()

        # OPTIMIZATION: Normalize Thai units and common abbreviations
        # This helps match products with different unit representations
        thai_unit_normalizations = {
            # Size/dimension units
            r'เซนติเมตร': 'ซม',
            r'เซนติ': 'ซม',
            r'เมตร': 'ม',
            r'มิลลิเมตร': 'มม',
            r'มิลลิ': 'มม',
            r'นิ้ว': 'นิ้ว',
            r'ฟุต': 'ฟุต',
            # Volume/capacity units
            r'ลิตร': 'ลิตร',
            r'แกลลอน': 'แกลลอน',
            r'ซีซี': 'cc',
            # Weight units
            r'กิโลกรัม': 'กก',
            r'กิโล': 'กก',
            r'กรัม': 'กรัม',
            # Power units
            r'วัตต์': 'วัตต์',
            r'แรงม้า': 'hp',
            r'เอชพี': 'hp',
            # Common abbreviations
            r'รุ่น': 'รุ่น',
            r'ขนาด': 'ขนาด',
            r'สี': 'สี',
        }

        for pattern, replacement in thai_unit_normalizations.items():
            text = re.sub(pattern, replacement, text)

        if config.NORMALIZATION['normalize_whitespace']:
            text = re.sub(r'\s+', ' ', text)

        if config.NORMALIZATION['remove_special_chars']:
            # Keep Thai characters, English letters, numbers, and basic punctuation
            text = re.sub(r'[^\u0E00-\u0E7Fa-zA-Z0-9\s\-\.]', '', text)

        return text.strip()

    def extract_numbers(self, text: str) -> List[float]:
        """
        Extract numeric values from a text string with Thai unit handling.

        Args:
            text: Text containing numbers

        Returns:
            List[float]: List of extracted numbers
        """
        if not text:
            return []

        # Normalize text first to handle Thai units
        normalized = self.normalize_text(text)

        # Find all numbers (including decimals)
        numbers = re.findall(r'\d+\.?\d*', str(normalized))
        return [float(n) for n in numbers]

    def compare_dimensions(self, dim1: Any, dim2: Any) -> float:
        """
        Compare dimension strings with tolerance - OPTIMIZED for stricter matching.

        Args:
            dim1: First dimension string
            dim2: Second dimension string

        Returns:
            float: Similarity score (0-100)
        """
        if not dim1 or not dim2:
            return 0.0

        # Extract numbers from both dimensions
        nums1 = self.extract_numbers(str(dim1))
        nums2 = self.extract_numbers(str(dim2))

        if not nums1 or not nums2:
            # Fall back to fuzzy string matching
            return fuzz.ratio(self.normalize_text(dim1), self.normalize_text(dim2))

        # Compare extracted numbers with tolerance
        if len(nums1) != len(nums2):
            # Different number of dimensions - be more lenient but still penalize
            # OPTIMIZATION: Increased penalty from 0.7 to 0.5 for different dimension counts
            fuzzy_score = fuzz.ratio(self.normalize_text(dim1), self.normalize_text(dim2))
            return fuzzy_score * 0.5

        # Compare each dimension with tolerance
        tolerance = config.DIMENSION_MATCHING['tolerance_percent'] / 100.0
        matches = 0
        total_diff = 0
        for n1, n2 in zip(sorted(nums1), sorted(nums2)):
            if n2 == 0:
                continue
            diff_percent = abs(n1 - n2) / max(n1, n2)
            total_diff += diff_percent
            if diff_percent <= tolerance:
                matches += 1

        # OPTIMIZATION: Calculate score based on both match count and average difference
        if len(nums1) == 0:
            return 0.0

        match_ratio = matches / len(nums1)
        avg_diff = total_diff / len(nums1)

        # Score decreases with average difference
        score = match_ratio * (1 - avg_diff) * 100
        return max(0.0, min(100.0, score))

    def fuzzy_match(self, text1: Any, text2: Any, field_type: str = 'name') -> float:
        """
        Perform fuzzy string matching between two texts.

        Args:
            text1: First text
            text2: Second text
            field_type: Type of field being compared (for threshold lookup)

        Returns:
            float: Similarity score (0-100)
        """
        norm1 = self.normalize_text(text1)
        norm2 = self.normalize_text(text2)

        if not norm1 or not norm2:
            return 0.0

        # Check cache
        cache_key = (norm1, norm2, field_type)
        if self.match_cache is not None and cache_key in self.match_cache:
            return self.match_cache[cache_key]

        # Use configured algorithm
        algorithm = config.FUZZY_MATCHING['algorithm']

        if algorithm == 'token_sort_ratio':
            score = fuzz.token_sort_ratio(norm1, norm2)
        elif algorithm == 'partial_ratio':
            score = fuzz.partial_ratio(norm1, norm2)
        else:
            score = fuzz.ratio(norm1, norm2)

        # Cache the result
        if self.match_cache is not None:
            self.match_cache[cache_key] = score

        return float(score)

    def calculate_match_score(self, product1: Dict, product2: Dict, retailer_name: Optional[str] = None) -> Tuple[float, Dict[str, float]]:
        """
        Calculate weighted match score between two products with stricter validation.
        OPTIMIZED: Added brand/model/dimension penalties to reduce false positives.
        ENHANCED: Now supports retailer-specific weights and thresholds.

        Args:
            product1: First product (Thai Watsadu)
            product2: Second product (Competitor)
            retailer_name: Optional retailer name for retailer-specific config

        Returns:
            Tuple[float, Dict]: Overall score (0-100) and individual field scores
        """
        field_scores = {}

        # Product name matching
        name_score = self.fuzzy_match(
            product1.get('name', ''),
            product2.get('name', ''),
            'name'
        )
        field_scores['product_name'] = name_score

        # Brand matching
        brand_score = self.fuzzy_match(
            product1.get('brand', ''),
            product2.get('brand', ''),
            'brand'
        )
        field_scores['brand'] = brand_score

        # Model matching
        model_score = self.fuzzy_match(
            product1.get('model', ''),
            product2.get('model', ''),
            'model'
        )
        field_scores['model'] = model_score

        # Category matching
        category_score = self.fuzzy_match(
            product1.get('category', ''),
            product2.get('category', ''),
            'category'
        )
        field_scores['category'] = category_score

        # Description matching
        desc_score = self.fuzzy_match(
            product1.get('description', ''),
            product2.get('description', ''),
            'description'
        )
        field_scores['description'] = desc_score

        # Dimensions matching (with special handling)
        dim_score = self.compare_dimensions(
            product1.get('dimensions', ''),
            product2.get('dimensions', '')
        )
        field_scores['dimensions'] = dim_score

        # Material matching
        material_score = self.fuzzy_match(
            product1.get('material', ''),
            product2.get('material', ''),
            'material'
        )
        field_scores['material'] = material_score

        # Color matching
        color_score = self.fuzzy_match(
            product1.get('color', ''),
            product2.get('color', ''),
            'color'
        )
        field_scores['color'] = color_score

        # Calculate weighted overall score using retailer-specific weights if available
        overall_score = 0.0
        for field, score in field_scores.items():
            weight = config.get_weight_for_retailer(field, retailer_name)
            overall_score += (score * weight / 100.0)

        # OPTIMIZATION: Apply penalties for critical field mismatches using retailer-specific thresholds
        # This reduces high-confidence errors from model/brand/dimension differences

        # Brand penalty: If brand is significantly different, apply heavy penalty
        brand_threshold = config.get_fuzzy_threshold('brand', retailer_name)
        brand1 = self.normalize_text(product1.get('brand', ''))
        brand2 = self.normalize_text(product2.get('brand', ''))
        if brand1 and brand2 and brand_score < brand_threshold:
            # Brands don't match well - apply 20% penalty
            overall_score *= 0.80
            self._log(f"Brand penalty applied: {brand1} vs {brand2} (score: {brand_score:.1f})", "DEBUG")

        # Model penalty: If both have models and they're different, apply penalty
        model_threshold = config.get_fuzzy_threshold('model', retailer_name)
        model1 = self.normalize_text(product1.get('model', ''))
        model2 = self.normalize_text(product2.get('model', ''))
        if model1 and model2 and len(model1) > 2 and len(model2) > 2:
            if model_score < model_threshold:
                # Models differ significantly - apply 25% penalty
                overall_score *= 0.75
                self._log(f"Model penalty applied: {model1} vs {model2} (score: {model_score:.1f})", "DEBUG")

        # Dimension penalty: If dimensions exist and differ, apply penalty
        dim1 = product1.get('dimensions', '')
        dim2 = product2.get('dimensions', '')
        if dim1 and dim2:
            nums1 = self.extract_numbers(str(dim1))
            nums2 = self.extract_numbers(str(dim2))
            if nums1 and nums2 and len(nums1) == len(nums2):
                # Check if any dimension differs by more than 10%
                for n1, n2 in zip(sorted(nums1), sorted(nums2)):
                    if n2 > 0:
                        diff_percent = abs(n1 - n2) / max(n1, n2)
                        if diff_percent > 0.10:  # More than 10% difference
                            # Significant dimension mismatch - apply 15% penalty
                            overall_score *= 0.85
                            self._log(f"Dimension penalty applied: {dim1} vs {dim2} (diff: {diff_percent*100:.1f}%)", "DEBUG")
                            break

        # ENHANCEMENT: Apply bonus scoring for exact matches when advanced normalization is enabled
        if config.NORMALIZATION_CONFIG.get('use_advanced_normalization', False):
            # Extract model numbers from product names
            if config.NORMALIZATION_CONFIG.get('use_model_extraction', False):
                models1 = extract_model_number_patterns(product1.get('name', ''))
                models2 = extract_model_number_patterns(product2.get('name', ''))
                # Check for exact model match
                if models1 and models2:
                    for m1 in models1:
                        if m1 in models2:
                            bonus = config.NORMALIZATION_CONFIG.get('model_match_bonus', 15)
                            overall_score = min(100.0, overall_score + bonus)
                            self._log(f"Model match bonus applied: {m1} (+{bonus})", "DEBUG")
                            break

            # Check for exact dimension matches
            if config.NORMALIZATION_CONFIG.get('use_dimension_matching', False):
                dims1 = extract_dimensions(product1.get('name', ''))
                dims2 = extract_dimensions(product2.get('name', ''))
                if dims1 and dims2:
                    # Check if any dimension matches exactly
                    for val1, unit1 in dims1:
                        for val2, unit2 in dims2:
                            if abs(val1 - val2) < 0.01 and unit1.lower() == unit2.lower():
                                bonus = config.NORMALIZATION_CONFIG.get('dimension_match_bonus', 10)
                                overall_score = min(100.0, overall_score + bonus)
                                self._log(f"Dimension match bonus applied: {val1}{unit1} (+{bonus})", "DEBUG")
                                break

            # Check for normalized brand match
            if config.NORMALIZATION_CONFIG.get('use_brand_normalization', False):
                brand1_norm = normalize_brand_name(product1.get('brand', ''))
                brand2_norm = normalize_brand_name(product2.get('brand', ''))
                if brand1_norm and brand2_norm and brand1_norm == brand2_norm:
                    bonus = config.NORMALIZATION_CONFIG.get('brand_match_bonus', 5)
                    overall_score = min(100.0, overall_score + bonus)
                    self._log(f"Brand match bonus applied: {brand1_norm} (+{bonus})", "DEBUG")

        return overall_score, field_scores

    def find_matches(self, progress_callback=None) -> List[Dict]:
        """
        Find matches for all Thai Watsadu products against competitors.
        Supports both sequential and parallel processing based on configuration.

        The matching algorithm automatically switches between:
        - Sequential mode: Processes one product at a time (easier to debug)
        - Parallel mode: Processes multiple products concurrently using ProcessPoolExecutor
          (3-4x faster on multi-core systems)

        Mode selection is controlled by config.PERFORMANCE['parallel_processing'].

        Args:
            progress_callback: Optional callback function for progress updates

        Returns:
            List[Dict]: List of products with their matches
        """
        total_products = len(self.thaiwatsadu_products)
        batch_size = config.PERFORMANCE['batch_size']

        self._log(f"Starting matching process for {total_products} products...")
        self._log(f"Comparing against {len(self.competitor_products)} retailers")

        # Check for existing state and offer resume
        resume_state = None
        if self.enable_resume and self.state_manager:
            resume_state = self._check_and_load_resume_state()

        # Wrap execution with error handling for checkpoint saving
        try:
            # Check if parallel processing is enabled
            if config.PERFORMANCE['parallel_processing']:
                return self._find_matches_parallel(progress_callback, resume_state)
            else:
                return self._find_matches_sequential(progress_callback, resume_state)
        except KeyboardInterrupt:
            self._log("Matching interrupted by user (Ctrl+C)", "WARNING")
            if self.enable_resume and self.state_manager:
                self._log("State will be saved automatically for resume", "INFO")
            raise
        except Exception as e:
            self._log(f"Error during matching: {e}", "ERROR")
            if self.enable_resume and self.state_manager:
                self._log("State will be saved for debugging", "INFO")
            raise

    def _check_and_load_resume_state(self) -> Optional[MatchingState]:
        """
        Check for existing state and prompt user to resume if found.

        Returns:
            MatchingState if resuming, None if starting fresh
        """
        if not self.state_manager.has_state():
            return None

        state_info = self.state_manager.get_state_info()
        if state_info is None:
            return None

        progress = state_info.get('progress', {})
        products_processed = progress.get('products_processed', 0)
        total_products = progress.get('total_products', 0)
        timestamp = state_info.get('timestamp', 'unknown')

        self._log(f"Found existing state from {timestamp}", "INFO")
        self._log(f"Progress: {products_processed}/{total_products} products processed", "INFO")

        # Check if we should resume
        should_resume = False
        if self.force_resume:
            should_resume = True
            self._log("Forcing resume (--resume flag)", "INFO")
        elif config.STATE_CONFIG['auto_resume'] == 'always':
            should_resume = True
            self._log("Auto-resuming (configured)", "INFO")
        elif config.STATE_CONFIG['auto_resume'] == 'never':
            should_resume = False
            self._log("Starting fresh (configured)", "INFO")
        else:  # 'prompt'
            try:
                response = input(f"Resume from previous session? ({products_processed}/{total_products} done) [Y/n]: ").strip().lower()
                should_resume = response in ['', 'y', 'yes']
            except (EOFError, KeyboardInterrupt):
                self._log("Resume cancelled, starting fresh", "INFO")
                should_resume = False

        if should_resume:
            state = self.state_manager.load_state()
            if state is not None:
                self._log(f"Resuming from checkpoint: {products_processed}/{total_products} products", "INFO")
                # Validate config compatibility
                if not self._validate_resume_config(state):
                    self._log("Config mismatch detected, starting fresh", "WARNING")
                    return None
                return state
            else:
                self._log("Failed to load state, starting fresh", "WARNING")
                return None
        else:
            self._log("Starting fresh matching process", "INFO")
            # Clear old state if not resuming
            if not config.STATE_CONFIG['keep_old_states']:
                self.state_manager.clear_state()
            return None

    def _validate_resume_config(self, state: MatchingState) -> bool:
        """
        Validate that current config matches saved state config.

        Args:
            state: Loaded matching state

        Returns:
            True if config is compatible, False otherwise
        """
        saved_config = state.config
        current_config = {
            'threshold': self.threshold,
            'retailers': sorted(self.retailers),
        }

        # Check threshold (allow small differences)
        saved_threshold = saved_config.get('threshold', 0)
        if abs(saved_threshold - current_config['threshold']) > 5.0:
            self._log(f"Threshold mismatch: saved={saved_threshold}, current={current_config['threshold']}", "WARNING")
            return False

        # Check retailers
        saved_retailers = sorted(saved_config.get('retailers', []))
        if saved_retailers != current_config['retailers']:
            self._log(f"Retailer mismatch: saved={saved_retailers}, current={current_config['retailers']}", "WARNING")
            return False

        return True

    def _save_checkpoint(self, results: List[Dict], processed_ids: set, products_processed: int, total_products: int):
        """
        Save checkpoint state for resume functionality.

        Args:
            results: Current matching results
            processed_ids: Set of processed product IDs
            products_processed: Number of products processed so far
            total_products: Total number of products
        """
        try:
            state = MatchingState(
                version="1.0",
                mode="fuzzy",
                config={
                    'threshold': self.threshold,
                    'retailers': self.retailers,
                    'parallel_processing': config.PERFORMANCE['parallel_processing']
                },
                progress={
                    'products_processed': products_processed,
                    'total_products': total_products,
                    'products_with_matches': len(results)
                },
                processed_product_ids=list(processed_ids),
                results=results
            )
            self.state_manager.save_state(state)
            self._log(f"Checkpoint saved: {products_processed}/{total_products} products", "INFO")
        except Exception as e:
            self._log(f"Failed to save checkpoint: {e}", "ERROR")

    def _find_matches_sequential(self, progress_callback=None, resume_state: Optional[MatchingState] = None) -> List[Dict]:
        """
        Sequential implementation of find_matches with resume support.

        Args:
            progress_callback: Optional callback function for progress updates
            resume_state: Optional state to resume from

        Returns:
            List[Dict]: List of products with their matches
        """
        results = []
        total_products = len(self.thaiwatsadu_products)
        batch_size = config.PERFORMANCE['batch_size']
        checkpoint_interval = config.STATE_CONFIG['checkpoint_interval']

        self._log(f"Using SEQUENTIAL processing mode")

        # Setup resume state
        processed_ids = set()
        start_idx = 0
        if resume_state is not None:
            results = resume_state.results
            processed_ids = set(resume_state.processed_product_ids)
            start_idx = resume_state.progress.get('products_processed', 0)
            self._log(f"Resuming from product {start_idx}/{total_products}")
            self._log(f"Loaded {len(results)} existing results")

        try:
            for idx, tw_product in enumerate(self.thaiwatsadu_products):
                # Skip already processed products when resuming
                product_id = tw_product.get('product_id') or tw_product.get('name', f'product_{idx}')
                if product_id in processed_ids:
                    continue

                # Progress reporting
                if idx % batch_size == 0:
                    progress = (idx / total_products) * 100
                    self._log(f"Progress: {idx}/{total_products} ({progress:.1f}%)")
                    if progress_callback:
                        progress_callback(idx, total_products)

                product_result = {
                    'thaiwatsadu_product': tw_product,
                    'matches': []
                }

                # Compare against each retailer
                for retailer, competitor_prods in self.competitor_products.items():
                    for comp_product in competitor_prods:
                        # Calculate match score
                        overall_score, field_scores = self.calculate_match_score(
                            tw_product, comp_product
                        )

                        # Only include if above threshold
                        if overall_score >= self.threshold:
                            # Calculate price comparison
                            tw_price = tw_product.get('current_price', 0) if config.PRICE_COMPARISON['use_current_price'] else tw_product.get('original_price', 0)
                            comp_price = comp_product.get('current_price', 0) if config.PRICE_COMPARISON['use_current_price'] else comp_product.get('original_price', 0)

                            price_diff = None
                            price_diff_percent = None
                            cheaper = None

                            if tw_price and comp_price:
                                price_diff = tw_price - comp_price
                                price_diff_percent = (price_diff / comp_price) * 100
                                cheaper = 'thaiwatsadu' if price_diff < 0 else 'competitor'

                            match = {
                                'retailer': retailer,
                                'product': comp_product,
                                'confidence_score': round(overall_score, 2),
                                'price_comparison': {
                                    'thaiwatsadu_price': tw_price,
                                    'competitor_price': comp_price,
                                    'price_difference': price_diff,
                                    'price_difference_percent': round(price_diff_percent, 2) if price_diff_percent else None,
                                    'cheaper': cheaper
                                }
                            }

                            # Include field score breakdown if configured
                            if config.OUTPUT_CONFIG['include_score_breakdown']:
                                match['field_scores'] = {k: round(v, 2) for k, v in field_scores.items()}

                            product_result['matches'].append(match)

                # Sort matches by confidence score
                if config.OUTPUT_CONFIG['sort_by_confidence']:
                    product_result['matches'].sort(key=lambda x: x['confidence_score'], reverse=True)

                # Limit number of matches
                max_matches = config.OUTPUT_CONFIG['max_matches_per_product']
                product_result['matches'] = product_result['matches'][:max_matches]

                # Add to results if there are matches
                if product_result['matches']:
                    results.append(product_result)

                # Mark product as processed
                processed_ids.add(product_id)

                # Save checkpoint periodically
                if self.enable_resume and self.state_manager and (idx + 1) % checkpoint_interval == 0:
                    self._save_checkpoint(results, processed_ids, idx + 1, total_products)

        except KeyboardInterrupt:
            # Save state before exiting
            if self.enable_resume and self.state_manager:
                self._save_checkpoint(results, processed_ids, len(processed_ids), total_products)
            raise
        except Exception as e:
            # Save state on error
            if self.enable_resume and self.state_manager:
                self._save_checkpoint(results, processed_ids, len(processed_ids), total_products)
            raise

        # Clear state on successful completion
        if self.enable_resume and self.state_manager and not config.STATE_CONFIG['keep_old_states']:
            self.state_manager.clear_state()
            self._log("State cleared after successful completion")

        self._log(f"Matching complete! Found matches for {len(results)}/{total_products} products")
        return results

    def _find_matches_parallel(self, progress_callback=None, resume_state: Optional[MatchingState] = None) -> List[Dict]:
        """
        Parallel implementation of find_matches with resume support.

        Args:
            progress_callback: Optional callback function for progress updates
            resume_state: Optional state to resume from

        Returns:
            List[Dict]: List of products with their matches
        """
        results = []
        total_products = len(self.thaiwatsadu_products)
        max_workers = config.PERFORMANCE['max_workers']
        checkpoint_interval = config.STATE_CONFIG['checkpoint_interval']

        self._log(f"Using PARALLEL processing mode with {max_workers} workers")

        # Setup resume state
        processed_ids = set()
        if resume_state is not None:
            results = resume_state.results
            processed_ids = set(resume_state.processed_product_ids)
            self._log(f"Resuming from {len(processed_ids)} processed products")
            self._log(f"Loaded {len(results)} existing results")

        # Prepare config dictionary for worker processes
        config_dict = {
            'use_current_price': config.PRICE_COMPARISON['use_current_price'],
            'include_score_breakdown': config.OUTPUT_CONFIG['include_score_breakdown'],
            'sort_by_confidence': config.OUTPUT_CONFIG['sort_by_confidence'],
            'max_matches_per_product': config.OUTPUT_CONFIG['max_matches_per_product'],
        }

        # Prepare arguments for each worker, filtering out already processed products
        worker_args = []
        for idx, tw_product in enumerate(self.thaiwatsadu_products):
            product_id = tw_product.get('product_id') or tw_product.get('name', f'product_{idx}')
            if product_id not in processed_ids:
                worker_args.append((tw_product, self.competitor_products, self.threshold, config_dict, product_id))

        products_to_process = len(worker_args)
        self._log(f"Processing {products_to_process} products (skipping {len(processed_ids)} already done)")

        # Use ProcessPoolExecutor for parallel processing
        completed_count = len(processed_ids)  # Start from already processed count
        try:
            with ProcessPoolExecutor(max_workers=max_workers) as executor:
                # Submit all tasks and track futures
                future_to_idx = {
                    executor.submit(_process_single_product_worker, args): idx
                    for idx, args in enumerate(worker_args)
                }

                # Process completed tasks as they finish
                for future in as_completed(future_to_idx):
                    try:
                        result_tuple = future.result()
                        if result_tuple is not None:
                            result, product_id = result_tuple
                            if result is not None:  # Only add if there are matches
                                results.append(result)
                            processed_ids.add(product_id)
                            completed_count += 1

                        # Progress reporting
                        if completed_count % config.PERFORMANCE['batch_size'] == 0 or completed_count == total_products:
                            progress = (completed_count / total_products) * 100
                            self._log(f"Progress: {completed_count}/{total_products} ({progress:.1f}%)")
                            if progress_callback:
                                progress_callback(completed_count, total_products)

                        # Save checkpoint periodically
                        if self.enable_resume and self.state_manager and completed_count % checkpoint_interval == 0:
                            self._save_checkpoint(results, processed_ids, completed_count, total_products)

                    except Exception as e:
                        idx = future_to_idx[future]
                        if idx < len(worker_args):
                            tw_product = worker_args[idx][0]
                            self._log(f"Error processing product {tw_product.get('name', 'Unknown')}: {e}", "ERROR")

        except KeyboardInterrupt:
            # Save state before exiting
            if self.enable_resume and self.state_manager:
                self._save_checkpoint(results, processed_ids, completed_count, total_products)
            raise
        except Exception as e:
            # Save state on error
            if self.enable_resume and self.state_manager:
                self._save_checkpoint(results, processed_ids, completed_count, total_products)
            raise

        # Clear state on successful completion
        if self.enable_resume and self.state_manager and not config.STATE_CONFIG['keep_old_states']:
            self.state_manager.clear_state()
            self._log("State cleared after successful completion")

        self._log(f"Matching complete! Found matches for {len(results)}/{total_products} products")
        return results

    def generate_price_comparison_report(self, matches: List[Dict]) -> Dict:
        """
        Generate price comparison analysis report.

        Args:
            matches: List of matched products

        Returns:
            Dict: Price comparison statistics and analysis
        """
        self._log("Generating price comparison report...")

        report = {
            'generated_at': datetime.now().isoformat(),
            'total_products_analyzed': len(self.thaiwatsadu_products),
            'total_matches_found': len(matches),
            'by_retailer': {},
            'price_statistics': {
                'thaiwatsadu_cheaper': 0,
                'thaiwatsadu_more_expensive': 0,
                'thaiwatsadu_same_price': 0,
            },
            'top_price_advantages': [],  # Where Thai Watsadu is cheaper
            'top_price_disadvantages': [],  # Where Thai Watsadu is more expensive
        }

        price_differences = []
        by_retailer = defaultdict(lambda: {
            'match_count': 0,
            'cheaper_count': 0,
            'more_expensive_count': 0,
            'avg_price_diff': 0,
            'price_diffs': []
        })

        # Analyze each match
        for match_result in matches:
            tw_product = match_result['thaiwatsadu_product']

            for match in match_result['matches']:
                retailer = match['retailer']
                price_comp = match['price_comparison']

                by_retailer[retailer]['match_count'] += 1

                if price_comp['price_difference'] is not None:
                    price_diff = price_comp['price_difference']
                    price_diff_pct = price_comp['price_difference_percent']

                    by_retailer[retailer]['price_diffs'].append(price_diff)

                    if price_diff < -0.01:  # Thai Watsadu is cheaper
                        report['price_statistics']['thaiwatsadu_cheaper'] += 1
                        by_retailer[retailer]['cheaper_count'] += 1

                        # Track for top advantages
                        report['top_price_advantages'].append({
                            'thaiwatsadu_product_name': tw_product['name'],
                            'thaiwatsadu_price': price_comp['thaiwatsadu_price'],
                            'competitor': retailer,
                            'competitor_product_name': match['product']['name'],
                            'competitor_price': price_comp['competitor_price'],
                            'savings': abs(price_diff),
                            'savings_percent': abs(price_diff_pct),
                            'confidence': match['confidence_score']
                        })

                    elif price_diff > 0.01:  # Thai Watsadu is more expensive
                        report['price_statistics']['thaiwatsadu_more_expensive'] += 1
                        by_retailer[retailer]['more_expensive_count'] += 1

                        # Track for top disadvantages
                        report['top_price_disadvantages'].append({
                            'thaiwatsadu_product_name': tw_product['name'],
                            'thaiwatsadu_price': price_comp['thaiwatsadu_price'],
                            'competitor': retailer,
                            'competitor_product_name': match['product']['name'],
                            'competitor_price': price_comp['competitor_price'],
                            'extra_cost': price_diff,
                            'extra_cost_percent': price_diff_pct,
                            'confidence': match['confidence_score']
                        })

                    else:  # Same price
                        report['price_statistics']['thaiwatsadu_same_price'] += 1

        # Calculate averages by retailer
        for retailer, data in by_retailer.items():
            if data['price_diffs']:
                data['avg_price_diff'] = sum(data['price_diffs']) / len(data['price_diffs'])
            report['by_retailer'][retailer] = {
                'match_count': data['match_count'],
                'cheaper_count': data['cheaper_count'],
                'more_expensive_count': data['more_expensive_count'],
                'same_price_count': data['match_count'] - data['cheaper_count'] - data['more_expensive_count'],
                'avg_price_difference': round(data['avg_price_diff'], 2)
            }

        # Sort top advantages and disadvantages
        report['top_price_advantages'].sort(key=lambda x: x['savings_percent'], reverse=True)
        report['top_price_advantages'] = report['top_price_advantages'][:20]

        report['top_price_disadvantages'].sort(key=lambda x: x['extra_cost_percent'], reverse=True)
        report['top_price_disadvantages'] = report['top_price_disadvantages'][:20]

        self._log(f"Price comparison report generated")
        return report

    def generate_summary_text(self, report: Dict) -> str:
        """
        Generate human-readable summary text from price comparison report.

        Args:
            report: Price comparison report dictionary

        Returns:
            str: Formatted summary text
        """
        lines = []
        lines.append("=" * 80)
        lines.append("THAI WATSADU PRODUCT MATCHING & PRICE COMPARISON REPORT")
        lines.append("=" * 80)
        lines.append(f"Generated: {report['generated_at']}")
        lines.append("")

        # Overall statistics
        lines.append("OVERALL STATISTICS")
        lines.append("-" * 80)
        lines.append(f"Total Thai Watsadu products analyzed: {report['total_products_analyzed']:,}")
        lines.append(f"Total products with matches found: {report['total_matches_found']:,}")
        match_rate = (report['total_matches_found'] / report['total_products_analyzed']) * 100 if report['total_products_analyzed'] > 0 else 0
        lines.append(f"Match rate: {match_rate:.1f}%")
        lines.append("")

        # Price comparison statistics
        lines.append("PRICE COMPARISON SUMMARY")
        lines.append("-" * 80)
        stats = report['price_statistics']
        total_comparisons = stats['thaiwatsadu_cheaper'] + stats['thaiwatsadu_more_expensive'] + stats['thaiwatsadu_same_price']

        if total_comparisons > 0:
            lines.append(f"Thai Watsadu is CHEAPER: {stats['thaiwatsadu_cheaper']:,} ({stats['thaiwatsadu_cheaper']/total_comparisons*100:.1f}%)")
            lines.append(f"Thai Watsadu is MORE EXPENSIVE: {stats['thaiwatsadu_more_expensive']:,} ({stats['thaiwatsadu_more_expensive']/total_comparisons*100:.1f}%)")
            lines.append(f"Same price: {stats['thaiwatsadu_same_price']:,} ({stats['thaiwatsadu_same_price']/total_comparisons*100:.1f}%)")
        lines.append("")

        # By retailer breakdown
        lines.append("BREAKDOWN BY RETAILER")
        lines.append("-" * 80)
        for retailer, data in report['by_retailer'].items():
            lines.append(f"\n{retailer}:")
            lines.append(f"  Total matches: {data['match_count']:,}")
            lines.append(f"  Thai Watsadu cheaper: {data['cheaper_count']:,}")
            lines.append(f"  Thai Watsadu more expensive: {data['more_expensive_count']:,}")
            lines.append(f"  Same price: {data['same_price_count']:,}")
            lines.append(f"  Average price difference: {data['avg_price_difference']:+.2f} THB")
        lines.append("")

        # Top price advantages
        if report['top_price_advantages']:
            lines.append("TOP 10 PRICE ADVANTAGES (Thai Watsadu is cheaper)")
            lines.append("-" * 80)
            for i, item in enumerate(report['top_price_advantages'][:10], 1):
                lines.append(f"\n{i}. {item['thaiwatsadu_product_name'][:60]}")
                lines.append(f"   Thai Watsadu: {item['thaiwatsadu_price']:.2f} THB")
                lines.append(f"   {item['competitor']}: {item['competitor_price']:.2f} THB")
                lines.append(f"   SAVINGS: {item['savings']:.2f} THB ({item['savings_percent']:.1f}%) - Match confidence: {item['confidence']:.1f}%")
        lines.append("")

        # Top price disadvantages
        if report['top_price_disadvantages']:
            lines.append("TOP 10 PRICE DISADVANTAGES (Thai Watsadu is more expensive)")
            lines.append("-" * 80)
            for i, item in enumerate(report['top_price_disadvantages'][:10], 1):
                lines.append(f"\n{i}. {item['thaiwatsadu_product_name'][:60]}")
                lines.append(f"   Thai Watsadu: {item['thaiwatsadu_price']:.2f} THB")
                lines.append(f"   {item['competitor']}: {item['competitor_price']:.2f} THB")
                lines.append(f"   EXTRA COST: {item['extra_cost']:.2f} THB ({item['extra_cost_percent']:.1f}%) - Match confidence: {item['confidence']:.1f}%")
        lines.append("")

        lines.append("=" * 80)
        lines.append("End of Report")
        lines.append("=" * 80)

        return "\n".join(lines)

    def save_results(self, matches: List[Dict], report: Dict, summary: str):
        """
        Save results to output files.

        Args:
            matches: List of matched products
            report: Price comparison report
            summary: Human-readable summary text
        """
        # Create output directory if it doesn't exist
        output_dir = os.path.dirname(config.OUTPUT_PATHS['matches'])
        os.makedirs(output_dir, exist_ok=True)

        # Save matches JSON
        self._log(f"Saving matches to {config.OUTPUT_PATHS['matches']}")
        with open(config.OUTPUT_PATHS['matches'], 'w', encoding='utf-8') as f:
            json.dump(matches, f, ensure_ascii=False, indent=2)

        # Save price comparison report JSON
        self._log(f"Saving price comparison report to {config.OUTPUT_PATHS['price_comparison']}")
        with open(config.OUTPUT_PATHS['price_comparison'], 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)

        # Save summary text
        self._log(f"Saving summary to {config.OUTPUT_PATHS['summary']}")
        with open(config.OUTPUT_PATHS['summary'], 'w', encoding='utf-8') as f:
            f.write(summary)

        self._log("All results saved successfully")


def main():
    """Main entry point for the product matcher script."""
    parser = argparse.ArgumentParser(
        description='Product Matching Script for Thai Watsadu vs Competitors',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                           # Run with default settings
  %(prog)s --threshold 70            # Use 70%% confidence threshold
  %(prog)s --retailers HomePro       # Only compare against HomePro
  %(prog)s --verbose                 # Show detailed progress
        """
    )

    parser.add_argument(
        '--threshold', '-t',
        type=float,
        default=None,
        help=f'Minimum confidence threshold for matches (default: {config.MINIMUM_CONFIDENCE_THRESHOLD}%%)'
    )

    parser.add_argument(
        '--retailers', '-r',
        nargs='+',
        choices=config.RETAILERS,
        default=None,
        help='Specific retailers to compare against (default: all)'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose output'
    )

    parser.add_argument(
        '--output-dir', '-o',
        type=str,
        default=None,
        help='Custom output directory (default: apps/output/)'
    )

    parser.add_argument(
        '--resume',
        action='store_true',
        help='Resume from previous checkpoint if available'
    )

    parser.add_argument(
        '--no-resume',
        action='store_true',
        help='Start fresh (ignore any saved checkpoints)'
    )

    parser.add_argument(
        '--clear-state',
        action='store_true',
        help='Clear all saved state files and exit'
    )

    args = parser.parse_args()

    # Handle clear-state command
    if args.clear_state:
        from matching_state import StateManager
        state_manager = StateManager(state_dir=config.STATE_CONFIG['state_dir'], mode='fuzzy')
        deleted = state_manager.clear_state()
        print(f"Cleared {deleted} state file(s)")
        return

    # Override output paths if specified
    if args.output_dir:
        for key in config.OUTPUT_PATHS:
            filename = os.path.basename(config.OUTPUT_PATHS[key])
            config.OUTPUT_PATHS[key] = os.path.join(args.output_dir, filename)

    print("=" * 80)
    print("Thai Watsadu Product Matcher")
    print("=" * 80)
    print(f"Confidence threshold: {args.threshold or config.MINIMUM_CONFIDENCE_THRESHOLD}%")
    print(f"Retailers: {', '.join(args.retailers or config.RETAILERS)}")
    print(f"Verbose mode: {'ON' if args.verbose else 'OFF'}")
    print("=" * 80)
    print()

    # Initialize matcher
    enable_resume = not args.no_resume
    force_resume = args.resume
    matcher = ProductMatcher(
        confidence_threshold=args.threshold,
        retailers=args.retailers,
        verbose=args.verbose,
        enable_resume=enable_resume,
        force_resume=force_resume
    )

    # Load products
    if not matcher.load_products():
        print("Error: Failed to load product data")
        sys.exit(1)

    # Run matching
    print("\nStarting product matching process...")
    matches = matcher.find_matches()

    # Generate reports
    print("\nGenerating price comparison report...")
    report = matcher.generate_price_comparison_report(matches)
    summary = matcher.generate_summary_text(report)

    # Save results
    print("\nSaving results...")
    matcher.save_results(matches, report, summary)

    # Print summary to console
    print("\n" + summary)

    print(f"\nResults saved to:")
    print(f"  - Matches: {config.OUTPUT_PATHS['matches']}")
    print(f"  - Report: {config.OUTPUT_PATHS['price_comparison']}")
    print(f"  - Summary: {config.OUTPUT_PATHS['summary']}")
    print("\nDone!")


if __name__ == '__main__':
    main()
