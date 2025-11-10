# Chore: Optimize Product Matching Algorithm

## Metadata
adw_id: `015f91fb`
prompt: `Optimize algorithm for product matching from matching results and reports:
- Comparison Report: apps/output/comparison_report.json
- Summary: apps/output/comparison_summary.txt`

## Chore Description
Optimize the product matching algorithm based on validation results showing poor performance (Precision: 50.77%, Recall: 7.44%, F1-Score: 12.98%). The algorithm currently:
- Makes too many incorrect matches (703 false positives) with high confidence scores that mislead users
- Misses majority of valid matches (9,017 false negatives out of 9,742 expected)
- Has 32 high-confidence errors (>80%) that are particularly concerning

Key issues identified:
1. **High False Positive Rate**: 50.8% precision means half of all matches are incorrect
2. **Very Low Recall**: Only 7.4% of expected matches are found
3. **High-Confidence Errors**: 32 incorrect matches with >80% confidence scores
4. **Retailer-Specific Issues**: Most retailers (BigC, Central, Lazada, Shopee, etc.) have 0% match rate

The optimization should improve matching accuracy by adjusting weights, thresholds, and matching logic based on URL-verified exact matching validation against ground truth test answers.

## Relevant Files
Use these files to complete the chore:

- **apps/product_matcher.py** - Main product matching algorithm with fuzzy matching logic, score calculation, and match filtering. Contains `calculate_match_score()` method that needs optimization.

- **apps/matching_config.py** - Configuration file with matching weights (currently: name=30%, brand=15%, model=15%, category=10%, description=10%, dimensions=10%, material=5%, color=5%), confidence threshold (60%), and fuzzy matching parameters. Primary file for tuning algorithm behavior.

- **apps/output/comparison_report.json** - Detailed validation results with true/false positives/negatives, confidence distributions, and mismatch analysis. Source of optimization insights.

- **apps/output/comparison_summary.txt** - Human-readable summary of algorithm performance with actionable recommendations. Key reference for understanding issues.

- **apps/test_script/compare_matches.py** - Validation script that compares algorithm output against ground truth using URL-verified exact matching. Used to validate improvements.

### New Files
No new files need to be created for this optimization.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Analyze Current Performance Issues
- Read and analyze comparison_summary.txt to understand specific failure patterns
- Examine comparison_report.json to identify:
  - Confidence score distribution for true vs false positives
  - Common characteristics of false negatives (missed matches)
  - High-confidence error patterns (32 cases with >80% confidence)
- Document key findings: why algorithm is too strict (low recall) yet too loose (low precision)
- Identify which field weights are likely causing issues based on mismatch patterns

### 2. Analyze Retailer-Specific Failures
- Review per-retailer performance metrics from comparison_report.json
- Identify retailers with 0% match rate: BigC, Central, Lazada, Shopee, PowerBuy, etc.
- Compare product naming conventions across retailers to understand why matches fail
- Determine if retailer-specific matching rules are needed or if global algorithm changes suffice
- Document retailer-specific data quality issues affecting matching

### 3. Review High-Confidence Errors
- Extract and analyze all 32 high-confidence errors (>80%) from comparison_report.json
- Examine what fields are causing high confidence scores for incorrect matches
- Identify patterns: Are these model number mismatches? Size/dimension differences? Color variations?
- Determine which weights need adjustment to prevent similar errors
- Document specific examples to test against after optimization

### 4. Optimize Matching Weights and Thresholds
- Based on analysis, adjust weights in apps/matching_config.py:
  - Consider increasing brand weight if brand mismatches are common in false positives
  - Consider increasing model weight if model differences cause high-confidence errors
  - Consider decreasing description/category weights if they cause false matches
  - Balance to improve both precision (reduce false positives) and recall (increase true positives)
- Adjust MINIMUM_CONFIDENCE_THRESHOLD:
  - Current: 60% - Consider lowering to improve recall (find more matches)
  - But ensure doesn't hurt precision (avoid more false positives)
  - May need iterative testing to find optimal threshold
- Update field-specific similarity thresholds in FUZZY_MATCHING config:
  - Adjust min_brand_similarity, min_model_similarity based on error patterns
  - Consider stricter thresholds for critical fields to reduce false positives

### 5. Improve Text Normalization for Thai Language
- Review normalize_text() method in apps/product_matcher.py
- Analyze if Thai text normalization is causing missed matches (low recall)
- Consider improvements:
  - Better handling of Thai vowels and tone marks
  - Common Thai abbreviations and variations
  - Unit normalization (ซม., cm, เซนติเมตร)
  - Size/color variations in Thai language
- Implement improvements while preserving performance

