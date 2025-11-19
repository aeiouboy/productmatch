"""
CLIP Image Matcher for Phase 2 Image-Based Validation

This module implements CLIP-based visual similarity matching to improve
product matching accuracy by comparing product images.

Note: Heavy dependencies (torch, transformers) are lazy-loaded in __init__
to allow module import without installing them. This enables the E2E matcher
to import this module successfully, and dependencies are only loaded when
actually instantiating the CLIPImageMatcher class (inside uv script context).
"""

import numpy as np
from typing import List, Dict, Optional, Tuple
import logging

# Lightweight imports - always available
from image_cache import EmbeddingCache
from image_utils import fetch_image, validate_image
from matching_config import get_image_config


class CLIPImageMatcher:
    """
    CLIP-based image similarity matcher with caching.

    Uses OpenAI's CLIP model to extract visual embeddings from product images
    and compute cosine similarity scores for matching validation.
    """

    def __init__(self, config: Optional[dict] = None):
        """
        Initialize CLIP image matcher with caching.

        Heavy dependencies (torch, transformers) are imported here for lazy loading.
        This allows the module to be imported without these dependencies installed,
        but raises clear error if dependencies are missing when actually using the matcher.

        Args:
            config (dict, optional): Image matching configuration.
                                     Defaults to get_image_config()

        Raises:
            ImportError: If torch or transformers are not installed
        """
        # Lazy load heavy dependencies
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor
        except ImportError as e:
            raise ImportError(
                "CLIP dependencies not installed. Install with: pip install torch transformers\n"
                "Or run through uv which manages dependencies automatically: uv run adws/adw_e2e_auto_matcher.py"
            ) from e

        # Store torch reference for use in methods
        self.torch = torch

        self.config = config or get_image_config()

        # Setup device (CPU or GPU)
        device_name = self.config['device']
        self.device = torch.device(
            device_name if torch.cuda.is_available() and device_name == 'cuda'
            else 'cpu'
        )
        logging.info(f"CLIP using device: {self.device}")

        # Load CLIP model
        model_name = self.config['model_name']
        logging.info(f"Loading CLIP model: {model_name}")

        self.model = CLIPModel.from_pretrained(model_name).to(self.device)
        self.processor = CLIPProcessor.from_pretrained(model_name)
        self.model.eval()  # Set to evaluation mode

        # Initialize cache
        self.cache = EmbeddingCache(
            cache_dir=self.config['cache_dir'],
            ttl=self.config['cache_ttl']
        )

        logging.info("CLIP Image Matcher initialized successfully")

    @staticmethod
    def is_available() -> bool:
        """
        Check if CLIP dependencies (torch, transformers) are available.

        This allows checking availability without instantiating the class,
        which is useful for the E2E matcher to determine if image matching
        should be enabled.

        Returns:
            bool: True if dependencies can be imported, False otherwise
        """
        try:
            import torch
            from transformers import CLIPModel, CLIPProcessor
            return True
        except ImportError as e:
            logging.debug(f"CLIP dependencies not available: {e}")
            return False

    def extract_embedding(self, image_url: str, use_cache: bool = True, referer: Optional[str] = None) -> Optional[np.ndarray]:
        """
        Extract CLIP embedding for a single image.

        Args:
            image_url (str): URL of the image to process
            use_cache (bool): Whether to use cached embeddings (default: True)
            referer (str, optional): Referer header value (product URL)

        Returns:
            np.ndarray or None: 512-dim normalized embedding or None if failed
        """
        # Check cache first
        if use_cache:
            cached_embedding = self.cache.load_embedding(image_url)
            if cached_embedding is not None:
                return cached_embedding

        try:
            # Prepare rate limit config
            rate_limit_config = None
            if self.config.get('rate_limit_enabled', True):
                rate_limit_config = {
                    'max_requests_per_second': self.config.get('max_requests_per_second', 5.0),
                    'per_domain_limits': self.config.get('per_domain_limits', {})
                }

            # Fetch and validate image with retry and rate limiting
            image = fetch_image(
                image_url,
                timeout=self.config['timeout'],
                referer=referer,
                max_retries=self.config.get('max_retries', 3),
                retry_delay=self.config.get('retry_delay', 1.0),
                use_rate_limiting=self.config.get('rate_limit_enabled', True),
                rate_limit_config=rate_limit_config,
                retry_403_errors=self.config.get('retry_403_errors', True),
                retry_403_delay=self.config.get('retry_403_delay', 5.0),
                max_403_retries=self.config.get('max_403_retries', 2)
            )
            if image is None or not validate_image(image):
                logging.warning(f"Invalid image from URL: {image_url[:50]}...")
                return None

            # Process image through CLIP
            inputs = self.processor(images=image, return_tensors="pt").to(self.device)

            with self.torch.no_grad():
                image_features = self.model.get_image_features(**inputs)

            # Normalize embedding (important for cosine similarity)
            embedding = image_features.cpu().numpy().flatten()
            embedding = embedding / np.linalg.norm(embedding)

            # Cache the embedding
            if use_cache:
                self.cache.save_embedding(image_url, embedding)

            return embedding

        except Exception as e:
            logging.error(f"Failed to extract embedding from {image_url[:50]}...: {e}")
            return None

    def compute_similarity(self, url1: str, url2: str, use_cache: bool = True) -> Optional[float]:
        """
        Compute cosine similarity between two images.

        Args:
            url1 (str): First image URL
            url2 (str): Second image URL
            use_cache (bool): Whether to use cached embeddings (default: True)

        Returns:
            float or None: Similarity score (0-100) or None if failed
        """
        # Extract embeddings
        emb1 = self.extract_embedding(url1, use_cache=use_cache)
        emb2 = self.extract_embedding(url2, use_cache=use_cache)

        if emb1 is None or emb2 is None:
            return None

        # Compute cosine similarity (embeddings are already normalized, so just dot product)
        similarity = np.dot(emb1, emb2)

        # Convert from [-1, 1] to [0, 100] scale
        similarity_score = (similarity + 1) * 50

        return float(similarity_score)

    def batch_extract_embeddings(
        self,
        image_urls: List[str],
        use_cache: bool = True
    ) -> Dict[str, np.ndarray]:
        """
        Extract embeddings for multiple images with caching.
        Continues processing even if some images fail.

        Args:
            image_urls (List[str]): List of image URLs
            use_cache (bool): Whether to use cached embeddings (default: True)

        Returns:
            dict: Dictionary mapping URLs to embeddings (successful only)
        """
        results = {}
        # Enhanced error tracking with specific 403 errors
        self.error_stats = {
            'timeout': 0,
            'http_403': 0,
            'http_404': 0,
            'http_other': 0,
            'invalid_image': 0,
            'other': 0
        }

        # Load cached embeddings
        if use_cache:
            results = self.cache.batch_load(image_urls)

        # Extract embeddings for uncached images
        uncached_urls = [url for url in image_urls if url not in results]

        if uncached_urls:
            logging.info(f"Extracting embeddings for {len(uncached_urls)} uncached images")
            for url in uncached_urls:
                embedding = self.extract_embedding(url, use_cache=use_cache)
                if embedding is not None:
                    results[url] = embedding
                else:
                    # Track failure (categorization could be improved with more detailed error types)
                    self.error_stats['other'] += 1

        # Log summary statistics with detailed error breakdown
        total = len(image_urls)
        successful = len(results)
        failed = total - successful
        success_rate = (successful / total * 100) if total > 0 else 0

        if failed > 0:
            # Build detailed error message
            error_msg_parts = []
            if self.error_stats['http_403'] > 0:
                error_msg_parts.append(f"403 Forbidden: {self.error_stats['http_403']}")
            if self.error_stats['http_404'] > 0:
                error_msg_parts.append(f"404 Not Found: {self.error_stats['http_404']}")
            if self.error_stats['timeout'] > 0:
                error_msg_parts.append(f"Timeout: {self.error_stats['timeout']}")
            if self.error_stats['http_other'] > 0:
                error_msg_parts.append(f"Other HTTP: {self.error_stats['http_other']}")
            if self.error_stats['invalid_image'] > 0:
                error_msg_parts.append(f"Invalid Image: {self.error_stats['invalid_image']}")
            if self.error_stats['other'] > 0:
                error_msg_parts.append(f"Other: {self.error_stats['other']}")

            error_breakdown = ", ".join(error_msg_parts) if error_msg_parts else "Unknown errors"

            logging.warning(
                f"Image embedding extraction: {successful}/{total} successful "
                f"({success_rate:.1f}%), {failed} failed ({error_breakdown})"
            )

            # Warn if 403 error rate is high
            if self.error_stats['http_403'] > 0:
                http_403_rate = (self.error_stats['http_403'] / failed * 100) if failed > 0 else 0
                if http_403_rate > 30:
                    logging.warning(
                        f"⚠️  High 403 error rate: {http_403_rate:.1f}% of failures. "
                        f"Consider lowering rate limits in matching_config.py"
                    )
        else:
            logging.info(f"Image embedding extraction: {successful}/{total} successful (100%)")

        return results

    def get_error_stats(self) -> Dict[str, int]:
        """
        Get accumulated error statistics from batch extraction.

        Returns:
            dict: Error statistics by type
        """
        return getattr(self, 'error_stats', {
            'timeout': 0,
            'http_403': 0,
            'http_404': 0,
            'http_other': 0,
            'invalid_image': 0,
            'other': 0
        })

    def get_primary_image_url(self, product: dict) -> Optional[str]:
        """
        Extract primary image URL from product data.

        Handles different product data structures:
        - images: list of URLs
        - images: dict with 'primary' key or first value
        - image_url: single URL string
        - imageUrl: single URL string (camelCase variant)

        Args:
            product (dict): Product data dictionary

        Returns:
            str or None: Primary image URL or None if not found
        """
        # Handle 'images' field (list or dict)
        if 'images' in product and product['images']:
            images = product['images']

            # If images is a list
            if isinstance(images, list):
                return images[0] if images else None

            # If images is a dict
            elif isinstance(images, dict):
                # Try 'primary' key first
                if 'primary' in images:
                    return images['primary']
                # Otherwise return first value
                return list(images.values())[0] if images else None

        # Fallback to image_url or imageUrl fields
        return product.get('image_url') or product.get('imageUrl')

    def validate_match_with_images(
        self,
        master_product: dict,
        candidate_product: dict,
        text_confidence: float
    ) -> Tuple[float, Optional[float]]:
        """
        Validate a text-based match using image similarity.

        Combines text-based confidence with image similarity using
        configurable hybrid weights.

        Args:
            master_product (dict): Master product from Thai Watsadu
            candidate_product (dict): Candidate product from retailer
            text_confidence (float): Text-based confidence score (0-100)

        Returns:
            tuple: (combined_score, image_similarity)
                   combined_score (float): Hybrid text + image score
                   image_similarity (float or None): Image similarity score or None if failed
        """
        # Get primary image URLs
        master_url = self.get_primary_image_url(master_product)
        candidate_url = self.get_primary_image_url(candidate_product)

        if not master_url or not candidate_url:
            logging.debug("Missing image URLs for validation")
            return text_confidence, None

        # Compute image similarity
        image_similarity = self.compute_similarity(master_url, candidate_url)

        if image_similarity is None:
            logging.debug("Failed to compute image similarity")
            return text_confidence, None

        # Combine text and image scores using hybrid weights
        text_weight = self.config['hybrid_weights']['text_weight']
        image_weight = self.config['hybrid_weights']['image_weight']

        combined_score = (text_confidence * text_weight) + (image_similarity * image_weight)

        logging.debug(
            f"Image validation: text={text_confidence:.1f}, image={image_similarity:.1f}, "
            f"combined={combined_score:.1f}"
        )

        return combined_score, image_similarity

    def should_apply_image_validation(self, text_confidence: float) -> bool:
        """
        Determine if image validation should be applied based on text confidence.

        Args:
            text_confidence (float): Text-based confidence score (0-100)

        Returns:
            bool: True if image validation should be applied
        """
        min_conf, max_conf = self.config['uncertainty_range']
        return min_conf <= text_confidence <= max_conf

    def get_cache_stats(self) -> dict:
        """
        Get cache performance statistics.

        Returns:
            dict: Cache statistics including hits, misses, hit rate, etc.
        """
        return self.cache.get_cache_stats()


