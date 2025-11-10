"""
Image Utility Functions for Phase 2 Image Matching

This module provides utilities for fetching, validating, and preprocessing images
for CLIP-based visual similarity matching.
"""

import requests
from PIL import Image
from io import BytesIO
from typing import Optional, Tuple, Dict
import logging
import time
import threading
from urllib.parse import urlparse


# Rate limiter for image fetching
class ImageFetchRateLimiter:
    """
    Thread-safe rate limiter using token bucket algorithm.
    Prevents anti-bot triggers by limiting requests per second.
    """

    def __init__(self, max_requests_per_second: float = 5.0, per_domain_limits: Optional[Dict[str, float]] = None):
        """
        Initialize rate limiter.

        Args:
            max_requests_per_second: Global rate limit (default: 5.0)
            per_domain_limits: Dict mapping domains to custom limits
        """
        self.global_limit = max_requests_per_second
        self.per_domain_limits = per_domain_limits or {}
        self.last_request_time = {}  # domain -> last request timestamp
        self.lock = threading.Lock()

    def wait_if_needed(self, url: str) -> None:
        """
        Wait if necessary to respect rate limits before making request.

        Args:
            url: URL being requested (used to determine domain)
        """
        domain = urlparse(url).netloc

        # Determine rate limit for this domain
        limit = self.per_domain_limits.get(domain, self.global_limit)
        is_custom_limit = domain in self.per_domain_limits

        if limit <= 0:
            return  # No rate limiting

        min_interval = 1.0 / limit  # Minimum time between requests

        with self.lock:
            now = time.time()
            last_time = self.last_request_time.get(domain, 0)
            time_since_last = now - last_time

            if time_since_last < min_interval:
                sleep_time = min_interval - time_since_last
                if is_custom_limit:
                    logging.debug(f"Rate limiting ({domain}): {limit} req/s (custom), sleeping {sleep_time:.2f}s")
                else:
                    logging.debug(f"Rate limiting ({domain}): {limit} req/s (global), sleeping {sleep_time:.2f}s")
                time.sleep(sleep_time)
                now = time.time()

            self.last_request_time[domain] = now


# Global rate limiter instance (initialized on first use)
_rate_limiter = None


def get_rate_limiter(config: Optional[Dict] = None) -> ImageFetchRateLimiter:
    """
    Get or create global rate limiter instance.

    Args:
        config: Optional configuration dict with 'max_requests_per_second' and 'per_domain_limits'

    Returns:
        ImageFetchRateLimiter instance
    """
    global _rate_limiter

    if _rate_limiter is None:
        max_rps = 2.0  # Default (reduced from 5.0 to reduce 403 errors)
        per_domain = {}

        if config:
            max_rps = config.get('max_requests_per_second', 2.0)
            per_domain = config.get('per_domain_limits', {})

        _rate_limiter = ImageFetchRateLimiter(max_rps, per_domain)

        # Log rate limiter initialization
        logging.info(f"Rate limiter initialized: global={max_rps} req/s, per_domain={len(per_domain)} custom limits")
        if per_domain:
            for domain, limit in sorted(per_domain.items()):
                logging.debug(f"  {domain}: {limit} req/s")

    return _rate_limiter


