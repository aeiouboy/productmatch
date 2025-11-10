#!/usr/bin/env python3
"""
Unit Tests for Retailer-Specific Matching Configuration

Tests the retailer-specific configuration system that enables per-retailer
thresholds and weights to improve matching accuracy.

Based on research findings:
- HomePro: 1,741 false positives (needs stricter thresholds)
- GlobalHouse: 97.1% false negative rate (needs looser thresholds)
- DoHome: 807 false positives (needs stricter thresholds)

Author: Claude Code
Date: 2025-11-08
"""

import pytest
import sys
from pathlib import Path

# Add apps directory to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'apps'))

import matching_config as config


class TestRetailerConfigRetrieval:
    """Test retrieval of retailer-specific configurations."""

    def test_get_retailer_config_homepro_all(self):
        """Test retrieving complete HomePro configuration."""
        homepro_config = config.get_retailer_config('HomePro', 'all')

        assert homepro_config is not None
        assert 'fuzzy_matching' in homepro_config
        assert 'weights' in homepro_config
        assert 'rationale' in homepro_config
        assert 'HomePro has 1,741 false positives' in homepro_config['rationale']

    def test_get_retailer_config_globalhouse_all(self):
        """Test retrieving complete GlobalHouse configuration."""
        gh_config = config.get_retailer_config('GlobalHouse', 'all')

        assert gh_config is not None
        assert 'fuzzy_matching' in gh_config
        assert 'weights' in gh_config
        assert 'rationale' in gh_config
        assert '97.1% false negative rate' in gh_config['rationale']

    def test_get_retailer_config_dohome_all(self):
        """Test retrieving complete DoHome configuration."""
        dohome_config = config.get_retailer_config('DoHome', 'all')

        assert dohome_config is not None
        assert 'fuzzy_matching' in dohome_config
        assert 'weights' in dohome_config
        assert 'rationale' in dohome_config

    def test_get_retailer_config_fuzzy_matching_only(self):
        """Test retrieving only fuzzy matching configuration."""
        fuzzy = config.get_retailer_config('HomePro', 'fuzzy_matching')

        assert fuzzy is not None
        assert 'min_brand_similarity' in fuzzy
        assert 'min_model_similarity' in fuzzy
        assert 'min_name_similarity' in fuzzy

    def test_get_retailer_config_weights_only(self):
        """Test retrieving only weight configuration."""
        weights = config.get_retailer_config('HomePro', 'weights')

        assert weights is not None
        assert 'model' in weights
        assert 'brand' in weights
        assert 'product_name' in weights

    def test_get_retailer_config_rationale_only(self):
        """Test retrieving only rationale."""
        rationale = config.get_retailer_config('HomePro', 'rationale')

        assert isinstance(rationale, str)
        assert len(rationale) > 0

    def test_get_retailer_config_fallback_to_global(self):
        """Test that unknown retailers fall back to global config."""
        unknown_config = config.get_retailer_config('UnknownRetailer', 'all')

        assert unknown_config is not None
        assert unknown_config['fuzzy_matching'] == config.FUZZY_MATCHING
        assert unknown_config['weights'] == config.MATCHING_WEIGHTS

    def test_get_retailer_config_fallback_fuzzy(self):
        """Test fallback for unknown retailer fuzzy matching."""
        fuzzy = config.get_retailer_config('UnknownRetailer', 'fuzzy_matching')
        assert fuzzy == config.FUZZY_MATCHING

    def test_get_retailer_config_fallback_weights(self):
        """Test fallback for unknown retailer weights."""
        weights = config.get_retailer_config('UnknownRetailer', 'weights')
        assert weights == config.MATCHING_WEIGHTS


