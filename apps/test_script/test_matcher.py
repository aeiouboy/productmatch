#!/usr/bin/env python3
"""
Product Matching Validation Test Script

This script validates the product matching algorithm against known answer data,
comparing matched products using product_key as the primary identifier and
generating accuracy metrics and detailed comparison reports.

Usage:
    python3 apps/test_matcher.py [options]

Examples:
    # Run with default settings
    python3 apps/test_matcher.py

    # Run with verbose output
    python3 apps/test_matcher.py --verbose

    # Run with custom confidence threshold
    python3 apps/test_matcher.py --threshold 60

    # Run for specific retailers only
    python3 apps/test_matcher.py --retailers HomePro DoHome

Author: Claude Code
Date: 2025-11-07
"""

import json
import os
import argparse
import sys
from typing import Dict, List, Set, Tuple, Any, Optional
from datetime import datetime
from collections import defaultdict, Counter

# Import the product matcher
from product_matcher import ProductMatcher
import matching_config as config


class ProductMatcherValidator:
    """
    Validation class for testing product matching algorithm against answer data.
    """

    def __init__(self, confidence_threshold: Optional[float] = None,
                 retailers: Optional[List[str]] = None,
                 verbose: bool = False):
        """
        Initialize the validator.

        Args:
            confidence_threshold: Minimum confidence score for matches (0-100)
            retailers: List of retailer names to validate against (None = all)
            verbose: Enable verbose logging
        """
        self.threshold = confidence_threshold or config.MINIMUM_CONFIDENCE_THRESHOLD
        self.retailers = retailers or config.RETAILERS
        self.verbose = verbose

        # Data structures
        self.test_answers = []
        self.thaiwatsadu_products = []
        self.competitor_products = {}

        # Mapping structures
        self.tw_products_by_key = {}  # Map product_key to Thai Watsadu product
        self.test_answers_by_tw_key = {}  # Map Thai Watsadu product_key to expected matches

        # Results
        self.matching_results = []
        self.validation_metrics = {}

        self._log(f"Initialized ProductMatcherValidator with threshold={self.threshold}%")

    def _log(self, message: str, level: str = "INFO"):
        """Log a message if verbose mode is enabled."""
        if self.verbose or level in ["ERROR", "WARNING"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {level}: {message}")

    def load_test_answers(self) -> bool:
        """
        Load test answer data from JSON file.

        Returns:
            bool: True if loading was successful, False otherwise
        """
        try:
            test_answer_path = 'apps/test_awnser/test_awnser.json'
            self._log(f"Loading test answers from {test_answer_path}...")

            with open(test_answer_path, 'r', encoding='utf-8') as f:
                self.test_answers = json.load(f)

            self._log(f"Loaded {len(self.test_answers)} test answer records")

            # Analyze retailer distribution
            retailer_counts = Counter([r.get('retailer', 'unknown') for r in self.test_answers])
            self._log(f"Retailer distribution in test answers:")
            for retailer, count in sorted(retailer_counts.items()):
                self._log(f"  {retailer}: {count}")

            return True

        except FileNotFoundError as e:
            self._log(f"Error: Test answer file not found: {e}", "ERROR")
            return False
        except json.JSONDecodeError as e:
            self._log(f"Error: Invalid JSON in test answer file: {e}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Error loading test answers: {e}", "ERROR")
            return False

    def load_products(self) -> bool:
        """
        Load product data from JSON files.

        Returns:
            bool: True if loading was successful, False otherwise
        """
        try:
            # Load Thai Watsadu products
            self._log("Loading Thai Watsadu products...")
            with open(config.FILE_PATHS['thaiwatsadu'], 'r', encoding='utf-8') as f:
                self.thaiwatsadu_products = json.load(f)
            self._log(f"Loaded {len(self.thaiwatsadu_products)} Thai Watsadu products")

            # Create lookup dictionary by product_key
            self.tw_products_by_key = {
                p.get('product_key'): p for p in self.thaiwatsadu_products
            }

            # Load competitor products
            for retailer in self.retailers:
                retailer_key = retailer.lower().replace(' ', '')
                if retailer_key in config.FILE_PATHS:
                    self._log(f"Loading {retailer} products...")
                    with open(config.FILE_PATHS[retailer_key], 'r', encoding='utf-8') as f:
                        products = json.load(f)
                        self.competitor_products[retailer] = products
                        self._log(f"Loaded {len(products)} {retailer} products")
                else:
                    self._log(f"Warning: No file path configured for {retailer}", "WARNING")

            return True

        except FileNotFoundError as e:
            self._log(f"Error: Product file not found: {e}", "ERROR")
            return False
        except json.JSONDecodeError as e:
            self._log(f"Error: Invalid JSON in product file: {e}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Error loading products: {e}", "ERROR")
            return False

    def map_test_answer_to_product(self, test_answer: Dict) -> Optional[Dict]:
        """
        Map test answer format to internal product format.

        Args:
            test_answer: Test answer record

        Returns:
            Dict: Mapped product or None if invalid
        """
        # Test answer uses 'product_name' field, our system uses 'name'
        # Test answer uses product_key as the product name, while our system uses hashed keys
        return {
            'name': test_answer.get('product_name', ''),
            'product_key': test_answer.get('product_key', ''),
            'retailer': test_answer.get('retailer', ''),
            'url': test_answer.get('url', ''),
            'current_price': test_answer.get('current_price'),
            'original_price': test_answer.get('original_price'),
            'brand': test_answer.get('brand', ''),
            'sku': test_answer.get('sku', ''),
            'category': test_answer.get('category', ''),
        }

    def build_expected_matches(self) -> Dict[str, List[Dict]]:
        """
        Build expected matches from test answer data.
        Groups competitor products by Thai Watsadu product_key.

        Returns:
            Dict: Mapping from Thai Watsadu product_key to list of expected competitor matches
        """
        self._log("Building expected matches from test answers...")

        expected_matches = defaultdict(list)
        tw_products_in_test = set()

        # Group test answers by product_key
        # Each unique product_key represents a product group
        # ThaiWatsadu entries show the source product
        # Other retailer entries show expected matches

        for answer in self.test_answers:
            product_key = answer.get('product_key', '')
            retailer = answer.get('retailer', '')

            if not product_key:
                continue

            if retailer == 'ThaiWatsadu':
                tw_products_in_test.add(product_key)
            else:
                # This is a competitor product that should match the Thai Watsadu product with same product_key
                expected_matches[product_key].append({
                    'retailer': retailer,
                    'product': self.map_test_answer_to_product(answer),
                    'product_key': product_key
                })

        self._log(f"Found {len(tw_products_in_test)} Thai Watsadu products in test answers")
        self._log(f"Built expected matches for {len(expected_matches)} products")

        # Count total expected matches
        total_expected = sum(len(matches) for matches in expected_matches.values())
        self._log(f"Total expected matches: {total_expected}")

        return expected_matches

    def filter_test_answers_by_tw_products(self, expected_matches: Dict) -> Dict[str, List[Dict]]:
        """
        Filter expected matches to only include Thai Watsadu products in our product master.

        Args:
            expected_matches: Expected matches from test answers

        Returns:
            Dict: Filtered expected matches
        """
        self._log("Filtering test answers to Thai Watsadu products in product master...")

        # In test answers, product_key is the product name (Thai text)
        # In our product master, product_key is a hashed identifier
        # We need to match by product name or SKU from the test answer

        # Build a lookup of Thai Watsadu products by name and SKU
        tw_by_name = {}
        tw_by_sku = {}

        for tw_product in self.thaiwatsadu_products:
            name = tw_product.get('name', '')
            sku = tw_product.get('sku', '')
            product_key = tw_product.get('product_key', '')

            if name:
                tw_by_name[name] = product_key
            if sku:
                tw_by_sku[sku] = product_key

        # Map test answer product_key (product name) to our product_key
        filtered_matches = {}
        unmapped_count = 0

        for test_product_key, matches in expected_matches.items():
            # Try to find our product_key by matching the test product_key (which is a name)
            our_product_key = None

            # First try exact name match
            if test_product_key in tw_by_name:
                our_product_key = tw_by_name[test_product_key]
            else:
                # Try to find by SKU from the test answers for this product_key
                # Get the Thai Watsadu entry from test answers
                tw_test_answer = next(
                    (a for a in self.test_answers
                     if a.get('product_key') == test_product_key and a.get('retailer') == 'ThaiWatsadu'),
                    None
                )

                if tw_test_answer:
                    sku = tw_test_answer.get('sku', '')
                    if sku and sku in tw_by_sku:
                        our_product_key = tw_by_sku[sku]

            if our_product_key:
                # Store matches using our product_key
                filtered_matches[our_product_key] = matches
            else:
                unmapped_count += 1

        self._log(f"Mapped {len(filtered_matches)} products from test answers to product master")
        self._log(f"Excluded {unmapped_count} products not found in Thai Watsadu product master")

        return filtered_matches

    def run_matching(self) -> List[Dict]:
        """
        Run the product matching algorithm.

        Returns:
            List[Dict]: Matching results
        """
        self._log("Running product matching algorithm...")

        matcher = ProductMatcher(
            confidence_threshold=self.threshold,
            retailers=self.retailers,
            verbose=self.verbose
        )

        # Set the products directly since we already loaded them
        matcher.thaiwatsadu_products = self.thaiwatsadu_products
        matcher.competitor_products = self.competitor_products

        # Run matching
        matches = matcher.find_matches()

        self._log(f"Matching complete! Found matches for {len(matches)} products")

        return matches

    def compare_matches(self, actual_matches: List[Dict],
                       expected_matches: Dict[str, List[Dict]]) -> Dict:
        """
        Compare actual matching results with expected matches.

        Args:
            actual_matches: Actual matches from our algorithm
            expected_matches: Expected matches from test answers

        Returns:
            Dict: Validation results with metrics
        """
        self._log("Comparing actual matches with expected matches...")

        true_positives = []  # Correctly matched
        false_positives = []  # Incorrectly matched
        false_negatives = []  # Missed matches

        # Build lookup of actual matches by product_key and retailer
        actual_by_key_retailer = defaultdict(lambda: defaultdict(list))

        for match_result in actual_matches:
            tw_product = match_result['thaiwatsadu_product']
            tw_key = tw_product.get('product_key', '')

            for match in match_result['matches']:
                retailer = match['retailer']
                actual_by_key_retailer[tw_key][retailer].append(match)

        # Compare with expected matches
        all_tw_keys = set(expected_matches.keys()) | set(actual_by_key_retailer.keys())

        for tw_key in all_tw_keys:
            expected = expected_matches.get(tw_key, [])
            actual_retailers = actual_by_key_retailer.get(tw_key, {})

            # Build set of expected retailers
            expected_by_retailer = defaultdict(list)
            for exp_match in expected:
                retailer = exp_match['retailer']
                expected_by_retailer[retailer].append(exp_match)

            # Get Thai Watsadu product info
            tw_product = self.tw_products_by_key.get(tw_key, {})

            # Check each expected retailer match
            for exp_retailer, exp_products in expected_by_retailer.items():
                if exp_retailer in actual_retailers:
                    # We found a match for this retailer - TRUE POSITIVE
                    for actual_match in actual_retailers[exp_retailer]:
                        true_positives.append({
                            'thaiwatsadu_product_key': tw_key,
                            'thaiwatsadu_product_name': tw_product.get('name', ''),
                            'retailer': exp_retailer,
                            'expected_product': exp_products[0]['product'] if exp_products else {},
                            'actual_match': actual_match,
                            'confidence': actual_match['confidence_score']
                        })
                else:
                    # We missed this match - FALSE NEGATIVE
                    for exp_product in exp_products:
                        false_negatives.append({
                            'thaiwatsadu_product_key': tw_key,
                            'thaiwatsadu_product_name': tw_product.get('name', ''),
                            'retailer': exp_retailer,
                            'expected_product': exp_product['product']
                        })

            # Check for false positives (matches we found but weren't expected)
            for actual_retailer, actual_matches_list in actual_retailers.items():
                if actual_retailer not in expected_by_retailer:
                    # We matched this retailer but it wasn't expected - FALSE POSITIVE
                    for actual_match in actual_matches_list:
                        false_positives.append({
                            'thaiwatsadu_product_key': tw_key,
                            'thaiwatsadu_product_name': tw_product.get('name', ''),
                            'retailer': actual_retailer,
                            'actual_match': actual_match,
                            'confidence': actual_match['confidence_score']
                        })

        # Calculate metrics
        tp_count = len(true_positives)
        fp_count = len(false_positives)
        fn_count = len(false_negatives)

        precision = tp_count / (tp_count + fp_count) if (tp_count + fp_count) > 0 else 0.0
        recall = tp_count / (tp_count + fn_count) if (tp_count + fn_count) > 0 else 0.0
        f1_score = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0
        accuracy = tp_count / (tp_count + fp_count + fn_count) if (tp_count + fp_count + fn_count) > 0 else 0.0

        self._log(f"Validation metrics:")
        self._log(f"  True Positives: {tp_count}")
        self._log(f"  False Positives: {fp_count}")
        self._log(f"  False Negatives: {fn_count}")
        self._log(f"  Precision: {precision:.2%}")
        self._log(f"  Recall: {recall:.2%}")
        self._log(f"  F1-Score: {f1_score:.2%}")
        self._log(f"  Accuracy: {accuracy:.2%}")

        # Build per-retailer breakdown
        by_retailer = self._calculate_retailer_metrics(
            true_positives, false_positives, false_negatives
        )

        return {
            'generated_at': datetime.now().isoformat(),
            'configuration': {
                'confidence_threshold': self.threshold,
                'retailers': self.retailers
            },
            'overall_metrics': {
                'true_positives': tp_count,
                'false_positives': fp_count,
                'false_negatives': fn_count,
                'precision': round(precision, 4),
                'recall': round(recall, 4),
                'f1_score': round(f1_score, 4),
                'accuracy': round(accuracy, 4)
            },
            'by_retailer': by_retailer,
            'true_positives': true_positives[:50],  # Limit to 50 examples
            'false_positives': false_positives[:50],
            'false_negatives': false_negatives[:50],
            'confidence_distribution': self._analyze_confidence_distribution(true_positives, false_positives)
        }

    def _calculate_retailer_metrics(self, true_positives: List[Dict],
                                   false_positives: List[Dict],
                                   false_negatives: List[Dict]) -> Dict:
        """
        Calculate per-retailer performance metrics.

        Args:
            true_positives: List of true positive matches
            false_positives: List of false positive matches
            false_negatives: List of false negative matches

        Returns:
            Dict: Per-retailer metrics
        """
        by_retailer = defaultdict(lambda: {'tp': 0, 'fp': 0, 'fn': 0})

        for tp in true_positives:
            by_retailer[tp['retailer']]['tp'] += 1

        for fp in false_positives:
            by_retailer[fp['retailer']]['fp'] += 1

        for fn in false_negatives:
            by_retailer[fn['retailer']]['fn'] += 1

        results = {}
        for retailer, counts in by_retailer.items():
            tp = counts['tp']
            fp = counts['fp']
            fn = counts['fn']

            precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
            recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
            f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

            results[retailer] = {
                'true_positives': tp,
                'false_positives': fp,
                'false_negatives': fn,
                'precision': round(precision, 4),
                'recall': round(recall, 4),
                'f1_score': round(f1, 4)
            }

        return results

    def _analyze_confidence_distribution(self, true_positives: List[Dict],
                                        false_positives: List[Dict]) -> Dict:
        """
        Analyze confidence score distribution for true and false positives.

        Args:
            true_positives: List of true positive matches
            false_positives: List of false positive matches

        Returns:
            Dict: Confidence distribution analysis
        """
        tp_confidences = [tp['confidence'] for tp in true_positives if 'confidence' in tp]
        fp_confidences = [fp['confidence'] for fp in false_positives if 'confidence' in fp]

        return {
            'true_positives': {
                'count': len(tp_confidences),
                'mean': round(sum(tp_confidences) / len(tp_confidences), 2) if tp_confidences else 0,
                'min': round(min(tp_confidences), 2) if tp_confidences else 0,
                'max': round(max(tp_confidences), 2) if tp_confidences else 0
            },
            'false_positives': {
                'count': len(fp_confidences),
                'mean': round(sum(fp_confidences) / len(fp_confidences), 2) if fp_confidences else 0,
                'min': round(min(fp_confidences), 2) if fp_confidences else 0,
                'max': round(max(fp_confidences), 2) if fp_confidences else 0
            }
        }

    def generate_summary_text(self, validation_results: Dict) -> str:
        """
        Generate human-readable summary text from validation results.

        Args:
            validation_results: Validation results dictionary

        Returns:
            str: Formatted summary text
        """
        lines = []
        lines.append("=" * 80)
        lines.append("PRODUCT MATCHING VALIDATION REPORT")
        lines.append("=" * 80)
        lines.append(f"Generated: {validation_results['generated_at']}")
        lines.append(f"Confidence Threshold: {validation_results['configuration']['confidence_threshold']}%")
        lines.append(f"Retailers: {', '.join(validation_results['configuration']['retailers'])}")
        lines.append("")

        # Overall metrics
        metrics = validation_results['overall_metrics']
        lines.append("OVERALL VALIDATION METRICS")
        lines.append("-" * 80)
        lines.append(f"True Positives:  {metrics['true_positives']:,}")
        lines.append(f"False Positives: {metrics['false_positives']:,}")
        lines.append(f"False Negatives: {metrics['false_negatives']:,}")
        lines.append("")
        lines.append(f"Precision: {metrics['precision']:.2%} (of matches found, how many were correct)")
        lines.append(f"Recall:    {metrics['recall']:.2%} (of expected matches, how many were found)")
        lines.append(f"F1-Score:  {metrics['f1_score']:.2%} (harmonic mean of precision and recall)")
        lines.append(f"Accuracy:  {metrics['accuracy']:.2%} (overall correctness)")
        lines.append("")

        # Per-retailer breakdown
        lines.append("BREAKDOWN BY RETAILER")
        lines.append("-" * 80)
        for retailer, data in validation_results['by_retailer'].items():
            lines.append(f"\n{retailer}:")
            lines.append(f"  True Positives:  {data['true_positives']:,}")
            lines.append(f"  False Positives: {data['false_positives']:,}")
            lines.append(f"  False Negatives: {data['false_negatives']:,}")
            lines.append(f"  Precision: {data['precision']:.2%}")
            lines.append(f"  Recall:    {data['recall']:.2%}")
            lines.append(f"  F1-Score:  {data['f1_score']:.2%}")
        lines.append("")

        # Confidence distribution
        conf_dist = validation_results['confidence_distribution']
        lines.append("CONFIDENCE SCORE DISTRIBUTION")
        lines.append("-" * 80)
        lines.append("True Positives:")
        lines.append(f"  Count: {conf_dist['true_positives']['count']}")
        lines.append(f"  Mean:  {conf_dist['true_positives']['mean']:.2f}")
        lines.append(f"  Range: {conf_dist['true_positives']['min']:.2f} - {conf_dist['true_positives']['max']:.2f}")
        lines.append("")
        lines.append("False Positives:")
        lines.append(f"  Count: {conf_dist['false_positives']['count']}")
        lines.append(f"  Mean:  {conf_dist['false_positives']['mean']:.2f}")
        lines.append(f"  Range: {conf_dist['false_positives']['min']:.2f} - {conf_dist['false_positives']['max']:.2f}")
        lines.append("")

        # Sample true positives
        if validation_results['true_positives']:
            lines.append("SAMPLE TRUE POSITIVES (First 5)")
            lines.append("-" * 80)
            for i, tp in enumerate(validation_results['true_positives'][:5], 1):
                lines.append(f"\n{i}. {tp['thaiwatsadu_product_name'][:60]}")
                lines.append(f"   Matched to: {tp['retailer']}")
                lines.append(f"   Confidence: {tp['confidence']:.2f}%")
        lines.append("")

        # Sample false positives
        if validation_results['false_positives']:
            lines.append("SAMPLE FALSE POSITIVES (First 5)")
            lines.append("-" * 80)
            for i, fp in enumerate(validation_results['false_positives'][:5], 1):
                lines.append(f"\n{i}. {fp['thaiwatsadu_product_name'][:60]}")
                lines.append(f"   Incorrectly matched to: {fp['retailer']}")
                lines.append(f"   Confidence: {fp['confidence']:.2f}%")
        lines.append("")

        # Sample false negatives
        if validation_results['false_negatives']:
            lines.append("SAMPLE FALSE NEGATIVES (First 5)")
            lines.append("-" * 80)
            for i, fn in enumerate(validation_results['false_negatives'][:5], 1):
                lines.append(f"\n{i}. {fn['thaiwatsadu_product_name'][:60]}")
                lines.append(f"   Missed match to: {fn['retailer']}")
                lines.append(f"   Expected: {fn['expected_product'].get('name', 'N/A')[:60]}")
        lines.append("")

        lines.append("=" * 80)
        lines.append("End of Validation Report")
        lines.append("=" * 80)

        return "\n".join(lines)

    def save_results(self, validation_results: Dict, summary: str):
        """
        Save validation results to output files.

        Args:
            validation_results: Validation results dictionary
            summary: Human-readable summary text
        """
        # Create output directory if it doesn't exist
        output_dir = 'apps/output'
        os.makedirs(output_dir, exist_ok=True)

        # Save validation report JSON
        report_path = os.path.join(output_dir, 'validation_report.json')
        self._log(f"Saving validation report to {report_path}")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(validation_results, f, ensure_ascii=False, indent=2)

        # Save summary text
        summary_path = os.path.join(output_dir, 'validation_summary.txt')
        self._log(f"Saving summary to {summary_path}")
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(summary)

        self._log("All validation results saved successfully")

    def run_validation(self) -> Dict:
        """
        Run the complete validation process.

        Returns:
            Dict: Validation results
        """
        # Load data
        if not self.load_test_answers():
            return {}

        if not self.load_products():
            return {}

        # Build expected matches
        expected_matches = self.build_expected_matches()

        # Filter to products in our master
        filtered_expected = self.filter_test_answers_by_tw_products(expected_matches)

        # Run matching
        actual_matches = self.run_matching()

        # Compare results
        validation_results = self.compare_matches(actual_matches, filtered_expected)

        return validation_results


def main():
    """Main entry point for the validation script."""
    parser = argparse.ArgumentParser(
        description='Product Matching Validation Test Script',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                           # Run with default settings
  %(prog)s --threshold 70            # Use 70%% confidence threshold
  %(prog)s --retailers HomePro       # Only validate against HomePro
  %(prog)s --verbose                 # Show detailed progress
        """
    )

    parser.add_argument(
        '--threshold', '-t',
        type=float,
        default=None,
        help=f'Minimum confidence threshold for matches (default: {config.MINIMUM_CONFIDENCE_THRESHOLD}%%)'
    )

    parser.add_argument(
        '--retailers', '-r',
        nargs='+',
        choices=config.RETAILERS,
        default=None,
        help='Specific retailers to validate against (default: all)'
    )

    parser.add_argument(
        '--verbose', '-v',
        action='store_true',
        help='Enable verbose output'
    )

    parser.add_argument(
        '--output-dir', '-o',
        type=str,
        default='apps/output',
        help='Output directory for validation results (default: apps/output/)'
    )

    args = parser.parse_args()

    print("=" * 80)
    print("Product Matching Validation Test")
    print("=" * 80)
    print(f"Confidence threshold: {args.threshold or config.MINIMUM_CONFIDENCE_THRESHOLD}%")
    print(f"Retailers: {', '.join(args.retailers or config.RETAILERS)}")
    print(f"Verbose mode: {'ON' if args.verbose else 'OFF'}")
    print("=" * 80)
    print()

    # Initialize validator
    validator = ProductMatcherValidator(
        confidence_threshold=args.threshold,
        retailers=args.retailers,
        verbose=args.verbose
    )

    # Run validation
    print("Starting validation process...")
    validation_results = validator.run_validation()

    if not validation_results:
        print("Error: Validation failed")
        sys.exit(1)

    # Generate summary
    print("\nGenerating validation summary...")
    summary = validator.generate_summary_text(validation_results)

    # Save results
    print("\nSaving results...")
    validator.save_results(validation_results, summary)

    # Print summary to console
    print("\n" + summary)

    print(f"\nResults saved to:")
    print(f"  - Validation Report: {args.output_dir}/validation_report.json")
    print(f"  - Summary: {args.output_dir}/validation_summary.txt")
    print("\nDone!")


if __name__ == '__main__':
    main()