### 6. Enhance Dimension and Specification Matching
- Review compare_dimensions() method in apps/product_matcher.py
- Analyze if dimension tolerance (current: 5%) is appropriate
- Check if dimension extraction handles Thai text (e.g., "80 x 200 ซม.")
- Consider improvements:
  - Better number extraction from mixed Thai-English text
  - Smarter unit conversion and normalization
  - Appropriate tolerance based on product categories
- Update DIMENSION_MATCHING config if needed

### 7. Implement Stricter Brand/Model Matching
- Add validation in calculate_match_score() to penalize matches with:
  - Different brands (unless fuzzy match is very high)
  - Different model numbers (critical for electronics, appliances)
  - Significantly different dimensions (indicates different products)
- Consider implementing minimum thresholds for critical fields:
  - If brand similarity < 80%, reduce overall score significantly
  - If model exists but doesn't match, reduce score more aggressively
- Add safeguards against high-confidence errors

### 8. Run Validation and Measure Improvement
- Run the updated product matcher: `python3 apps/product_matcher.py --verbose`
- Run comparison validation: `python3 apps/test_script/compare_matches.py --verbose`
- Compare new metrics against baseline:
  - Target: Precision > 75% (current: 50.77%)
  - Target: Recall > 30% (current: 7.44%)
  - Target: F1-Score > 40% (current: 12.98%)
  - Target: High-confidence errors < 10 (current: 32)
- Document improvements and any regressions by retailer

### 9. Iterate Based on Results
- If targets not met, analyze what improved and what didn't
- Review new false positives/negatives patterns
- Adjust weights and thresholds incrementally
- Re-run validation after each adjustment
- Document the iterative process and rationale for changes
- Continue until acceptable performance is achieved or identify data quality blockers

### 10. Document Final Configuration and Results
- Update configuration comments in apps/matching_config.py with rationale
- Document final performance metrics in optimization summary
- Create list of remaining issues that require data quality improvements
- Document any retailer-specific issues that couldn't be resolved algorithmically
- Provide recommendations for future improvements (e.g., ML-based matching, retailer-specific rules)

## Validation Commands
Execute these commands to validate the chore is complete:

**Step 8 - Run matching and validation:**
```bash
cd /Users/tachongrak/Projects/productmatch
python3 apps/product_matcher.py --verbose
python3 apps/test_script/compare_matches.py --verbose
```

**Verify improvements:**
```bash
# Check that new results show improved metrics
grep -A 5 "ACCURACY METRICS" apps/output/comparison_summary.txt

# Verify high-confidence errors reduced
grep "HIGH CONFIDENCE ERRORS" apps/output/comparison_summary.txt

# Check per-retailer improvements
grep -A 3 "BREAKDOWN BY RETAILER" apps/output/comparison_summary.txt
```

**Validate configuration syntax:**
```bash
python3 apps/matching_config.py
```

**Success Criteria:**
- Precision improved to > 75% (from 50.77%)
- Recall improved to > 30% (from 7.44%)
- F1-Score improved to > 40% (from 12.98%)
- High-confidence errors reduced to < 10 (from 32)
- At least 3-4 retailers show non-zero match rates

## Notes

### Current Algorithm Performance (Baseline)
- **Precision**: 50.77% - Half of all matches are incorrect
- **Recall**: 7.44% - Missing 92.56% of valid matches
- **F1-Score**: 12.98% - Poor overall performance
- **True Positives**: 725 correct matches
- **False Positives**: 703 incorrect matches (many with high confidence)
- **False Negatives**: 9,017 missed matches

### Key Optimization Strategies
1. **Balance precision vs recall**: Current algorithm is paradoxically both too strict (low recall) and too loose (low precision)
2. **Fix high-confidence errors**: These are systematic issues in weight configuration
3. **Improve Thai language handling**: Many misses likely due to Thai text normalization issues
4. **Stricter critical field matching**: Brand and model should be weighted more heavily
5. **Iterative approach**: Small adjustments + validation loops rather than big changes

### Recommendations from Comparison Report
1. **CRITICAL**: Review matching weights - high confidence errors indicate systematic issues
2. **HIGH**: Algorithm too strict - missing 9,017 valid matches
3. **HIGH**: Too many wrong matches affecting user trust
4. **MEDIUM**: Retailer-specific data quality issues (especially for retailers with 0% matches)

### Potential Challenges
- **Trade-off**: Improving recall may hurt precision and vice versa
- **Data Quality**: Some issues may be unsolvable without better product data
- **Thai Language**: Normalization complexity for Thai text mixed with English/numbers
- **Retailer Variations**: Different naming conventions may require retailer-specific handling
- **Ground Truth Coverage**: 109 unmapped products in test data (validation limitation)
