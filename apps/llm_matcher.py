#!/usr/bin/env python3
"""
LLM-Based Product Matcher using Gemini 2.5 Flash Lite

This module implements product matching using Google's Gemini 2.5 Flash Lite via OpenRouter.
It provides a hybrid approach combining fuzzy matching (for pre-filtering) with LLM-based
scoring (for final matching decisions).

The hybrid approach:
1. Stage 1 (Fuzzy): Quickly filter thousands of products down to top 10-20 candidates
2. Stage 2 (LLM): Use Gemini 2.5 Flash Lite to accurately score the filtered candidates

This reduces API costs by 99%+ while maintaining high accuracy.

Author: Claude Code
Date: 2025-11-07
"""

import os
import sys
import json
import hashlib
import logging
from typing import Dict, List, Optional, Tuple, Any
from pathlib import Path
from datetime import datetime

# Import local modules
from openrouter_client import OpenRouterClient
import gemini_prompts
from product_matcher import ProductMatcher
import matching_config as config

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class LLMMatcher:
    """
    Product matcher that uses Gemini 2.5 Flash Lite for enhanced matching accuracy.

    This class implements a hybrid matching strategy:
    - Uses fuzzy matching to pre-filter candidates (fast, free)
    - Uses LLM for final scoring of top candidates (accurate, low cost)
    - Caches LLM responses to avoid redundant API calls
    - Tracks costs and provides detailed analytics
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "google/gemini-2.5-flash-lite",
        confidence_threshold: float = 50.0,
        fuzzy_prefilter_count: int = 20,
        use_llm_threshold: Tuple[float, float] = (40.0, 80.0),
        enable_cache: bool = True,
        cache_dir: Optional[str] = None,
        max_cost: float = 10.0,
        verbose: bool = False,
        image_matcher: Optional[Any] = None
    ):
        """
        Initialize LLM-based product matcher.

        Args:
            api_key: OpenRouter API key (reads from env if not provided)
            model: Gemini model to use (default: google/gemini-2.5-flash-lite)
            confidence_threshold: Minimum confidence for matches (0-100)
            fuzzy_prefilter_count: Number of candidates to pass to LLM after fuzzy filtering
            use_llm_threshold: (min, max) fuzzy confidence range where LLM is used
            enable_cache: Enable caching of LLM responses
            cache_dir: Directory for cache storage
            max_cost: Maximum allowed cost per run (USD)
            verbose: Enable verbose logging
            image_matcher: Optional CLIPImageMatcher instance for image-based validation
        """
        self.confidence_threshold = confidence_threshold
        self.fuzzy_prefilter_count = fuzzy_prefilter_count
        self.use_llm_threshold = use_llm_threshold
        self.enable_cache = enable_cache
        self.max_cost = max_cost
        self.verbose = verbose
        self.image_matcher = image_matcher

        # Initialize OpenRouter client
        try:
            self.client = OpenRouterClient(
                api_key=api_key,
                model=model,
                enable_logging=verbose
            )
            logger.info(f"Initialized OpenRouter client with model: {model}")
        except ValueError as e:
            logger.error(f"Failed to initialize OpenRouter client: {e}")
            raise

        # Initialize fuzzy matcher for pre-filtering
        self.fuzzy_matcher = ProductMatcher(
            confidence_threshold=0.0,  # Get all scores for filtering
            verbose=verbose
        )

        # Initialize cache
        self.cache_dir = cache_dir or os.getenv('CACHE_DIR', 'apps/.cache/llm_responses')
        if self.enable_cache:
            Path(self.cache_dir).mkdir(parents=True, exist_ok=True)
            logger.info(f"LLM response cache enabled: {self.cache_dir}")

        # Statistics tracking
        self.stats = {
            'products_processed': 0,
            'fuzzy_only_matches': 0,
            'llm_scored_matches': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'llm_api_calls': 0,
            'total_candidates_filtered': 0,
            'total_candidates_scored': 0,
            'json_parse_errors': 0,
            'json_parse_repairs': 0,
            'llm_api_errors': 0,
            'image_validations_applied': 0,
            'image_validations_upgraded': 0,
            'image_validations_downgraded': 0,
            'image_validation_failures': 0
        }

        logger.info("LLMMatcher initialized successfully")

    def _get_cache_key(self, product1: Dict, product2: Dict) -> str:
        """
        Generate cache key for a product pair.

        Args:
            product1: First product
            product2: Second product

        Returns:
            str: Cache key (hash)
        """
        # Create deterministic string from both products
        p1_str = f"{product1.get('name', '')}|{product1.get('brand', '')}|{product1.get('model', '')}"
        p2_str = f"{product2.get('name', '')}|{product2.get('brand', '')}|{product2.get('model', '')}"

        # Sort to ensure same hash regardless of order
        combined = "|".join(sorted([p1_str, p2_str]))

        # Generate hash
        return hashlib.md5(combined.encode('utf-8')).hexdigest()

    def _get_cached_response(self, cache_key: str) -> Optional[Dict]:
        """
        Retrieve cached LLM response.

        Args:
            cache_key: Cache key

        Returns:
            Optional[Dict]: Cached response or None
        """
        if not self.enable_cache:
            return None

        cache_file = Path(self.cache_dir) / f"{cache_key}.json"

        if cache_file.exists():
            try:
                with open(cache_file, 'r', encoding='utf-8') as f:
                    self.stats['cache_hits'] += 1
                    logger.debug(f"Cache hit: {cache_key}")
                    return json.load(f)
            except Exception as e:
                logger.warning(f"Failed to read cache file {cache_file}: {e}")

        self.stats['cache_misses'] += 1
        return None

    def _save_to_cache(self, cache_key: str, response: Dict):
        """
        Save LLM response to cache.

        Args:
            cache_key: Cache key
            response: Response to cache
        """
        if not self.enable_cache:
            return

        cache_file = Path(self.cache_dir) / f"{cache_key}.json"

        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump(response, f, ensure_ascii=False, indent=2)
            logger.debug(f"Cached response: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to save cache file {cache_file}: {e}")

    def _check_cost_limit(self):
        """Check if cost limit has been exceeded."""
        current_cost = self.client.total_cost

        if current_cost >= self.max_cost:
            raise RuntimeError(
                f"Cost limit exceeded: ${current_cost:.4f} >= ${self.max_cost:.4f}\n"
                f"Increase --max-cost parameter or enable caching to reduce costs."
            )

        # Warnings at 50%, 75%, 90%
        percentage = (current_cost / self.max_cost) * 100
        if percentage >= 90:
            logger.warning(f"Cost limit 90% reached: ${current_cost:.4f} / ${self.max_cost:.4f}")
        elif percentage >= 75:
            logger.warning(f"Cost limit 75% reached: ${current_cost:.4f} / ${self.max_cost:.4f}")
        elif percentage >= 50:
            logger.info(f"Cost limit 50% reached: ${current_cost:.4f} / ${self.max_cost:.4f}")

    def load_products(self, max_products: Optional[int] = None) -> bool:
        """
        Load product data using fuzzy matcher.

        Args:
            max_products: Maximum number of products to load (for testing)

        Returns:
            bool: True if successful
        """
        logger.info("Loading product data...")
        return self.fuzzy_matcher.load_products(max_products=max_products)

    def _fuzzy_prefilter(
        self,
        source_product: Dict,
        competitor_products: Dict[str, List[Dict]]
    ) -> List[Tuple[Dict, float, str]]:
        """
        Use fuzzy matching to pre-filter top candidates.

        Args:
            source_product: Thai Watsadu product
            competitor_products: Dict of retailer -> products

        Returns:
            List[Tuple[Dict, float, str]]: (product, fuzzy_score, retailer)
        """
        candidates = []

        for retailer, products in competitor_products.items():
            for product in products:
                # Calculate fuzzy score with retailer-specific config
                fuzzy_score, field_scores = self.fuzzy_matcher.calculate_match_score(
                    source_product,
                    product,
                    retailer_name=retailer
                )

                candidates.append((product, fuzzy_score, retailer))

        # Sort by fuzzy score descending
        candidates.sort(key=lambda x: x[1], reverse=True)

        # Return top N
        top_candidates = candidates[:self.fuzzy_prefilter_count]

        self.stats['total_candidates_filtered'] += len(candidates)
        self.stats['total_candidates_scored'] += len(top_candidates)

        if self.verbose:
            logger.info(
                f"Fuzzy pre-filter: {len(candidates)} candidates -> "
                f"top {len(top_candidates)} (scores: "
                f"{top_candidates[0][1]:.1f} to {top_candidates[-1][1]:.1f})"
            )

        return top_candidates

    def _should_use_llm(self, fuzzy_score: float) -> bool:
        """
        Determine if LLM should be used based on fuzzy score.

        Args:
            fuzzy_score: Fuzzy matching score (0-100)

        Returns:
            bool: True if LLM should be used
        """
        min_threshold, max_threshold = self.use_llm_threshold

        # Use LLM for uncertain matches (between thresholds)
        return min_threshold <= fuzzy_score <= max_threshold

    def _score_with_llm(
        self,
        source_product: Dict,
        candidates: List[Tuple[Dict, float, str]]
    ) -> List[Dict]:
        """
        Score candidates using Gemini 2.5 Flash Lite.

        Args:
            source_product: Source product
            candidates: List of (product, fuzzy_score, retailer) tuples

        Returns:
            List[Dict]: Scored matches with LLM confidence
        """
        if not candidates:
            return []

        # Check cost limit before proceeding
        self._check_cost_limit()

        # Prepare candidates for LLM
        candidate_products = []
        for product, fuzzy_score, retailer in candidates:
            # Add retailer info for reference
            product_copy = product.copy()
            product_copy['_retailer'] = retailer
            product_copy['_fuzzy_score'] = fuzzy_score
            candidate_products.append(product_copy)

        # Generate prompt
        prompt = gemini_prompts.create_product_comparison_prompt(
            source_product,
            candidate_products,
            include_field_scores=True
        )

        # Check cache (use hash of prompt as key)
        prompt_hash = hashlib.md5(prompt.encode('utf-8')).hexdigest()
        cached_response = self._get_cached_response(prompt_hash)

        if cached_response:
            llm_result = cached_response
        else:
            # Call LLM
            try:
                messages = [
                    {"role": "system", "content": gemini_prompts.SYSTEM_PROMPT},
                    {"role": "user", "content": prompt}
                ]

                response_text, metadata = self.client.chat_completion(
                    messages,
                    temperature=config.LLM_CONFIG.get('temperature', 0.3),
                    max_tokens=config.LLM_CONFIG.get('max_tokens', 30000)
                )

                self.stats['llm_api_calls'] += 1

                # Parse response with detailed error handling
                try:
                    llm_result = gemini_prompts.parse_json_response(response_text)

                    # Check if result was repaired (if we got partial data)
                    if llm_result and not llm_result.get('matches'):
                        logger.warning("LLM response parsed but no 'matches' field found - may be incomplete")
                        self.stats['json_parse_repairs'] += 1

                except ValueError as parse_error:
                    # JSON parsing failed even after all repair attempts
                    self.stats['json_parse_errors'] += 1
                    logger.error(
                        f"JSON parsing failed for LLM response: {parse_error}\n"
                        f"Response text (first 1000 chars): {response_text[:1000]}\n"
                        f"Response length: {len(response_text)} chars\n"
                        f"Input tokens: {metadata.get('input_tokens', 'N/A')}, "
                        f"Output tokens: {metadata.get('output_tokens', 'N/A')}"
                    )
                    # Raise to trigger fallback to fuzzy scores
                    raise

                # Add metadata
                llm_result['_metadata'] = metadata

                # Cache the response
                self._save_to_cache(prompt_hash, llm_result)

                if self.verbose:
                    logger.info(
                        f"LLM scored {len(candidate_products)} candidates: "
                        f"{metadata['input_tokens']} + {metadata['output_tokens']} tokens = "
                        f"${metadata['cost']:.6f}"
                    )

            except ValueError as e:
                # JSON parsing error - log and fallback
                self.stats['llm_api_errors'] += 1
                logger.error(f"JSON parsing failed, falling back to fuzzy scores: {e}")
                # Fallback to fuzzy scores
                llm_result = {
                    "matches": [
                        {
                            "candidate_index": idx,
                            "is_match": fuzzy_score >= self.confidence_threshold,
                            "confidence_score": fuzzy_score,
                            "reasoning": "JSON parsing failed, using fuzzy score",
                            "price_competitive": True
                        }
                        for idx, (_, fuzzy_score, _) in enumerate(candidates, 1)
                    ]
                }
            except Exception as e:
                # Other API errors - log and fallback
                self.stats['llm_api_errors'] += 1
                logger.error(
                    f"LLM API call failed: {type(e).__name__}: {e}\n"
                    f"Falling back to fuzzy scores for this batch"
                )
                # Fallback to fuzzy scores
                llm_result = {
                    "matches": [
                        {
                            "candidate_index": idx,
                            "is_match": fuzzy_score >= self.confidence_threshold,
                            "confidence_score": fuzzy_score,
                            "reasoning": "LLM unavailable, using fuzzy score",
                            "price_competitive": True
                        }
                        for idx, (_, fuzzy_score, _) in enumerate(candidates, 1)
                    ]
                }

        # Process LLM results
        matches = []
        for match_result in llm_result.get('matches', []):
            if not match_result.get('is_match', False):
                continue

            candidate_idx = match_result.get('candidate_index', 1) - 1
            if candidate_idx >= len(candidates):
                continue

            product, fuzzy_score, retailer = candidates[candidate_idx]

            llm_confidence = match_result.get('confidence_score', 0)

            # Apply image validation if image_matcher is available and confidence is in uncertainty range
            final_confidence = llm_confidence
            image_similarity = None
            scoring_method = 'llm'

            if self.image_matcher and self.image_matcher.should_apply_image_validation(llm_confidence):
                try:
                    combined_score, img_sim = self.image_matcher.validate_match_with_images(
                        source_product,
                        product,
                        llm_confidence
                    )

                    if img_sim is not None:
                        self.stats['image_validations_applied'] += 1
                        image_similarity = img_sim

                        # Track if image validation changed the score significantly
                        if combined_score > llm_confidence + 5:
                            self.stats['image_validations_upgraded'] += 1
                        elif combined_score < llm_confidence - 5:
                            self.stats['image_validations_downgraded'] += 1

                        final_confidence = combined_score
                        scoring_method = 'hybrid_llm_image'

                        if self.verbose:
                            logger.info(
                                f"Image validation: LLM={llm_confidence:.1f}, "
                                f"Image={img_sim:.1f}, Final={final_confidence:.1f}"
                            )
                except Exception as e:
                    logger.warning(f"Image validation failed: {e}")
                    self.stats['image_validation_failures'] += 1

            if final_confidence >= self.confidence_threshold:
                self.stats['llm_scored_matches'] += 1

                match_entry = {
                    'retailer': retailer,
                    'product': product,
                    'confidence_score': final_confidence,
                    'fuzzy_score': fuzzy_score,
                    'llm_score': llm_confidence,
                    'image_similarity': image_similarity,
                    'scoring_method': scoring_method,
                    'llm_reasoning': match_result.get('reasoning', ''),
                    'field_scores': match_result.get('field_scores', {}),
                    'price_comparison': self._calculate_price_comparison(source_product, product)
                }

                matches.append(match_entry)

        return matches

    def _calculate_price_comparison(self, product1: Dict, product2: Dict) -> Dict:
        """
        Calculate price comparison between two products.

        Args:
            product1: First product (Thai Watsadu)
            product2: Second product (Competitor)

        Returns:
            Dict: Price comparison data
        """
        p1_price = product1.get('current_price', 0) or product1.get('original_price', 0)
        p2_price = product2.get('current_price', 0) or product2.get('original_price', 0)

        if not p1_price or not p2_price:
            return {
                'thaiwatsadu_price': p1_price,
                'competitor_price': p2_price,
                'price_difference': None,
                'price_difference_percent': None,
                'cheaper': None
            }

        price_diff = p1_price - p2_price
        price_diff_percent = (price_diff / p2_price) * 100
        cheaper = 'thaiwatsadu' if price_diff < 0 else 'competitor'

        return {
            'thaiwatsadu_price': p1_price,
            'competitor_price': p2_price,
            'price_difference': price_diff,
            'price_difference_percent': round(price_diff_percent, 2),
            'cheaper': cheaper
        }

    def find_matches(self, progress_callback=None) -> List[Dict]:
        """
        Find matches using hybrid fuzzy + LLM approach.

        Args:
            progress_callback: Optional callback for progress updates

        Returns:
            List[Dict]: Matched products with LLM scores
        """
        if not self.fuzzy_matcher.thaiwatsadu_products:
            logger.error("No products loaded. Call load_products() first.")
            return []

        logger.info("Starting hybrid matching (fuzzy + LLM)...")
        logger.info(f"Processing {len(self.fuzzy_matcher.thaiwatsadu_products)} products")

        results = []
        total_products = len(self.fuzzy_matcher.thaiwatsadu_products)

        for idx, tw_product in enumerate(self.fuzzy_matcher.thaiwatsadu_products):
            self.stats['products_processed'] += 1

            # Progress reporting
            if idx % 10 == 0 or idx == total_products - 1:
                progress = ((idx + 1) / total_products) * 100
                logger.info(f"Progress: {idx + 1}/{total_products} ({progress:.1f}%)")
                if progress_callback:
                    progress_callback(idx + 1, total_products)

            # Stage 1: Fuzzy pre-filtering
            top_candidates = self._fuzzy_prefilter(
                tw_product,
                self.fuzzy_matcher.competitor_products
            )

            if not top_candidates:
                continue

            # Stage 2: LLM scoring for uncertain matches
            llm_matches = []
            fuzzy_matches = []

            for product, fuzzy_score, retailer in top_candidates:
                if self._should_use_llm(fuzzy_score):
                    # Will be scored by LLM
                    continue
                elif fuzzy_score >= self.confidence_threshold:
                    # High confidence fuzzy match - no LLM needed
                    self.stats['fuzzy_only_matches'] += 1
                    fuzzy_matches.append({
                        'retailer': retailer,
                        'product': product,
                        'confidence_score': fuzzy_score,
                        'fuzzy_score': fuzzy_score,
                        'scoring_method': 'fuzzy',
                        'price_comparison': self._calculate_price_comparison(tw_product, product)
                    })

            # Score uncertain matches with LLM
            uncertain_candidates = [
                (p, s, r) for p, s, r in top_candidates
                if self._should_use_llm(s)
            ]

            if uncertain_candidates:
                llm_matches = self._score_with_llm(tw_product, uncertain_candidates)

            # Combine matches
            all_matches = fuzzy_matches + llm_matches

            if all_matches:
                # Sort by confidence
                all_matches.sort(key=lambda x: x['confidence_score'], reverse=True)

                # Limit number of matches
                max_matches = config.OUTPUT_CONFIG['max_matches_per_product']
                all_matches = all_matches[:max_matches]

                results.append({
                    'thaiwatsadu_product': tw_product,
                    'matches': all_matches
                })

        logger.info(f"Matching complete! Found matches for {len(results)}/{total_products} products")
        self._log_statistics()

        return results

    def _log_statistics(self):
        """Log matching statistics."""
        logger.info("=" * 80)
        logger.info("MATCHING STATISTICS")
        logger.info("=" * 80)
        logger.info(f"Products processed: {self.stats['products_processed']}")
        logger.info(f"Fuzzy-only matches: {self.stats['fuzzy_only_matches']}")
        logger.info(f"LLM-scored matches: {self.stats['llm_scored_matches']}")
        logger.info(f"Total candidates filtered: {self.stats['total_candidates_filtered']}")
        logger.info(f"Total candidates scored by LLM: {self.stats['total_candidates_scored']}")
        logger.info(f"LLM API calls: {self.stats['llm_api_calls']}")
        logger.info(f"Cache hits: {self.stats['cache_hits']}")
        logger.info(f"Cache misses: {self.stats['cache_misses']}")

        # Image validation statistics
        if self.image_matcher:
            logger.info("")
            logger.info("IMAGE VALIDATION STATISTICS")
            logger.info(f"Image validations applied: {self.stats['image_validations_applied']}")
            logger.info(f"Scores upgraded: {self.stats['image_validations_upgraded']}")
            logger.info(f"Scores downgraded: {self.stats['image_validations_downgraded']}")
            logger.info(f"Validation failures: {self.stats['image_validation_failures']}")

            # Image cache statistics
            cache_stats = self.image_matcher.get_cache_stats()
            logger.info(f"Image cache hit rate: {cache_stats['hit_rate_percent']:.1f}%")
            logger.info(f"Cached images: {cache_stats['total_cached']}")
            logger.info(f"Cache size: {cache_stats['cache_size_mb']} MB")

        usage_stats = self.client.get_usage_stats()
        logger.info("")
        logger.info("COST STATISTICS")
        logger.info(f"Total cost: ${usage_stats['total_cost']:.4f}")
        logger.info(f"Total tokens: {usage_stats['total_tokens']:,}")
        logger.info(f"Avg cost per request: ${usage_stats['avg_cost_per_request']:.6f}")

        # Calculate cost per product
        if self.stats['products_processed'] > 0:
            cost_per_product = usage_stats['total_cost'] / self.stats['products_processed']
            logger.info(f"Cost per product: ${cost_per_product:.6f}")

        logger.info("=" * 80)

    def get_statistics(self) -> Dict:
        """Get matching statistics and cost information."""
        usage_stats = self.client.get_usage_stats()

        return {
            'matching_stats': self.stats,
            'api_usage': usage_stats,
            'cost_per_product': usage_stats['total_cost'] / max(self.stats['products_processed'], 1)
        }

    def export_usage_log(self, filepath: str):
        """Export detailed usage log."""
        self.client.export_usage_log(filepath)


if __name__ == '__main__':
    print("LLM Product Matcher")
    print("=" * 80)
    print("This module provides LLM-enhanced product matching.")
    print("Use product_matcher.py CLI or create a custom script to run matching.")
    print("\nExample usage:")
    print("  matcher = LLMMatcher(verbose=True)")
    print("  matcher.load_products()")
    print("  results = matcher.find_matches()")
    print("=" * 80)
