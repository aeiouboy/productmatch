#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = [
#   "scikit-learn",
#   "numpy",
# ]
# ///
"""
Test script for ensemble similarity module

Validates that the ensemble similarity functions work correctly with
Thai language text and product matching scenarios.

Usage:
    ./apps/test_ensemble_similarity.py
    or
    uv run apps/test_ensemble_similarity.py
"""

import sys
from pathlib import Path

# Add apps directory to path
sys.path.insert(0, str(Path(__file__).parent))

from ensemble_similarity import (
    compute_cosine_similarity,
    compute_jaccard_similarity,
    compute_sequence_similarity,
    compute_multi_similarity
)
from matching_config import get_ensemble_config, get_ensemble_weights


def test_cosine_similarity():
    """Test cosine similarity function."""
    print("\n=== Testing Cosine Similarity ===")

    # Test 1: Identical texts
    score = compute_cosine_similarity("คีมล็อคปากตรง 10 นิ้ว", "คีมล็อคปากตรง 10 นิ้ว")
    assert score == 100.0, f"Expected 100.0 for identical texts, got {score}"
    print(f"✓ Test 1 (identical): {score}")

    # Test 2: Similar texts
    score = compute_cosine_similarity("คีมล็อคปากตรง", "คีมล็อคปากโค้ง")
    assert score > 50, f"Expected >50 for similar texts, got {score}"
    print(f"✓ Test 2 (similar): {score}")

    # Test 3: Different texts
    score = compute_cosine_similarity("คีมล็อค", "ประแจ")
    assert score < 50, f"Expected <50 for different texts, got {score}"
    print(f"✓ Test 3 (different): {score}")

    # Test 4: Empty string
    score = compute_cosine_similarity("", "test")
    assert score == 0.0, f"Expected 0.0 for empty string, got {score}"
    print(f"✓ Test 4 (empty): {score}")

    print("✓ All cosine similarity tests passed!")


def test_jaccard_similarity():
    """Test Jaccard similarity function."""
    print("\n=== Testing Jaccard Similarity ===")

    # Test 1: Identical texts
    score = compute_jaccard_similarity("คีมล็อค ปากตรง 10 นิ้ว", "คีมล็อค ปากตรง 10 นิ้ว")
    assert score == 100.0, f"Expected 100.0 for identical texts, got {score}"
    print(f"✓ Test 1 (identical): {score}")

    # Test 2: Word reordering (should still score high)
    score = compute_jaccard_similarity("คีมล็อค ปากตรง 10 นิ้ว", "ปากตรง คีมล็อค 10 นิ้ว")
    assert score == 100.0, f"Expected 100.0 for reordered words, got {score}"
    print(f"✓ Test 2 (reordered): {score}")

    # Test 3: Partial match
    score = compute_jaccard_similarity("คีมล็อค ปากตรง", "คีมล็อค ปากโค้ง")
    assert 30 < score < 70, f"Expected 30-70 for partial match, got {score}"
    print(f"✓ Test 3 (partial): {score}")

    # Test 4: No common tokens
    score = compute_jaccard_similarity("คีมล็อค", "ประแจ")
    assert score == 0.0, f"Expected 0.0 for no common tokens, got {score}"
    print(f"✓ Test 4 (no common): {score}")

    print("✓ All Jaccard similarity tests passed!")


def test_sequence_similarity():
    """Test sequence similarity function."""
    print("\n=== Testing Sequence Similarity ===")

    # Test 1: Identical texts
    score = compute_sequence_similarity("คีมล็อคปากตรง", "คีมล็อคปากตรง")
    assert score == 100.0, f"Expected 100.0 for identical texts, got {score}"
    print(f"✓ Test 1 (identical): {score}")

    # Test 2: Typo (should still score high)
    score = compute_sequence_similarity("คีมล็อคปากตรง", "คีมล๊อคปากตรง")
    assert score > 90, f"Expected >90 for typo, got {score}"
    print(f"✓ Test 2 (typo): {score}")

    # Test 3: Model number variation
    score = compute_sequence_similarity("877-CP", "877CP")
    assert score > 85, f"Expected >85 for minor variation, got {score}"
    print(f"✓ Test 3 (variation): {score}")

    # Test 4: Completely different
    score = compute_sequence_similarity("คีมล็อค", "ประแจ")
    assert score < 30, f"Expected <30 for different texts, got {score}"
    print(f"✓ Test 4 (different): {score}")

    print("✓ All sequence similarity tests passed!")