class TestRetailerSpecificThresholds:
    """Test retailer-specific fuzzy matching thresholds."""

    def test_homepro_stricter_thresholds(self):
        """HomePro should have STRICTER thresholds than global to reduce false positives."""
        global_brand = config.FUZZY_MATCHING['min_brand_similarity']
        global_model = config.FUZZY_MATCHING['min_model_similarity']
        global_name = config.FUZZY_MATCHING['min_name_similarity']

        homepro_config = config.get_retailer_config('HomePro', 'fuzzy_matching')

        # HomePro should be stricter (higher thresholds)
        assert homepro_config['min_brand_similarity'] >= global_brand
        assert homepro_config['min_model_similarity'] >= global_model
        assert homepro_config['min_name_similarity'] >= global_name

    def test_globalhouse_looser_thresholds(self):
        """GlobalHouse should have LOOSER thresholds than global to increase recall."""
        global_brand = config.FUZZY_MATCHING['min_brand_similarity']
        global_model = config.FUZZY_MATCHING['min_model_similarity']
        global_name = config.FUZZY_MATCHING['min_name_similarity']

        gh_config = config.get_retailer_config('GlobalHouse', 'fuzzy_matching')

        # GlobalHouse should be looser (lower thresholds)
        assert gh_config['min_brand_similarity'] <= global_brand
        assert gh_config['min_model_similarity'] <= global_model
        assert gh_config['min_name_similarity'] <= global_name

    def test_dohome_stricter_thresholds(self):
        """DoHome should have STRICTER model thresholds to reduce false positives."""
        global_model = config.FUZZY_MATCHING['min_model_similarity']
        global_name = config.FUZZY_MATCHING['min_name_similarity']

        dohome_config = config.get_retailer_config('DoHome', 'fuzzy_matching')

        # DoHome should be stricter on model and name
        assert dohome_config['min_model_similarity'] >= global_model
        assert dohome_config['min_name_similarity'] >= global_name

    def test_get_fuzzy_threshold_homepro(self):
        """Test get_fuzzy_threshold helper function for HomePro."""
        brand_threshold = config.get_fuzzy_threshold('brand', 'HomePro')
        model_threshold = config.get_fuzzy_threshold('model', 'HomePro')

        assert brand_threshold == 90  # INCREASED from 85
        assert model_threshold == 85  # INCREASED from 80

    def test_get_fuzzy_threshold_globalhouse(self):
        """Test get_fuzzy_threshold helper function for GlobalHouse."""
        brand_threshold = config.get_fuzzy_threshold('brand', 'GlobalHouse')
        model_threshold = config.get_fuzzy_threshold('model', 'GlobalHouse')

        assert brand_threshold == 80  # DECREASED from 85
        assert model_threshold == 75  # DECREASED from 80

    def test_get_fuzzy_threshold_no_retailer(self):
        """Test get_fuzzy_threshold without retailer uses global config."""
        brand_threshold = config.get_fuzzy_threshold('brand')
        assert brand_threshold == config.FUZZY_MATCHING['min_brand_similarity']


class TestRetailerSpecificWeights:
    """Test retailer-specific matching weights."""

    def test_homepro_model_weight_increased(self):
        """HomePro should have HIGHER model weight to distinguish variants."""
        global_model_weight = config.MATCHING_WEIGHTS['model']
        homepro_weights = config.get_retailer_config('HomePro', 'weights')

        assert homepro_weights['model'] > global_model_weight
        assert homepro_weights['model'] == 30  # INCREASED from 20

    def test_homepro_description_weight_increased(self):
        """HomePro should have HIGHER description weight (detailed descriptions)."""
        global_desc_weight = config.MATCHING_WEIGHTS['description']
        homepro_weights = config.get_retailer_config('HomePro', 'weights')

        assert homepro_weights['description'] > global_desc_weight
        assert homepro_weights['description'] == 10  # INCREASED from 5

    def test_globalhouse_name_weight_increased(self):
        """GlobalHouse should have HIGHER name weight (different naming structure)."""
        global_name_weight = config.MATCHING_WEIGHTS['product_name']
        gh_weights = config.get_retailer_config('GlobalHouse', 'weights')

        assert gh_weights['product_name'] > global_name_weight
        assert gh_weights['product_name'] == 35  # INCREASED from 25

    def test_globalhouse_brand_weight_decreased(self):
        """GlobalHouse should have LOWER brand weight (less reliable)."""
        global_brand_weight = config.MATCHING_WEIGHTS['brand']
        gh_weights = config.get_retailer_config('GlobalHouse', 'weights')

        assert gh_weights['brand'] < global_brand_weight
        assert gh_weights['brand'] == 15  # DECREASED from 20

    def test_dohome_model_weight_increased(self):
        """DoHome should have HIGHER model weight to distinguish size variants."""
        global_model_weight = config.MATCHING_WEIGHTS['model']
        dohome_weights = config.get_retailer_config('DoHome', 'weights')

        assert dohome_weights['model'] > global_model_weight
        assert dohome_weights['model'] == 30  # INCREASED from 20

    def test_get_weight_for_retailer_homepro(self):
        """Test get_weight_for_retailer helper function for HomePro."""
        model_weight = config.get_weight_for_retailer('model', 'HomePro')
        brand_weight = config.get_weight_for_retailer('brand', 'HomePro')

        assert model_weight == 30
        assert brand_weight == 20

    def test_get_weight_for_retailer_globalhouse(self):
        """Test get_weight_for_retailer helper function for GlobalHouse."""
        name_weight = config.get_weight_for_retailer('product_name', 'GlobalHouse')
        brand_weight = config.get_weight_for_retailer('brand', 'GlobalHouse')

        assert name_weight == 35
        assert brand_weight == 15

    def test_get_weight_for_retailer_no_retailer(self):
        """Test get_weight_for_retailer without retailer uses global config."""
        model_weight = config.get_weight_for_retailer('model')
        assert model_weight == config.MATCHING_WEIGHTS['model']


