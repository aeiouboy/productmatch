#!/usr/bin/env python3
"""
Unit Analysis Script

Systematically analyzes all unit variations across product catalogs.
Extracts numeric + unit patterns, generates frequency distributions,
and identifies normalization gaps.

Usage:
    python3 apps/analyze_units.py --verbose
    python3 apps/analyze_units.py --output apps/output/unit_analysis.json
"""

import json
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Tuple, Any
import argparse


# Regex pattern to match numeric value + unit
# Matches: number (with optional decimal) followed by unit characters
UNIT_PATTERN = re.compile(
    r'\d+(?:\.\d+)?\s*([ก-๙a-zA-Z\.°×*xX]+)',
    re.UNICODE
)

# Thai character ranges for categorization
THAI_CHARS = re.compile(r'[ก-๙]')

# Unit categories (for classification)
LENGTH_UNITS = {
    'นิ้ว', 'inch', 'in', 'IN', 'In',
    'ซม', 'ซม.', 'cm', 'CM', 'CM.', 'Cm',
    'มม', 'มม.', 'mm', 'MM', 'MM.', 'Mm',
    'เมตร', 'ม', 'ม.', 'm', 'M', 'เม',
    'ฟุต', 'ft', 'feet', 'FT', 'Ft',
    'km', 'KM', 'กม', 'กม.',
}

WEIGHT_UNITS = {
    'กก', 'กก.', 'กิโลกรัม', 'kg', 'KG', 'Kg', 'kG',
    'กรัม', 'กร', 'ก.', 'g', 'G', 'gr', 'GR', 'Gr',
    'ตัน', 'ton', 'Ton', 'TON',
}

VOLUME_UNITS = {
    'ลิตร', 'ล', 'ล.', 'L', 'l', 'litre', 'liter',
    'มล', 'มล.', 'ml', 'ML', 'Ml', 'mL',
    'แกลลอน', 'แกลอน', 'gal', 'gallon', 'GAL',
    'ซีซี', 'cc', 'CC', 'Cc',
}

ELECTRICAL_UNITS = {
    'โวลต์', 'V', 'v', 'volt', 'VOLT', 'Volt',
    'แอมป์', 'A', 'a', 'amp', 'AMP', 'Amp', 'Ah', 'ah', 'AH',
    'วัตต์', 'W', 'w', 'watt', 'WATT', 'Watt',
    'กิโลวัตต์', 'kW', 'KW', 'kw', 'Kw',
    'BTU', 'btu', 'Btu', 'บีทียู',
    'ลูเมน', 'lm', 'lumen', 'LM', 'Lumen',
    'Hz', 'hz', 'HZ', 'เฮิร์ตซ์',
}

OTHER_UNITS = {
    'องศา', 'องศาเซลเซียส', '°C', 'C', 'c', 'celsius',
    'บาร์', 'bar', 'Bar', 'BAR',
    'แรงม้า', 'HP', 'hp', 'Hp', 'horsepower',
    'GSM', 'gsm', 'Gsm',
    'Sqmm', 'Sqmm.', 'sqmm', 'sq.mm', 'SQ.MM', 'ตร.มม',
    'x', 'X', '×', '*',  # Dimension separators
}


def load_product_catalogs(product_dir: Path) -> List[Dict[str, Any]]:
    """Load all product catalogs from JSON files."""
    all_products = []
    catalog_files = [
        'thaiwatsadu_products.json',
        'homepro_products.json',
        'dohome_products.json',
        'boonthavorn_products.json',
        'globalhouse_products.json',
        'megahome_products.json',
    ]

    for filename in catalog_files:
        filepath = product_dir / filename
        if filepath.exists():
            with open(filepath, 'r', encoding='utf-8') as f:
                products = json.load(f)
                all_products.extend(products)
                print(f"Loaded {len(products)} products from {filename}")

    return all_products


def extract_units(text: str) -> List[str]:
    """Extract all unit patterns from text."""
    if not text:
        return []

    matches = UNIT_PATTERN.findall(text)
    return [match.strip() for match in matches if match.strip()]


def categorize_unit(unit: str) -> str:
    """Categorize a unit into length/weight/volume/electrical/other."""
    if unit in LENGTH_UNITS:
        return 'length'
    elif unit in WEIGHT_UNITS:
        return 'weight'
    elif unit in VOLUME_UNITS:
        return 'volume'
    elif unit in ELECTRICAL_UNITS:
        return 'electrical'
    elif unit in OTHER_UNITS:
        return 'other'
    else:
        # Try to infer from content
        if THAI_CHARS.search(unit):
            return 'thai_unknown'
        return 'unknown'