def test_multi_similarity():
    """Test ensemble multi-similarity function."""
    print("\n=== Testing Ensemble Multi-Similarity ===")

    # Test 1: Identical texts
    score = compute_multi_similarity("คีมล็อคปากตรง 10 นิ้ว SOLO", "คีมล็อคปากตรง 10 นิ้ว SOLO")
    assert score == 100.0, f"Expected 100.0 for identical texts, got {score}"
    print(f"✓ Test 1 (identical): {score}")

    # Test 2: Word reordering (should score very high)
    score = compute_multi_similarity("SOLO คีมล็อค ปากตรง", "คีมล็อค ปากตรง SOLO")
    assert score > 90, f"Expected >90 for reordered words, got {score}"
    print(f"✓ Test 2 (reordered): {score}")

    # Test 3: Partial match
    score = compute_multi_similarity("คีมล็อค 877-CP SOLO", "คีมล็อค 877 SOLO")
    assert 70 < score < 95, f"Expected 70-95 for partial match, got {score}"
    print(f"✓ Test 3 (partial): {score}")

    # Test 4: Different products
    score = compute_multi_similarity("คีมล็อค SOLO", "ประแจ SOLO")
    assert score < 50, f"Expected <50 for different products, got {score}"
    print(f"✓ Test 4 (different): {score}")

    # Test 5: Empty string
    score = compute_multi_similarity("", "test")
    assert score == 0.0, f"Expected 0.0 for empty string, got {score}"
    print(f"✓ Test 5 (empty): {score}")

    print("✓ All ensemble multi-similarity tests passed!")


def test_custom_weights():
    """Test ensemble with custom weights."""
    print("\n=== Testing Custom Weights ===")

    # Test with custom weights (favor cosine)
    custom_weights = {'cosine': 0.6, 'jaccard': 0.2, 'sequence': 0.2}
    score1 = compute_multi_similarity(
        "คีมล็อคปากตรง",
        "คีมล็อคปากโค้ง",
        weights=custom_weights
    )
    print(f"✓ Test 1 (custom weights - favor cosine): {score1}")

    # Test with different custom weights (favor jaccard)
    custom_weights = {'cosine': 0.2, 'jaccard': 0.6, 'sequence': 0.2}
    score2 = compute_multi_similarity(
        "คีมล็อคปากตรง",
        "คีมล็อคปากโค้ง",
        weights=custom_weights
    )
    print(f"✓ Test 2 (custom weights - favor jaccard): {score2}")

    # Test with default weights
    score3 = compute_multi_similarity("คีมล็อคปากตรง", "คีมล็อคปากโค้ง")
    print(f"✓ Test 3 (default weights): {score3}")

    # Scores should be different with different weights
    assert score1 != score2, "Different weights should produce different scores"
    print("✓ All custom weights tests passed!")


def test_weight_validation():
    """Test weight validation."""
    print("\n=== Testing Weight Validation ===")

    # Test 1: Weights that don't sum to 1.0 (should raise error)
    try:
        bad_weights = {'cosine': 0.5, 'jaccard': 0.3, 'sequence': 0.3}  # Sum = 1.1
        compute_multi_similarity("test1", "test2", weights=bad_weights)
        assert False, "Should have raised ValueError for weights not summing to 1.0"
    except ValueError as e:
        print(f"✓ Test 1 (weights sum validation): Correctly raised ValueError: {e}")

    # Test 2: Missing weight keys (should raise error)
    try:
        bad_weights = {'cosine': 0.6, 'jaccard': 0.4}  # Missing 'sequence'
        compute_multi_similarity("test1", "test2", weights=bad_weights)
        assert False, "Should have raised ValueError for missing weight keys"
    except ValueError as e:
        print(f"✓ Test 2 (missing keys validation): Correctly raised ValueError: {e}")

    print("✓ All weight validation tests passed!")


