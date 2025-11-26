"""
Integration tests for E2E specification validation in auto-matcher.

Tests the integration of specification matching with auto-validation rules.
"""

import pytest
from apps.specification_matcher import check_specification_compatibility


class TestE2ESpecificationValidation:
    """Integration tests for specification validation in E2E matching."""

    def test_ison_lock_40mm_vs_50mm_rejected(self):
        """
        Test that ISON locks with different sizes are rejected.

        This is a critical false positive that should be prevented.
        """
        product_name = "กุญแจลูกปืน ISON 877 CP 40MM"
        candidate_name = "กุญแจลูกปืน ISON 877 CP 50MM"
        category = "locks"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be incompatible due to different sizes
        assert compatible is False, "ISON 40MM and 50MM locks should be incompatible"
        assert '40' in reason and '50' in reason, f"Reason should mention both sizes: {reason}"
        assert 'dimension' in reason.lower(), f"Reason should mention dimensions: {reason}"

    def test_ison_lock_40mm_thai_english_accepted(self):
        """
        Test that ISON locks with same size in different languages are accepted.

        This ensures we don't over-reject valid matches.
        """
        product_name = "กุญแจลูกปืน ISON 877 CP 40MM"
        candidate_name = "กุญแจลูกปืน ISON 877 CP 40 มม"
        category = "locks"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be compatible (same size, different language)
        assert compatible is True, "ISON 40MM (English) and 40มม (Thai) should be compatible"
        assert score >= 0.9, f"Score should be high for exact match: {score}"

    def test_scg_pipe_class5_vs_class13_rejected(self):
        """
        Test that SCG pipes with different classes are rejected.

        Different pipe classes are critical specifications.
        """
        product_name = "SCG ท่อ PVC Class 5"
        candidate_name = "SCG ท่อ PVC Class 13.5"
        category = "pipes"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be incompatible due to different classes
        assert compatible is False, "SCG Class 5 and Class 13.5 should be incompatible"
        assert 'class' in reason.lower(), f"Reason should mention class: {reason}"

    def test_paint_5l_vs_17_5l_rejected(self):
        """
        Test that paint with significantly different volumes are rejected.

        5L vs 17.5L is > 10% tolerance for paint category.
        """
        product_name = "สีทาอะครีลิค TOA 5 ลิตร"
        candidate_name = "สีทาอะครีลิค TOA 17.5 ลิตร"
        category = "paint"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be incompatible (difference > 10% tolerance)
        assert compatible is False, "5L and 17.5L paint should be incompatible"
        assert 'volume' in reason.lower(), f"Reason should mention volume: {reason}"

    def test_pliers_10inch_thai_english_accepted(self):
        """
        Test that pliers with same size in Thai/English are accepted.

        Ensures cross-language matching works correctly.
        """
        product_name = "คีมล๊อคปากตรง SOLO รุ่น 2000 ขนาด 10 นิ้ว"
        candidate_name = "คีมล็อกปากตรง SOLO NO.2000 10 INCH"
        category = "tools"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be compatible
        assert compatible is True, "10นิ้ว and 10 INCH should be compatible"
        assert score >= 0.9, f"Score should be high: {score}"

    def test_stanley_wrench_different_sizes_rejected(self):
        """
        Test STANLEY wrenches with different sizes are rejected.

        Real-world example from specification document.
        """
        product_name = "ประแจปากตาย STANLEY 40MM"
        candidate_name = "ประแจปากตาย STANLEY 50MM"
        category = "tools"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be incompatible
        assert compatible is False, "STANLEY 40MM and 50MM wrenches should be incompatible"
        assert '40' in reason and '50' in reason, f"Reason should mention sizes: {reason}"

    def test_motor_different_voltage_rejected(self):
        """
        Test that motors with different voltages are rejected.

        Voltage is a critical specification for electronics.
        """
        product_name = "มอเตอร์ 220V 1500W"
        candidate_name = "มอเตอร์ 110V 1500W"
        category = "electronics"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be incompatible
        assert compatible is False, "220V and 110V motors should be incompatible"
        assert 'voltage' in reason.lower(), f"Reason should mention voltage: {reason}"

    def test_adapter_voltage_range_accepted(self):
        """
        Test that voltage range includes specific voltage.

        110-240V range should accept 220V.
        """
        product_name = "อะแดปเตอร์ 110-240V"
        candidate_name = "อะแดปเตอร์ 220V"
        category = "electronics"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be compatible (220V within 110-240V range)
        assert compatible is True, "220V should be compatible with 110-240V range"

    def test_no_specification_products_accepted(self):
        """
        Test that products without specifications are accepted (fail-safe).

        This ensures we don't over-reject when specs are missing.
        """
        product_name = "ค้อนทุบไม้"
        candidate_name = "ค้อนทุบไม้แบบมือถือ"
        category = "tools"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be compatible (no specs to mismatch)
        assert compatible is True, "Products without specs should be compatible"

    def test_furniture_within_tolerance_accepted(self):
        """
        Test that furniture with dimensions within ±5% tolerance are accepted.

        Tolerant categories should allow small variations.
        """
        product_name = "โต๊ะทำงาน 100 CM"
        candidate_name = "โต๊ะทำงาน 102 CM"
        category = "furniture"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be compatible (2% difference < 5% tolerance)
        assert compatible is True, "Furniture with 2% difference should be compatible"

    def test_furniture_outside_tolerance_rejected(self):
        """
        Test that furniture with dimensions outside ±5% tolerance are rejected.
        """
        product_name = "โต๊ะทำงาน 100 CM"
        candidate_name = "โต๊ะทำงาน 110 CM"
        category = "furniture"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Should be incompatible (10% difference > 5% tolerance)
        assert compatible is False, "Furniture with 10% difference should be incompatible"


