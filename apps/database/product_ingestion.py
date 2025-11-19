#!/usr/bin/env python3
"""
Product Ingestion Pipeline
Load product master data from JSON files and ingest into Supabase with embeddings.
Supports batch processing, progress tracking, and error handling.
"""

import sys
import json
import logging
import argparse
from pathlib import Path
from typing import List, Dict, Any
from datetime import datetime
from .supabase_client import SupabaseClient
from .embedding_generator import EmbeddingGenerator
from .database_config import DatabaseConfig

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ProductIngestion:
    """
    Ingest products from JSON files to Supabase with embeddings.
    """

    def __init__(self, dry_run: bool = False, use_service_role: bool = False):
        """
        Initialize ingestion pipeline.

        Args:
            dry_run: If True, process but don't insert to database
            use_service_role: If True, use service role key for ingestion
        """
        self.dry_run = dry_run
        self.config = DatabaseConfig

        # Initialize clients
        logger.info("Initializing Supabase client...")
        self.db_client = SupabaseClient(use_service_role=use_service_role)

        logger.info("Initializing embedding generator...")
        self.embedding_generator = EmbeddingGenerator()

        # Statistics
        self.stats = {
            "total_products": 0,
            "successful_inserts": 0,
            "failed_inserts": 0,
            "skipped": 0,
            "products_with_image_embeddings": 0,
            "retailers": {},
            "start_time": None,
            "end_time": None,
            "errors": []
        }

    def load_products_from_json(self, json_file: Path) -> List[Dict[str, Any]]:
        """
        Load products from JSON file.

        Args:
            json_file: Path to JSON file

        Returns:
            List of product dictionaries
        """
        if not json_file.exists():
            logger.error(f"File not found: {json_file}")
            return []

        try:
            with open(json_file, 'r', encoding='utf-8') as f:
                products = json.load(f)

            logger.info(f"Loaded {len(products)} products from {json_file.name}")
            return products

        except Exception as e:
            logger.error(f"Failed to load {json_file}: {e}")
            return []

    def sanitize_product(self, product: Dict[str, Any]) -> Dict[str, Any]:
        """
        Sanitize product by replacing None values appropriately.
        - Text fields: Replace None with empty string
        - Numeric fields: Keep None as None (NULL in database)
        - String fields: Strip whitespace

        Args:
            product: Product dictionary

        Returns:
            Sanitized product dictionary
        """
        # Define numeric fields that should remain None instead of ""
        numeric_fields = {"current_price", "original_price", "volume"}

        sanitized = {}
        for key, value in product.items():
            if value is None:
                # Keep None for numeric fields (will be NULL in database)
                # Replace with empty string for text fields
                if key in numeric_fields:
                    sanitized[key] = None
                else:
                    sanitized[key] = ""
            elif isinstance(value, str):
                # Strip whitespace from strings
                stripped = value.strip()
                # Convert empty strings to None for numeric fields
                if key in numeric_fields and stripped == "":
                    sanitized[key] = None
                else:
                    sanitized[key] = stripped
            else:
                sanitized[key] = value

        return sanitized

    def validate_product(self, product: Dict[str, Any]) -> bool:
        """
        Validate product has required fields.

        Args:
            product: Product dictionary

        Returns:
            True if valid, False otherwise
        """
        # Minimum required: product_key, retailer, and at least a name
        product_key = product.get("product_key")
        retailer = product.get("retailer")
        name = product.get("name", "").strip()

        if not product_key:
            logger.warning(f"Product missing product_key: {product}")
            return False

        if not retailer:
            logger.warning(f"Product missing retailer: {product}")
            return False

        if not name:
            logger.warning(f"Product missing name: {product.get('product_key')}")
            return False

        return True

    def prepare_product_for_db(
        self,
        product: Dict[str, Any],
        embeddings: Dict[str, List[float]]
    ) -> Dict[str, Any]:
        """
        Prepare product dictionary for database insertion.

        Args:
            product: Original product dictionary
            embeddings: Generated embeddings

        Returns:
            Prepared product dictionary
        """
        # Extract and map fields
        db_product = {
            "product_key": product.get("product_key"),
            "retailer": product.get("retailer"),
            "name": product.get("name"),
            "brand": product.get("brand"),
            "model": product.get("model"),
            "sku": product.get("sku"),
            "category": product.get("category"),
            "description": product.get("description"),
            "dimensions": product.get("dimensions"),
            "volume": product.get("volume"),
            "material": product.get("material"),
            "color": product.get("color"),
            "current_price": product.get("current_price"),
            "original_price": product.get("original_price"),
            "url": product.get("url"),
            "images": product.get("images", []),
            "scraped_at": product.get("scraped_at"),
            # Embeddings
            "name_embedding": embeddings.get("name_embedding"),
            "description_embedding": embeddings.get("description_embedding"),
            "combined_embedding": embeddings.get("combined_embedding"),
            "image_embedding": embeddings.get("image_embedding")
        }

        return db_product

    def deduplicate_products(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Remove duplicate products based on product_key AND name.
        Only removes if both product_key and name are identical.
        Keeps the first occurrence of each unique product.

        Args:
            products: List of products

        Returns:
            Deduplicated list of products
        """
        seen_combinations = set()
        deduplicated = []
        duplicates = 0

        for product in products:
            product_key = product.get("product_key", "")
            name = product.get("name", "").strip()

            # Create unique identifier from both product_key and name
            unique_id = (product_key, name)

            if unique_id not in seen_combinations:
                seen_combinations.add(unique_id)
                deduplicated.append(product)
            else:
                duplicates += 1
                logger.debug(f"Removed duplicate: {product_key} - {name[:50]}")

        if duplicates > 0:
            logger.info(f"Removed {duplicates} duplicate products (same product_key AND name)")

        return deduplicated

    def ingest_products(
        self,
        products: List[Dict[str, Any]],
        batch_size: int = None
    ) -> Dict[str, Any]:
        """
        Ingest products to database with embeddings.

        Args:
            products: List of products to ingest
            batch_size: Batch size for insertion (default from config)

        Returns:
            Statistics dictionary
        """
        if not products:
            logger.warning("No products to ingest")
            return self.stats

        batch_size = batch_size or self.config.DB_INSERT_BATCH_SIZE

        # Deduplicate products globally before processing
        logger.info(f"Deduplicating {len(products)} products...")
        products = self.deduplicate_products(products)
        total = len(products)

        logger.info(f"Ingesting {total} products (batch size: {batch_size})...")

        if self.dry_run:
            logger.info("DRY RUN MODE - No data will be inserted")

        # Process in batches
        for i in range(0, total, batch_size):
            batch = products[i:i + batch_size]
            batch_num = (i // batch_size) + 1
            total_batches = (total + batch_size - 1) // batch_size

            logger.info(f"Processing batch {batch_num}/{total_batches} ({len(batch)} products)...")

            try:
                # Sanitize and validate products
                sanitized_products = [self.sanitize_product(p) for p in batch]
                valid_products = [p for p in sanitized_products if self.validate_product(p)]
                self.stats["skipped"] += len(batch) - len(valid_products)

                if not valid_products:
                    logger.warning("No valid products in batch, skipping...")
                    continue

                # Generate embeddings in batch
                logger.info(f"Generating embeddings for {len(valid_products)} products...")
                embeddings_list = self.embedding_generator.generate_batch_product_embeddings(
                    valid_products,
                    show_progress=False
                )

                # Prepare products for database
                db_products = []
                for product, embeddings in zip(valid_products, embeddings_list):
                    db_product = self.prepare_product_for_db(product, embeddings)
                    db_products.append(db_product)

                    # Update retailer statistics
                    retailer = product.get("retailer", "unknown")
                    self.stats["retailers"][retailer] = self.stats["retailers"].get(retailer, 0) + 1

                    # Track image embedding coverage
                    if embeddings.get("image_embedding") is not None:
                        self.stats["products_with_image_embeddings"] += 1
                        # DEBUG: Log image embedding details for first product
                        if self.stats["products_with_image_embeddings"] == 1:
                            img_emb = embeddings.get("image_embedding")
                            logger.debug(f"DEBUG: Image embedding sample - Type: {type(img_emb)}, "
                                       f"Len: {len(img_emb) if img_emb else 0}, "
                                       f"First 5 values: {img_emb[:5] if img_emb else 'None'}")

                # Insert to database (unless dry run)
                if not self.dry_run:
                    # DEBUG: Log database payload for first batch
                    if batch_num == 1 and db_products:
                        first_product = db_products[0]
                        logger.debug(f"DEBUG: First product payload keys: {first_product.keys()}")
                        logger.debug(f"DEBUG: Has image_embedding: {'image_embedding' in first_product}")
                        if 'image_embedding' in first_product:
                            img_emb = first_product['image_embedding']
                            logger.debug(f"DEBUG: image_embedding value - Type: {type(img_emb)}, "
                                       f"Is None: {img_emb is None}, "
                                       f"Len: {len(img_emb) if img_emb else 0}")

                    result = self.db_client.insert_products(db_products)

                    if result["success"]:
                        self.stats["successful_inserts"] += result["count"]
                        logger.info(f"✓ Batch {batch_num} inserted successfully")
                    else:
                        self.stats["failed_inserts"] += len(db_products)
                        self.stats["errors"].append({
                            "batch": batch_num,
                            "error": result.get("error")
                        })
                        logger.error(f"✗ Batch {batch_num} failed: {result.get('error')}")
                else:
                    # Dry run: count as successful
                    self.stats["successful_inserts"] += len(db_products)
                    logger.info(f"✓ Batch {batch_num} processed (dry run)")

                self.stats["total_products"] += len(db_products)

            except Exception as e:
                logger.error(f"Error processing batch {batch_num}: {e}")
                self.stats["failed_inserts"] += len(batch)
                self.stats["errors"].append({
                    "batch": batch_num,
                    "error": str(e)
                })

        return self.stats

    def generate_report(self) -> str:
        """
        Generate human-readable ingestion report.

        Returns:
            Report as string
        """
        duration = None
        if self.stats["start_time"] and self.stats["end_time"]:
            duration = (self.stats["end_time"] - self.stats["start_time"]).total_seconds()

        # Calculate image embedding coverage
        image_coverage_percent = 0
        if self.stats['total_products'] > 0:
            image_coverage_percent = (self.stats['products_with_image_embeddings'] / self.stats['total_products']) * 100

        report = f"""
=== Product Ingestion Report ===

Status: {'DRY RUN' if self.dry_run else 'COMPLETED'}

Summary:
  Total Products: {self.stats['total_products']}
  Successful: {self.stats['successful_inserts']}
  Failed: {self.stats['failed_inserts']}
  Skipped: {self.stats['skipped']}
  With Image Embeddings: {self.stats['products_with_image_embeddings']} ({image_coverage_percent:.1f}%)

Retailers:
"""

        for retailer, count in sorted(self.stats["retailers"].items()):
            report += f"  - {retailer}: {count} products\n"

        if duration:
            report += f"\nDuration: {duration:.2f} seconds\n"
            if self.stats['successful_inserts'] > 0:
                rate = self.stats['successful_inserts'] / duration
                report += f"Rate: {rate:.2f} products/second\n"

        if self.stats["errors"]:
            report += f"\nErrors ({len(self.stats['errors'])}):\n"
            for error in self.stats["errors"][:10]:  # Show first 10 errors
                report += f"  - Batch {error['batch']}: {error['error']}\n"
            if len(self.stats["errors"]) > 10:
                report += f"  ... and {len(self.stats['errors']) - 10} more errors\n"

        report += "\n=== End Report ===\n"

        return report


def main():
    """Main ingestion function."""
    parser = argparse.ArgumentParser(description="Ingest product data to Supabase")
    parser.add_argument(
        "--product-dir",
        type=str,
        default="apps/product_master",
        help="Directory containing product JSON files"
    )
    parser.add_argument(
        "--retailers",
        nargs="+",
        help="Specific retailers to ingest (default: all)"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Process without inserting to database"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--use-service-role",
        action="store_true",
        help="Use service role key for ingestion (requires SUPABASE_SERVICE_ROLE_KEY)"
    )
    parser.add_argument(
        "--output",
        type=str,
        help="Output file for ingestion report (optional)"
    )

    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    # Initialize ingestion
    ingestion = ProductIngestion(
        dry_run=args.dry_run,
        use_service_role=args.use_service_role
    )

    # Find product files
    product_dir = Path(args.product_dir)
    if not product_dir.exists():
        logger.error(f"Product directory not found: {product_dir}")
        return 1

    # Load all products
    all_products = []
    retailer_files = {
        "thaiwatsadu": "thaiwatsadu_products.json",
        "homepro": "homepro_products.json",
        "dohome": "dohome_products.json",
        "boonthavorn": "boonthavorn_products.json",
        "globalhouse": "globalhouse_products.json",
        "megahome": "megahome_products.json"
    }

    # Filter retailers if specified
    if args.retailers:
        retailer_files = {
            k: v for k, v in retailer_files.items()
            if k in [r.lower() for r in args.retailers]
        }

    logger.info(f"Loading products from {len(retailer_files)} retailers...")

    for retailer, filename in retailer_files.items():
        file_path = product_dir / filename
        if file_path.exists():
            products = ingestion.load_products_from_json(file_path)
            all_products.extend(products)
        else:
            logger.warning(f"File not found: {file_path}")

    if not all_products:
        logger.error("No products loaded")
        return 1

    logger.info(f"Total products to ingest: {len(all_products)}")

    # Start ingestion
    ingestion.stats["start_time"] = datetime.now()

    stats = ingestion.ingest_products(all_products)

    ingestion.stats["end_time"] = datetime.now()

    # Generate report
    report = ingestion.generate_report()
    print(report)

    # Save report if output specified
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report)

        logger.info(f"Report saved to: {output_path}")

    # Return exit code based on success
    if stats["failed_inserts"] > 0:
        return 1
    else:
        return 0


if __name__ == "__main__":
    sys.exit(main())
