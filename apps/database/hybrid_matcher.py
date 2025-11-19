#!/usr/bin/env python3
"""
Hybrid Product Matcher
Combines vector similarity search with fuzzy text matching for improved accuracy.
Multi-stage matching pipeline: Vector pre-filter → Fuzzy scoring → Optional LLM validation
"""

import sys
import os
import logging
from typing import List, Dict, Any, Optional, Tuple
from pathlib import Path

# Add parent directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from .vector_search import VectorSearch
from .database_config import DatabaseConfig
import matching_config
from rapidfuzz import fuzz

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class HybridMatcher:
    """
    Hybrid product matching combining vector search and fuzzy matching.
    """

    def __init__(self, enable_llm: bool = False):
        """
        Initialize hybrid matcher.

        Args:
            enable_llm: Enable LLM validation for uncertain matches
        """
        self.config = DatabaseConfig
        self.vector_search = VectorSearch()
        self.enable_llm = enable_llm

        # Load LLM matcher if enabled
        if self.enable_llm:
            try:
                from llm_matcher import LLMMatcher
                self.llm_matcher = LLMMatcher()
                logger.info("LLM validation enabled")
            except ImportError:
                logger.warning("LLM matcher not available, disabling LLM validation")
                self.enable_llm = False
                self.llm_matcher = None
        else:
            self.llm_matcher = None

    def _calculate_fuzzy_score(
        self,
        source_product: Dict[str, Any],
        candidate_product: Dict[str, Any],
        retailer: str = None
    ) -> Tuple[float, Dict[str, float]]:
        """
        Calculate fuzzy matching score using existing matching logic.

        Args:
            source_product: Source product dictionary
            candidate_product: Candidate product to score
            retailer: Retailer name for retailer-specific config

        Returns:
            Tuple of (overall_score, field_scores)
        """
        # Get retailer-specific configuration
        weights = matching_config.get_retailer_config(retailer, 'weights') if retailer else matching_config.MATCHING_WEIGHTS
        fuzzy_config = matching_config.get_retailer_config(retailer, 'fuzzy_matching') if retailer else matching_config.FUZZY_MATCHING

        field_scores = {}
        weighted_sum = 0.0

        # Product name similarity
        name1 = source_product.get('name', '').lower().strip()
        name2 = candidate_product.get('name', '').lower().strip()
        if name1 and name2:
            name_score = fuzz.token_sort_ratio(name1, name2)
            field_scores['product_name'] = name_score
            weighted_sum += (name_score * weights.get('product_name', 0)) / 100.0

        # Brand similarity
        brand1 = source_product.get('brand', '').lower().strip()
        brand2 = candidate_product.get('brand', '').lower().strip()
        if brand1 and brand2:
            brand_score = fuzz.ratio(brand1, brand2)
            field_scores['brand'] = brand_score
            weighted_sum += (brand_score * weights.get('brand', 0)) / 100.0

        # Model similarity
        model1 = source_product.get('model', '').lower().strip()
        model2 = candidate_product.get('model', '').lower().strip()
        if model1 and model2:
            model_score = fuzz.ratio(model1, model2)
            field_scores['model'] = model_score
            weighted_sum += (model_score * weights.get('model', 0)) / 100.0

        # Category similarity
        cat1 = source_product.get('category', '').lower().strip()
        cat2 = candidate_product.get('category', '').lower().strip()
        if cat1 and cat2:
            cat_score = fuzz.token_sort_ratio(cat1, cat2)
            field_scores['category'] = cat_score
            weighted_sum += (cat_score * weights.get('category', 0)) / 100.0

        # Description similarity
        desc1 = source_product.get('description', '').lower().strip()
        desc2 = candidate_product.get('description', '').lower().strip()
        if desc1 and desc2:
            desc_score = fuzz.token_sort_ratio(desc1, desc2)
            field_scores['description'] = desc_score
            weighted_sum += (desc_score * weights.get('description', 0)) / 100.0

        # Dimensions similarity (simplified)
        dim1 = source_product.get('dimensions', '').lower().strip()
        dim2 = candidate_product.get('dimensions', '').lower().strip()
        if dim1 and dim2:
            dim_score = fuzz.ratio(dim1, dim2)
            field_scores['dimensions'] = dim_score
            weighted_sum += (dim_score * weights.get('dimensions', 0)) / 100.0

        # Material similarity
        mat1 = source_product.get('material', '').lower().strip()
        mat2 = candidate_product.get('material', '').lower().strip()
        if mat1 and mat2:
            mat_score = fuzz.ratio(mat1, mat2)
            field_scores['material'] = mat_score
            weighted_sum += (mat_score * weights.get('material', 0)) / 100.0

        # Color similarity
        col1 = source_product.get('color', '').lower().strip()
        col2 = candidate_product.get('color', '').lower().strip()
        if col1 and col2:
            col_score = fuzz.ratio(col1, col2)
            field_scores['color'] = col_score
            weighted_sum += (col_score * weights.get('color', 0)) / 100.0

        # Overall score (0-100)
        overall_score = weighted_sum

        return overall_score, field_scores

    def _calculate_hybrid_score(
        self,
        vector_similarity: float,
        fuzzy_score: float,
        llm_score: Optional[float] = None
    ) -> float:
        """
        Calculate hybrid score combining vector, fuzzy, and optional LLM scores.

        Args:
            vector_similarity: Vector similarity score (0-1)
            fuzzy_score: Fuzzy matching score (0-100)
            llm_score: Optional LLM score (0-100)

        Returns:
            Hybrid score (0-100)
        """
        # Normalize vector similarity to 0-100
        vector_score = vector_similarity * 100.0

        # Get weights
        vector_weight = self.config.HYBRID_VECTOR_WEIGHT
        fuzzy_weight = self.config.HYBRID_FUZZY_WEIGHT
        llm_weight = self.config.HYBRID_LLM_WEIGHT

        if llm_score is not None:
            # Use all three scores
            hybrid_score = (
                vector_score * vector_weight +
                fuzzy_score * fuzzy_weight +
                llm_score * llm_weight
            )
        else:
            # Use only vector and fuzzy, renormalize weights
            total_weight = vector_weight + fuzzy_weight
            hybrid_score = (
                vector_score * (vector_weight / total_weight) +
                fuzzy_score * (fuzzy_weight / total_weight)
            )

        return hybrid_score

    def find_matches(
        self,
        product_key: str,
        limit: int = 10,
        min_confidence: float = None,
        use_llm: bool = False
    ) -> List[Dict[str, Any]]:
        """
        Find matches for a product using hybrid matching.

        Args:
            product_key: Product to find matches for
            limit: Maximum number of results
            min_confidence: Minimum confidence threshold (0-100)
            use_llm: Enable LLM validation for uncertain matches

        Returns:
            List of matches with scores
        """
        min_confidence = min_confidence or matching_config.MINIMUM_CONFIDENCE_THRESHOLD

        # Step 1: Vector pre-filter (get top N candidates)
        vector_candidates_limit = self.config.VECTOR_SEARCH_LIMIT
        logger.info(f"Step 1: Vector search for top {vector_candidates_limit} candidates...")

        candidates = self.vector_search.find_similar_by_product_key(
            product_key=product_key,
            limit=vector_candidates_limit,
            min_similarity=0.0,  # Get all candidates, filter later
            exclude_same_retailer=True
        )

        if not candidates:
            logger.info("No candidates found in vector search")
            return []

        logger.info(f"Found {len(candidates)} candidates from vector search")

        # Get source product
        source_product = self.vector_search.db_client.get_product(product_key)
        if not source_product:
            logger.error(f"Source product not found: {product_key}")
            return []

        source_retailer = source_product.get('retailer')

        # Step 2: Fuzzy scoring
        logger.info(f"Step 2: Calculating fuzzy scores for {len(candidates)} candidates...")

        scored_candidates = []
        for candidate in candidates:
            candidate_retailer = candidate.get('retailer')

            # Calculate fuzzy score
            fuzzy_score, field_scores = self._calculate_fuzzy_score(
                source_product,
                candidate,
                retailer=candidate_retailer
            )

            # Get vector similarity
            vector_similarity = candidate.get('similarity', 0.0)

            # Calculate hybrid score (without LLM)
            hybrid_score = self._calculate_hybrid_score(
                vector_similarity,
                fuzzy_score,
                llm_score=None
            )

            # Store scores
            match = {
                **candidate,
                'vector_similarity': vector_similarity,
                'fuzzy_score': fuzzy_score,
                'hybrid_score': hybrid_score,
                'field_scores': field_scores,
                'llm_score': None,
                'llm_validated': False
            }

            scored_candidates.append(match)

        # Step 3: Optional LLM validation for uncertain matches
        if use_llm and self.enable_llm:
            logger.info("Step 3: LLM validation for uncertain matches...")

            # Filter candidates in uncertainty range
            llm_min = self.config.LLM_MIN_CONFIDENCE
            llm_max = self.config.LLM_MAX_CONFIDENCE

            uncertain_matches = [
                m for m in scored_candidates
                if llm_min <= m['hybrid_score'] <= llm_max
            ]

            if uncertain_matches:
                logger.info(f"Validating {len(uncertain_matches)} uncertain matches with LLM...")

                # TODO: Implement LLM validation
                # For now, skip LLM validation
                logger.warning("LLM validation not yet implemented")

        # Step 4: Filter by confidence and sort
        final_matches = [
            m for m in scored_candidates
            if m['hybrid_score'] >= min_confidence
        ]

        # Sort by hybrid score (descending)
        final_matches.sort(key=lambda x: x['hybrid_score'], reverse=True)

        # Limit results
        final_matches = final_matches[:limit]

        logger.info(f"Found {len(final_matches)} matches above {min_confidence}% confidence")

        return final_matches

    def batch_find_matches(
        self,
        product_keys: List[str],
        limit_per_product: int = 5,
        min_confidence: float = None,
        use_llm: bool = False
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Find matches for multiple products.

        Args:
            product_keys: List of product keys
            limit_per_product: Max matches per product
            min_confidence: Minimum confidence threshold
            use_llm: Enable LLM validation

        Returns:
            Dictionary mapping product_key to list of matches
        """
        results = {}

        for i, product_key in enumerate(product_keys, 1):
            logger.info(f"Processing {i}/{len(product_keys)}: {product_key}")

            matches = self.find_matches(
                product_key=product_key,
                limit=limit_per_product,
                min_confidence=min_confidence,
                use_llm=use_llm
            )

            results[product_key] = matches

        return results


def main():
    """Main function for CLI usage."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description="Hybrid product matching")
    parser.add_argument(
        "--product-key",
        type=str,
        required=True,
        help="Product key to find matches for"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of results"
    )
    parser.add_argument(
        "--min-confidence",
        type=float,
        help="Minimum confidence threshold (0-100)"
    )
    parser.add_argument(
        "--use-llm",
        action="store_true",
        help="Enable LLM validation"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Output file for matches (JSON)"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize matcher
    matcher = HybridMatcher(enable_llm=args.use_llm)

    # Find matches
    matches = matcher.find_matches(
        product_key=args.product_key,
        limit=args.limit,
        min_confidence=args.min_confidence,
        use_llm=args.use_llm
    )

    # Display results
    if not matches:
        print("No matches found")
        return 0

    print(f"\n=== Found {len(matches)} matches ===\n")

    for i, match in enumerate(matches, 1):
        print(f"{i}. {match.get('name')}")
        print(f"   Retailer: {match.get('retailer')}")
        print(f"   Hybrid Score: {match.get('hybrid_score', 0):.2f}%")
        print(f"   - Vector Similarity: {match.get('vector_similarity', 0):.3f}")
        print(f"   - Fuzzy Score: {match.get('fuzzy_score', 0):.2f}%")
        if match.get('llm_validated'):
            print(f"   - LLM Score: {match.get('llm_score', 0):.2f}%")
        print(f"   Price: {match.get('current_price', 'N/A')}")
        print(f"   Product Key: {match.get('product_key')}")
        print()

    # Save to file if specified
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(matches, f, ensure_ascii=False, indent=2)

        print(f"Matches saved to: {output_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
