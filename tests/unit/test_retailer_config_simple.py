#!/usr/bin/env python3
"""
Simple Unit Tests for Retailer-Specific Matching Configuration
(No pytest dependency)

Author: Claude Code
Date: 2025-11-08
"""

import sys
from pathlib import Path

# Add apps directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'apps'))

import matching_config as config


def test_get_retailer_config_homepro():
    """Test HomePro configuration retrieval."""
    homepro_config = config.get_retailer_config('HomePro', 'all')
    assert homepro_config is not None, "HomePro config should exist"
    assert 'fuzzy_matching' in homepro_config, "Should have fuzzy_matching"
    assert 'weights' in homepro_config, "Should have weights"
    print("✓ HomePro config retrieval test passed")


def test_get_retailer_config_globalhouse():
    """Test GlobalHouse configuration retrieval."""
    gh_config = config.get_retailer_config('GlobalHouse', 'all')
    assert gh_config is not None, "GlobalHouse config should exist"
    assert '97.1% false negative rate' in gh_config['rationale']
    print("✓ GlobalHouse config retrieval test passed")


def test_homepro_stricter_thresholds():
    """HomePro should have stricter thresholds than global."""
    global_brand = config.FUZZY_MATCHING['min_brand_similarity']
    global_model = config.FUZZY_MATCHING['min_model_similarity']

    homepro_config = config.get_retailer_config('HomePro', 'fuzzy_matching')

    assert homepro_config['min_brand_similarity'] >= global_brand, "HomePro brand threshold should be stricter"
    assert homepro_config['min_model_similarity'] >= global_model, "HomePro model threshold should be stricter"
    print("✓ HomePro stricter thresholds test passed")


def test_globalhouse_looser_thresholds():
    """GlobalHouse should have looser thresholds than global."""
    global_brand = config.FUZZY_MATCHING['min_brand_similarity']
    global_model = config.FUZZY_MATCHING['min_model_similarity']

    gh_config = config.get_retailer_config('GlobalHouse', 'fuzzy_matching')

    assert gh_config['min_brand_similarity'] <= global_brand, "GlobalHouse brand threshold should be looser"
    assert gh_config['min_model_similarity'] <= global_model, "GlobalHouse model threshold should be looser"
    print("✓ GlobalHouse looser thresholds test passed")


def test_all_weights_sum_to_100():
    """All retailer weights must sum to 100."""
    for retailer in ['HomePro', 'GlobalHouse', 'DoHome']:
        weights = config.get_retailer_config(retailer, 'weights')
        total = sum(weights.values())
        assert total == 100, f"{retailer} weights sum to {total}, must be 100"
        print(f"✓ {retailer} weights sum to 100% test passed")


def test_get_weight_for_retailer():
    """Test get_weight_for_retailer helper function."""
    homepro_model = config.get_weight_for_retailer('model', 'HomePro')
    assert homepro_model == 30, "HomePro model weight should be 30"

    gh_name = config.get_weight_for_retailer('product_name', 'GlobalHouse')
    assert gh_name == 35, "GlobalHouse product_name weight should be 35"
    print("✓ get_weight_for_retailer test passed")


def test_get_fuzzy_threshold():
    """Test get_fuzzy_threshold helper function."""
    homepro_brand = config.get_fuzzy_threshold('brand', 'HomePro')
    assert homepro_brand == 90, "HomePro brand threshold should be 90"

    gh_brand = config.get_fuzzy_threshold('brand', 'GlobalHouse')
    assert gh_brand == 80, "GlobalHouse brand threshold should be 80"
    print("✓ get_fuzzy_threshold test passed")


def test_backward_compatibility():
    """Test backward compatibility with existing code."""
    # Without retailer should use global config
    weight = config.get_weight('model')
    assert weight == config.MATCHING_WEIGHTS['model'], "get_weight should work without retailer"

    threshold = config.get_fuzzy_threshold('brand')
    assert threshold == config.FUZZY_MATCHING['min_brand_similarity'], "get_fuzzy_threshold should work without retailer"

    # None retailer should use global config
    weight_none = config.get_weight_for_retailer('model', None)
    assert weight_none == config.MATCHING_WEIGHTS['model'], "None retailer should use global"
    print("✓ Backward compatibility test passed")


def test_validate_config():
    """Test that validate_config passes with retailer configs."""
    config.validate_config()
    print("✓ Config validation test passed")


def main():
    """Run all tests."""
    tests = [
        test_get_retailer_config_homepro,
        test_get_retailer_config_globalhouse,
        test_homepro_stricter_thresholds,
        test_globalhouse_looser_thresholds,
        test_all_weights_sum_to_100,
        test_get_weight_for_retailer,
        test_get_fuzzy_threshold,
        test_backward_compatibility,
        test_validate_config,
    ]

    print("\n" + "=" * 80)
    print("Running Retailer-Specific Configuration Tests")
    print("=" * 80 + "\n")

    passed = 0
    failed = 0

    for test in tests:
        try:
            test()
            passed += 1
        except AssertionError as e:
            print(f"✗ {test.__name__} FAILED: {e}")
            failed += 1
        except Exception as e:
            print(f"✗ {test.__name__} ERROR: {e}")
            failed += 1

    print("\n" + "=" * 80)
    print(f"Test Results: {passed} passed, {failed} failed")
    print("=" * 80 + "\n")

    return 0 if failed == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
