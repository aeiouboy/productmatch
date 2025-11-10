#!/usr/bin/env python3
"""
Retailer Pattern Analysis

Analyzes retailer-specific patterns in product matching to determine if
retailer-specific algorithms would improve matching accuracy.

Usage:
    python3 apps/research/retailer_pattern_analysis.py --verbose
"""

import json
import argparse
from pathlib import Path
from collections import defaultdict
import statistics
from typing import Dict, List, Any

PROJECT_ROOT = Path(__file__).parent.parent.parent


def load_comparison_report():
    """Load comparison report with validation results"""
    report_path = PROJECT_ROOT / 'apps' / 'output' / 'comparison_report.json'
    with open(report_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_product_data(retailer_name: str):
    """Load product data for a specific retailer"""
    file_map = {
        'HomePro': 'homepro_products.json',
        'DoHome': 'dohome_products.json',
        'Boonthavorn': 'boonthavorn_products.json',
        'GlobalHouse': 'globalhouse_products.json',
        'MegaHome': 'megahome_products.json'
    }
    
    if retailer_name not in file_map:
        return []
    
    file_path = PROJECT_ROOT / 'apps' / 'product_master' / file_map[retailer_name]
    if not file_path.exists():
        return []
    
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def load_master_products():
    """Load Thai Watsadu master products"""
    file_path = PROJECT_ROOT / 'apps' / 'product_master' / 'thaiwatsadu_products.json'
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)


def analyze_retailer_metrics(report: Dict) -> Dict:
    """Extract and analyze per-retailer performance metrics"""
    results = {}
    
    for retailer, metrics in report['by_retailer'].items():
        tp = report['overall_metrics']['true_positives']
        fp = metrics['false_positives']
        fn = metrics['false_negatives']
        
        # Count true positives for this retailer
        retailer_tp = sum(1 for match in report.get('true_positives', []) 
                         if match.get('retailer') == retailer)
        
        # Calculate total expected (TP + FN)
        expected = retailer_tp + fn
        found = retailer_tp + fp
        
        results[retailer] = {
            'expected_matches': expected,
            'found_matches': found,
            'true_positives': retailer_tp,
            'false_positives': fp,
            'false_negatives': fn,
            'precision': (retailer_tp / found * 100) if found > 0 else 0,
            'recall': (retailer_tp / expected * 100) if expected > 0 else 0,
            'f1_score': metrics.get('f1_score', 0) * 100
        }
    
    return results


def analyze_naming_conventions(products: List[Dict], retailer: str) -> Dict:
    """Analyze product naming conventions for a retailer"""
    
    if not products:
        return {
            'total_products': 0,
            'avg_name_length': 0,
            'brand_prefix_pct': 0,
            'model_in_name_pct': 0,
            'has_brand_field': 0,
            'has_model_field': 0,
            'has_description': 0,
            'avg_description_length': 0,
            'category_populated': 0
        }
    
    name_lengths = []
    brand_prefix_count = 0
    model_in_name_count = 0
    has_brand = 0
    has_model = 0
    has_desc = 0
    desc_lengths = []
    has_category = 0
    
    for p in products:
        # Name analysis
        name = p.get('name', '')
        name_lengths.append(len(name))
        
        # Brand prefix check
        brand = p.get('brand', '')
        if brand and name.startswith(brand):
            brand_prefix_count += 1
        
        # Model in name check
        model = p.get('model', '')
        if model and model in name:
            model_in_name_count += 1
        
        # Field population
        if brand:
            has_brand += 1
        if model:
            has_model += 1
        
        desc = p.get('description', '')
        if desc:
            has_desc += 1
            desc_lengths.append(len(desc))
        
        if p.get('category'):
            has_category += 1
    
    total = len(products)
    
    return {
        'total_products': total,
        'avg_name_length': statistics.mean(name_lengths) if name_lengths else 0,
        'brand_prefix_pct': (brand_prefix_count / total * 100) if total > 0 else 0,
        'model_in_name_pct': (model_in_name_count / total * 100) if total > 0 else 0,
        'has_brand_field': (has_brand / total * 100) if total > 0 else 0,
        'has_model_field': (has_model / total * 100) if total > 0 else 0,
        'has_description': (has_desc / total * 100) if total > 0 else 0,
        'avg_description_length': statistics.mean(desc_lengths) if desc_lengths else 0,
        'category_populated': (has_category / total * 100) if total > 0 else 0
    }


