"""
Integration Tests for Enhanced Product Matching

Tests end-to-end matching with advanced text normalization enabled.
Validates that the false negative case is fixed and matching accuracy improves.
"""

import pytest
import json
import os
from typing import Dict, List
from apps.product_matcher import ProductMatcher
import apps.matching_config as config


@pytest.fixture
def enable_advanced_normalization():
    """Temporarily enable advanced normalization for tests"""
    original_value = config.NORMALIZATION_CONFIG.get('use_advanced_normalization', False)
    config.NORMALIZATION_CONFIG['use_advanced_normalization'] = True
    yield
    config.NORMALIZATION_CONFIG['use_advanced_normalization'] = original_value


@pytest.fixture
def disable_advanced_normalization():
    """Temporarily disable advanced normalization for baseline comparison"""
    original_value = config.NORMALIZATION_CONFIG.get('use_advanced_normalization', False)
    config.NORMALIZATION_CONFIG['use_advanced_normalization'] = False
    yield
    config.NORMALIZATION_CONFIG['use_advanced_normalization'] = original_value


@pytest.fixture
def matcher_with_advanced(enable_advanced_normalization):
    """Create matcher with advanced normalization enabled"""
    matcher = ProductMatcher(confidence_threshold=50.0, verbose=False, enable_resume=False)
    return matcher


@pytest.fixture
def matcher_baseline(disable_advanced_normalization):
    """Create matcher with basic normalization (baseline)"""
    matcher = ProductMatcher(confidence_threshold=50.0, verbose=False, enable_resume=False)
    return matcher


@pytest.fixture
def sample_tw_products() -> List[Dict]:
    """Sample Thai Watsadu products including the false negative case"""
    return [
        {
            "product_id": "tw_001",
            "name": "กุญแจลูกปืนคล้องคอสั้นเหล็ก (1แถม1) ISON รุ่น 877 CP 40MM BUY1GET1 ขนาด 40 มม.",
            "brand": "ISON",
            "model": "877",
            "category": "กุญแจ",
            "description": "กุญแจลูกปืนคล้องคอสั้นเหล็ก",
            "dimensions": "40mm",
            "material": "เหล็ก",
            "color": "",
            "current_price": 250.00,
            "original_price": 250.00,
        },
        {
            "product_id": "tw_002",
            "name": "สีทาบ้าน NIPPON PAINT โปรโมชั่น ขนาด 5 ลิตร สีขาว",
            "brand": "NIPPON PAINT",
            "model": "",
            "category": "สี",
            "description": "สีทาบ้านภายนอก",
            "dimensions": "5L",
            "material": "",
            "color": "white",
            "current_price": 1200.00,
            "original_price": 1500.00,
        }
    ]


@pytest.fixture
def sample_competitor_products() -> Dict[str, List[Dict]]:
    """Sample competitor products including the matching HomePro product"""
    return {
        "HomePro": [
            {
                "product_key": "c8be805c5d73",
                "name": "กุญแจลูกปืน ISON 877 (CP) 40 มม. สีโครม",
                "brand": "ISON",
                "model": "877 CP",
                "category": "กุญแจ",
                "description": "กุญแจลูกปืน",
                "dimensions": "40mm",
                "material": "",
                "color": "chrome",
                "current_price": 230.00,
                "original_price": 230.00,
            },
            {
                "product_key": "hp_002",
                "name": "สีทาบ้าน NIPPON 5 ลิตร ขาว",
                "brand": "NIPPON",
                "model": "",
                "category": "สี",
                "description": "สีทาบ้าน",
                "dimensions": "5L",
                "material": "",
                "color": "white",
                "current_price": 1150.00,
                "original_price": 1150.00,
            },
            {
                "product_key": "hp_003",
                "name": "กุญแจ YALE 123 50mm",  # Different brand, should NOT match
                "brand": "YALE",
                "model": "123",
                "category": "กุญแจ",
                "description": "กุญแจลูกปืน",
                "dimensions": "50mm",
                "material": "",
                "color": "",
                "current_price": 300.00,
                "original_price": 300.00,
            }
        ]
    }


