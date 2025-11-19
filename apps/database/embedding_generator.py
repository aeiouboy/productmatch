"""
Embedding Generator Module
Generates vector embeddings for product data using sentence-transformers.
Supports Thai language with multilingual models.
"""

import logging
import hashlib
import numpy as np
import os
import sys
from typing import List, Dict, Any, Optional
from sentence_transformers import SentenceTransformer
from .database_config import DatabaseConfig

# Add parent directory to path to import image_matcher
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from image_matcher import CLIPImageMatcher

# Set up logging
logging.basicConfig(
    level=getattr(logging, DatabaseConfig.LOG_LEVEL),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class EmbeddingGenerator:
    """
    Generate vector embeddings for product text using multilingual models.
    Supports caching to avoid regenerating embeddings.
    """

    def __init__(
        self,
        model_name: Optional[str] = None,
        device: Optional[str] = None,
        enable_cache: bool = True,
        enable_image_embeddings: bool = None
    ):
        """
        Initialize embedding generator.

        Args:
            model_name: Name of sentence-transformers model
            device: Device for inference ('cpu', 'cuda', 'mps')
            enable_cache: Enable embedding caching
            enable_image_embeddings: Enable CLIP image embeddings (default from config)
        """
        self.model_name = model_name or DatabaseConfig.EMBEDDING_MODEL_NAME
        self.device = device or DatabaseConfig.EMBEDDING_DEVICE
        self.enable_cache = enable_cache and DatabaseConfig.ENABLE_EMBEDDING_CACHE
        self.cache_dir = DatabaseConfig.EMBEDDING_CACHE_DIR
        self.enable_image_embeddings = (
            enable_image_embeddings if enable_image_embeddings is not None
            else DatabaseConfig.ENABLE_IMAGE_EMBEDDINGS
        )

        # Create cache directory if caching is enabled
        if self.enable_cache:
            os.makedirs(self.cache_dir, exist_ok=True)

        # Load text embedding model
        logger.info(f"Loading embedding model: {self.model_name}")
        logger.info(f"Using device: {self.device}")

        try:
            self.model = SentenceTransformer(self.model_name, device=self.device)
            self.embedding_dim = self.model.get_sentence_embedding_dimension()
            logger.info(f"Model loaded successfully. Embedding dimension: {self.embedding_dim}")

            # Verify dimension matches config
            if self.embedding_dim != DatabaseConfig.EMBEDDING_DIMENSION:
                logger.warning(
                    f"Model dimension ({self.embedding_dim}) differs from config "
                    f"({DatabaseConfig.EMBEDDING_DIMENSION})"
                )
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise

        # Initialize CLIP image matcher if enabled
        self.image_matcher = None
        if self.enable_image_embeddings:
            try:
                logger.info("Initializing CLIP image matcher for image embeddings...")
                self.image_matcher = CLIPImageMatcher()
                logger.info(f"✓ CLIP image matcher initialized successfully")
                logger.info(f"Image embedding mode: {DatabaseConfig.IMAGE_EMBEDDING_FALLBACK_MODE}")
            except Exception as e:
                logger.warning(f"Failed to initialize image matcher: {e}")
                logger.warning("Image embedding generation will be disabled")
                self.enable_image_embeddings = False
        else:
            logger.info("Image embeddings: DISABLED (set ENABLE_IMAGE_EMBEDDINGS=True to enable)")

    def _get_cache_key(self, text: str, prefix: str = "") -> str:
        """
        Generate cache key for text.

        Args:
            text: Text to generate key for
            prefix: Optional prefix for cache key

        Returns:
            Cache key (hash)
        """
        content = f"{prefix}:{text}:{self.model_name}"
        return hashlib.md5(content.encode('utf-8')).hexdigest()

    def _load_from_cache(self, cache_key: str) -> Optional[np.ndarray]:
        """
        Load embedding from cache.

        Args:
            cache_key: Cache key

        Returns:
            Cached embedding or None if not found
        """
        if not self.enable_cache:
            return None

        cache_path = os.path.join(self.cache_dir, f"{cache_key}.npy")

        if os.path.exists(cache_path):
            try:
                embedding = np.load(cache_path)
                logger.debug(f"Loaded embedding from cache: {cache_key}")
                return embedding
            except Exception as e:
                logger.warning(f"Failed to load cached embedding: {e}")
                return None

        return None

    def _save_to_cache(self, cache_key: str, embedding: np.ndarray) -> None:
        """
        Save embedding to cache.

        Args:
            cache_key: Cache key
            embedding: Embedding to cache
        """
        if not self.enable_cache:
            return

        cache_path = os.path.join(self.cache_dir, f"{cache_key}.npy")

        try:
            np.save(cache_path, embedding)
            logger.debug(f"Saved embedding to cache: {cache_key}")
        except Exception as e:
            logger.warning(f"Failed to save embedding to cache: {e}")

    def generate_embedding(self, text: str, cache_prefix: str = "") -> List[float]:
        """
        Generate embedding for text.

        Args:
            text: Text to embed
            cache_prefix: Optional cache key prefix

        Returns:
            Embedding as list of floats
        """
        if not text or not text.strip():
            logger.warning("Empty text provided for embedding")
            return [0.0] * self.embedding_dim

        # Clean text
        text = text.strip()

        # Check cache
        cache_key = self._get_cache_key(text, cache_prefix)
        cached = self._load_from_cache(cache_key)

        if cached is not None:
            return cached.tolist()

        # Generate embedding
        try:
            embedding = self.model.encode(
                text,
                convert_to_numpy=True,
                normalize_embeddings=True  # L2 normalization for cosine similarity
            )

            # Save to cache
            self._save_to_cache(cache_key, embedding)

            return embedding.tolist()

        except Exception as e:
            logger.error(f"Failed to generate embedding for text: {e}")
            return [0.0] * self.embedding_dim

    def generate_batch_embeddings(
        self,
        texts: List[str],
        batch_size: Optional[int] = None,
        show_progress: bool = True
    ) -> List[List[float]]:
        """
        Generate embeddings for multiple texts in batches.

        Args:
            texts: List of texts to embed
            batch_size: Batch size (default from config)
            show_progress: Show progress bar

        Returns:
            List of embeddings
        """
        if not texts:
            return []

        batch_size = batch_size or DatabaseConfig.EMBEDDING_BATCH_SIZE

        try:
            embeddings = self.model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=show_progress,
                convert_to_numpy=True,
                normalize_embeddings=True
            )

            return embeddings.tolist()

        except Exception as e:
            logger.error(f"Failed to generate batch embeddings: {e}")
            return [[0.0] * self.embedding_dim] * len(texts)

    def generate_name_embedding(self, product: Dict[str, Any]) -> List[float]:
        """
        Generate embedding for product name.

        Args:
            product: Product dictionary

        Returns:
            Name embedding
        """
        name = product.get("name", "")
        return self.generate_embedding(name, cache_prefix="name")

    def generate_description_embedding(self, product: Dict[str, Any]) -> List[float]:
        """
        Generate embedding for product description.

        Args:
            product: Product dictionary

        Returns:
            Description embedding
        """
        description = product.get("description", "")
        return self.generate_embedding(description, cache_prefix="description")

    def generate_combined_embedding(self, product: Dict[str, Any]) -> List[float]:
        """
        Generate embedding for combined product fields.
        Combines: name, brand, model, category

        Args:
            product: Product dictionary

        Returns:
            Combined embedding
        """
        # Build combined text with weighted importance
        parts = []

        # Name (most important)
        name = product.get("name", "").strip()
        if name:
            parts.append(name)

        # Brand and model
        brand = product.get("brand", "").strip()
        model = product.get("model", "").strip()
        if brand:
            parts.append(brand)
        if model:
            parts.append(model)

        # Category
        category = product.get("category", "").strip()
        if category:
            parts.append(category)

        # Combine with spaces
        combined_text = " ".join(parts)

        return self.generate_embedding(combined_text, cache_prefix="combined")

    def generate_image_embedding(self, product: Dict[str, Any]) -> Optional[List[float]]:
        """
        Generate CLIP embedding for product image.

        Args:
            product: Product dictionary

        Returns:
            Image embedding (512-dim) or None if no image/failed
        """
        if not self.enable_image_embeddings or self.image_matcher is None:
            return None

        try:
            # Extract primary image URL
            image_url = self.image_matcher.get_primary_image_url(product)

            if not image_url:
                logger.debug("No image URL found for product")
                return None

            # Generate CLIP embedding using image matcher (with caching)
            embedding = self.image_matcher.extract_embedding(image_url, use_cache=True)

            if embedding is None:
                logger.debug(f"Failed to extract image embedding for URL: {image_url[:50]}...")
                return None

            # Convert to list
            return embedding.tolist() if isinstance(embedding, np.ndarray) else embedding

        except Exception as e:
            logger.error(f"Failed to generate image embedding: {e}")
            return None

    def generate_batch_image_embeddings(
        self,
        products: List[Dict[str, Any]],
        show_progress: bool = True
    ) -> List[Optional[List[float]]]:
        """
        Generate image embeddings for multiple products efficiently.
        Respects IMAGE_EMBEDDING_FALLBACK_MODE configuration.

        Args:
            products: List of product dictionaries
            show_progress: Show progress information

        Returns:
            List of image embeddings (512-dim each, or None if failed/missing)
        """
        if not self.enable_image_embeddings or self.image_matcher is None:
            if show_progress:
                logger.info("Image embeddings: DISABLED")
            return [None] * len(products)

        if not products:
            return []

        fallback_mode = DatabaseConfig.IMAGE_EMBEDDING_FALLBACK_MODE

        try:
            # Extract all primary image URLs
            image_urls = []
            url_to_index = {}  # Map URL to product index

            for i, product in enumerate(products):
                image_url = self.image_matcher.get_primary_image_url(product)
                if image_url:
                    image_urls.append(image_url)
                    url_to_index[image_url] = i

            if not image_urls:
                logger.info("No images found in products")
                return [None] * len(products)

            if show_progress:
                logger.info(f"Generating image embeddings for {len(image_urls)}/{len(products)} products with images...")
                logger.info(f"Image embedding fallback mode: {fallback_mode}")

            # Handle cache_only mode - skip fetching new images
            if fallback_mode == "cache_only":
                logger.info("Image embedding mode: cache_only (skipping new fetches, using cached embeddings only)")
                # Load only cached embeddings, don't fetch new ones
                embeddings_dict = self.image_matcher.cache.batch_load(image_urls)
                cached_count = len(embeddings_dict)
                logger.info(f"Loaded {cached_count}/{len(image_urls)} cached image embeddings")
            else:
                # Batch extract embeddings (uses cache internally)
                # Continue processing even if some images fail (best_effort mode)
                embeddings_dict = self.image_matcher.batch_extract_embeddings(
                    image_urls,
                    use_cache=True
                )

            # Map embeddings back to product order
            results = [None] * len(products)
            for url, embedding in embeddings_dict.items():
                if url in url_to_index and embedding is not None:
                    idx = url_to_index[url]
                    results[idx] = embedding.tolist() if isinstance(embedding, np.ndarray) else embedding

            success_count = sum(1 for r in results if r is not None)
            failed_count = len(image_urls) - success_count

            if show_progress:
                logger.info(
                    f"Image embeddings: {success_count}/{len(image_urls)} successful "
                    f"({success_count * 100 / len(image_urls):.1f}%)"
                )
                if failed_count > 0:
                    logger.warning(f"  {failed_count} images failed to process (continuing with partial results)")

                # Log error statistics if available
                if fallback_mode != "cache_only":
                    error_stats = self.image_matcher.get_error_stats()
                    if error_stats.get('http_403', 0) > 0:
                        logger.warning(f"  403 Forbidden errors: {error_stats['http_403']}")
                        http_403_rate = (error_stats['http_403'] / failed_count * 100) if failed_count > 0 else 0
                        if http_403_rate > 30:
                            logger.warning(
                                f"  ⚠️  High 403 error rate ({http_403_rate:.1f}% of failures). "
                                f"Consider: (1) Lower rate limits in matching_config.py, or "
                                f"(2) Set IMAGE_EMBEDDING_FALLBACK_MODE='cache_only' in database_config.py"
                            )

            return results

        except Exception as e:
            logger.error(f"Failed to generate batch image embeddings: {e}")
            if fallback_mode == "skip":
                logger.warning("Fallback mode 'skip': Returning no image embeddings")
            return [None] * len(products)

    def generate_product_embeddings(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """
        Generate all embeddings for a product.

        Args:
            product: Product dictionary

        Returns:
            Dictionary with name_embedding, description_embedding, combined_embedding, image_embedding
        """
        embeddings = {
            "name_embedding": self.generate_name_embedding(product),
            "description_embedding": self.generate_description_embedding(product),
            "combined_embedding": self.generate_combined_embedding(product),
            "image_embedding": self.generate_image_embedding(product)
        }
        return embeddings

    def generate_batch_product_embeddings(
        self,
        products: List[Dict[str, Any]],
        show_progress: bool = True
    ) -> List[Dict[str, List[float]]]:
        """
        Generate embeddings for multiple products efficiently.

        Args:
            products: List of product dictionaries
            show_progress: Show progress bar

        Returns:
            List of embedding dictionaries
        """
        if not products:
            return []

        logger.info(f"Generating embeddings for {len(products)} products...")

        # Prepare texts for batch processing
        names = []
        descriptions = []
        combined_texts = []

        for product in products:
            # Name
            names.append(product.get("name", "").strip())

            # Description
            descriptions.append(product.get("description", "").strip())

            # Combined
            parts = []
            name = product.get("name", "").strip()
            brand = product.get("brand", "").strip()
            model = product.get("model", "").strip()
            category = product.get("category", "").strip()

            if name:
                parts.append(name)
            if brand:
                parts.append(brand)
            if model:
                parts.append(model)
            if category:
                parts.append(category)

            combined_texts.append(" ".join(parts))

        # Generate embeddings in batches
        logger.info("Generating name embeddings...")
        name_embeddings = self.generate_batch_embeddings(names, show_progress=show_progress)

        logger.info("Generating description embeddings...")
        description_embeddings = self.generate_batch_embeddings(descriptions, show_progress=show_progress)

        logger.info("Generating combined embeddings...")
        combined_embeddings = self.generate_batch_embeddings(combined_texts, show_progress=show_progress)

        # Generate image embeddings if enabled
        logger.info("Generating image embeddings...")
        image_embeddings = self.generate_batch_image_embeddings(products, show_progress=show_progress)

        # Combine results
        results = []
        for i in range(len(products)):
            results.append({
                "name_embedding": name_embeddings[i],
                "description_embedding": description_embeddings[i],
                "combined_embedding": combined_embeddings[i],
                "image_embedding": image_embeddings[i]
            })

        logger.info(f"Generated embeddings for {len(products)} products")
        return results


# Example usage and testing
if __name__ == "__main__":
    # Test embedding generation
    generator = EmbeddingGenerator()

    # Test single product
    test_product = {
        "name": "คีมล๊อคปากตรง SOLO 10 นิ้ว",
        "brand": "SOLO",
        "model": "LS-10",
        "category": "เครื่องมือช่าง",
        "description": "คีมล๊อคปากตรง สำหรับงานจับยึด ขนาด 10 นิ้ว"
    }

    print("Testing embedding generation...")
    print(f"Product: {test_product['name']}")

    embeddings = generator.generate_product_embeddings(test_product)

    print(f"\nName embedding dimension: {len(embeddings['name_embedding'])}")
    print(f"Description embedding dimension: {len(embeddings['description_embedding'])}")
    print(f"Combined embedding dimension: {len(embeddings['combined_embedding'])}")

    print(f"\nFirst 5 values of combined embedding:")
    print(embeddings['combined_embedding'][:5])

    print("\n✓ Embedding generation test successful")