def analyze_units(products: List[Dict[str, Any]], verbose: bool = False) -> Dict[str, Any]:
    """Analyze unit variations across all products."""
    unit_counter = Counter()
    category_counter = Counter()
    unit_to_category = {}
    unit_examples = defaultdict(list)

    total_products = len(products)
    products_with_units = 0

    for product in products:
        name = product.get('name', '')
        description = product.get('description', '')

        # Extract units from both name and description
        units_in_name = extract_units(name)
        units_in_desc = extract_units(description)

        all_units = units_in_name + units_in_desc

        if all_units:
            products_with_units += 1

        for unit in all_units:
            unit_counter[unit] += 1

            # Categorize and track
            if unit not in unit_to_category:
                category = categorize_unit(unit)
                unit_to_category[unit] = category
                category_counter[category] += 1

            # Store example (limit to 3 per unit)
            if len(unit_examples[unit]) < 3:
                unit_examples[unit].append({
                    'product_name': name,
                    'retailer': product.get('retailer', 'unknown')
                })

    # Generate statistics
    total_units = sum(unit_counter.values())
    unique_units = len(unit_counter)

    # Top units
    top_100_units = unit_counter.most_common(100)

    # Category breakdown
    category_stats = {
        category: {
            'count': count,
            'percentage': round(count / total_units * 100, 2) if total_units > 0 else 0
        }
        for category, count in category_counter.items()
    }

    # Coverage analysis
    top_50_coverage = sum(count for _, count in unit_counter.most_common(50))
    top_50_percentage = round(top_50_coverage / total_units * 100, 2) if total_units > 0 else 0

    results = {
        'summary': {
            'total_products': total_products,
            'products_with_units': products_with_units,
            'products_with_units_percentage': round(products_with_units / total_products * 100, 2),
            'total_unit_occurrences': total_units,
            'unique_units': unique_units,
            'top_50_coverage_percentage': top_50_percentage,
        },
        'category_breakdown': category_stats,
        'top_100_units': [
            {
                'unit': unit,
                'count': count,
                'percentage': round(count / total_units * 100, 2),
                'category': unit_to_category.get(unit, 'unknown'),
                'examples': unit_examples[unit][:2]  # First 2 examples
            }
            for unit, count in top_100_units
        ],
        'all_units': {
            unit: {
                'count': count,
                'category': unit_to_category.get(unit, 'unknown')
            }
            for unit, count in unit_counter.items()
        }
    }

    if verbose:
        print("\n" + "="*80)
        print("UNIT ANALYSIS SUMMARY")
        print("="*80)
        print(f"\nTotal Products: {total_products:,}")
        print(f"Products with Units: {products_with_units:,} ({results['summary']['products_with_units_percentage']}%)")
        print(f"Total Unit Occurrences: {total_units:,}")
        print(f"Unique Units Found: {unique_units:,}")
        print(f"Top 50 Coverage: {top_50_percentage}%")

        print("\n" + "-"*80)
        print("CATEGORY BREAKDOWN")
        print("-"*80)
        for category, stats in sorted(category_stats.items(), key=lambda x: x[1]['count'], reverse=True):
            print(f"{category:20s}: {stats['count']:6,} ({stats['percentage']:5.2f}%)")

        print("\n" + "-"*80)
        print("TOP 20 MOST COMMON UNITS")
        print("-"*80)
        print(f"{'Rank':<5} {'Unit':<20} {'Count':<10} {'%':<8} {'Category':<15}")
        print("-"*80)
        for i, item in enumerate(results['top_100_units'][:20], 1):
            print(f"{i:<5} {item['unit']:<20} {item['count']:<10,} {item['percentage']:<8.2f} {item['category']:<15}")

    return results


def main():
    """Main execution function."""
    parser = argparse.ArgumentParser(description='Analyze unit variations across product catalogs')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    parser.add_argument('--output', '-o', type=str, default='apps/output/unit_analysis.json',
                       help='Output JSON file path')
    args = parser.parse_args()

    # Setup paths
    project_root = Path(__file__).parent.parent
    product_dir = project_root / 'apps' / 'product_master'
    output_path = project_root / args.output

    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)

    print("Loading product catalogs...")
    products = load_product_catalogs(product_dir)

    print(f"\nAnalyzing units from {len(products):,} products...")
    results = analyze_units(products, verbose=args.verbose)

    # Save results
    print(f"\nSaving analysis to {output_path}...")
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)

    print(f"\n✓ Analysis complete! Results saved to {output_path}")
    print(f"  - Found {results['summary']['unique_units']} unique units")
    print(f"  - Total {results['summary']['total_unit_occurrences']:,} occurrences")
    print(f"  - Top 50 units cover {results['summary']['top_50_coverage_percentage']}% of all occurrences")


if __name__ == '__main__':
    main()