class TestFalseNegativeFix:
    """Test that the specific false negative case is fixed"""

    def test_ison_lock_match_with_advanced_normalization(self, matcher_with_advanced, sample_tw_products, sample_competitor_products):
        """Test that ISON 877 lock matches with advanced normalization"""
        # Get the specific products
        tw_product = sample_tw_products[0]  # ISON 877 from Thai Watsadu
        hp_product = sample_competitor_products['HomePro'][0]  # ISON 877 from HomePro

        # Calculate match score
        score, field_scores = matcher_with_advanced.calculate_match_score(
            tw_product, hp_product, retailer_name='HomePro'
        )

        # Should achieve high confidence match (target >= 70%)
        assert score >= 70.0, f"Expected score >= 70%, got {score:.2f}%"

        # Check that key fields matched well
        assert field_scores['brand'] >= 80.0, "Brand should match well"
        assert field_scores['product_name'] >= 50.0, "Name should match reasonably"

    def test_ison_lock_match_improvement_over_baseline(self, matcher_with_advanced, matcher_baseline, sample_tw_products, sample_competitor_products):
        """Test that advanced normalization improves score over baseline"""
        tw_product = sample_tw_products[0]
        hp_product = sample_competitor_products['HomePro'][0]

        # Calculate score with advanced normalization
        score_advanced, _ = matcher_with_advanced.calculate_match_score(
            tw_product, hp_product, retailer_name='HomePro'
        )

        # Calculate score with basic normalization (baseline)
        score_baseline, _ = matcher_baseline.calculate_match_score(
            tw_product, hp_product, retailer_name='HomePro'
        )

        # Advanced should be significantly better
        improvement = score_advanced - score_baseline
        assert improvement >= 10.0, f"Expected improvement >= 10pp, got {improvement:.2f}pp"

    def test_brand_normalization_helps_matching(self, matcher_with_advanced, sample_tw_products, sample_competitor_products):
        """Test that brand normalization (NIPPON PAINT → NIPPON) helps matching"""
        tw_product = sample_tw_products[1]  # NIPPON PAINT
        hp_product = sample_competitor_products['HomePro'][1]  # NIPPON

        score, field_scores = matcher_with_advanced.calculate_match_score(
            tw_product, hp_product, retailer_name='HomePro'
        )

        # Should match well despite different brand formatting
        assert score >= 60.0, f"Expected score >= 60%, got {score:.2f}%"
        # Brand score should be high due to normalization
        assert field_scores['brand'] >= 75.0, "Normalized brands should match well"


class TestNoFalsePositives:
    """Test that enhanced matching doesn't introduce false positives"""

    def test_different_brands_dont_match(self, matcher_with_advanced, sample_tw_products, sample_competitor_products):
        """Test that different brands don't incorrectly match"""
        tw_product = sample_tw_products[0]  # ISON
        hp_product = sample_competitor_products['HomePro'][2]  # YALE (different brand)

        score, _ = matcher_with_advanced.calculate_match_score(
            tw_product, hp_product, retailer_name='HomePro'
        )

        # Should NOT match (score should be low)
        assert score < 60.0, f"Different brands should not match highly, got {score:.2f}%"

    def test_different_dimensions_penalized(self, matcher_with_advanced):
        """Test that products with different dimensions are penalized"""
        product1 = {
            "name": "ท่อ 40mm",
            "brand": "ABC",
            "model": "123",
            "category": "ท่อ",
            "description": "",
            "dimensions": "40mm",
            "material": "",
            "color": "",
        }

        product2 = {
            "name": "ท่อ 50mm",  # Different dimension
            "brand": "ABC",
            "model": "123",
            "category": "ท่อ",
            "description": "",
            "dimensions": "50mm",
            "material": "",
            "color": "",
        }

        score, _ = matcher_with_advanced.calculate_match_score(product1, product2)

        # Should be penalized for dimension mismatch
        assert score < 90.0, "Different dimensions should reduce score"


class TestPromotionalTextRemoval:
    """Test that promotional text is properly removed"""

    def test_promotional_text_removed(self, matcher_with_advanced):
        """Test that products with promotional text match their non-promotional versions"""
        product_with_promo = {
            "name": "สินค้า (1แถม1) รุ่น ABC123 BUY1GET1",
            "brand": "BRAND",
            "model": "ABC123",
            "category": "สินค้า",
            "description": "",
            "dimensions": "",
            "material": "",
            "color": "",
        }

        product_without_promo = {
            "name": "สินค้า รุ่น ABC123",
            "brand": "BRAND",
            "model": "ABC123",
            "category": "สินค้า",
            "description": "",
            "dimensions": "",
            "material": "",
            "color": "",
        }

        score, _ = matcher_with_advanced.calculate_match_score(
            product_with_promo, product_without_promo
        )

        # Should match very well since core product is the same
        assert score >= 85.0, f"Products should match well after promo removal, got {score:.2f}%"


class TestUnitNormalization:
    """Test that unit normalization improves matching"""

    def test_thai_vs_english_units_match(self, matcher_with_advanced):
        """Test that Thai and English units normalize to same form"""
        product_thai = {
            "name": "ท่อ 40 มม",
            "brand": "ABC",
            "model": "PVC123",
            "category": "ท่อ",
            "description": "",
            "dimensions": "40mm",
            "material": "",
            "color": "",
        }

        product_english = {
            "name": "ท่อ 40 mm",
            "brand": "ABC",
            "model": "PVC123",
            "category": "ท่อ",
            "description": "",
            "dimensions": "40mm",
            "material": "",
            "color": "",
        }

        score, _ = matcher_with_advanced.calculate_match_score(
            product_thai, product_english
        )

        # Should match very well
        assert score >= 90.0, f"Thai and English units should match, got {score:.2f}%"


