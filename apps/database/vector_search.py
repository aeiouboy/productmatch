#!/usr/bin/env python3
"""
Vector Similarity Search Module
Implements vector-based product matching using pgvector.
Provides semantic similarity search for product discovery.
"""

import sys
import time
import json
import logging
import argparse
from typing import List, Dict, Any, Optional, Union
from .supabase_client import SupabaseClient
from .embedding_generator import EmbeddingGenerator
from .database_config import DatabaseConfig

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class VectorSearch:
    """
    Vector similarity search for products.
    """

    def __init__(self):
        """Initialize vector search with database client and embedding generator."""
        self.config = DatabaseConfig
        self.db_client = SupabaseClient()
        self.embedding_generator = EmbeddingGenerator()

    def _ensure_float_list(self, embedding: Union[List[float], str, Any]) -> Optional[List[float]]:
        """
        Convert embedding to a list of floats, handling various input types.

        Args:
            embedding: Can be a list, string (JSON array), numpy array, or None

        Returns:
            List of floats, or None if conversion fails
        """
        if embedding is None:
            logger.debug("Embedding is None")
            return None

        # Already a list - verify it contains numbers
        if isinstance(embedding, list):
            try:
                # Ensure all elements are floats
                return [float(x) for x in embedding]
            except (ValueError, TypeError) as e:
                logger.error(f"Failed to convert list elements to floats: {e}")
                return None

        # String - parse as JSON
        if isinstance(embedding, str):
            logger.debug(f"Converting string embedding to list (length: {len(embedding)})")
            try:
                parsed = json.loads(embedding)
                if isinstance(parsed, list):
                    return [float(x) for x in parsed]
                else:
                    logger.error(f"Parsed JSON is not a list: {type(parsed)}")
                    return None
            except (json.JSONDecodeError, TypeError, ValueError) as e:
                logger.error(f"Failed to parse string embedding: {e}, sample: {embedding[:100] if len(embedding) > 100 else embedding}")
                return None

        # Numpy array - convert to list
        if hasattr(embedding, 'tolist'):
            logger.debug("Converting numpy array to list")
            try:
                return embedding.tolist()
            except Exception as e:
                logger.error(f"Failed to convert numpy array to list: {e}")
                return None

        # Unknown type
        logger.error(f"Unsupported embedding type: {type(embedding)}")
        return None

    def _convert_distance_to_similarity(self, distance: float) -> float:
        """
        Convert L2 distance to similarity score (0-1).

        Args:
            distance: L2 distance from pgvector

        Returns:
            Similarity score (higher is more similar)
        """
        # For cosine distance (which we use with HNSW), distance is already 0-1
        # where 0 is identical and 1 is opposite
        # Convert to similarity: similarity = 1 - distance
        return 1.0 - distance

    def find_similar_products(
        self,
        query_embedding: List[float],
        limit: int = None,
        min_similarity: float = None,
        exclude_retailer: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Find similar products using vector similarity search.
        Uses pgvector's native <=> operator via RPC for optimized performance.

        Args:
            query_embedding: Query vector embedding
            limit: Maximum number of results
            min_similarity: Minimum similarity threshold (0-1)
            exclude_retailer: Retailer to exclude from results
            filters: Additional filters (category, brand, etc.)

        Returns:
            List of similar products with similarity scores
        """
        limit = limit or self.config.VECTOR_SEARCH_LIMIT
        min_similarity = min_similarity or self.config.VECTOR_SIMILARITY_THRESHOLD

        # Ensure query embedding is a list of floats
        query_embedding_list = self._ensure_float_list(query_embedding)
        if query_embedding_list is None:
            logger.error("Failed to convert query embedding to float list")
            return []

        # Validate embedding dimension
        if len(query_embedding_list) != self.config.EMBEDDING_DIMENSION:
            logger.error(f"Query embedding dimension mismatch: {len(query_embedding_list)} vs expected {self.config.EMBEDDING_DIMENSION}")
            return []

        start_time = time.time()

        try:
            # Use pgvector's native RPC function for optimized similarity search
            # This leverages HNSW indexes for fast approximate nearest neighbor search
            rpc_params = {
                "query_embedding": query_embedding_list,
                "match_threshold": min_similarity,
                "match_count": limit,
                "excluded_retailer": exclude_retailer
            }

            logger.debug(f"Calling find_similar_products RPC with threshold={min_similarity}, limit={limit}")
            response = self.db_client.client.rpc("find_similar_products", rpc_params).execute()

            results = response.data if response.data else []

            # The RPC function returns only key fields + similarity score
            # Fetch full product details for each result to maintain backward compatibility
            if results:
                product_keys = [r["product_key"] for r in results]
                similarity_map = {r["product_key"]: r.get("similarity", 0.0) for r in results}

                # Fetch full product details in a single query
                full_products_response = self.db_client.client.table("products")\
                    .select("*")\
                    .in_("product_key", product_keys)\
                    .execute()

                # Enrich results with full product data and preserve similarity scores
                product_map = {p["product_key"]: p for p in full_products_response.data}
                enriched_results = []
                for product_key in product_keys:  # Preserve order from RPC
                    if product_key in product_map:
                        product = product_map[product_key]
                        product["similarity"] = similarity_map[product_key]
                        enriched_results.append(product)

                results = enriched_results

            # Apply additional filters if provided (post-processing)
            # Note: This is less efficient than filtering in SQL, but maintains backward compatibility
            if filters:
                filtered_results = []
                for result in results:
                    match = True
                    for field, value in filters.items():
                        if result.get(field) != value:
                            match = False
                            break
                    if match:
                        filtered_results.append(result)
                results = filtered_results

            query_time = time.time() - start_time
            logger.info(f"Found {len(results)} similar products (min similarity: {min_similarity}) in {query_time:.3f}s using pgvector")
            return results

        except Exception as e:
            logger.error(f"Vector search via RPC failed: {e}")
            logger.warning(f"Attempting fallback to Python-based similarity calculation")

            # Fallback to old Python-based calculation if RPC fails
            try:
                return self._fallback_python_similarity_search(
                    query_embedding=query_embedding_list,
                    limit=limit,
                    min_similarity=min_similarity,
                    exclude_retailer=exclude_retailer,
                    filters=filters
                )
            except Exception as fallback_error:
                logger.error(f"Fallback search also failed: {fallback_error}")
                return []

    def _fallback_python_similarity_search(
        self,
        query_embedding: List[float],
        limit: int,
        min_similarity: float,
        exclude_retailer: Optional[str],
        filters: Optional[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """
        Fallback method using Python-based cosine similarity calculation.
        Used when pgvector RPC function fails.

        DEPRECATED: This method is inefficient for large datasets.
        Only used as a fallback when pgvector queries fail.
        """
        logger.warning("Using deprecated Python-based similarity search. This is slow for large datasets.")

        query = self.db_client.client.table("products").select("*")

        if exclude_retailer:
            query = query.neq("retailer", exclude_retailer)

        if filters:
            for field, value in filters.items():
                query = query.eq(field, value)

        response = query.execute()
        products = response.data

        results = []
        for product in products:
            combined_emb = product.get("combined_embedding")
            if not combined_emb:
                continue

            combined_emb = self._ensure_float_list(combined_emb)
            if combined_emb is None:
                continue

            similarity = self._calculate_cosine_similarity(query_embedding, combined_emb)

            if similarity >= min_similarity:
                product["similarity"] = similarity
                results.append(product)

        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:limit]

    def _calculate_cosine_similarity(self, vec1: Union[List[float], str, Any], vec2: Union[List[float], str, Any]) -> float:
        """
        Calculate cosine similarity between two vectors.

        DEPRECATED for database queries: Use pgvector's native <=> operator instead.
        This method is still used for:
        - Multi-modal weighted scoring
        - In-memory similarity calculations
        - Fallback when pgvector RPC fails

        Args:
            vec1: First vector (can be list, string representation, or numpy array)
            vec2: Second vector (can be list, string representation, or numpy array)

        Returns:
            Cosine similarity (0-1, higher is more similar)
        """
        # Convert both vectors to float lists
        vec1_list = self._ensure_float_list(vec1)
        vec2_list = self._ensure_float_list(vec2)

        # Check if conversion succeeded
        if vec1_list is None or vec2_list is None:
            logger.debug("One or both vectors failed conversion")
            return 0.0

        # Check dimensions match
        if len(vec1_list) != len(vec2_list):
            logger.error(f"Vector dimension mismatch: {len(vec1_list)} vs {len(vec2_list)}")
            return 0.0

        if len(vec1_list) == 0:
            logger.debug("Empty vectors")
            return 0.0

        # Dot product
        dot_product = sum(a * b for a, b in zip(vec1_list, vec2_list))

        # Magnitudes
        mag1 = sum(a * a for a in vec1_list) ** 0.5
        mag2 = sum(b * b for b in vec2_list) ** 0.5

        if mag1 == 0 or mag2 == 0:
            logger.debug("Zero magnitude vector")
            return 0.0

        # Cosine similarity
        similarity = dot_product / (mag1 * mag2)

        # Ensure result is in [0, 1] range
        return max(0.0, min(1.0, similarity))

    def find_similar_by_product_key(
        self,
        product_key: str,
        limit: int = None,
        min_similarity: float = None,
        exclude_same_retailer: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Find products similar to a given product.

        Args:
            product_key: Product to find similar items for
            limit: Maximum number of results
            min_similarity: Minimum similarity threshold
            exclude_same_retailer: If True, exclude products from same retailer

        Returns:
            List of similar products
        """
        # Fetch source product
        source_product = self.db_client.get_product(product_key)

        if not source_product:
            logger.error(f"Product not found: {product_key}")
            return []

        # Get embedding
        query_embedding = source_product.get("combined_embedding")

        if not query_embedding:
            logger.error(f"Product has no embedding: {product_key}")
            return []

        # Convert embedding from string to list if needed
        query_embedding = self._ensure_float_list(query_embedding)
        if query_embedding is None:
            logger.error(f"Failed to convert embedding for product: {product_key}")
            return []

        # Determine retailer to exclude
        exclude_retailer = None
        if exclude_same_retailer:
            exclude_retailer = source_product.get("retailer")

        logger.info(f"Finding products similar to: {source_product.get('name')}")

        # Search
        results = self.find_similar_products(
            query_embedding=query_embedding,
            limit=limit,
            min_similarity=min_similarity,
            exclude_retailer=exclude_retailer
        )

        return results

    def find_similar_by_text(
        self,
        query_text: str,
        limit: int = None,
        min_similarity: float = None,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict[str, Any]]:
        """
        Find products similar to text query.

        Args:
            query_text: Text query
            limit: Maximum number of results
            min_similarity: Minimum similarity threshold
            filters: Additional filters

        Returns:
            List of similar products
        """
        logger.info(f"Searching for: {query_text}")

        # Generate embedding for query
        query_embedding = self.embedding_generator.generate_embedding(query_text)

        # Search
        results = self.find_similar_products(
            query_embedding=query_embedding,
            limit=limit,
            min_similarity=min_similarity,
            filters=filters
        )

        return results

    def find_similar_by_image(
        self,
        image_url: str,
        limit: int = None,
        min_similarity: float = None,
        exclude_retailer: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Find products similar to an image using CLIP embeddings.
        Uses pgvector's native <=> operator via RPC for optimized performance.

        Args:
            image_url: URL of the image to search for
            limit: Maximum number of results
            min_similarity: Minimum similarity threshold
            exclude_retailer: Retailer to exclude from results

        Returns:
            List of similar products with image similarity scores
        """
        if not self.embedding_generator.enable_image_embeddings:
            logger.error("Image embeddings are not enabled")
            return []

        logger.info(f"Searching by image: {image_url[:50]}...")

        # Generate image embedding
        image_embedding = self.embedding_generator.image_matcher.extract_embedding(
            image_url,
            use_cache=True
        )

        if image_embedding is None:
            logger.error("Failed to generate image embedding")
            return []

        # Convert to list if numpy array
        if hasattr(image_embedding, 'tolist'):
            image_embedding = image_embedding.tolist()

        # Ensure it's a list of floats
        image_embedding = self._ensure_float_list(image_embedding)
        if image_embedding is None:
            logger.error("Failed to convert image embedding to float list")
            return []

        # Validate embedding dimension
        if len(image_embedding) != self.config.IMAGE_EMBEDDING_DIMENSION:
            logger.error(f"Image embedding dimension mismatch: {len(image_embedding)} vs expected {self.config.IMAGE_EMBEDDING_DIMENSION}")
            return []

        # Search using image embedding
        limit = limit or self.config.VECTOR_SEARCH_LIMIT
        min_similarity = min_similarity or self.config.VECTOR_SIMILARITY_THRESHOLD

        start_time = time.time()

        try:
            # Use pgvector's native RPC function for image similarity
            rpc_params = {
                "query_embedding": image_embedding,
                "match_threshold": min_similarity,
                "match_count": limit,
                "excluded_retailer": exclude_retailer
            }

            logger.debug(f"Calling match_products_by_image_embedding RPC with threshold={min_similarity}, limit={limit}")
            response = self.db_client.client.rpc("match_products_by_image_embedding", rpc_params).execute()

            results = response.data if response.data else []

            # Fetch full product details to maintain backward compatibility
            if results:
                product_keys = [r["product_key"] for r in results]
                similarity_map = {r["product_key"]: r.get("similarity", 0.0) for r in results}

                # Fetch full product details in a single query
                full_products_response = self.db_client.client.table("products")\
                    .select("*")\
                    .in_("product_key", product_keys)\
                    .execute()

                # Enrich results with full product data and preserve similarity scores
                product_map = {p["product_key"]: p for p in full_products_response.data}
                enriched_results = []
                for product_key in product_keys:  # Preserve order from RPC
                    if product_key in product_map:
                        product = product_map[product_key]
                        product["image_similarity"] = similarity_map[product_key]
                        product["similarity"] = similarity_map[product_key]  # For consistency
                        enriched_results.append(product)

                results = enriched_results

            query_time = time.time() - start_time
            logger.info(f"Found {len(results)} similar products by image in {query_time:.3f}s using pgvector")
            return results

        except Exception as e:
            logger.error(f"Image-based search via RPC failed: {e}")
            logger.warning(f"Attempting fallback to Python-based similarity calculation")

            # Fallback to old Python-based calculation
            try:
                return self._fallback_image_similarity_search(
                    image_embedding=image_embedding,
                    limit=limit,
                    min_similarity=min_similarity,
                    exclude_retailer=exclude_retailer
                )
            except Exception as fallback_error:
                logger.error(f"Fallback image search also failed: {fallback_error}")
                return []

    def _fallback_image_similarity_search(
        self,
        image_embedding: List[float],
        limit: int,
        min_similarity: float,
        exclude_retailer: Optional[str]
    ) -> List[Dict[str, Any]]:
        """
        Fallback method for image-based similarity search using Python calculation.

        DEPRECATED: This method is inefficient for large datasets.
        Only used as a fallback when pgvector RPC fails.
        """
        logger.warning("Using deprecated Python-based image similarity search.")

        query = self.db_client.client.table("products").select("*")

        if exclude_retailer:
            query = query.neq("retailer", exclude_retailer)

        # Filter to only products with image embeddings
        query = query.not_.is_("image_embedding", "null")

        response = query.execute()
        products = response.data

        # Calculate similarities
        results = []
        for product in products:
            image_emb = product.get("image_embedding")
            if not image_emb:
                continue

            # Convert embedding from string to list if needed
            image_emb = self._ensure_float_list(image_emb)
            if image_emb is None:
                continue

            similarity = self._calculate_cosine_similarity(image_embedding, image_emb)

            if similarity >= min_similarity:
                product["image_similarity"] = similarity
                product["similarity"] = similarity  # For consistency
                results.append(product)

        # Sort and limit
        results.sort(key=lambda x: x["image_similarity"], reverse=True)
        return results[:limit]

    def find_similar_multimodal(
        self,
        product_key: str,
        limit: int = None,
        text_weight: float = None,
        image_weight: float = None,
        min_similarity: float = None,
        exclude_same_retailer: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Find products using multi-modal similarity (text + image embeddings).

        Args:
            product_key: Source product key
            limit: Maximum number of results
            text_weight: Weight for text embedding similarity (0-1)
            image_weight: Weight for image embedding similarity (0-1)
            min_similarity: Minimum combined similarity threshold
            exclude_same_retailer: If True, exclude products from same retailer

        Returns:
            List of similar products with multi-modal scores
        """
        if not self.embedding_generator.enable_image_embeddings:
            logger.warning("Image embeddings not enabled, falling back to text-only search")
            return self.find_similar_by_product_key(
                product_key,
                limit=limit,
                min_similarity=min_similarity,
                exclude_same_retailer=exclude_same_retailer
            )

        # Get weights from config if not provided
        text_weight = text_weight or self.config.MULTIMODAL_TEXT_WEIGHT
        image_weight = image_weight or self.config.MULTIMODAL_IMAGE_WEIGHT

        # Normalize weights
        total_weight = text_weight + image_weight
        if total_weight > 0:
            text_weight = text_weight / total_weight
            image_weight = image_weight / total_weight

        # Fetch source product
        source_product = self.db_client.get_product(product_key)

        if not source_product:
            logger.error(f"Product not found: {product_key}")
            return []

        # Get embeddings
        text_embedding = source_product.get("combined_embedding")
        image_embedding = source_product.get("image_embedding")

        if not text_embedding:
            logger.error(f"Product has no text embedding: {product_key}")
            return []

        # Convert text embedding from string to list if needed
        text_embedding = self._ensure_float_list(text_embedding)
        if text_embedding is None:
            logger.error(f"Failed to convert text embedding for product: {product_key}")
            return []

        # Convert image embedding if present
        if image_embedding:
            image_embedding = self._ensure_float_list(image_embedding)
            if image_embedding is None:
                logger.warning(f"Failed to convert image embedding for product: {product_key}")
                image_embedding = None  # Will fall back to text-only if configured

        # If no image embedding, fall back to text-only
        if not image_embedding and self.config.MULTIMODAL_FALLBACK_TO_TEXT:
            logger.warning(f"Product has no image embedding, using text-only search: {product_key}")
            return self.find_similar_by_product_key(
                product_key,
                limit=limit,
                min_similarity=min_similarity,
                exclude_same_retailer=exclude_same_retailer
            )

        logger.info(f"Multi-modal search for: {source_product.get('name')}")
        logger.info(f"Weights - Text: {text_weight:.2f}, Image: {image_weight:.2f}")

        # Determine retailer to exclude
        exclude_retailer = None
        if exclude_same_retailer:
            exclude_retailer = source_product.get("retailer")

        limit = limit or self.config.VECTOR_SEARCH_LIMIT
        min_similarity = min_similarity or self.config.VECTOR_SIMILARITY_THRESHOLD

        start_time = time.time()

        try:
            # Use pgvector's native RPC function for multi-modal similarity
            rpc_params = {
                "text_embedding": text_embedding,
                "image_embedding": image_embedding,
                "text_weight": text_weight,
                "image_weight": image_weight,
                "match_threshold": min_similarity,
                "match_count": limit,
                "excluded_retailer": exclude_retailer
            }

            logger.debug(f"Calling match_products_multimodal RPC with threshold={min_similarity}, limit={limit}")
            response = self.db_client.client.rpc("match_products_multimodal", rpc_params).execute()

            results = response.data if response.data else []

            # Fetch full product details to maintain backward compatibility
            if results:
                product_keys = [r["product_key"] for r in results]
                score_map = {
                    r["product_key"]: {
                        "text_similarity": r.get("text_similarity", 0.0),
                        "image_similarity": r.get("image_similarity", 0.0),
                        "combined_score": r.get("combined_score", 0.0)
                    } for r in results
                }

                # Fetch full product details in a single query
                full_products_response = self.db_client.client.table("products")\
                    .select("*")\
                    .in_("product_key", product_keys)\
                    .execute()

                # Enrich results with full product data and preserve scores
                product_map = {p["product_key"]: p for p in full_products_response.data}
                enriched_results = []
                for product_key in product_keys:  # Preserve order from RPC
                    if product_key in product_map:
                        product = product_map[product_key]
                        scores = score_map[product_key]
                        product["text_similarity"] = scores["text_similarity"]
                        product["image_similarity"] = scores["image_similarity"]
                        product["multimodal_score"] = scores["combined_score"]
                        product["similarity"] = scores["combined_score"]  # For consistency
                        enriched_results.append(product)

                results = enriched_results

            query_time = time.time() - start_time
            logger.info(f"Found {len(results)} similar products using multi-modal search in {query_time:.3f}s using pgvector")
            return results

        except Exception as e:
            logger.error(f"Multi-modal search via RPC failed: {e}")
            logger.warning(f"Attempting fallback to Python-based similarity calculation")

            # Fallback to old Python-based calculation
            try:
                return self._fallback_multimodal_similarity_search(
                    text_embedding=text_embedding,
                    image_embedding=image_embedding,
                    text_weight=text_weight,
                    image_weight=image_weight,
                    limit=limit,
                    min_similarity=min_similarity,
                    exclude_retailer=exclude_retailer
                )
            except Exception as fallback_error:
                logger.error(f"Fallback multi-modal search also failed: {fallback_error}")
                return []

    def _fallback_multimodal_similarity_search(
        self,
        text_embedding: List[float],
        image_embedding: Optional[List[float]],
        text_weight: float,
        image_weight: float,
        limit: int,
        min_similarity: float,
        exclude_retailer: Optional[str]
    ) -> List[Dict[str, Any]]:
        """
        Fallback method for multi-modal similarity search using Python calculation.

        DEPRECATED: This method is inefficient for large datasets.
        Only used as a fallback when pgvector RPC fails.
        """
        logger.warning("Using deprecated Python-based multi-modal similarity search.")

        query = self.db_client.client.table("products").select("*")

        if exclude_retailer:
            query = query.neq("retailer", exclude_retailer)

        # Filter to products with both embeddings
        query = query.not_.is_("combined_embedding", "null")
        if not self.config.MULTIMODAL_FALLBACK_TO_TEXT:
            query = query.not_.is_("image_embedding", "null")

        response = query.execute()
        products = response.data

        # Calculate multi-modal similarities
        results = []
        for product in products:
            text_emb = product.get("combined_embedding")
            image_emb = product.get("image_embedding")

            if not text_emb:
                continue

            # Convert text embedding from string to list if needed
            text_emb = self._ensure_float_list(text_emb)
            if text_emb is None:
                continue

            # Convert image embedding if present
            if image_emb:
                image_emb = self._ensure_float_list(image_emb)
                if image_emb is None:
                    image_emb = None

            # Calculate text similarity
            text_sim = self._calculate_cosine_similarity(text_embedding, text_emb)

            # Calculate image similarity if available
            image_sim = 0.0
            if image_emb and image_embedding:
                image_sim = self._calculate_cosine_similarity(image_embedding, image_emb)
            else:
                # If image not available, use text similarity only
                image_sim = text_sim

            # Calculate combined score
            combined_score = (text_sim * text_weight) + (image_sim * image_weight)

            if combined_score >= min_similarity:
                product["text_similarity"] = text_sim
                product["image_similarity"] = image_sim
                product["multimodal_score"] = combined_score
                product["similarity"] = combined_score  # For consistency
                results.append(product)

        # Sort and limit
        results.sort(key=lambda x: x["multimodal_score"], reverse=True)
        return results[:limit]

    def batch_find_similar(
        self,
        product_keys: List[str],
        limit_per_product: int = 10,
        min_similarity: float = None
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Find similar products for multiple source products.

        Args:
            product_keys: List of product keys
            limit_per_product: Max results per source product
            min_similarity: Minimum similarity threshold

        Returns:
            Dictionary mapping product_key to list of similar products
        """
        results = {}

        for product_key in product_keys:
            logger.info(f"Processing: {product_key}")
            similar = self.find_similar_by_product_key(
                product_key=product_key,
                limit=limit_per_product,
                min_similarity=min_similarity
            )
            results[product_key] = similar

        return results


def main():
    """Main search function for CLI usage."""
    parser = argparse.ArgumentParser(description="Vector similarity search for products")
    parser.add_argument(
        "--query",
        type=str,
        help="Text query to search for"
    )
    parser.add_argument(
        "--product-key",
        type=str,
        help="Find products similar to this product"
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=10,
        help="Maximum number of results (default: 10)"
    )
    parser.add_argument(
        "--min-similarity",
        type=float,
        help=f"Minimum similarity threshold (default: {DatabaseConfig.VECTOR_SIMILARITY_THRESHOLD})"
    )
    parser.add_argument(
        "--category",
        type=str,
        help="Filter by category"
    )
    parser.add_argument(
        "--brand",
        type=str,
        help="Filter by brand"
    )
    parser.add_argument(
        "--image-url",
        type=str,
        help="Image URL to search for similar products"
    )
    parser.add_argument(
        "--multimodal",
        action="store_true",
        help="Enable multi-modal search (text + image embeddings)"
    )
    parser.add_argument(
        "--text-weight",
        type=float,
        help=f"Text embedding weight for multi-modal search (default: {DatabaseConfig.MULTIMODAL_TEXT_WEIGHT})"
    )
    parser.add_argument(
        "--image-weight",
        type=float,
        help=f"Image embedding weight for multi-modal search (default: {DatabaseConfig.MULTIMODAL_IMAGE_WEIGHT})"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Validation: Ensure at least one search input is provided
    if not args.query and not args.product_key and not args.image_url:
        parser.error("Either --query, --product-key, or --image-url is required")

    # Validation: Mutually exclusive search modes
    if args.multimodal and args.image_url:
        parser.error("--multimodal and --image-url cannot be used together (mutually exclusive modes)")

    # Validation: Multi-modal requires product-key
    if args.multimodal and not args.product_key:
        parser.error("--multimodal requires --product-key (cannot use with --query)")

    if args.multimodal and args.query:
        parser.error("--multimodal cannot be used with --query (use --product-key instead)")

    # Validation: Image-url cannot be used with query or product-key
    if args.image_url and args.query:
        parser.error("--image-url cannot be used with --query")

    if args.image_url and args.product_key:
        parser.error("--image-url cannot be used with --product-key")

    # Validation: Weight parameters only valid with --multimodal
    if args.text_weight is not None and not args.multimodal:
        parser.error("--text-weight requires --multimodal flag")

    if args.image_weight is not None and not args.multimodal:
        parser.error("--image-weight requires --multimodal flag")

    # Validation: Weight ranges (0.0-1.0)
    if args.text_weight is not None and (args.text_weight < 0.0 or args.text_weight > 1.0):
        parser.error("--text-weight must be between 0.0 and 1.0")

    if args.image_weight is not None and (args.image_weight < 0.0 or args.image_weight > 1.0):
        parser.error("--image-weight must be between 0.0 and 1.0")

    # Validation: Check if image embeddings are enabled when needed
    if (args.image_url or args.multimodal) and not DatabaseConfig.ENABLE_IMAGE_EMBEDDINGS:
        parser.error("Image-based search is disabled. Set DatabaseConfig.ENABLE_IMAGE_EMBEDDINGS = True to enable.")

    # Initialize search
    search = VectorSearch()

    # Build filters
    filters = {}
    if args.category:
        filters["category"] = args.category
    if args.brand:
        filters["brand"] = args.brand

    # Execute search
    search_mode = None
    if args.image_url:
        # Image-based search mode
        search_mode = "image"
        results = search.find_similar_by_image(
            image_url=args.image_url,
            limit=args.limit,
            min_similarity=args.min_similarity
        )
    elif args.multimodal:
        # Multi-modal search mode (text + image embeddings)
        search_mode = "multimodal"
        results = search.find_similar_multimodal(
            product_key=args.product_key,
            limit=args.limit,
            min_similarity=args.min_similarity,
            text_weight=args.text_weight,
            image_weight=args.image_weight
        )
    elif args.query:
        # Text-based search mode
        search_mode = "text"
        results = search.find_similar_by_text(
            query_text=args.query,
            limit=args.limit,
            min_similarity=args.min_similarity,
            filters=filters if filters else None
        )
    else:
        # Product key-based search mode
        search_mode = "product"
        results = search.find_similar_by_product_key(
            product_key=args.product_key,
            limit=args.limit,
            min_similarity=args.min_similarity
        )

    # Display results
    if not results:
        print("No results found")
        return 0

    # Display search mode header
    mode_labels = {
        "text": "Text Search",
        "product": "Product Similarity Search",
        "image": "Image-based Search",
        "multimodal": "Multi-modal Search (Text + Image)"
    }
    print(f"\n=== {mode_labels.get(search_mode, 'Search')} - Found {len(results)} similar products ===\n")

    for i, product in enumerate(results, 1):
        print(f"{i}. {product.get('name')}")
        print(f"   Retailer: {product.get('retailer')}")
        print(f"   Brand: {product.get('brand', 'N/A')}")
        print(f"   Category: {product.get('category', 'N/A')}")

        # Display appropriate similarity scores based on search mode
        if search_mode == "multimodal" and "multimodal_score" in product:
            print(f"   Multi-modal Score: {product.get('multimodal_score', 0):.3f}")
            if "text_similarity" in product:
                print(f"   ├─ Text Similarity: {product.get('text_similarity', 0):.3f}")
            if "image_similarity" in product:
                print(f"   └─ Image Similarity: {product.get('image_similarity', 0):.3f}")
        elif search_mode == "image" and "image_similarity" in product:
            print(f"   Image Similarity: {product.get('image_similarity', 0):.3f}")
        else:
            print(f"   Similarity: {product.get('similarity', 0):.3f}")

        print(f"   Price: {product.get('current_price', 'N/A')}")
        print(f"   Product Key: {product.get('product_key')}")
        print()

    return 0


if __name__ == "__main__":
    sys.exit(main())