class TestAutoValidationRulesIntegration:
    """
    Test auto-validation rules with specification checking.

    These tests simulate the auto-validation logic in adw_e2e_auto_matcher.py
    """

    def test_perfect_brand_no_model_different_specs(self):
        """
        Test Rule 4: Perfect brand + perfect price but different specs.

        This should NOT be auto-accepted due to specification mismatch.
        """
        # Simulate Rule 4 conditions
        brand_sim = 98  # Perfect brand
        model_sim = 5   # No model data
        price_diff = 3  # Perfect price
        name_sim = 70   # Good name similarity

        # Check specifications
        product_name = "ISON 877 CP 40MM"
        candidate_name = "ISON 877 CP 50MM"
        category = "locks"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Even though Rule 4 conditions are met, specs are incompatible
        # So this should NOT be auto-accepted
        assert compatible is False, "Should fail spec check despite meeting Rule 4 conditions"

        # Simulate the rule logic
        rule4_conditions_met = (
            brand_sim >= 98 and
            model_sim < 10 and
            price_diff < 5 and
            name_sim >= 65
        )

        assert rule4_conditions_met is True, "Rule 4 conditions should be met"

        # But spec check prevents auto-accept
        should_auto_accept = rule4_conditions_met and compatible
        assert should_auto_accept is False, "Should not auto-accept due to spec mismatch"

    def test_perfect_brand_no_model_same_specs(self):
        """
        Test Rule 4: Perfect brand + perfect price with compatible specs.

        This should be auto-accepted.
        """
        # Simulate Rule 4 conditions
        brand_sim = 98
        model_sim = 5
        price_diff = 3
        name_sim = 70

        # Check specifications
        product_name = "ISON 877 CP 40MM"
        candidate_name = "ISON 877 CP 40 มม"  # Same size, different language
        category = "locks"

        compatible, score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Specs are compatible
        assert compatible is True, "Should pass spec check"

        # Simulate the rule logic
        rule4_conditions_met = (
            brand_sim >= 98 and
            model_sim < 10 and
            price_diff < 5 and
            name_sim >= 65
        )

        assert rule4_conditions_met is True, "Rule 4 conditions should be met"

        # Spec check allows auto-accept
        should_auto_accept = rule4_conditions_met and compatible
        assert should_auto_accept is True, "Should auto-accept with compatible specs"


class TestPreRankingSpecificationPenalty:
    """
    Test pre-ranking score adjustment based on specification compatibility.

    Simulates the _pre_rank_candidates() logic.
    """

    def test_incompatible_specs_penalty(self):
        """
        Test that incompatible specs receive 0.5x penalty in pre-ranking.
        """
        # Base score before spec adjustment
        base_score = 80.0

        # Check specifications
        product_name = "ISON 877 CP 40MM"
        candidate_name = "ISON 877 CP 50MM"
        category = "locks"

        compatible, spec_score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Simulate pre-ranking penalty
        if not compatible:
            adjusted_score = base_score * 0.5  # Apply penalty
        else:
            adjusted_score = base_score

        assert compatible is False, "Specs should be incompatible"
        assert adjusted_score == 40.0, f"Score should be halved: {adjusted_score}"

    def test_exact_spec_match_bonus(self):
        """
        Test that exact spec matches receive 1.1x bonus in pre-ranking.
        """
        # Base score before spec adjustment
        base_score = 80.0

        # Check specifications
        product_name = "ISON 877 CP 40MM"
        candidate_name = "ISON 877 CP 40MM"
        category = "locks"

        compatible, spec_score, reason = check_specification_compatibility(
            product_name, candidate_name, category
        )

        # Simulate pre-ranking bonus
        if compatible and spec_score >= 0.95:
            adjusted_score = base_score * 1.1  # Apply bonus
        else:
            adjusted_score = base_score

        assert compatible is True, "Specs should be compatible"
        assert spec_score == 1.0, "Spec score should be perfect"
        assert adjusted_score == 88.0, f"Score should get 10% bonus: {adjusted_score}"


if __name__ == '__main__':
    # Run tests with pytest
    pytest.main([__file__, '-v'])