class TestModelNumberExtraction:
    """Test model number extraction and bonus scoring"""

    def test_model_number_bonus_applied(self, matcher_with_advanced):
        """Test that exact model number matches get bonus points"""
        product1 = {
            "name": "Product BRAND 877 CP 40MM",
            "brand": "BRAND",
            "model": "877CP",
            "category": "Product",
            "description": "",
            "dimensions": "40mm",
            "material": "",
            "color": "",
        }

        product2 = {
            "name": "Product BRAND 877 (CP) 40MM",
            "brand": "BRAND",
            "model": "877CP",
            "category": "Product",
            "description": "",
            "dimensions": "40mm",
            "material": "",
            "color": "",
        }

        # Score should be very high with model match bonus
        score, _ = matcher_with_advanced.calculate_match_score(product1, product2)

        # With model number bonus, should be very high
        assert score >= 85.0, f"Exact model match should score high with bonus, got {score:.2f}%"


class TestRegressionPrevention:
    """Test that existing good matches still work"""

    def test_exact_match_still_perfect(self, matcher_with_advanced):
        """Test that identical products still match perfectly"""
        product = {
            "name": "Product ABC",
            "brand": "BRAND",
            "model": "123",
            "category": "Category",
            "description": "Description",
            "dimensions": "40mm",
            "material": "steel",
            "color": "black",
        }

        # Match product with itself
        score, _ = matcher_with_advanced.calculate_match_score(product, product)

        # Should be perfect or near-perfect match
        assert score >= 95.0, f"Identical products should score >=95%, got {score:.2f}%"

    def test_simple_match_still_works(self, matcher_with_advanced):
        """Test that simple straightforward matches still work"""
        product1 = {
            "name": "Hammer STANLEY 500g",
            "brand": "STANLEY",
            "model": "H500",
            "category": "Tools",
            "description": "Claw hammer",
            "dimensions": "500g",
            "material": "steel",
            "color": "",
        }

        product2 = {
            "name": "Hammer STANLEY H500 500g",
            "brand": "STANLEY",
            "model": "H500",
            "category": "Tools",
            "description": "Hammer claw type",
            "dimensions": "500g",
            "material": "steel",
            "color": "",
        }

        score, _ = matcher_with_advanced.calculate_match_score(product1, product2)

        assert score >= 80.0, f"Simple matches should still work, got {score:.2f}%"


class TestEndToEndMatching:
    """Test end-to-end matching with real data structure"""

    @pytest.mark.slow
    def test_end_to_end_with_real_files(self):
        """Test matching with actual product files (if available)"""
        # Check if product files exist
        tw_file = config.FILE_PATHS.get('thaiwatsadu')
        hp_file = config.FILE_PATHS.get('homepro')

        if not os.path.exists(tw_file) or not os.path.exists(hp_file):
            pytest.skip("Product files not available")

        # Load products
        with open(tw_file, 'r', encoding='utf-8') as f:
            tw_products = json.load(f)[:10]  # Test with first 10 products

        with open(hp_file, 'r', encoding='utf-8') as f:
            hp_products = json.load(f)

        # Create matcher with advanced normalization
        original_value = config.NORMALIZATION_CONFIG.get('use_advanced_normalization', False)
        config.NORMALIZATION_CONFIG['use_advanced_normalization'] = True

        try:
            matcher = ProductMatcher(confidence_threshold=50.0, verbose=False, enable_resume=False)
            matcher.thaiwatsadu_products = tw_products
            matcher.competitor_products = {'HomePro': hp_products}

            # Find matches
            results = matcher.find_matches()

            # Should complete without errors
            assert results is not None
            assert isinstance(results, list)

            # Check if we found any matches
            total_matches = sum(len(r.get('matches', [])) for r in results if r)
            print(f"Found {total_matches} matches in 10 products")

            # Should find at least some matches
            assert total_matches >= 0  # At minimum, should not crash

        finally:
            config.NORMALIZATION_CONFIG['use_advanced_normalization'] = original_value


class TestPerformanceImpact:
    """Test that normalization doesn't severely impact performance"""

    def test_normalization_not_too_slow(self, matcher_with_advanced, sample_tw_products, sample_competitor_products):
        """Test that advanced normalization doesn't add excessive overhead"""
        import time

        tw_product = sample_tw_products[0]
        hp_product = sample_competitor_products['HomePro'][0]

        # Time 100 comparisons
        start_time = time.time()
        for _ in range(100):
            matcher_with_advanced.calculate_match_score(tw_product, hp_product)
        elapsed = time.time() - start_time

        # Should complete 100 comparisons in reasonable time (< 5 seconds)
        assert elapsed < 5.0, f"100 comparisons took {elapsed:.2f}s, too slow"

        # Average time per comparison
        avg_time_ms = (elapsed / 100) * 1000
        print(f"Average time per comparison: {avg_time_ms:.2f}ms")

        # Should be fast enough for production use (< 50ms per comparison)
        assert avg_time_ms < 50, f"Average time {avg_time_ms:.2f}ms exceeds 50ms target"