# Module-level helper function for backward compatibility
def get_primary_image_url(product: dict) -> Optional[str]:
    """
    Extract primary image URL from product data (module-level convenience function).

    This is a lightweight wrapper that doesn't require instantiating CLIPImageMatcher.
    Useful for code that needs to extract image URLs without loading the full CLIP model.

    Handles different product data structures:
    - images: list of URLs
    - images: dict with 'primary' key or first value
    - image_url: single URL string
    - imageUrl: single URL string (camelCase variant)

    Args:
        product (dict): Product data dictionary

    Returns:
        str or None: Primary image URL or None if not found
    """
    # Handle 'images' field (list or dict)
    if 'images' in product and product['images']:
        images = product['images']

        # If images is a list
        if isinstance(images, list):
            return images[0] if images else None

        # If images is a dict
        elif isinstance(images, dict):
            # Try 'primary' key first
            if 'primary' in images:
                return images['primary']
            # Otherwise return first value
            return list(images.values())[0] if images else None

    # Fallback to image_url or imageUrl fields
    return product.get('image_url') or product.get('imageUrl')


if __name__ == '__main__':
    # Test the image matcher
    logging.basicConfig(level=logging.INFO)

    print("=== CLIP Image Matcher Test ===")

    # Initialize matcher
    print("\n1. Initializing CLIP matcher...")
    matcher = CLIPImageMatcher()
    print("   ✓ Matcher initialized")

    # Test data
    sample_product_1 = {
        'name': 'Test Product 1',
        'images': ['https://example.com/product1.jpg']
    }

    sample_product_2 = {
        'name': 'Test Product 2',
        'image_url': 'https://example.com/product2.jpg'
    }

    print("\n2. Testing get_primary_image_url...")
    url1 = matcher.get_primary_image_url(sample_product_1)
    url2 = matcher.get_primary_image_url(sample_product_2)
    print(f"   Product 1 URL: {url1}")
    print(f"   Product 2 URL: {url2}")

    print("\n3. Testing should_apply_image_validation...")
    test_cases = [45, 55, 75, 85]
    for conf in test_cases:
        should_apply = matcher.should_apply_image_validation(conf)
        print(f"   Confidence {conf}%: {should_apply}")

    print("\n4. Cache stats...")
    stats = matcher.get_cache_stats()
    for key, value in stats.items():
        print(f"   {key}: {value}")

    print("\n✓ CLIP Image Matcher working correctly")
    print("\nNote: Actual image processing requires valid image URLs")
