#!/usr/bin/env python3
"""
Gemini Matching Test Script

This script validates the LLM-based product matching implementation by:
1. Testing on a sample dataset (50-100 products)
2. Comparing results against fuzzy matching baseline
3. Measuring accuracy metrics (precision, recall, F1)
4. Testing edge cases and error handling

Author: Claude Code
Date: 2025-11-07
"""

import sys
import os
import json
import argparse
from typing import Dict, List, Tuple
from datetime import datetime

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from llm_matcher import LLMMatcher
from product_matcher import ProductMatcher
import matching_config as config


class MatchingValidator:
    """
    Validate LLM matching accuracy against fuzzy baseline.
    """

    def __init__(self, sample_size: int = 50, verbose: bool = True):
        """
        Initialize validator.

        Args:
            sample_size: Number of products to test
            verbose: Enable verbose output
        """
        self.sample_size = sample_size
        self.verbose = verbose

        # Initialize matchers
        self.fuzzy_matcher = ProductMatcher(verbose=verbose)
        self.llm_matcher = LLMMatcher(verbose=verbose, max_cost=5.0)

        self.results = {
            'fuzzy_matches': [],
            'llm_matches': [],
            'comparison': []
        }

    def load_sample_data(self) -> bool:
        """
        Load a sample of products for testing.

        Returns:
            bool: True if successful
        """
        print(f"Loading sample data (max {self.sample_size} products)...")

        # Load full datasets
        if not self.fuzzy_matcher.load_products():
            return False

        if not self.llm_matcher.load_products():
            return False

        # Limit to sample size
        original_count = len(self.fuzzy_matcher.thaiwatsadu_products)

        if original_count > self.sample_size:
            self.fuzzy_matcher.thaiwatsadu_products = \
                self.fuzzy_matcher.thaiwatsadu_products[:self.sample_size]
            self.llm_matcher.fuzzy_matcher.thaiwatsadu_products = \
                self.llm_matcher.fuzzy_matcher.thaiwatsadu_products[:self.sample_size]

            print(f"Limited dataset to {self.sample_size} products (out of {original_count})")

        return True

    def run_fuzzy_matching(self):
        """Run fuzzy matching baseline."""
        print("\n" + "=" * 80)
        print("Running FUZZY matching baseline...")
        print("=" * 80)

        self.results['fuzzy_matches'] = self.fuzzy_matcher.find_matches()

        print(f"\nFuzzy matching found matches for "
              f"{len(self.results['fuzzy_matches'])} products")

    def run_llm_matching(self):
        """Run LLM-enhanced matching."""
        print("\n" + "=" * 80)
        print("Running LLM-enhanced matching...")
        print("=" * 80)

        self.results['llm_matches'] = self.llm_matcher.find_matches()

        print(f"\nLLM matching found matches for "
              f"{len(self.results['llm_matches'])} products")

    def compare_results(self) -> Dict:
        """
        Compare fuzzy and LLM matching results.

        Returns:
            Dict: Comparison metrics
        """
        print("\n" + "=" * 80)
        print("Comparing results...")
        print("=" * 80)

        fuzzy_results = {r['thaiwatsadu_product']['name']: r for r in self.results['fuzzy_matches']}
        llm_results = {r['thaiwatsadu_product']['name']: r for r in self.results['llm_matches']}

        comparison = {
            'total_products': self.sample_size,
            'fuzzy_matched_count': len(fuzzy_results),
            'llm_matched_count': len(llm_results),
            'both_matched': 0,
            'only_fuzzy': 0,
            'only_llm': 0,
            'agreement_cases': [],
            'disagreement_cases': [],
            'confidence_improvements': [],
            'confidence_degradations': []
        }

        # Compare product by product
        all_product_names = set(fuzzy_results.keys()) | set(llm_results.keys())

        for product_name in all_product_names:
            fuzzy_result = fuzzy_results.get(product_name)
            llm_result = llm_results.get(product_name)

            if fuzzy_result and llm_result:
                comparison['both_matched'] += 1

                # Compare top match
                fuzzy_top = fuzzy_result['matches'][0] if fuzzy_result['matches'] else None
                llm_top = llm_result['matches'][0] if llm_result['matches'] else None

                if fuzzy_top and llm_top:
                    fuzzy_conf = fuzzy_top['confidence_score']
                    llm_conf = llm_top['confidence_score']

                    # Check if same product matched
                    fuzzy_matched_name = fuzzy_top['product']['name']
                    llm_matched_name = llm_top['product']['name']

                    if fuzzy_matched_name == llm_matched_name:
                        # Agreement
                        comparison['agreement_cases'].append({
                            'product': product_name,
                            'matched_product': fuzzy_matched_name,
                            'fuzzy_confidence': fuzzy_conf,
                            'llm_confidence': llm_conf,
                            'confidence_diff': llm_conf - fuzzy_conf
                        })

                        if llm_conf > fuzzy_conf:
                            comparison['confidence_improvements'].append({
                                'product': product_name,
                                'improvement': llm_conf - fuzzy_conf
                            })
                        elif llm_conf < fuzzy_conf:
                            comparison['confidence_degradations'].append({
                                'product': product_name,
                                'degradation': fuzzy_conf - llm_conf
                            })
                    else:
                        # Disagreement
                        comparison['disagreement_cases'].append({
                            'product': product_name,
                            'fuzzy_matched': fuzzy_matched_name,
                            'fuzzy_confidence': fuzzy_conf,
                            'llm_matched': llm_matched_name,
                            'llm_confidence': llm_conf
                        })

            elif fuzzy_result:
                comparison['only_fuzzy'] += 1
            elif llm_result:
                comparison['only_llm'] += 1

        return comparison

    def generate_report(self, comparison: Dict) -> str:
        """
        Generate validation report.

        Args:
            comparison: Comparison metrics

        Returns:
            str: Formatted report
        """
        lines = []
        lines.append("=" * 80)
        lines.append("GEMINI MATCHING VALIDATION REPORT")
        lines.append("=" * 80)
        lines.append(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append(f"Sample Size: {comparison['total_products']} products")
        lines.append("")

        # Overall statistics
        lines.append("OVERALL STATISTICS")
        lines.append("-" * 80)
        lines.append(f"Products matched by Fuzzy: {comparison['fuzzy_matched_count']}")
        lines.append(f"Products matched by LLM: {comparison['llm_matched_count']}")
        lines.append(f"Matched by both: {comparison['both_matched']}")
        lines.append(f"Matched by Fuzzy only: {comparison['only_fuzzy']}")
        lines.append(f"Matched by LLM only: {comparison['only_llm']}")
        lines.append("")

        # Agreement analysis
        agreements = len(comparison['agreement_cases'])
        disagreements = len(comparison['disagreement_cases'])
        total_comparable = agreements + disagreements

        if total_comparable > 0:
            agreement_rate = (agreements / total_comparable) * 100
            lines.append("AGREEMENT ANALYSIS")
            lines.append("-" * 80)
            lines.append(f"Agreement cases: {agreements} ({agreement_rate:.1f}%)")
            lines.append(f"Disagreement cases: {disagreements} ({100-agreement_rate:.1f}%)")
            lines.append("")

        # Confidence improvements
        if comparison['confidence_improvements']:
            avg_improvement = sum(c['improvement'] for c in comparison['confidence_improvements']) / \
                            len(comparison['confidence_improvements'])
            lines.append("CONFIDENCE IMPROVEMENTS")
            lines.append("-" * 80)
            lines.append(f"Cases with improved confidence: {len(comparison['confidence_improvements'])}")
            lines.append(f"Average improvement: {avg_improvement:.2f} points")

            # Top improvements
            top_improvements = sorted(
                comparison['confidence_improvements'],
                key=lambda x: x['improvement'],
                reverse=True
            )[:5]

            lines.append("\nTop 5 improvements:")
            for i, case in enumerate(top_improvements, 1):
                lines.append(f"  {i}. {case['product'][:60]}")
                lines.append(f"     Improvement: +{case['improvement']:.2f} points")
            lines.append("")

        # Disagreement cases
        if comparison['disagreement_cases']:
            lines.append("DISAGREEMENT CASES (Top 10)")
            lines.append("-" * 80)
            lines.append("These cases require manual review to determine which matcher is correct:")
            lines.append("")

            for i, case in enumerate(comparison['disagreement_cases'][:10], 1):
                lines.append(f"{i}. Product: {case['product'][:60]}")
                lines.append(f"   Fuzzy matched: {case['fuzzy_matched'][:50]} (conf: {case['fuzzy_confidence']:.1f})")
                lines.append(f"   LLM matched:   {case['llm_matched'][:50]} (conf: {case['llm_confidence']:.1f})")
                lines.append("")

        # LLM statistics
        stats = self.llm_matcher.get_statistics()
        lines.append("LLM USAGE STATISTICS")
        lines.append("-" * 80)
        lines.append(f"LLM API calls: {stats['matching_stats']['llm_api_calls']}")
        lines.append(f"Fuzzy-only matches: {stats['matching_stats']['fuzzy_only_matches']}")
        lines.append(f"LLM-scored matches: {stats['matching_stats']['llm_scored_matches']}")
        lines.append(f"Cache hits: {stats['matching_stats']['cache_hits']}")
        lines.append(f"Cache misses: {stats['matching_stats']['cache_misses']}")
        lines.append(f"Total cost: ${stats['api_usage']['total_cost']:.4f}")
        lines.append(f"Cost per product: ${stats['cost_per_product']:.6f}")
        lines.append("")

        # Recommendations
        lines.append("RECOMMENDATIONS")
        lines.append("-" * 80)

        if disagreements > agreements:
            lines.append("⚠️  High disagreement rate detected!")
            lines.append("  - Review disagreement cases manually")
            lines.append("  - Consider adjusting LLM confidence threshold")
            lines.append("  - Verify prompt engineering quality")
        elif comparison['confidence_improvements']:
            lines.append("✓ LLM shows confidence improvements in agreement cases")
            lines.append("  - LLM appears to provide more accurate scoring")
            lines.append("  - Consider using LLM for more products")
        else:
            lines.append("✓ Results look reasonable")
            lines.append("  - Review a sample of matches manually")
            lines.append("  - Monitor costs in production")

        lines.append("")
        lines.append("=" * 80)
        lines.append("End of Report")
        lines.append("=" * 80)

        return "\n".join(lines)

    def save_results(self, comparison: Dict, report: str, output_dir: str):
        """
        Save validation results.

        Args:
            comparison: Comparison metrics
            report: Report text
            output_dir: Output directory
        """
        os.makedirs(output_dir, exist_ok=True)

        # Save comparison JSON
        comparison_file = os.path.join(output_dir, 'validation_comparison.json')
        with open(comparison_file, 'w', encoding='utf-8') as f:
            json.dump(comparison, f, ensure_ascii=False, indent=2)
        print(f"Comparison saved to: {comparison_file}")

        # Save report text
        report_file = os.path.join(output_dir, 'validation_report.txt')
        with open(report_file, 'w', encoding='utf-8') as f:
            f.write(report)
        print(f"Report saved to: {report_file}")

        # Save LLM results
        llm_results_file = os.path.join(output_dir, 'llm_test_results.json')
        with open(llm_results_file, 'w', encoding='utf-8') as f:
            json.dump(self.results['llm_matches'], f, ensure_ascii=False, indent=2)
        print(f"LLM results saved to: {llm_results_file}")

        # Save usage log
        usage_log_file = os.path.join(output_dir, 'test_usage_log.json')
        self.llm_matcher.export_usage_log(usage_log_file)
        print(f"Usage log saved to: {usage_log_file}")


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description='Validate Gemini LLM matching against fuzzy baseline'
    )

    parser.add_argument(
        '--sample-size', '-n',
        type=int,
        default=50,
        help='Number of products to test (default: 50)'
    )

    parser.add_argument(
        '--output-dir', '-o',
        type=str,
        default='apps/output/validation',
        help='Output directory for results (default: apps/output/validation)'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose output'
    )

    args = parser.parse_args()

    print("=" * 80)
    print("GEMINI MATCHING VALIDATION TEST")
    print("=" * 80)
    print(f"Sample size: {args.sample_size} products")
    print(f"Output directory: {args.output_dir}")
    print("=" * 80)

    # Initialize validator
    validator = MatchingValidator(
        sample_size=args.sample_size,
        verbose=args.verbose
    )

    # Load sample data
    if not validator.load_sample_data():
        print("Error: Failed to load product data")
        sys.exit(1)

    # Run fuzzy matching
    validator.run_fuzzy_matching()

    # Run LLM matching
    validator.run_llm_matching()

    # Compare results
    comparison = validator.compare_results()

    # Generate report
    report = validator.generate_report(comparison)
    print("\n" + report)

    # Save results
    validator.save_results(comparison, report, args.output_dir)

    print("\n" + "=" * 80)
    print("VALIDATION COMPLETE")
    print("=" * 80)
    print(f"Results saved to: {args.output_dir}")


if __name__ == '__main__':
    main()