def test_config_integration():
    """Test integration with matching_config.py."""
    print("\n=== Testing Config Integration ===")

    # Test 1: Get ensemble config
    config = get_ensemble_config()
    assert 'enabled' in config, "Config should have 'enabled' key"
    assert 'weights' in config, "Config should have 'weights' key"
    print(f"✓ Test 1 (get config): {config}")

    # Test 2: Get ensemble weights
    weights = get_ensemble_weights()
    assert 'cosine' in weights, "Weights should have 'cosine' key"
    assert 'jaccard' in weights, "Weights should have 'jaccard' key"
    assert 'sequence' in weights, "Weights should have 'sequence' key"
    weight_sum = sum(weights.values())
    assert abs(weight_sum - 1.0) < 0.01, f"Weights should sum to 1.0, got {weight_sum}"
    print(f"✓ Test 2 (get weights): {weights}, sum={weight_sum}")

    # Test 3: Use config weights in ensemble
    score = compute_multi_similarity("test text", "test text", weights=weights)
    assert score == 100.0, f"Expected 100.0 for identical texts, got {score}"
    print(f"✓ Test 3 (use config weights): {score}")

    print("✓ All config integration tests passed!")


def test_real_product_scenarios():
    """Test with real product matching scenarios."""
    print("\n=== Testing Real Product Scenarios ===")

    # Scenario 1: Same product, different retailers
    prod1 = "คีมล๊อคปากตรง 10 นิ้ว SOLO 877-40L"
    prod2 = "คีมล็อคปากตรง 10นิ้ว SOLO รุ่น 877-40L"
    score = compute_multi_similarity(prod1, prod2)
    assert score > 65, f"Expected >65 for same product, got {score}"
    print(f"✓ Scenario 1 (same product): {score}")

    # Scenario 2: Same model, different sizes
    prod1 = "คีมล็อคปากตรง SOLO 877-40L (40มม)"
    prod2 = "คีมล็อคปากตรง SOLO 877-50L (50มม)"
    score = compute_multi_similarity(prod1, prod2)
    assert 60 < score < 85, f"Expected 60-85 for different sizes, got {score}"
    print(f"✓ Scenario 2 (different sizes): {score}")

    # Scenario 3: Same brand, different products
    prod1 = "คีมล็อคปากตรง SOLO 877"
    prod2 = "คีมล็อคปากโค้ง SOLO 879"
    score = compute_multi_similarity(prod1, prod2)
    assert 50 < score < 75, f"Expected 50-75 for different models, got {score}"
    print(f"✓ Scenario 3 (different models): {score}")

    # Scenario 4: Completely different products
    prod1 = "คีมล็อคปากตรง SOLO 877"
    prod2 = "ประแจเลื่อน STANLEY 10 นิ้ว"
    score = compute_multi_similarity(prod1, prod2)
    assert score < 40, f"Expected <40 for different products, got {score}"
    print(f"✓ Scenario 4 (different products): {score}")

    print("✓ All real product scenario tests passed!")


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("Ensemble Similarity Module Test Suite")
    print("="*60)

    try:
        test_cosine_similarity()
        test_jaccard_similarity()
        test_sequence_similarity()
        test_multi_similarity()
        test_custom_weights()
        test_weight_validation()
        test_config_integration()
        test_real_product_scenarios()

        print("\n" + "="*60)
        print("✓ ALL TESTS PASSED!")
        print("="*60)
        print("\nEnsemble similarity module is working correctly.")
        print("Ready for production use in adw_e2e_auto_matcher.py")
        return 0

    except AssertionError as e:
        print(f"\n✗ TEST FAILED: {e}")
        return 1
    except Exception as e:
        print(f"\n✗ UNEXPECTED ERROR: {e}")
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
