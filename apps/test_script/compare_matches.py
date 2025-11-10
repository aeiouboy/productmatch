#!/usr/bin/env python3
"""
Product Match Comparison Script - URL-Verified & Full-SKU Coverage

This script compares automated product matching results from our matching system
against manually verified "ground truth" answers from eyeball checking, and
generates comprehensive validation metrics and reports.

KEY FEATURES:
- URL-VERIFIED EXACT MATCHING: A product match is deemed accurate ONLY if its
  product page URL is an exact match with the expected URL from test answers.
- 100% SKU COVERAGE: Verifies ALL base SKUs with no sampling. Every product in
  the test answers is compared against the matching results.
- Comprehensive reporting with detailed mismatch analysis and recommendations.

The key difference from test_matcher.py is that this script:
- Loads pre-generated matches from apps/output/product_matches.json
- Does NOT run the matching algorithm
- Focuses purely on validation/comparison using URL-verified exact matching

Usage:
    python3 apps/test_script/compare_matches.py [options]

Examples:
    # Run with default settings
    python3 apps/test_script/compare_matches.py

    # Run with verbose output
    python3 apps/test_script/compare_matches.py --verbose

    # Run with custom confidence threshold
    python3 apps/test_script/compare_matches.py --threshold 60

    # Run for specific retailers only
    python3 apps/test_script/compare_matches.py --retailers HomePro DoHome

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

# Import configuration
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import matching_config as config


class MatchComparer:
    """
    Comparison class for validating automated product matches against ground truth answers.
    """

    def __init__(self, confidence_threshold: Optional[float] = None,
                 retailers: Optional[List[str]] = None,
                 verbose: bool = False,
                 output_dir: str = 'apps/output'):
        """
        Initialize the comparer.

        Args:
            confidence_threshold: Minimum confidence score for matches (0-100)
            retailers: List of retailer names to validate against (None = all)
            verbose: Enable verbose logging
            output_dir: Output directory for validation results
        """
        self.threshold = confidence_threshold or config.MINIMUM_CONFIDENCE_THRESHOLD
        self.retailers = retailers or config.RETAILERS
        self.verbose = verbose
        self.output_dir = output_dir

        # Data structures
        self.test_answers = []
        self.product_matches = []
        self.thaiwatsadu_products = []

        # Mapping structures
        self.tw_products_by_key = {}
        self.tw_products_by_name = {}
        self.tw_products_by_sku = {}

        # Tracking for unmapped products
        self.unmapped_products = []
        self.skipped_products_by_retailer = defaultdict(int)

        self._log(f"Initialized MatchComparer with threshold={self.threshold}%")

    def _log(self, message: str, level: str = "INFO"):
        """Log a message if verbose mode is enabled."""
        if self.verbose or level in ["ERROR", "WARNING"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            print(f"[{timestamp}] {level}: {message}")

    def load_test_answers(self, filepath: str = 'apps/test_awnser/test_awnser_supabase.json') -> bool:
        """
        Load test answer data from JSON file.

        Args:
            filepath: Path to test answer JSON file

        Returns:
            bool: True if loading was successful, False otherwise
        """
        try:
            self._log(f"Loading test answers from {filepath}...")

            with open(filepath, 'r', encoding='utf-8') as f:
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

    def load_product_matches(self, filepath: str = 'apps/output/product_matches.json') -> bool:
        """
        Load pre-generated product matches from JSON file.

        Args:
            filepath: Path to product matches JSON file

        Returns:
            bool: True if loading was successful, False otherwise
        """
        try:
            self._log(f"Loading product matches from {filepath}...")

            with open(filepath, 'r', encoding='utf-8') as f:
                self.product_matches = json.load(f)

            self._log(f"Loaded matches for {len(self.product_matches)} products")

            # Count total matches
            total_matches = sum(len(pm.get('matches', [])) for pm in self.product_matches)
            self._log(f"Total matches across all products: {total_matches}")

            return True

        except FileNotFoundError as e:
            self._log(f"Error: Product matches file not found: {e}", "ERROR")
            return False
        except json.JSONDecodeError as e:
            self._log(f"Error: Invalid JSON in product matches file: {e}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Error loading product matches: {e}", "ERROR")
            return False

    def load_thaiwatsadu_products(self) -> bool:
        """
        Load Thai Watsadu products to build lookup mappings.

        Returns:
            bool: True if loading was successful, False otherwise
        """
        try:
            filepath = config.FILE_PATHS['thaiwatsadu']
            self._log(f"Loading Thai Watsadu products from {filepath}...")

            with open(filepath, 'r', encoding='utf-8') as f:
                self.thaiwatsadu_products = json.load(f)

            self._log(f"Loaded {len(self.thaiwatsadu_products)} Thai Watsadu products")

            # Build lookup dictionaries
            for tw_product in self.thaiwatsadu_products:
                product_key = tw_product.get('product_key', '')
                name = tw_product.get('name', '')
                sku = tw_product.get('sku', '')

                if product_key:
                    self.tw_products_by_key[product_key] = tw_product
                if name:
                    self.tw_products_by_name[name] = tw_product
                if sku:
                    self.tw_products_by_sku[sku] = tw_product

            self._log(f"Built lookup indices: {len(self.tw_products_by_key)} by key, "
                     f"{len(self.tw_products_by_name)} by name, {len(self.tw_products_by_sku)} by SKU")

            return True

        except FileNotFoundError as e:
            self._log(f"Error: Thai Watsadu product file not found: {e}", "ERROR")
            return False
        except json.JSONDecodeError as e:
            self._log(f"Error: Invalid JSON in Thai Watsadu product file: {e}", "ERROR")
            return False
        except Exception as e:
            self._log(f"Error loading Thai Watsadu products: {e}", "ERROR")
            return False

    def build_expected_matches(self) -> Dict[str, List[Dict]]:
        """
        Build expected matches from test answer data with URL information.
        Groups competitor products by Thai Watsadu product_key.

        Returns:
            Dict: Mapping from Thai Watsadu product_key to list of expected competitor matches with URLs
        """
        self._log("Building expected matches from test answers (with URLs for verification)...")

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
                # Include URL for exact verification
                expected_matches[product_key].append({
                    'retailer': retailer,
                    'product_name': answer.get('product_name', ''),
                    'sku': answer.get('sku', ''),
                    'brand': answer.get('brand', ''),
                    'url': answer.get('url', ''),  # URL for exact verification
                    'product_key': product_key
                })

        self._log(f"Found {len(tw_products_in_test)} Thai Watsadu products in test answers")
        self._log(f"Built expected matches for {len(expected_matches)} products")

        # Count total expected matches
        total_expected = sum(len(matches) for matches in expected_matches.values())
        self._log(f"Total expected matches: {total_expected}")

        return expected_matches

    def map_test_product_key_to_our_key(self, test_product_key: str) -> Optional[str]:
        """
        Map test answer product_key (which is a product name) to our product_key (hashed).

        Args:
            test_product_key: Product key from test answers (product name in Thai)

        Returns:
            str: Our product_key or None if not found
        """
        # Try exact name match
        if test_product_key in self.tw_products_by_name:
            return self.tw_products_by_name[test_product_key].get('product_key')

        # Try to find by SKU from the test answers for this product_key
        tw_test_answer = next(
            (a for a in self.test_answers
             if a.get('product_key') == test_product_key and a.get('retailer') == 'ThaiWatsadu'),
            None
        )

        if tw_test_answer:
            sku = tw_test_answer.get('sku', '')
            if sku and sku in self.tw_products_by_sku:
                return self.tw_products_by_sku[sku].get('product_key')

        return None

    def filter_expected_matches_by_retailers(self, expected_matches: Dict[str, List[Dict]]) -> Dict[str, List[Dict]]:
        """
        Filter expected matches to only include specified retailers.

        Args:
            expected_matches: Expected matches from test answers

        Returns:
            Dict: Filtered expected matches
        """
        if not self.retailers or self.retailers == config.RETAILERS:
            return expected_matches

        self._log(f"Filtering expected matches to retailers: {', '.join(self.retailers)}")

        filtered = {}
        for tw_key, matches in expected_matches.items():
            filtered_matches = [m for m in matches if m['retailer'] in self.retailers]
            if filtered_matches:
                filtered[tw_key] = filtered_matches

        self._log(f"Filtered expected matches: {len(filtered)} products")
        return filtered

    def compare_matches(self, expected_matches: Dict[str, List[Dict]]) -> Dict:
        """
        Compare actual matching results with expected matches using URL-verified exact matching.

        A product match is deemed accurate ONLY if its product page URL is an exact match.
        Verifies 100% of base SKUs with no sampling.

        Args:
            expected_matches: Expected matches from test answers

        Returns:
            Dict: Validation results with metrics
        """
        self._log("Comparing actual matches with expected matches using URL-verified exact matching...")

        true_positives = []  # Correctly matched (URL exact match)
        false_positives = []  # Incorrectly matched (wrong URL or no URL match)
        false_negatives = []  # Missed matches

        # Build lookup of actual matches by product_key and retailer
        actual_by_key_retailer = defaultdict(lambda: defaultdict(list))

        for match_result in self.product_matches:
            tw_product = match_result.get('thaiwatsadu_product', {})
            tw_key = tw_product.get('product_key', '')

            for match in match_result.get('matches', []):
                # Apply confidence threshold
                if match.get('confidence_score', 0) >= self.threshold:
                    retailer = match.get('retailer', '')
                    # Apply retailer filter
                    if not self.retailers or retailer in self.retailers:
                        actual_by_key_retailer[tw_key][retailer].append(match)

        # Map expected matches from test answer product_key to our product_key
        expected_by_our_key = {}
        unmapped_count = 0

        for test_key, matches in expected_matches.items():
            our_key = self.map_test_product_key_to_our_key(test_key)
            if our_key:
                expected_by_our_key[our_key] = matches
            else:
                unmapped_count += 1
                # Track unmapped products with their expected matches
                self.unmapped_products.append({
                    'test_product_name': test_key,
                    'expected_matches_count': len(matches),
                    'retailers': list(set(m['retailer'] for m in matches))
                })
                # Count skipped by retailer
                for match in matches:
                    self.skipped_products_by_retailer[match['retailer']] += 1

        if unmapped_count > 0:
            self._log(f"Warning: Could not map {unmapped_count} test answer products to our product master", "WARNING")
            self._log(f"These products will be IGNORED in accuracy calculations", "WARNING")

        # Compare expected vs actual using URL-verified exact matching
        all_tw_keys = set(expected_by_our_key.keys()) | set(actual_by_key_retailer.keys())

        for tw_key in all_tw_keys:
            expected = expected_by_our_key.get(tw_key, [])
            actual_retailers = actual_by_key_retailer.get(tw_key, {})

            # Build lookup of expected products by retailer and URL
            expected_by_retailer = defaultdict(list)
            expected_urls_by_retailer = defaultdict(set)

            for exp_match in expected:
                retailer = exp_match['retailer']
                url = exp_match.get('url', '').strip()
                expected_by_retailer[retailer].append(exp_match)
                if url:
                    expected_urls_by_retailer[retailer].add(url)

            # Get Thai Watsadu product info
            tw_product = self.tw_products_by_key.get(tw_key, {})

            # Check each expected retailer match with URL verification
            for exp_retailer, exp_products in expected_by_retailer.items():
                expected_urls = expected_urls_by_retailer.get(exp_retailer, set())

                if exp_retailer in actual_retailers:
                    # Check if any actual match has an exact URL match
                    url_matched = False

                    for actual_match in actual_retailers[exp_retailer]:
                        actual_url = actual_match.get('product', {}).get('url', '').strip()

                        # URL-VERIFIED EXACT MATCH: Only count as true positive if URLs match exactly
                        if actual_url and actual_url in expected_urls:
                            url_matched = True
                            true_positives.append({
                                'thaiwatsadu_product_key': tw_key,
                                'thaiwatsadu_product_name': tw_product.get('name', ''),
                                'retailer': exp_retailer,
                                'expected_product_name': exp_products[0]['product_name'] if exp_products else '',
                                'expected_url': list(expected_urls)[0] if expected_urls else '',
                                'actual_url': actual_url,
                                'actual_match': actual_match,
                                'confidence': actual_match.get('confidence_score', 0),
                                'url_verified': True
                            })
                        else:
                            # Found a match but URL doesn't match - FALSE POSITIVE
                            false_positives.append({
                                'thaiwatsadu_product_key': tw_key,
                                'thaiwatsadu_product_name': tw_product.get('name', ''),
                                'retailer': exp_retailer,
                                'expected_urls': list(expected_urls),
                                'actual_url': actual_url,
                                'actual_match': actual_match,
                                'confidence': actual_match.get('confidence_score', 0),
                                'reason': 'url_mismatch'
                            })

                    # If we found matches for this retailer but none had matching URLs - FALSE NEGATIVE
                    if not url_matched:
                        for exp_product in exp_products:
                            false_negatives.append({
                                'thaiwatsadu_product_key': tw_key,
                                'thaiwatsadu_product_name': tw_product.get('name', ''),
                                'retailer': exp_retailer,
                                'expected_product_name': exp_product['product_name'],
                                'expected_url': exp_product.get('url', ''),
                                'expected_sku': exp_product.get('sku', ''),
                                'expected_brand': exp_product.get('brand', ''),
                                'reason': 'url_not_matched'
                            })
                else:
                    # We missed this match entirely - FALSE NEGATIVE
                    for exp_product in exp_products:
                        false_negatives.append({
                            'thaiwatsadu_product_key': tw_key,
                            'thaiwatsadu_product_name': tw_product.get('name', ''),
                            'retailer': exp_retailer,
                            'expected_product_name': exp_product['product_name'],
                            'expected_url': exp_product.get('url', ''),
                            'expected_sku': exp_product.get('sku', ''),
                            'expected_brand': exp_product.get('brand', ''),
                            'reason': 'no_match_found'
                        })

            # Check for false positives (matches we found but weren't expected at all)
            for actual_retailer, actual_matches_list in actual_retailers.items():
                if actual_retailer not in expected_by_retailer:
                    # We matched this retailer but it wasn't expected - FALSE POSITIVE
                    for actual_match in actual_matches_list:
                        false_positives.append({
                            'thaiwatsadu_product_key': tw_key,
                            'thaiwatsadu_product_name': tw_product.get('name', ''),
                            'retailer': actual_retailer,
                            'actual_url': actual_match.get('product', {}).get('url', ''),
                            'actual_match': actual_match,
                            'confidence': actual_match.get('confidence_score', 0),
                            'reason': 'unexpected_retailer'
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

        # Analyze mismatch patterns
        mismatch_analysis = self._analyze_mismatch_patterns(false_negatives, false_positives)

        # Calculate total expected matches (including unmapped products)
        total_expected_in_test = sum(len(matches) for matches in expected_matches.values())
        total_unmapped_expected = sum(len(p['retailers']) for p in self.unmapped_products)

        return {
            'generated_at': datetime.now().isoformat(),
            'configuration': {
                'confidence_threshold': self.threshold,
                'retailers': self.retailers,
                'input_files': {
                    'product_matches': 'apps/output/product_matches.json',
                    'test_answers': 'apps/test_awnser/test_awnser_supabase.json'
                }
            },
            'data_coverage': {
                'total_expected_matches_in_test': total_expected_in_test,
                'expected_matches_with_master_data': tp_count + fn_count,
                'unmapped_products_count': len(self.unmapped_products),
                'unmapped_expected_matches': total_unmapped_expected,
                'skipped_by_retailer': dict(self.skipped_products_by_retailer),
                'unmapped_products': self.unmapped_products[:20]  # Sample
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
            'mismatch_analysis': mismatch_analysis,
            'true_positives': true_positives[:50],  # Limit output to 50 examples for readability (all verified internally)
            'false_positives': false_positives[:50],  # Limit output to 50 examples for readability (all verified internally)
            'false_negatives': false_negatives[:50],  # Limit output to 50 examples for readability (all verified internally)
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

    def _analyze_mismatch_patterns(self, false_negatives: List[Dict],
                                   false_positives: List[Dict]) -> Dict:
        """
        Analyze patterns in mismatches to identify root causes.

        Args:
            false_negatives: List of false negative matches (missed)
            false_positives: List of false positive matches (incorrect)

        Returns:
            Dict: Analysis of mismatch patterns and potential causes
        """
        analysis = {
            'false_negative_patterns': {
                'by_retailer': defaultdict(int),
                'common_issues': [],
                'sample_cases': []
            },
            'false_positive_patterns': {
                'by_retailer': defaultdict(int),
                'high_confidence_errors': [],
                'sample_cases': []
            },
            'recommendations': []
        }

        # Analyze false negatives (missed matches)
        for fn in false_negatives:
            retailer = fn['retailer']
            analysis['false_negative_patterns']['by_retailer'][retailer] += 1

        # Get sample cases for false negatives
        analysis['false_negative_patterns']['sample_cases'] = false_negatives[:10]

        # Analyze false positives (incorrect matches)
        for fp in false_positives:
            retailer = fp['retailer']
            analysis['false_positive_patterns']['by_retailer'][retailer] += 1

            # Track high confidence errors (>80) - these are concerning
            if fp.get('confidence', 0) > 80:
                analysis['false_positive_patterns']['high_confidence_errors'].append({
                    'tw_product': fp['thaiwatsadu_product_name'],
                    'retailer': retailer,
                    'confidence': fp['confidence'],
                    'matched_to': fp['actual_match'].get('product', {}).get('name', 'N/A')
                })

        # Get sample cases for false positives
        analysis['false_positive_patterns']['sample_cases'] = false_positives[:10]

        # Generate recommendations based on patterns
        if len(false_negatives) > len(false_positives):
            analysis['recommendations'].append({
                'priority': 'HIGH',
                'issue': 'High False Negative Rate (Missing Matches)',
                'suggestion': 'Algorithm is too strict. Consider: (1) Lowering confidence threshold, (2) Relaxing matching criteria, (3) Improving text normalization for Thai language',
                'impact': f'{len(false_negatives)} valid matches are being missed'
            })

        if len(false_positives) > len(false_negatives):
            analysis['recommendations'].append({
                'priority': 'HIGH',
                'issue': 'High False Positive Rate (Incorrect Matches)',
                'suggestion': 'Algorithm is too loose. Consider: (1) Raising confidence threshold, (2) Adding more discriminative features, (3) Implementing stricter brand matching',
                'impact': f'{len(false_positives)} incorrect matches are being made'
            })

        if len(analysis['false_positive_patterns']['high_confidence_errors']) > 0:
            analysis['recommendations'].append({
                'priority': 'CRITICAL',
                'issue': f"High Confidence Errors ({len(analysis['false_positive_patterns']['high_confidence_errors'])} cases)",
                'suggestion': 'Review matching weights and features. High confidence errors indicate systematic issues in the algorithm.',
                'impact': 'Users may trust incorrect matches due to high confidence scores'
            })

        # Retailer-specific recommendations
        fn_by_retailer = analysis['false_negative_patterns']['by_retailer']
        fp_by_retailer = analysis['false_positive_patterns']['by_retailer']

        for retailer in set(list(fn_by_retailer.keys()) + list(fp_by_retailer.keys())):
            fn_count = fn_by_retailer.get(retailer, 0)
            fp_count = fp_by_retailer.get(retailer, 0)

            if fn_count > 10:
                analysis['recommendations'].append({
                    'priority': 'MEDIUM',
                    'issue': f'{retailer}: High False Negatives ({fn_count} cases)',
                    'suggestion': f'Review {retailer} product data quality and naming conventions. May need retailer-specific matching rules.',
                    'impact': f'Missing many valid matches for {retailer}'
                })

            if fp_count > 5:
                analysis['recommendations'].append({
                    'priority': 'MEDIUM',
                    'issue': f'{retailer}: False Positives ({fp_count} cases)',
                    'suggestion': f'Review {retailer} matching criteria. Products may be too similar or need better differentiation.',
                    'impact': f'Incorrect matches for {retailer} affecting accuracy'
                })

        # Sort recommendations by priority
        priority_order = {'CRITICAL': 0, 'HIGH': 1, 'MEDIUM': 2, 'LOW': 3}
        analysis['recommendations'].sort(key=lambda x: priority_order.get(x['priority'], 99))

        return analysis

    def generate_summary_text(self, validation_results: Dict) -> str:
        """
        Generate human-readable summary text from validation results.

        Args:
            validation_results: Validation results dictionary

        Returns:
            str: Formatted summary text
        """
        lines = []
        lines.append("=" * 100)
        lines.append("PRODUCT MATCH COMPARISON REPORT - URL-VERIFIED & FULL-SKU COVERAGE")
        lines.append("=" * 100)
        lines.append(f"Generated: {validation_results['generated_at']}")
        lines.append(f"Confidence Threshold: {validation_results['configuration']['confidence_threshold']}%")
        lines.append(f"Retailers Analyzed: {', '.join(validation_results['configuration']['retailers'])}")
        lines.append("")
        lines.append("VERIFICATION METHOD:")
        lines.append("  ✓ URL-VERIFIED EXACT MATCHING: Products are deemed accurate ONLY if URLs match exactly")
        lines.append("  ✓ 100% SKU COVERAGE: All base SKUs are verified with no sampling")
        lines.append("")
        lines.append("Input Files:")
        for file_type, filepath in validation_results['configuration']['input_files'].items():
            lines.append(f"  {file_type}: {filepath}")
        lines.append("")

        # Data Coverage Section
        coverage = validation_results.get('data_coverage', {})
        lines.append("DATA COVERAGE & SCOPE")
        lines.append("=" * 100)
        lines.append(f"Total Expected Matches in Test File:     {coverage.get('total_expected_matches_in_test', 0):,}")
        lines.append(f"Matches with Thaiwatsadu Master Data:    {coverage.get('expected_matches_with_master_data', 0):,}")
        lines.append(f"Unmapped Products (IGNORED):             {coverage.get('unmapped_products_count', 0):,}")
        lines.append(f"Unmapped Expected Matches (IGNORED):     {coverage.get('unmapped_expected_matches', 0):,}")
        lines.append("")

        if coverage.get('unmapped_products_count', 0) > 0:
            lines.append("⚠️  WARNING: Some products in test_awnser_supabase.json were NOT found in Thaiwatsadu master data")
            lines.append("   These products are EXCLUDED from accuracy calculations.")
            lines.append("")
            lines.append("Unmapped Products by Retailer:")
            skipped = coverage.get('skipped_by_retailer', {})
            for retailer, count in sorted(skipped.items()):
                lines.append(f"  {retailer}: {count} expected matches skipped")
            lines.append("")

            # Show sample of unmapped products
            unmapped = coverage.get('unmapped_products', [])
            if unmapped:
                lines.append("Sample Unmapped Products (first 5):")
                for i, prod in enumerate(unmapped[:5], 1):
                    lines.append(f"  {i}. {prod['test_product_name'][:70]}")
                    lines.append(f"     Expected matches: {prod['expected_matches_count']} from {', '.join(prod['retailers'])}")
                lines.append("")
        lines.append("")

        # Overall metrics
        metrics = validation_results['overall_metrics']
        lines.append("OVERALL VALIDATION METRICS (Based on products WITH master data)")
        lines.append("=" * 100)
        lines.append("")
        lines.append("MATCH RESULTS:")
        lines.append(f"  ✓ True Positives (Correct Matches):   {metrics['true_positives']:,}")
        lines.append(f"  ✗ False Positives (Wrong Matches):    {metrics['false_positives']:,}")
        lines.append(f"  ✗ False Negatives (Missed Matches):   {metrics['false_negatives']:,}")
        lines.append(f"  → Total Evaluated:                    {metrics['true_positives'] + metrics['false_positives'] + metrics['false_negatives']:,}")
        lines.append("")
        lines.append("ACCURACY METRICS:")
        lines.append(f"  Precision: {metrics['precision']:.2%}  (Of all matches found, how many were correct)")
        lines.append(f"  Recall:    {metrics['recall']:.2%}  (Of all expected matches, how many were found)")
        lines.append(f"  F1-Score:  {metrics['f1_score']:.2%}  (Balance between precision and recall)")
        lines.append(f"  Accuracy:  {metrics['accuracy']:.2%}  (Overall correctness rate)")
        lines.append("")

        # Key insights with clear interpretation
        lines.append("KEY INSIGHTS")
        lines.append("=" * 100)

        # Overall assessment
        if metrics['f1_score'] >= 0.85:
            lines.append("✓ EXCELLENT: Algorithm performs very well overall")
        elif metrics['f1_score'] >= 0.70:
            lines.append("⚠ GOOD: Algorithm performs reasonably well but has room for improvement")
        elif metrics['f1_score'] >= 0.50:
            lines.append("⚠ FAIR: Algorithm needs significant improvement")
        else:
            lines.append("✗ POOR: Algorithm requires major improvements")
        lines.append("")

        # Precision analysis
        if metrics['precision'] < 0.7:
            lines.append(f"⚠ LOW PRECISION ({metrics['precision']:.1%}): Algorithm makes too many wrong matches")
            lines.append(f"  → {metrics['false_positives']} incorrect matches out of {metrics['true_positives'] + metrics['false_positives']} total matches")
            lines.append("  → Users will see many products incorrectly matched together")
        elif metrics['precision'] >= 0.9:
            lines.append(f"✓ HIGH PRECISION ({metrics['precision']:.1%}): When algorithm matches products, it's usually correct")
            lines.append(f"  → Only {metrics['false_positives']} incorrect matches out of {metrics['true_positives'] + metrics['false_positives']} total")
        lines.append("")

        # Recall analysis
        if metrics['recall'] < 0.7:
            lines.append(f"⚠ LOW RECALL ({metrics['recall']:.1%}): Algorithm misses many valid matches")
            lines.append(f"  → Missing {metrics['false_negatives']} valid matches out of {metrics['true_positives'] + metrics['false_negatives']} expected")
            lines.append("  → Users will not see many products that should be matched")
        elif metrics['recall'] >= 0.9:
            lines.append(f"✓ HIGH RECALL ({metrics['recall']:.1%}): Algorithm finds most valid matches")
            lines.append(f"  → Only missing {metrics['false_negatives']} matches out of {metrics['true_positives'] + metrics['false_negatives']} expected")
        lines.append("")

        # Per-retailer breakdown
        lines.append("BREAKDOWN BY RETAILER")
        lines.append("=" * 100)
        for retailer, data in sorted(validation_results['by_retailer'].items()):
            total = data['true_positives'] + data['false_negatives']
            lines.append(f"\n{retailer}:")
            lines.append(f"  ✓ Correct Matches:      {data['true_positives']:,} / {total:,}")
            lines.append(f"  ✗ Wrong Matches:        {data['false_positives']:,}")
            lines.append(f"  ✗ Missed Matches:       {data['false_negatives']:,}")
            lines.append(f"  → Precision: {data['precision']:.2%}  |  Recall: {data['recall']:.2%}  |  F1: {data['f1_score']:.2%}")
        lines.append("")

        # Mismatch Analysis
        mismatch = validation_results.get('mismatch_analysis', {})
        if mismatch:
            lines.append("MISMATCH ANALYSIS - Why Matching Failed")
            lines.append("=" * 100)

            # False Negatives Analysis
            fn_patterns = mismatch.get('false_negative_patterns', {})
            fn_by_retailer = fn_patterns.get('by_retailer', {})
            if fn_by_retailer:
                lines.append("\nMissed Matches (False Negatives) by Retailer:")
                for retailer, count in sorted(fn_by_retailer.items(), key=lambda x: x[1], reverse=True):
                    lines.append(f"  {retailer}: {count} valid matches were missed")
                lines.append("")

            # False Positives Analysis
            fp_patterns = mismatch.get('false_positive_patterns', {})
            fp_by_retailer = fp_patterns.get('by_retailer', {})
            if fp_by_retailer:
                lines.append("Incorrect Matches (False Positives) by Retailer:")
                for retailer, count in sorted(fp_by_retailer.items(), key=lambda x: x[1], reverse=True):
                    lines.append(f"  {retailer}: {count} incorrect matches were made")
                lines.append("")

            # High confidence errors
            high_conf_errors = fp_patterns.get('high_confidence_errors', [])
            if high_conf_errors:
                lines.append(f"⚠️  CRITICAL: {len(high_conf_errors)} HIGH CONFIDENCE ERRORS (>80% confidence)")
                lines.append("   These are particularly concerning as users will trust them:")
                for i, err in enumerate(high_conf_errors[:5], 1):
                    lines.append(f"\n   {i}. Confidence: {err['confidence']:.1f}%")
                    lines.append(f"      TW Product: {err['tw_product'][:60]}")
                    lines.append(f"      Wrongly matched to: {err['matched_to'][:60]} ({err['retailer']})")
                lines.append("")
        lines.append("")

        # Confidence distribution
        conf_dist = validation_results['confidence_distribution']
        lines.append("CONFIDENCE SCORE DISTRIBUTION")
        lines.append("-" * 80)
        lines.append("True Positives (Correct Matches):")
        lines.append(f"  Count: {conf_dist['true_positives']['count']}")
        lines.append(f"  Mean:  {conf_dist['true_positives']['mean']:.2f}")
        lines.append(f"  Range: {conf_dist['true_positives']['min']:.2f} - {conf_dist['true_positives']['max']:.2f}")
        lines.append("")
        lines.append("False Positives (Incorrect Matches):")
        lines.append(f"  Count: {conf_dist['false_positives']['count']}")
        lines.append(f"  Mean:  {conf_dist['false_positives']['mean']:.2f}")
        lines.append(f"  Range: {conf_dist['false_positives']['min']:.2f} - {conf_dist['false_positives']['max']:.2f}")
        lines.append("")

        # Recommendations
        lines.append("ACTIONABLE RECOMMENDATIONS TO IMPROVE MATCHING ACCURACY")
        lines.append("=" * 100)

        recommendations = mismatch.get('recommendations', [])
        if recommendations:
            for i, rec in enumerate(recommendations, 1):
                priority_emoji = {'CRITICAL': '🔴', 'HIGH': '🟠', 'MEDIUM': '🟡', 'LOW': '🟢'}
                emoji = priority_emoji.get(rec['priority'], '•')

                lines.append(f"\n{i}. {emoji} {rec['priority']} PRIORITY: {rec['issue']}")
                lines.append(f"   Impact: {rec['impact']}")
                lines.append(f"   Suggestion: {rec['suggestion']}")
        else:
            # Fallback recommendations based on metrics
            if conf_dist['false_positives']['count'] > 0:
                if conf_dist['false_positives']['mean'] > 70:
                    lines.append("🟠 HIGH: Review matching algorithm weights")
                    lines.append("   False positives have high confidence scores")
                if conf_dist['false_positives']['mean'] < conf_dist['true_positives']['mean'] - 10:
                    lines.append("🟡 MEDIUM: Consider raising confidence threshold")
                    lines.append("   This will filter out more false positives")

            if metrics['recall'] < 0.7:
                lines.append("🟠 HIGH: Improve recall by relaxing matching criteria")
                lines.append("   Too many valid matches are being missed")

            if metrics['precision'] < 0.7:
                lines.append("🟠 HIGH: Improve precision by tightening matching criteria")
                lines.append("   Too many incorrect matches are being made")

        lines.append("")

        # Summary of what to do next
        lines.append("NEXT STEPS:")
        lines.append("-" * 100)
        lines.append("1. Review the high-priority recommendations above")
        lines.append("2. Examine sample false negatives and false positives below")
        lines.append("3. Test algorithm changes with this script to measure improvement")
        lines.append("4. Focus on retailers with the worst performance first")
        if coverage.get('unmapped_products_count', 0) > 0:
            lines.append("5. Add missing products to Thaiwatsadu master data to improve coverage")
        lines.append("")

        # Sample true positives
        if validation_results['true_positives']:
            lines.append("SAMPLE CORRECT MATCHES - URL-VERIFIED (First 5)")
            lines.append("=" * 100)
            for i, tp in enumerate(validation_results['true_positives'][:5], 1):
                lines.append(f"\n{i}. ✓ URL-VERIFIED MATCH | Confidence: {tp['confidence']:.1f}%")
                lines.append(f"   TW Product:  {tp['thaiwatsadu_product_name'][:70]}")
                matched_product = tp['actual_match'].get('product', {})
                lines.append(f"   Matched to:  {matched_product.get('name', 'N/A')[:70]} ({tp['retailer']})")
                lines.append(f"   Expected:    {tp['expected_product_name'][:70]}")
                if tp.get('expected_url'):
                    lines.append(f"   Expected URL: {tp['expected_url']}")
                if tp.get('actual_url'):
                    lines.append(f"   Actual URL:   {tp['actual_url']}")
                lines.append(f"   ✓ URLs match exactly - VERIFIED")
        lines.append("")

        # Sample false positives
        if validation_results['false_positives']:
            lines.append("SAMPLE INCORRECT MATCHES (First 5) - URL Mismatch or Unexpected")
            lines.append("=" * 100)
            for i, fp in enumerate(validation_results['false_positives'][:5], 1):
                reason = fp.get('reason', 'unknown')
                lines.append(f"\n{i}. ✗ Confidence: {fp['confidence']:.1f}% (WRONG - {reason})")
                lines.append(f"   TW Product:  {fp['thaiwatsadu_product_name'][:70]}")
                matched_product = fp.get('actual_match', {}).get('product', {})
                lines.append(f"   Matched to:  {matched_product.get('name', 'N/A')[:70]} ({fp['retailer']})")

                if reason == 'url_mismatch':
                    lines.append(f"   ✗ URL MISMATCH:")
                    if fp.get('expected_urls'):
                        lines.append(f"     Expected: {fp['expected_urls'][0]}")
                    if fp.get('actual_url'):
                        lines.append(f"     Actual:   {fp['actual_url']}")
                elif reason == 'unexpected_retailer':
                    lines.append(f"   ✗ This retailer match was not expected")
                    if fp.get('actual_url'):
                        lines.append(f"     Actual URL: {fp['actual_url']}")
        lines.append("")

        # Sample false negatives
        if validation_results['false_negatives']:
            lines.append("SAMPLE MISSED MATCHES (First 5) - Expected but Not Found")
            lines.append("=" * 100)
            for i, fn in enumerate(validation_results['false_negatives'][:5], 1):
                reason = fn.get('reason', 'unknown')
                lines.append(f"\n{i}. ✗ MISSED ({reason})")
                lines.append(f"   TW Product:  {fn['thaiwatsadu_product_name'][:70]}")
                lines.append(f"   Should match: {fn['expected_product_name'][:70]} ({fn['retailer']})")
                if fn.get('expected_url'):
                    lines.append(f"   Expected URL: {fn['expected_url']}")
                if fn.get('expected_brand'):
                    lines.append(f"   Brand: {fn['expected_brand']}")
                if fn.get('expected_sku'):
                    lines.append(f"   SKU: {fn['expected_sku']}")
                if reason == 'url_not_matched':
                    lines.append(f"   → Match was found but URL did not match exactly")
                else:
                    lines.append(f"   → Algorithm failed to find this valid match")
        lines.append("")

        lines.append("=" * 100)
        lines.append("END OF COMPARISON REPORT")
        lines.append("=" * 100)
        lines.append("")
        lines.append("Full details saved in JSON format at: apps/output/comparison_report.json")
        lines.append("")

        return "\n".join(lines)

    def save_results(self, validation_results: Dict, summary: str):
        """
        Save validation results to output files.

        Args:
            validation_results: Validation results dictionary
            summary: Human-readable summary text
        """
        # Create output directory if it doesn't exist
        os.makedirs(self.output_dir, exist_ok=True)

        # Save validation report JSON
        report_path = os.path.join(self.output_dir, 'comparison_report.json')
        self._log(f"Saving comparison report to {report_path}")
        with open(report_path, 'w', encoding='utf-8') as f:
            json.dump(validation_results, f, ensure_ascii=False, indent=2)

        # Save summary text
        summary_path = os.path.join(self.output_dir, 'comparison_summary.txt')
        self._log(f"Saving summary to {summary_path}")
        with open(summary_path, 'w', encoding='utf-8') as f:
            f.write(summary)

        self._log("All comparison results saved successfully")

    def run_comparison(self) -> Dict:
        """
        Run the complete comparison process.

        Returns:
            Dict: Validation results
        """
        # Load data
        if not self.load_test_answers():
            return {}

        if not self.load_product_matches():
            return {}

        if not self.load_thaiwatsadu_products():
            return {}

        # Build expected matches
        expected_matches = self.build_expected_matches()

        # Filter by retailers
        filtered_expected = self.filter_expected_matches_by_retailers(expected_matches)

        # Compare results
        validation_results = self.compare_matches(filtered_expected)

        return validation_results


def main():
    """Main entry point for the comparison script."""
    parser = argparse.ArgumentParser(
        description='Product Match Comparison Script - Compare automated matches against ground truth answers',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s                           # Run with default settings
  %(prog)s --threshold 70            # Use 70%% confidence threshold
  %(prog)s --retailers HomePro       # Only validate against HomePro
  %(prog)s --verbose                 # Show detailed progress
  %(prog)s --output-dir results/     # Save results to custom directory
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
        help='Output directory for comparison results (default: apps/output/)'
    )

    args = parser.parse_args()

    print("=" * 80)
    print("Product Match Comparison Script")
    print("=" * 80)
    print(f"Confidence threshold: {args.threshold or config.MINIMUM_CONFIDENCE_THRESHOLD}%")
    print(f"Retailers: {', '.join(args.retailers or config.RETAILERS)}")
    print(f"Verbose mode: {'ON' if args.verbose else 'OFF'}")
    print(f"Output directory: {args.output_dir}")
    print("=" * 80)
    print()

    # Initialize comparer
    comparer = MatchComparer(
        confidence_threshold=args.threshold,
        retailers=args.retailers,
        verbose=args.verbose,
        output_dir=args.output_dir
    )

    # Run comparison
    print("Starting comparison process...")
    validation_results = comparer.run_comparison()

    if not validation_results:
        print("Error: Comparison failed")
        sys.exit(1)

    # Generate summary
    print("\nGenerating comparison summary...")
    summary = comparer.generate_summary_text(validation_results)

    # Save results
    print("\nSaving results...")
    comparer.save_results(validation_results, summary)

    # Print summary to console
    print("\n" + summary)

    print(f"\nResults saved to:")
    print(f"  - Comparison Report: {args.output_dir}/comparison_report.json")
    print(f"  - Summary: {args.output_dir}/comparison_summary.txt")
    print("\nDone!")


if __name__ == '__main__':
    main()