def analyze_confidence_distribution(report: Dict, retailer: str) -> Dict:
    """Analyze confidence score distribution for true/false matches by retailer"""
    
    tp_scores = []
    fp_scores = []
    
    # True positives
    for match in report.get('true_positives', []):
        if match.get('retailer') == retailer:
            tp_scores.append(match.get('confidence', 0))
    
    # False positives
    for match in report.get('false_positives', []):
        if match.get('retailer') == retailer:
            tp_scores.append(match.get('confidence', 0))
    
    return {
        'true_positive_scores': {
            'count': len(tp_scores),
            'mean': statistics.mean(tp_scores) if tp_scores else 0,
            'median': statistics.median(tp_scores) if tp_scores else 0,
            'min': min(tp_scores) if tp_scores else 0,
            'max': max(tp_scores) if tp_scores else 0
        },
        'false_positive_scores': {
            'count': len(fp_scores),
            'mean': statistics.mean(fp_scores) if fp_scores else 0,
            'median': statistics.median(fp_scores) if fp_scores else 0,
            'min': min(fp_scores) if fp_scores else 0,
            'max': max(fp_scores) if fp_scores else 0
        }
    }


def extract_mismatch_samples(report: Dict, retailer: str, max_samples: int = 10) -> Dict:
    """Extract sample mismatches for pattern analysis"""
    
    false_positives = []
    false_negatives = []
    
    # False positives (wrong matches)
    for fp in report.get('false_positives', []):
        if fp.get('retailer') == retailer and len(false_positives) < max_samples:
            false_positives.append({
                'master_name': fp.get('thaiwatsadu_product_name', 'N/A'),
                'matched_name': fp.get('actual_match', {}).get('product', {}).get('name', 'N/A'),
                'confidence': fp.get('confidence', 0),
                'expected_url': fp.get('expected_urls', ['N/A'])[0] if fp.get('expected_urls') else 'N/A',
                'actual_url': fp.get('actual_url', 'N/A')
            })
    
    # False negatives (missed matches)
    for fn in report.get('false_negatives', []):
        if fn.get('retailer') == retailer and len(false_negatives) < max_samples:
            false_negatives.append({
                'master_name': fn.get('thaiwatsadu_product_name', 'N/A'),
                'expected_url': fn.get('expected_url', 'N/A'),
                'reason': fn.get('reason', 'unknown')
            })
    
    return {
        'false_positives': false_positives,
        'false_negatives': false_negatives
    }


def main():
    parser = argparse.ArgumentParser(description='Analyze retailer-specific matching patterns')
    parser.add_argument('--verbose', action='store_true', help='Print detailed output')
    parser.add_argument('--output', default='docs/research/retailer_pattern_analysis.json',
                       help='Output JSON file path')
    args = parser.parse_args()
    
    print("Loading comparison report...")
    report = load_comparison_report()
    
    print("Loading product data...")
    master_products = load_master_products()
    
    # Active retailers with product data
    active_retailers = ['HomePro', 'DoHome', 'Boonthavorn', 'GlobalHouse', 'MegaHome']
    
    results = {
        'generated_at': report.get('generated_at'),
        'overall_metrics': report.get('overall_metrics'),
        'retailer_analysis': {}
    }
    
    for retailer in active_retailers:
        if args.verbose:
            print(f"\n=== Analyzing {retailer} ===")
        
        # Load retailer products
        retailer_products = load_product_data(retailer)
        
        # Analyze metrics
        metrics = analyze_retailer_metrics(report)[retailer]
        
        # Analyze naming conventions
        naming = analyze_naming_conventions(retailer_products, retailer)
        
        # Analyze confidence distribution
        confidence = analyze_confidence_distribution(report, retailer)
        
        # Extract sample mismatches
        samples = extract_mismatch_samples(report, retailer, max_samples=5)
        
        results['retailer_analysis'][retailer] = {
            'metrics': metrics,
            'naming_conventions': naming,
            'confidence_distribution': confidence,
            'mismatch_samples': samples
        }
        
        if args.verbose:
            print(f"  Products: {naming['total_products']}")
            print(f"  F1 Score: {metrics['f1_score']:.2f}%")
            print(f"  Precision: {metrics['precision']:.2f}%")
            print(f"  Recall: {metrics['recall']:.2f}%")
            print(f"  False Positives: {metrics['false_positives']}")
            print(f"  False Negatives: {metrics['false_negatives']}")
            print(f"  Avg Name Length: {naming['avg_name_length']:.1f} chars")
            print(f"  Brand Field: {naming['has_brand_field']:.1f}% populated")
            print(f"  Model Field: {naming['has_model_field']:.1f}% populated")
    
    # Save results
    output_path = PROJECT_ROOT / args.output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    
    if args.verbose:
        print(f"\n✓ Analysis complete. Results saved to: {output_path}")
    else:
        print(f"Analysis complete: {output_path}")


if __name__ == '__main__':
    main()