class TestConfigurationValidation:
    """Test validation of retailer-specific configurations."""

    def test_all_retailer_weights_sum_to_100(self):
        """All retailer-specific weights must sum to exactly 100%."""
        for retailer in ['HomePro', 'GlobalHouse', 'DoHome']:
            weights = config.get_retailer_config(retailer, 'weights')
            total = sum(weights.values())
            assert total == 100, f"{retailer} weights sum to {total}, must be 100"

    def test_all_thresholds_in_valid_range(self):
        """All fuzzy thresholds must be 0-100."""
        for retailer in ['HomePro', 'GlobalHouse', 'DoHome']:
            fuzzy = config.get_retailer_config(retailer, 'fuzzy_matching')
            for key, value in fuzzy.items():
                if key.startswith('min_') and key.endswith('_similarity'):
                    assert 0 <= value <= 100, f"{retailer} {key}={value} out of range"

    def test_validate_config_passes_with_retailer_configs(self):
        """Test that validate_config() passes with retailer configs."""
        # Should not raise any assertions
        config.validate_config()

    def test_retailer_specific_config_exists(self):
        """Test that RETAILER_SPECIFIC_CONFIG is defined and populated."""
        assert hasattr(config, 'RETAILER_SPECIFIC_CONFIG')
        assert len(config.RETAILER_SPECIFIC_CONFIG) >= 3
        assert 'HomePro' in config.RETAILER_SPECIFIC_CONFIG
        assert 'GlobalHouse' in config.RETAILER_SPECIFIC_CONFIG
        assert 'DoHome' in config.RETAILER_SPECIFIC_CONFIG


class TestExpectedImprovements:
    """Test that configuration reflects expected improvements from research."""

    def test_homepro_expected_improvement_documented(self):
        """HomePro config should document expected improvement."""
        homepro_config = config.get_retailer_config('HomePro', 'all')
        assert 'expected_improvement' in homepro_config
        assert '32.65%' in homepro_config['expected_improvement']
        assert '42-45%' in homepro_config['expected_improvement']

    def test_globalhouse_expected_improvement_documented(self):
        """GlobalHouse config should document expected improvement."""
        gh_config = config.get_retailer_config('GlobalHouse', 'all')
        assert 'expected_improvement' in gh_config
        assert '5.30%' in gh_config['expected_improvement']
        assert '20%' in gh_config['expected_improvement']

    def test_dohome_expected_improvement_documented(self):
        """DoHome config should document expected improvement."""
        dohome_config = config.get_retailer_config('DoHome', 'all')
        assert 'expected_improvement' in dohome_config
        assert '28.98%' in dohome_config['expected_improvement']
        assert '38-40%' in dohome_config['expected_improvement']


class TestBackwardCompatibility:
    """Test backward compatibility with existing code."""

    def test_get_weight_without_retailer_works(self):
        """Original get_weight() function still works without retailer."""
        weight = config.get_weight('model')
        assert weight == config.MATCHING_WEIGHTS['model']

    def test_get_fuzzy_threshold_without_retailer_works(self):
        """Original get_fuzzy_threshold() still works without retailer."""
        threshold = config.get_fuzzy_threshold('brand')
        assert threshold == config.FUZZY_MATCHING['min_brand_similarity']

    def test_none_retailer_uses_global_config(self):
        """Passing None as retailer should use global config."""
        weight = config.get_weight_for_retailer('model', None)
        assert weight == config.MATCHING_WEIGHTS['model']

        threshold = config.get_fuzzy_threshold('brand', None)
        assert threshold == config.FUZZY_MATCHING['min_brand_similarity']


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
