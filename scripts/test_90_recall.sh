#!/bin/bash
#
# Quick test script to verify 90% recall optimizations
#

echo "================================================================"
echo "  90% RECALL OPTIMIZATION TEST"
echo "  Testing aggressive settings for maximum recall"
echo "================================================================"

# Test with increasingly aggressive settings
echo -e "\n=== Test 1: Current optimized defaults (baseline) ==="
echo "Threshold: 20%, Max candidates: 20, Relaxed auto-reject"
uv run adws/adw_e2e_auto_matcher.py \
    --max-products 100 \
    --retailers HomePro \
    --validation-model haiku 2>&1 | grep -E "Recall:|Precision:|F1-Score:"

echo -e "\n=== Test 2: Very low threshold ==="
echo "Threshold: 15%, Max candidates: 25"
uv run adws/adw_e2e_auto_matcher.py \
    --max-products 100 \
    --retailers HomePro \
    --validation-model haiku \
    --fuzzy-threshold 15 \
    --max-candidates 25 2>&1 | grep -E "Recall:|Precision:|F1-Score:"

echo -e "\n=== Test 3: Disable auto-validation completely ==="
echo "No auto-rejection, all candidates go to LLM"
uv run adws/adw_e2e_auto_matcher.py \
    --max-products 100 \
    --retailers HomePro \
    --validation-model haiku \
    --fuzzy-threshold 20 \
    --disable-auto-validation 2>&1 | grep -E "Recall:|Precision:|F1-Score:"

echo -e "\n=== Test 4: Multi-modal with images ==="
echo "Adding image similarity for better matching"
uv run adws/adw_e2e_auto_matcher.py \
    --max-products 100 \
    --retailers HomePro \
    --validation-model haiku \
    --use-images \
    --smart-image-matching \
    --image-weight 0.25 2>&1 | grep -E "Recall:|Precision:|F1-Score:"

echo -e "\n=== Test 5: Maximum aggression ==="
echo "Threshold: 10%, Max candidates: 30, No auto-reject, Multi-modal"
uv run adws/adw_e2e_auto_matcher.py \
    --max-products 100 \
    --retailers HomePro \
    --validation-model haiku \
    --fuzzy-threshold 10 \
    --max-candidates 30 \
    --disable-auto-validation \
    --use-images \
    --image-weight 0.3 2>&1 | grep -E "Recall:|Precision:|F1-Score:"

echo -e "\n================================================================"
echo "  TEST COMPLETE - Check which configuration achieves 90% recall"
echo "================================================================"