def get_default_headers(referer: Optional[str] = None) -> Dict[str, str]:
    """
    Get default HTTP headers for image fetching.
    Mimics a real browser to avoid anti-bot detection.

    Args:
        referer: Optional Referer header (product URL or retailer homepage)

    Returns:
        Dict of HTTP headers
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8',
        'Accept-Language': 'th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Sec-Fetch-Dest': 'image',
        'Sec-Fetch-Mode': 'no-cors',
        'Sec-Fetch-Site': 'same-origin',
    }

    if referer:
        headers['Referer'] = referer

    return headers


def fetch_image(
    url: str,
    timeout: int = 10,
    headers: Optional[Dict[str, str]] = None,
    referer: Optional[str] = None,
    max_retries: int = 3,
    retry_delay: float = 1.0,
    use_rate_limiting: bool = True,
    rate_limit_config: Optional[Dict] = None,
    retry_403_errors: bool = True,
    retry_403_delay: float = 5.0,
    max_403_retries: int = 2
) -> Optional[Image.Image]:
    """
    Fetch image from URL with timeout, retry logic, and anti-bot protection.

    Args:
        url (str): Image URL to fetch
        timeout (int): Timeout in seconds (default: 10)
        headers (dict, optional): Custom HTTP headers (merged with defaults)
        referer (str, optional): Referer header value (product URL)
        max_retries (int): Maximum retry attempts (default: 3)
        retry_delay (float): Initial delay between retries in seconds (default: 1.0)
        use_rate_limiting (bool): Enable rate limiting (default: True)
        rate_limit_config (dict, optional): Rate limiter configuration
        retry_403_errors (bool): Enable retrying 403 Forbidden errors (default: True)
        retry_403_delay (float): Initial delay for 403 retries in seconds (default: 5.0)
        max_403_retries (int): Maximum retry attempts for 403 errors (default: 2)

    Returns:
        PIL.Image.Image or None: Loaded image or None if failed

    Examples:
        >>> image = fetch_image('https://example.com/image.jpg')
        >>> if image:
        ...     print(f'Image size: {image.size}')

        >>> image = fetch_image('https://example.com/product.jpg', referer='https://example.com/product/123')
    """
    # Apply rate limiting if enabled
    if use_rate_limiting:
        rate_limiter = get_rate_limiter(rate_limit_config)
        rate_limiter.wait_if_needed(url)

    # Prepare headers
    default_headers = get_default_headers(referer)
    if headers:
        default_headers.update(headers)

    # Retry loop with exponential backoff
    for attempt in range(max_retries):
        try:
            response = requests.get(url, timeout=timeout, headers=default_headers)
            response.raise_for_status()
            image = Image.open(BytesIO(response.content))

            if attempt > 0:
                logging.info(f"Successfully fetched image after {attempt + 1} attempts: {url[:50]}...")

            return image

        except requests.exceptions.Timeout:
            if attempt < max_retries - 1:
                delay = retry_delay * (2 ** attempt)  # Exponential backoff
                logging.warning(f"Timeout fetching image (attempt {attempt + 1}/{max_retries}), retrying in {delay}s: {url[:50]}...")
                time.sleep(delay)
            else:
                logging.error(f"Timeout fetching image after {max_retries} attempts: {url[:50]}...")

        except requests.exceptions.HTTPError as e:
            status_code = e.response.status_code if e.response else 0
            domain = urlparse(url).netloc

            # Never retry 404 (not found)
            if status_code == 404:
                logging.error(f"HTTP 404 error for {url[:50]}... (not retrying)")
                return None

            # Retry 403 (forbidden) with special handling if enabled
            if status_code == 403:
                if retry_403_errors and attempt < max_403_retries:
                    # Use longer delay for 403 retries (exponential backoff from retry_403_delay)
                    delay = retry_403_delay * (2 ** attempt)
                    logging.warning(
                        f"HTTP 403 Forbidden from {domain} (attempt {attempt + 1}/{max_403_retries}), "
                        f"retrying in {delay:.1f}s: {url[:50]}..."
                    )
                    time.sleep(delay)
                else:
                    logging.error(f"HTTP 403 Forbidden from {domain} (not retrying): {url[:50]}...")
                    return None

            # Retry on 429 (rate limit) or 503 (service unavailable)
            elif status_code in (429, 503) and attempt < max_retries - 1:
                delay = retry_delay * (2 ** attempt)
                logging.warning(f"HTTP {status_code} error (attempt {attempt + 1}/{max_retries}), retrying in {delay}s: {url[:50]}...")
                time.sleep(delay)
            elif status_code not in (403,):  # Already handled 403 above
                logging.error(f"HTTP {status_code} error fetching image: {e} ({url[:50]}...)")

        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                delay = retry_delay * (2 ** attempt)
                logging.warning(f"Request failed (attempt {attempt + 1}/{max_retries}), retrying in {delay}s: {url[:50]}... - {e}")
                time.sleep(delay)
            else:
                logging.error(f"Request failed after {max_retries} attempts: {url[:50]}... - {e}")

        except Exception as e:
            logging.error(f"Failed to fetch image from {url[:50]}...: {e}")
            return None

    return None


def validate_image(image: Optional[Image.Image], min_size: Tuple[int, int] = (50, 50)) -> bool:
    """
    Validate image is not corrupted and meets minimum size requirements.

    Args:
        image (PIL.Image.Image or None): Image to validate
        min_size (tuple): Minimum (width, height) in pixels (default: (50, 50))

    Returns:
        bool: True if image is valid, False otherwise

    Examples:
        >>> image = Image.new('RGB', (100, 100))
        >>> validate_image(image)
        True
        >>> validate_image(image, min_size=(200, 200))
        False
    """
    if image is None:
        return False

    try:
        width, height = image.size
        return width >= min_size[0] and height >= min_size[1]
    except Exception as e:
        logging.error(f"Image validation failed: {e}")
        return False


def preprocess_image(image: Image.Image, target_size: Tuple[int, int] = (224, 224)) -> Image.Image:
    """
    Resize and normalize image for CLIP processing.

    CLIP expects RGB images at 224x224 resolution.

    Args:
        image (PIL.Image.Image): Input image
        target_size (tuple): Target (width, height) in pixels (default: (224, 224))

    Returns:
        PIL.Image.Image: Preprocessed image

    Examples:
        >>> image = Image.new('RGB', (1000, 1000))
        >>> processed = preprocess_image(image)
        >>> processed.size
        (224, 224)
    """
    # CLIP expects RGB images
    if image.mode != 'RGB':
        image = image.convert('RGB')

    # Resize using high-quality Lanczos resampling
    return image.resize(target_size, Image.Resampling.LANCZOS)


def fetch_and_preprocess(
    url: str,
    timeout: int = 10,
    target_size: Tuple[int, int] = (224, 224),
    referer: Optional[str] = None,
    max_retries: int = 3,
    retry_delay: float = 1.0,
    use_rate_limiting: bool = True,
    rate_limit_config: Optional[Dict] = None,
    retry_403_errors: bool = True,
    retry_403_delay: float = 5.0,
    max_403_retries: int = 2
) -> Optional[Image.Image]:
    """
    Fetch image from URL and preprocess for CLIP in one step.

    Args:
        url (str): Image URL to fetch
        timeout (int): Timeout in seconds (default: 10)
        target_size (tuple): Target image size (default: (224, 224))
        referer (str, optional): Referer header value
        max_retries (int): Maximum retry attempts (default: 3)
        retry_delay (float): Initial delay between retries in seconds (default: 1.0)
        use_rate_limiting (bool): Enable rate limiting (default: True)
        rate_limit_config (dict, optional): Rate limiter configuration
        retry_403_errors (bool): Enable retrying 403 Forbidden errors (default: True)
        retry_403_delay (float): Initial delay for 403 retries in seconds (default: 5.0)
        max_403_retries (int): Maximum retry attempts for 403 errors (default: 2)

    Returns:
        PIL.Image.Image or None: Preprocessed image or None if failed

    Examples:
        >>> image = fetch_and_preprocess('https://example.com/image.jpg')
        >>> if image:
        ...     print(f'Preprocessed image ready: {image.size}')
    """
    image = fetch_image(
        url,
        timeout=timeout,
        referer=referer,
        max_retries=max_retries,
        retry_delay=retry_delay,
        use_rate_limiting=use_rate_limiting,
        rate_limit_config=rate_limit_config,
        retry_403_errors=retry_403_errors,
        retry_403_delay=retry_403_delay,
        max_403_retries=max_403_retries
    )
    if image is None or not validate_image(image):
        return None

    return preprocess_image(image, target_size=target_size)


def is_valid_image_url(url: str) -> bool:
    """
    Check if URL looks like a valid image URL.

    Args:
        url (str): URL to check

    Returns:
        bool: True if URL looks valid, False otherwise

    Examples:
        >>> is_valid_image_url('https://example.com/image.jpg')
        True
        >>> is_valid_image_url('not a url')
        False
    """
    if not url or not isinstance(url, str):
        return False

    # Check if URL starts with http/https
    if not url.startswith(('http://', 'https://')):
        return False

    # Check if URL ends with common image extensions
    common_extensions = ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp')
    url_lower = url.lower()

    # Also check if URL contains image path patterns
    return any(url_lower.endswith(ext) for ext in common_extensions) or '/image' in url_lower


if __name__ == '__main__':
    # Test the utilities
    logging.basicConfig(level=logging.INFO)

    print("=== Image Utilities Test ===")

    # Test validation
    test_image = Image.new('RGB', (100, 100))
    print(f"Valid 100x100 image: {validate_image(test_image)}")
    print(f"Invalid (too small): {validate_image(test_image, min_size=(200, 200))}")
    print(f"None image: {validate_image(None)}")

    # Test preprocessing
    large_image = Image.new('RGB', (1000, 1000))
    processed = preprocess_image(large_image)
    print(f"Preprocessed size: {processed.size}")
    print(f"Preprocessed mode: {processed.mode}")

    # Test URL validation
    print(f"Valid URL: {is_valid_image_url('https://example.com/image.jpg')}")
    print(f"Invalid URL: {is_valid_image_url('not a url')}")

    print("\n✓ Image utilities working correctly")
