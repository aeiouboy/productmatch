"""
Embedding Cache System for Phase 2 Image Matching

This module provides persistent caching of CLIP image embeddings to avoid
recomputing embeddings for the same images across multiple matching runs.
"""

import os
import hashlib
import pickle
import numpy as np
from typing import Optional, Dict, List
from pathlib import Path
import time
import logging


class EmbeddingCache:
    """
    Persistent cache for image embeddings with TTL support.

    The cache stores embeddings as pickle files with MD5-hashed filenames.
    Each cache entry includes the embedding, timestamp, and source URL.
    """

    def __init__(self, cache_dir: str = 'apps/.cache/image_embeddings', ttl: int = 2592000):
        """
        Initialize embedding cache.

        Args:
            cache_dir (str): Directory to store cached embeddings
            ttl (int): Time-to-live in seconds (default: 30 days)
        """
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.ttl = ttl
        self.stats = {'hits': 0, 'misses': 0, 'saves': 0}

    def _get_cache_key(self, image_url: str) -> str:
        """
        Generate MD5 hash cache key from image URL.

        Args:
            image_url (str): Source image URL

        Returns:
            str: MD5 hash of the URL
        """
        return hashlib.md5(image_url.encode('utf-8')).hexdigest()

    def _get_cache_path(self, cache_key: str) -> Path:
        """
        Get file path for cached embedding.

        Args:
            cache_key (str): MD5 hash key

        Returns:
            Path: Full path to cache file
        """
        return self.cache_dir / f"{cache_key}.pkl"

    def save_embedding(self, image_url: str, embedding: np.ndarray) -> bool:
        """
        Save embedding to cache.

        Args:
            image_url (str): Source image URL
            embedding (np.ndarray): CLIP embedding vector

        Returns:
            bool: True if saved successfully, False otherwise
        """
        try:
            cache_key = self._get_cache_key(image_url)
            cache_path = self._get_cache_path(cache_key)

            cache_data = {
                'embedding': embedding,
                'timestamp': time.time(),
                'url': image_url
            }

            with open(cache_path, 'wb') as f:
                pickle.dump(cache_data, f)

            self.stats['saves'] += 1
            logging.debug(f"Cached embedding for {image_url[:50]}...")
            return True

        except Exception as e:
            logging.error(f"Failed to save embedding: {e}")
            return False

    def load_embedding(self, image_url: str) -> Optional[np.ndarray]:
        """
        Load embedding from cache if exists and not expired.

        Args:
            image_url (str): Source image URL

        Returns:
            np.ndarray or None: Cached embedding or None if not found/expired
        """
        try:
            cache_key = self._get_cache_key(image_url)
            cache_path = self._get_cache_path(cache_key)

            if not cache_path.exists():
                self.stats['misses'] += 1
                return None

            with open(cache_path, 'rb') as f:
                cache_data = pickle.load(f)

            # Check if expired
            age = time.time() - cache_data['timestamp']
            if age > self.ttl:
                logging.debug(f"Cache expired for {image_url[:50]}... (age: {age/86400:.1f} days)")
                cache_path.unlink()  # Delete expired cache
                self.stats['misses'] += 1
                return None

            self.stats['hits'] += 1
            logging.debug(f"Cache hit for {image_url[:50]}...")
            return cache_data['embedding']

        except Exception as e:
            logging.error(f"Failed to load embedding: {e}")
            self.stats['misses'] += 1
            return None

    def batch_load(self, urls: List[str]) -> Dict[str, np.ndarray]:
        """
        Load multiple embeddings from cache.

        Args:
            urls (List[str]): List of image URLs

        Returns:
            dict: Dictionary mapping URLs to embeddings (only cached ones)
        """
        results = {}
        for url in urls:
            embedding = self.load_embedding(url)
            if embedding is not None:
                results[url] = embedding
        return results

    def invalidate(self, image_url: str) -> bool:
        """
        Remove embedding from cache.

        Args:
            image_url (str): Image URL to invalidate

        Returns:
            bool: True if removed, False if not found
        """
        try:
            cache_key = self._get_cache_key(image_url)
            cache_path = self._get_cache_path(cache_key)

            if cache_path.exists():
                cache_path.unlink()
                logging.info(f"Invalidated cache for {image_url[:50]}...")
                return True

            return False

        except Exception as e:
            logging.error(f"Failed to invalidate cache: {e}")
            return False

    def get_cache_stats(self) -> dict:
        """
        Get cache performance statistics.

        Returns:
            dict: Statistics including hits, misses, hit rate, size, etc.
        """
        total_requests = self.stats['hits'] + self.stats['misses']
        hit_rate = (self.stats['hits'] / total_requests * 100) if total_requests > 0 else 0

        # Count cache files and total size
        cache_files = list(self.cache_dir.glob('*.pkl'))
        total_size = sum(f.stat().st_size for f in cache_files) if cache_files else 0

        return {
            'hits': self.stats['hits'],
            'misses': self.stats['misses'],
            'saves': self.stats['saves'],
            'hit_rate_percent': round(hit_rate, 2),
            'total_cached': len(cache_files),
            'cache_size_mb': round(total_size / (1024 * 1024), 2),
            'cache_dir': str(self.cache_dir)
        }

    def clear_cache(self) -> int:
        """
        Clear all cached embeddings.

        Returns:
            int: Number of files deleted
        """
        count = 0
        for cache_file in self.cache_dir.glob('*.pkl'):
            cache_file.unlink()
            count += 1

        logging.info(f"Cleared {count} cached embeddings")
        return count

    def get_cache_size(self) -> int:
        """
        Get total cache size in bytes.

        Returns:
            int: Total size of all cache files in bytes
        """
        cache_files = list(self.cache_dir.glob('*.pkl'))
        return sum(f.stat().st_size for f in cache_files) if cache_files else 0


if __name__ == '__main__':
    # Test the cache
    logging.basicConfig(level=logging.INFO)

    print("=== Embedding Cache Test ===")

    # Create cache
    cache = EmbeddingCache(cache_dir='apps/.cache/test_embeddings', ttl=60)

    # Test save/load
    test_url = 'https://example.com/test_image.jpg'
    test_embedding = np.random.rand(512)  # 512-dim CLIP embedding

    print(f"\n1. Saving embedding...")
    success = cache.save_embedding(test_url, test_embedding)
    print(f"   Save successful: {success}")

    print(f"\n2. Loading embedding...")
    loaded = cache.load_embedding(test_url)
    print(f"   Load successful: {loaded is not None}")
    print(f"   Embeddings match: {np.array_equal(test_embedding, loaded)}")

    print(f"\n3. Cache miss test...")
    missing = cache.load_embedding('https://example.com/missing.jpg')
    print(f"   Missing returns None: {missing is None}")

    print(f"\n4. Batch load test...")
    urls = [test_url, 'https://example.com/missing.jpg']
    batch = cache.batch_load(urls)
    print(f"   Batch loaded: {len(batch)} out of {len(urls)}")

    print(f"\n5. Cache stats...")
    stats = cache.get_cache_stats()
    for key, value in stats.items():
        print(f"   {key}: {value}")

    print(f"\n6. Invalidate test...")
    invalidated = cache.invalidate(test_url)
    print(f"   Invalidated: {invalidated}")
    reloaded = cache.load_embedding(test_url)
    print(f"   After invalidation (should be None): {reloaded}")

    print(f"\n7. Clear cache...")
    cleared = cache.clear_cache()
    print(f"   Files cleared: {cleared}")

    print("\n✓ Embedding cache working correctly")
