"""
Incremental Processing Tracker for Batch Hybrid Matching

This module provides utilities for detecting changed/new products to enable
incremental batch processing. It uses content-based hashing to identify products
that have been modified since the last run, allowing efficient re-processing of
only the changed subset.

Key Features:
- SHA-256 content hashing for change detection
- Atomic file operations for state persistence
- Support for selective field hashing (only matching-relevant fields)
- Statistics logging for visibility into change patterns

Usage Example:
    # Detect changed products
    current_products = load_products_from_json()
    changed_keys = detect_changed_products(
        current_products,
        hash_file=".matching_state/product_hashes_hybrid.json"
    )

    # Process only changed products
    products_to_process = [p for p in current_products if p['product_key'] in changed_keys]
"""

import hashlib
import json
import logging
import os
import tempfile
from pathlib import Path
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


def calculate_product_hash(product: Dict) -> str:
    """
    Calculate a content hash for a product based on matching-relevant fields.

    Uses SHA-256 to hash a deterministic JSON representation of fields that
    affect matching results. Only includes fields that would change match scores:
    - name, brand, model, category, description (text matching)
    - dimensions, weight, volume (spec matching)
    - price (price-based filtering)

    Excludes fields that don't affect matching:
    - product_id (internal identifier)
    - created_at, updated_at (metadata)
    - image_urls (handled separately by image embeddings)

    Args:
        product: Product dictionary with standard fields

    Returns:
        64-character hex digest of SHA-256 hash

    Example:
        >>> product = {"product_key": "tw_12345", "name": "คีมล็อค", "price": 150}
        >>> hash1 = calculate_product_hash(product)
        >>> product["price"] = 200  # Price changed
        >>> hash2 = calculate_product_hash(product)
        >>> hash1 != hash2  # Different hashes for different content
        True
    """
    # Extract only matching-relevant fields
    relevant_fields = {
        'product_key': product.get('product_key', ''),
        'name': product.get('name', ''),
        'brand': product.get('brand', ''),
        'model': product.get('model', ''),
        'category': product.get('category', ''),
        'description': product.get('description', ''),
        'dimensions': product.get('dimensions', ''),
        'weight': product.get('weight', ''),
        'volume': product.get('volume', ''),
        'price': product.get('price', 0),
        'unit': product.get('unit', ''),
    }

    # Create deterministic JSON string (sorted keys, no ASCII escaping for Thai)
    json_str = json.dumps(relevant_fields, sort_keys=True, ensure_ascii=False)

    # Calculate SHA-256 hash
    hash_obj = hashlib.sha256(json_str.encode('utf-8'))
    return hash_obj.hexdigest()


def load_product_hashes(file_path: str) -> Dict[str, str]:
    """
    Load product hashes from a JSON file.

    Args:
        file_path: Path to hash file (JSON format: {product_key: hash})

    Returns:
        Dictionary mapping product_key → hash string
        Returns empty dict if file doesn't exist (first run)

    Raises:
        json.JSONDecodeError: If file exists but contains invalid JSON
    """
    if not os.path.exists(file_path):
        logger.info(f"Hash file not found: {file_path} (first run)")
        return {}

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            hashes = json.load(f)
        logger.info(f"Loaded {len(hashes)} product hashes from {file_path}")
        return hashes
    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse hash file {file_path}: {e}")
        logger.warning("Starting with empty hash state (will process all products)")
        return {}
    except Exception as e:
        logger.error(f"Unexpected error loading hash file {file_path}: {e}")
        return {}


def save_product_hashes(hashes: Dict[str, str], file_path: str) -> None:
    """
    Save product hashes to a JSON file using atomic write pattern.

    Uses a temporary file + rename to ensure atomic writes (prevents corruption
    if the process is interrupted during write).

    Args:
        hashes: Dictionary mapping product_key → hash string
        file_path: Target path for hash file

    Raises:
        OSError: If directory creation or file write fails
    """
    # Ensure parent directory exists
    parent_dir = os.path.dirname(file_path)
    if parent_dir and not os.path.exists(parent_dir):
        os.makedirs(parent_dir, exist_ok=True)
        logger.info(f"Created hash directory: {parent_dir}")

    # Write to temporary file first
    fd, temp_path = tempfile.mkstemp(
        dir=parent_dir or '.',
        prefix='.tmp_hashes_',
        suffix='.json'
    )

    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            json.dump(hashes, f, indent=2, ensure_ascii=False)

        # Atomic rename (overwrites target if exists)
        os.replace(temp_path, file_path)
        logger.info(f"Saved {len(hashes)} product hashes to {file_path}")
    except Exception as e:
        # Clean up temp file on error
        try:
            os.unlink(temp_path)
        except:
            pass
        raise OSError(f"Failed to save hash file {file_path}: {e}")


