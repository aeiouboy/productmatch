#!/usr/bin/env python3
"""
P2SPY HTML Report Generator

This script generates a comprehensive HTML product comparison report from the
product matching output JSON file. The report displays Thai Watsadu products
as the base reference and shows price comparisons across all competitor retailers.

Usage:
    python3 apps/report/generate_html_report.py
    python3 apps/report/generate_html_report.py --input custom_input.json
    python3 apps/report/generate_html_report.py --output custom_output.html
    python3 apps/report/generate_html_report.py --title "Custom Report Title"
    python3 apps/report/generate_html_report.py --verbose

Author: P2SPY Team
Date: 2025-11-07
"""

import json
import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Set
import re


class HTMLReportGenerator:
    """Generates HTML product comparison reports from product matching data."""

    def __init__(self, verbose: bool = False):
        """
        Initialize the HTML report generator.

        Args:
            verbose: Enable verbose logging
        """
        self.verbose = verbose
        self.retailers = []
        self.categories = {}
        self.total_products = 0
        self.matched_products = 0
        self.unmatched_products = 0

    def log(self, message: str):
        """Print message if verbose mode is enabled."""
        if self.verbose:
            print(f"[INFO] {message}")

    def load_product_data(self, input_path: str) -> List[Dict[str, Any]]:
        """
        Load product matching data from JSON file.

        Args:
            input_path: Path to the product matches JSON file

        Returns:
            List of product match dictionaries

        Raises:
            FileNotFoundError: If input file doesn't exist
            json.JSONDecodeError: If JSON is invalid
        """
        self.log(f"Loading product data from {input_path}")

        if not Path(input_path).exists():
            raise FileNotFoundError(f"Input file not found: {input_path}")

        with open(input_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.log(f"Loaded {len(data)} products")
        return data

    def load_all_thaiwatsadu_products(self, thaiwatsadu_path: str) -> List[Dict[str, Any]]:
        """
        Load all Thaiwatsadu products from JSON file.

        Args:
            thaiwatsadu_path: Path to the Thaiwatsadu products JSON file

        Returns:
            List of Thaiwatsadu product dictionaries

        Raises:
            FileNotFoundError: If input file doesn't exist
            json.JSONDecodeError: If JSON is invalid
        """
        self.log(f"Loading all Thaiwatsadu products from {thaiwatsadu_path}")

        if not Path(thaiwatsadu_path).exists():
            raise FileNotFoundError(f"Thaiwatsadu products file not found: {thaiwatsadu_path}")

        with open(thaiwatsadu_path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        self.log(f"Loaded {len(data)} Thaiwatsadu products")
        return data

    def merge_with_all_products(self, matched_data: List[Dict[str, Any]],
                               all_thaiwatsadu_products: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Merge matched products with all Thaiwatsadu products to include unmatched items.

        Args:
            matched_data: List of product match dictionaries
            all_thaiwatsadu_products: List of all Thaiwatsadu products

        Returns:
            List of product match dictionaries including unmatched products
        """
        self.log("Merging matched products with all Thaiwatsadu products...")

        # Create a dictionary of matched products by SKU
        matched_by_sku = {
            match['thaiwatsadu_product']['sku']: match
            for match in matched_data
        }

        # Create result list with all products
        result = []

        for twd_product in all_thaiwatsadu_products:
            sku = twd_product.get('sku')

            if sku in matched_by_sku:
                # Product has matches - use existing match data
                result.append(matched_by_sku[sku])
            else:
                # Product has no matches - create entry with empty matches
                result.append({
                    'thaiwatsadu_product': twd_product,
                    'matches': []
                })

        self.log(f"Total products after merge: {len(result)}")
        return result

    def analyze_data(self, data: List[Dict[str, Any]]):
        """
        Analyze product data to extract categories and retailers.

        Args:
            data: List of product match dictionaries
        """
        self.log("Analyzing product data...")

        # Extract unique retailers from matches
        retailer_set = set()
        category_products = {}
        matched_count = 0
        unmatched_count = 0

        for product_match in data:
            # Get category from Thai Watsadu product
            category = product_match['thaiwatsadu_product'].get('category', 'อื่นๆ')

            # Add to category dictionary
            if category not in category_products:
                category_products[category] = []
            category_products[category].append(product_match)

            # Extract retailers from matches and count matched/unmatched
            matches = product_match.get('matches', [])
            if matches:
                matched_count += 1
                for match in matches:
                    retailer_set.add(match['retailer'])
            else:
                unmatched_count += 1

        # Sort retailers for consistent ordering
        self.retailers = sorted(list(retailer_set))
        self.categories = category_products
        self.total_products = len(data)
        self.matched_products = matched_count
        self.unmatched_products = unmatched_count

        self.log(f"Found {len(self.categories)} categories")
        self.log(f"Found {len(self.retailers)} retailers: {', '.join(self.retailers)}")
        self.log(f"Matched products: {matched_count}, Unmatched products: {unmatched_count}")

    def get_css_styles(self) -> str:
        """
        Get CSS styles matching the sample report exactly.

        Returns:
            CSS style string
        """
        return """
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; line-height: 1.6; color: #333; background: #f5f5f5; padding: 20px; }
        .container { max-width: 1800px; margin: 0 auto; background: white; padding: 40px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        h1 { color: #2c3e50; margin-bottom: 10px; font-size: 2.5em; }
        .timestamp { color: #7f8c8d; font-size: 0.9em; margin-bottom: 30px; }
        .info-box { background: #e8f4f8; padding: 15px; border-radius: 8px; margin-bottom: 30px; border-left: 4px solid #3498db; }
        .info-box h3 { color: #2c3e50; margin-bottom: 10px; }
        .stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 20px; margin-bottom: 40px; }
        .stat-card { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; border-radius: 8px; }
        .stat-card.primary { background: linear-gradient(135deg, #3498db 0%, #2980b9 100%); }
        .stat-card h3 { font-size: 0.9em; opacity: 0.9; margin-bottom: 5px; }
        .stat-card .value { font-size: 2em; font-weight: bold; }
        .toc { background: #ecf0f1; padding: 20px; border-radius: 8px; margin-bottom: 30px; }
        .toc h2 { color: #2c3e50; margin-bottom: 15px; }
        .toc ul { list-style: none; display: grid; grid-template-columns: repeat(auto-fit, minmax(250px, 1fr)); gap: 10px; }
        .toc a { color: #3498db; text-decoration: none; padding: 8px 12px; display: block; background: white; border-radius: 4px; transition: all 0.3s; }
        .toc a:hover { background: #3498db; color: white; transform: translateX(5px); }
        .category { margin-bottom: 50px; page-break-inside: avoid; }
        .category h2 { color: #2c3e50; padding-bottom: 10px; border-bottom: 3px solid #3498db; margin-bottom: 20px; }

        /* Table styles - matching reference format */
        .comparison-table-wrapper { overflow-x: auto; margin-bottom: 30px; border: 1px solid #ddd; border-radius: 8px; }
        .comparison-table { width: 100%; border-collapse: collapse; font-size: 0.85em; }
        .comparison-table thead { position: sticky; top: 0; z-index: 10; }
        .comparison-table th { background: #34495e; color: white; padding: 12px 8px; text-align: left; font-weight: 600; border-right: 1px solid #2c3e50; white-space: nowrap; }
        .comparison-table th:first-child { width: 300px; min-width: 300px; background: #2c3e50; position: sticky; left: 0; z-index: 11; }
        .comparison-table th.primary { background: linear-gradient(135deg, #FF6B35 0%, #F72585 100%); font-size: 1.1em; text-align: center; }
        .comparison-table tbody tr { border-bottom: 1px solid #ecf0f1; }
        .comparison-table tbody tr:hover { background: #f8f9fa; }
        .comparison-table tbody tr:nth-child(even) { background: #fafafa; }
        .comparison-table td { padding: 10px 8px; border-right: 1px solid #ecf0f1; vertical-align: top; }
        .comparison-table td:first-child { font-weight: 600; color: #2c3e50; background: white; position: sticky; left: 0; z-index: 1; border-right: 2px solid #ddd; }
        .comparison-table td.primary-cell { background: #fff5f0; border-left: 2px solid #FF6B35; border-right: 2px solid #FF6B35; }

        /* Price and match styles */
        .price-cell { text-align: center; }
        .price-value { font-size: 1.1em; font-weight: bold; color: #2c3e50; display: block; margin-bottom: 5px; }
        .savings-badge { display: inline-block; padding: 3px 8px; border-radius: 12px; font-size: 0.75em; font-weight: 600; margin-top: 3px; }
        .savings-badge.save { background: #d4edda; color: #155724; border: 1px solid #c3e6cb; }
        .savings-badge.more { background: #f8d7da; color: #721c24; border: 1px solid #f5c6cb; }
        .view-link { color: #3498db; text-decoration: none; font-size: 0.8em; display: inline-block; margin-top: 5px; }
        .view-link:hover { text-decoration: underline; }
        .not-available { color: #95a5a6; font-style: italic; text-align: center; }

        @media (max-width: 768px) {
            .container { padding: 20px; }
            h1 { font-size: 1.8em; }
            .comparison-table { font-size: 0.75em; }
        }
        """

    def sanitize_category_id(self, category: str) -> str:
        """
        Create a URL-safe ID from category name.

        Args:
            category: Category name

        Returns:
            Sanitized category ID
        """
        # Replace Thai and special characters with underscores
        sanitized = re.sub(r'[^\w\s-]', '_', category.lower())
        sanitized = re.sub(r'[\s]+', '_', sanitized)
        return sanitized

    def format_price(self, price: float) -> str:
        """
        Format price with Thai Baht symbol.

        Args:
            price: Price value

        Returns:
            Formatted price string
        """
        if price is None:
            return "N/A"
        return f"฿{price:,.0f}"

    def calculate_price_comparison(self, base_price: float, competitor_price: float) -> Dict[str, Any]:
        """
        Calculate price difference and percentage.

        Args:
            base_price: Thai Watsadu price
            competitor_price: Competitor price

        Returns:
            Dictionary with price comparison data
        """
        if base_price is None or competitor_price is None:
            return None

        diff = competitor_price - base_price
        diff_percent = (diff / base_price) * 100 if base_price > 0 else 0

        return {
            'difference': diff,
            'difference_percent': diff_percent,
            'is_cheaper': diff < 0,
            'is_more_expensive': diff > 0
        }

    def generate_price_badge(self, comparison: Dict[str, Any]) -> str:
        """
        Generate HTML for price comparison badge.

        Args:
            comparison: Price comparison dictionary

        Returns:
            HTML string for badge
        """
        if comparison is None or comparison['difference'] == 0:
            return ""

        diff = comparison['difference']
        diff_percent = comparison['difference_percent']

        if diff > 0:
            # Competitor is more expensive - show "more" badge
            return f'<span class="savings-badge more">+{self.format_price(diff)} (+{diff_percent:.1f}%)</span>'
        else:
            # Competitor is cheaper - show "save" badge
            return f'<span class="savings-badge save">{self.format_price(diff)} ({diff_percent:.1f}%)</span>'

    def generate_header(self, title: str) -> str:
        """
        Generate report header with title and timestamp.

        Args:
            title: Report title

        Returns:
            HTML string for header
        """
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        return f"""
        <h1>🏗️ {title}</h1>
        <p class="timestamp">Generated: {timestamp}</p>

        <div class="info-box">
            <h3>📊 P2SPY Multi-Retailer Price Comparison</h3>
            <p>This report shows comprehensive product price comparison across multiple Thai home improvement retailers.</p>
            <p><strong>Base Retailer:</strong> Thai Watsadu is used as the reference for all comparisons.</p>
            <p><strong>Data Source:</strong> P2SPY aggregated product data</p>
        </div>
        """

    def generate_statistics(self) -> str:
        """
        Generate statistics cards showing totals.

        Returns:
            HTML string for statistics grid
        """
        match_percentage = (self.matched_products / self.total_products * 100) if self.total_products > 0 else 0

        return f"""
        <div class="stats-grid">
            <div class="stat-card primary">
                <h3>Total Products (Thai Watsadu)</h3>
                <div class="value">{self.total_products:,}</div>
            </div>
            <div class="stat-card">
                <h3>Matched Products</h3>
                <div class="value">{self.matched_products:,}</div>
                <small style="opacity: 0.8;">({match_percentage:.1f}%)</small>
            </div>
            <div class="stat-card">
                <h3>Unmatched Products</h3>
                <div class="value">{self.unmatched_products:,}</div>
            </div>
            <div class="stat-card">
                <h3>Product Categories</h3>
                <div class="value">{len(self.categories)}</div>
            </div>
            <div class="stat-card primary">
                <h3>Retailers Compared</h3>
                <div class="value">{len(self.retailers)}</div>
            </div>
        </div>
        """

    def generate_table_of_contents(self) -> str:
        """
        Generate table of contents with category links.

        Returns:
            HTML string for TOC
        """
        toc_items = []

        for category, products in sorted(self.categories.items()):
            category_id = self.sanitize_category_id(category)
            product_count = len(products)
            toc_items.append(
                f'<li><a href="#{category_id}">{category} ({product_count} products)</a></li>'
            )

        toc_html = '\n'.join(toc_items)

        return f"""
        <div class="toc">
            <h2>📋 Product Categories</h2>
            <ul>
                {toc_html}
            </ul>
        </div>
        """

    def generate_product_row(self, product_match: Dict[str, Any]) -> str:
        """
        Generate table row for a single product.

        Args:
            product_match: Product match dictionary

        Returns:
            HTML string for table row
        """
        twd_product = product_match['thaiwatsadu_product']
        matches = product_match.get('matches', [])

        # Create matches dictionary by retailer
        matches_by_retailer = {match['retailer']: match for match in matches}

        # Product name cell
        product_name = twd_product.get('name', 'Unknown Product')
        brand = twd_product.get('brand', 'N/A')
        sku = twd_product.get('sku', 'N/A')

        row_html = f"""
        <tr>
            <td>
                <div style="font-weight: 600; margin-bottom: 5px;">
                    {product_name}
                </div>
                <small style="color: #666;">Brand: {brand}</small><br>
                <small style="color: #666;">SKU: {sku}</small>
            </td>
        """

        # Thai Watsadu primary cell
        twd_price = twd_product.get('current_price')
        twd_url = twd_product.get('url', '#')

        row_html += f"""
            <td class="primary-cell price-cell">
                <span class="price-value">{self.format_price(twd_price)}</span>
                <br><span style="font-size: 0.8em; color: #666;">Thai Watsadu</span>
                <br><a href="{twd_url}" class="view-link" target="_blank">View Product</a>
            </td>
        """

        # Retailer cells
        for retailer in self.retailers:
            if retailer in matches_by_retailer:
                match = matches_by_retailer[retailer]
                competitor_product = match['product']
                competitor_price = competitor_product.get('current_price')
                competitor_url = competitor_product.get('url', '#')

                # Calculate price comparison
                comparison = self.calculate_price_comparison(twd_price, competitor_price)
                badge_html = self.generate_price_badge(comparison)

                row_html += f"""
            <td class="price-cell">
                <span class="price-value">{self.format_price(competitor_price)}</span>
                <br><a href="{competitor_url}" class="view-link" target="_blank">View</a>
                <br>{badge_html}
            </td>
                """
            else:
                # No match found
                row_html += """
            <td class="price-cell">
                <span class="not-available">Not found</span>
            </td>
                """

        row_html += "\n        </tr>"
        return row_html

    def generate_category_table(self, category: str, products: List[Dict[str, Any]]) -> str:
        """
        Generate complete table for a category.

        Args:
            category: Category name
            products: List of product matches in this category

        Returns:
            HTML string for category section with table
        """
        category_id = self.sanitize_category_id(category)

        # Generate table header
        header_cells = ['<th>Product Name</th>']
        header_cells.append(
            '<th class="primary">🏪 Thai Watsadu<br>(Base Reference)</th>'
        )

        for retailer in self.retailers:
            header_cells.append(f'<th>{retailer}</th>')

        header_html = '\n'.join(header_cells)

        # Generate product rows
        rows_html = []
        for product_match in products:
            rows_html.append(self.generate_product_row(product_match))

        rows_html_str = '\n'.join(rows_html)

        return f"""
        <div class="category" id="{category_id}">
            <h2>{category}</h2>
            <div class="comparison-table-wrapper">
                <table class="comparison-table">
                    <thead>
                        <tr>
                            {header_html}
                        </tr>
                    </thead>
                    <tbody>
                        {rows_html_str}
                    </tbody>
                </table>
            </div>
        </div>
        """

    def generate_report(self, data: List[Dict[str, Any]], title: str = "P2SPY Product Comparison Report") -> str:
        """
        Generate complete HTML report.

        Args:
            data: List of product match dictionaries
            title: Report title

        Returns:
            Complete HTML document string
        """
        self.log("Generating HTML report...")

        # Analyze data
        self.analyze_data(data)

        # Generate sections
        css = self.get_css_styles()
        header = self.generate_header(title)
        statistics = self.generate_statistics()
        toc = self.generate_table_of_contents()

        # Generate category tables
        category_tables = []
        for category, products in sorted(self.categories.items()):
            self.log(f"Generating table for category: {category} ({len(products)} products)")
            category_tables.append(self.generate_category_table(category, products))

        category_tables_html = '\n'.join(category_tables)

        # Assemble complete HTML
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>{css}</style>
</head>
<body>
    <div class="container">
        {header}
        {statistics}
        {toc}
        {category_tables_html}
    </div>
</body>
</html>
"""

        self.log("HTML report generation complete")
        return html

    def save_report(self, html: str, output_path: str):
        """
        Save HTML report to file.

        Args:
            html: HTML document string
            output_path: Path to save the HTML file
        """
        self.log(f"Saving report to {output_path}")

        # Ensure output directory exists
        output_dir = Path(output_path).parent
        output_dir.mkdir(parents=True, exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)

        file_size = Path(output_path).stat().st_size
        self.log(f"Report saved successfully ({file_size:,} bytes)")


def main():
    """Main entry point for the script."""
    parser = argparse.ArgumentParser(
        description='Generate HTML product comparison report from product matching data',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Generate report with default settings
  python3 apps/report/generate_html_report.py

  # Use custom input file
  python3 apps/report/generate_html_report.py --input custom_matches.json

  # Specify custom output path
  python3 apps/report/generate_html_report.py --output reports/comparison.html

  # Custom title with verbose output
  python3 apps/report/generate_html_report.py --title "Monthly Price Report" --verbose
        """
    )

    parser.add_argument(
        '--input',
        default='apps/output/product_matches.json',
        help='Path to product matches JSON file (default: apps/output/product_matches.json)'
    )

    parser.add_argument(
        '--thaiwatsadu',
        default='apps/product_master/thaiwatsadu_products.json',
        help='Path to all Thaiwatsadu products JSON file (default: apps/product_master/thaiwatsadu_products.json)'
    )

    parser.add_argument(
        '--output',
        default='apps/output/product_comparison_report.html',
        help='Path for generated HTML report (default: apps/output/product_comparison_report.html)'
    )

    parser.add_argument(
        '--title',
        default='P2SPY Product Comparison Report',
        help='Custom report title (default: "P2SPY Product Comparison Report")'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='Enable verbose logging'
    )

    args = parser.parse_args()

    try:
        # Create generator
        generator = HTMLReportGenerator(verbose=args.verbose)

        # Load matched products data
        matched_data = generator.load_product_data(args.input)

        # Load all Thaiwatsadu products
        all_thaiwatsadu_products = generator.load_all_thaiwatsadu_products(args.thaiwatsadu)

        # Merge to include all products (matched and unmatched)
        data = generator.merge_with_all_products(matched_data, all_thaiwatsadu_products)

        if not data:
            print("Error: No product data found", file=sys.stderr)
            sys.exit(1)

        # Generate report
        html = generator.generate_report(data, title=args.title)

        # Save report
        generator.save_report(html, args.output)

        print(f"✅ Report generated successfully: {args.output}")
        print(f"📊 Total products: {generator.total_products:,}")
        print(f"✓ Matched products: {generator.matched_products:,}")
        print(f"✗ Unmatched products: {generator.unmatched_products:,}")
        print(f"📁 Categories: {len(generator.categories)}")
        print(f"🏪 Retailers: {len(generator.retailers)}")

    except FileNotFoundError as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"❌ Error: Invalid JSON in input file - {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}", file=sys.stderr)
        if args.verbose:
            import traceback
            traceback.print_exc()
        sys.exit(1)


if __name__ == '__main__':
    main()
