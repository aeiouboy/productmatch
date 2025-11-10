#!/usr/bin/env python3
"""
Filter Test Answer File by Supabase Products

This script reads the test answer file (test_awnser_core_retailers.json),
queries Supabase to check which products exist in the database, and generates
a filtered version that only includes products present in Supabase.

Usage:
    python3 apps/test_awnser/filter_by_supabase.py [--verbose] [--dry-run] [--output OUTPUT]

Options:
    --verbose       Enable verbose logging
    --dry-run       Preview statistics without writing output file
    --output PATH   Specify custom output file path
"""

import json
import logging
import sys
import argparse
from pathlib import Path
from typing import List, Dict, Any

# Add parent directory and database directory to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(project_root / "apps" / "database"))

from apps.database.supabase_client import SupabaseClient

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class ProductFilter:
    """Filters test answer products by Supabase database presence."""

    def __init__(self, input_file: Path, output_file: Path, dry_run: bool = False):
        """
        Initialize the filter.

        Args:
            input_file: Path to input JSON file
            output_file: Path to output JSON file
            dry_run: If True, only preview statistics without writing
        """
        self.input_file = input_file
        self.output_file = output_file
        self.dry_run = dry_run
        self.supabase_client = SupabaseClient()

        # Statistics
        self.total_products = 0
        self.matched_products = 0
        self.excluded_products = 0

    def load_input_file(self) -> List[Dict[str, Any]]:
        """
        Load the input JSON file.

        Returns:
            List of product dictionaries

        Raises:
            FileNotFoundError: If input file doesn't exist
            json.JSONDecodeError: If JSON is invalid
        """
        logger.info(f"Loading input file: {self.input_file}")

        if not self.input_file.exists():
            raise FileNotFoundError(f"Input file not found: {self.input_file}")

        with open(self.input_file, 'r', encoding='utf-8') as f:
            products = json.load(f)

        self.total_products = len(products)
        logger.info(f"Loaded {self.total_products} products from input file")

        return products

    def filter_products(self, products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Filter products by checking existence in Supabase.

        Args:
            products: List of product dictionaries

        Returns:
            Filtered list of products that exist in Supabase
        """
        filtered_products = []
        batch_size = 100

        logger.info("Starting product filtering...")

        for idx, product in enumerate(products, 1):
            # Extract product_key
            product_key = product.get("product_key")

            if not product_key:
                logger.warning(f"Product at index {idx-1} has no product_key, skipping")
                self.excluded_products += 1
                continue

            # Query Supabase
            try:
                supabase_product = self.supabase_client.get_product(product_key)

                if supabase_product:
                    # Product exists in Supabase, include it
                    filtered_products.append(product)
                    self.matched_products += 1
                    logger.debug(f"✓ Product found: {product_key}")
                else:
                    # Product not in Supabase, exclude it
                    self.excluded_products += 1
                    logger.debug(f"✗ Product not found: {product_key}")

            except Exception as e:
                logger.error(f"Error checking product {product_key}: {e}")
                self.excluded_products += 1

            # Log progress every batch_size products
            if idx % batch_size == 0:
                logger.info(
                    f"Progress: {idx}/{self.total_products} products processed "
                    f"({self.matched_products} matched, {self.excluded_products} excluded)"
                )

        logger.info(f"Filtering complete: {self.matched_products}/{self.total_products} products matched")

        return filtered_products

    def write_output_file(self, filtered_products: List[Dict[str, Any]]) -> None:
        """
        Write filtered products to output file.

        Args:
            filtered_products: List of filtered product dictionaries
        """
        if self.dry_run:
            logger.info(f"Dry run mode: skipping output file write")
            return

        logger.info(f"Writing filtered products to: {self.output_file}")

        # Ensure output directory exists
        self.output_file.parent.mkdir(parents=True, exist_ok=True)

        # Write JSON with proper formatting and UTF-8 encoding
        with open(self.output_file, 'w', encoding='utf-8') as f:
            json.dump(filtered_products, f, ensure_ascii=False, indent=2)

        logger.info(f"Output file written successfully: {self.output_file}")

    def print_statistics(self) -> None:
        """Print summary statistics."""
        match_percentage = (self.matched_products / self.total_products * 100) if self.total_products > 0 else 0

        print("\n" + "="*60)
        print("FILTERING STATISTICS")
        print("="*60)
        print(f"Total products in original file:  {self.total_products:>10,}")
        print(f"Products found in Supabase:        {self.matched_products:>10,} ({match_percentage:.1f}%)")
        print(f"Products not found in Supabase:    {self.excluded_products:>10,}")
        print(f"Output file:                       {self.output_file}")
        print("="*60 + "\n")

    def run(self) -> None:
        """Execute the filtering process."""
        try:
            # Load input file
            products = self.load_input_file()

            # Filter products by Supabase presence
            filtered_products = self.filter_products(products)

            # Write output file
            self.write_output_file(filtered_products)

            # Print statistics
            self.print_statistics()

        except Exception as e:
            logger.error(f"Filtering failed: {e}")
            raise


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Filter test answer file to include only products in Supabase"
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview statistics without writing output file"
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Custom output file path (default: test_awnser_core_retailers_filtered.json)"
    )

    args = parser.parse_args()

    # Set logging level
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
        logger.setLevel(logging.DEBUG)

    # Determine file paths
    script_dir = Path(__file__).parent
    input_file = script_dir / "test_awnser_core_retailers.json"
    output_file = args.output if args.output else script_dir / "test_awnser_core_retailers_filtered.json"

    # Run filtering
    filter_tool = ProductFilter(input_file, output_file, dry_run=args.dry_run)
    filter_tool.run()


if __name__ == "__main__":
    main()