def detect_changed_products(
    current_products: List[Dict],
    hash_file: str,
    ttl_seconds: Optional[int] = None
) -> List[str]:
    """
    Detect which products have changed since the last run.

    Compares current product hashes against stored hashes to identify:
    - New products (not in previous hash file)
    - Changed products (hash mismatch)
    - Unchanged products (hash match)

    Args:
        current_products: List of current product dictionaries
        hash_file: Path to hash file from previous run
        ttl_seconds: Optional TTL in seconds (reprocess if file older than this)

    Returns:
        List of product_keys that need processing (new or changed)

    Example:
        >>> products = [{"product_key": "tw_1", "name": "Product A", ...}]
        >>> changed = detect_changed_products(products, ".state/hashes.json")
        >>> if changed:
        ...     # Process only changed products
        ...     process_products([p for p in products if p['product_key'] in changed])
    """
    logger.info(f"Detecting changed products (total: {len(current_products)})")

    # Check TTL if specified
    if ttl_seconds and os.path.exists(hash_file):
        file_age = os.path.getmtime(hash_file)
        current_time = os.path.getmtime(__file__)  # Use current time
        age_seconds = current_time - file_age

        if age_seconds > ttl_seconds:
            logger.info(
                f"Hash file is {age_seconds:.0f}s old (TTL: {ttl_seconds}s). "
                f"Processing all products."
            )
            # Return all product keys (reprocess everything)
            all_keys = [p['product_key'] for p in current_products]
            return all_keys

    # Load previous hashes
    previous_hashes = load_product_hashes(hash_file)

    # Calculate current hashes and detect changes
    changed_keys = []
    new_keys = []
    unchanged_keys = []

    for product in current_products:
        product_key = product.get('product_key')
        if not product_key:
            logger.warning(f"Product missing 'product_key', skipping: {product}")
            continue

        current_hash = calculate_product_hash(product)
        previous_hash = previous_hashes.get(product_key)

        if previous_hash is None:
            # New product
            new_keys.append(product_key)
            changed_keys.append(product_key)
        elif previous_hash != current_hash:
            # Changed product
            changed_keys.append(product_key)
        else:
            # Unchanged product
            unchanged_keys.append(product_key)

    # Log statistics
    total = len(current_products)
    new_count = len(new_keys)
    changed_count = len(changed_keys) - new_count  # Subtract new from changed
    unchanged_count = len(unchanged_keys)

    logger.info(
        f"Incremental detection complete: "
        f"{changed_count + new_count} to process "
        f"({new_count} new, {changed_count} changed, {unchanged_count} unchanged)"
    )

    if new_count > 0:
        logger.debug(f"New products: {new_keys[:10]}{'...' if new_count > 10 else ''}")

    return changed_keys


def update_product_hashes(
    products: List[Dict],
    hash_file: str
) -> None:
    """
    Update stored hashes for a list of products (typically after processing).

    This merges new/updated hashes with existing hashes, preserving hashes for
    products that weren't in the current batch.

    Args:
        products: List of product dictionaries to update hashes for
        hash_file: Path to hash file
    """
    # Load existing hashes
    existing_hashes = load_product_hashes(hash_file)

    # Calculate and merge new hashes
    updated_count = 0
    for product in products:
        product_key = product.get('product_key')
        if not product_key:
            continue

        new_hash = calculate_product_hash(product)
        if existing_hashes.get(product_key) != new_hash:
            updated_count += 1
        existing_hashes[product_key] = new_hash

    # Save merged hashes
    save_product_hashes(existing_hashes, hash_file)
    logger.info(f"Updated {updated_count} product hashes in {hash_file}")
