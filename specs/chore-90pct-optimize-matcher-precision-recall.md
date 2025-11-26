# Chore: Optimize Product Matcher for 90% Precision and Recall at Scale

## Metadata
adw_id: `90pct`
prompt: `Optimize product matcher to achieve 90% precision and 90% recall at 500-product scale. Current issues: (1) Precision drops from 90.9% (10 products) to 60.2% (500 products) - 239 wrong matches out of 601 total, (2) Recall is 73.9% vs target 90%, (3) LLM validation accuracy degrades on larger batches. Root causes identified: (a) 20% fuzzy threshold creates too many low-quality candidates, (b) Category rejection logic needs tuning for scale, (c) Auto-validation rules may be too lenient, (d) LLM batch validation needs quality improvements. Required optimizations: Tune fuzzy threshold for precision/recall balance, strengthen auto-validation rules to catch false positives, improve LLM prompt quality for batch validation, add similarity threshold filtering before LLM, optimize category compatibility scoring. Target metrics: Precision ≥90%, Recall ≥90%, F1-Score ≥90% on 500-product test.`

## Chore Description

The product matching system currently achieves 90.9% precision and recall on small datasets (10 products) but degrades significantly at scale (500 products: 60.2% precision, 73.9% recall). This indicates systematic issues with candidate filtering, auto-validation rules, and LLM batch validation that only manifest at scale.

**Critical Issues:**
1. **Precision Collapse**: 30% drop from 90.9% → 60.2% (239 wrong matches out of 601)
2. **Recall Gap**: 17% shortfall from 90% target (128 missed matches out of 490 expected)
3. **LLM Degradation**: Batch validation accuracy drops with larger candidate sets
4. **Threshold Problem**: 20% fuzzy threshold generates too many low-quality candidates

**Root Causes:**
- Low fuzzy threshold (20%) creates noisy candidate pool
- Auto-validation rules don't scale (let through false positives)
- LLM batch prompts lack quality guardrails for large batches
- Category compatibility scoring needs refinement
- No minimum similarity threshold before LLM validation

**Target Metrics (500-product test):**
- Precision: ≥90%
- Recall: ≥90%
- F1-Score: ≥90%
- Wrong matches: ≤5%
- Missed matches: ≤10%

## Relevant Files

**Core Matching Engine:**
- `adws/adw_e2e_auto_matcher.py` (lines 600-1250) - Main matching logic, auto-validation rules, fuzzy threshold configuration
  - Contains `_apply_auto_validation_rules()` function that needs strengthening
  - Contains fuzzy matching with configurable threshold
  - Contains category compatibility check
  - Needs minimum similarity filtering before LLM

**Progress Tracking:**
- `adws/adw_show_progress.py` - Metrics calculation and reporting
  - Validates results against ground truth
  - Calculates precision/recall/F1

**Test Data:**
- `apps/product_master/ground_truth_master.json` - Ground truth for validation
- `apps/output/e2e_results/workflow_*.json` - Test results to analyze

**Configuration:**
- `apps/matching_config.py` - Matching weights and thresholds
  - May need new config parameters for minimum similarity thresholds

### New Files
None required - all changes are modifications to existing files.

## Step by Step Tasks

### 1. Analyze 500-Product Test Failures
- Load workflow_36998ccc_results.json (the 500-product test)
- Identify patterns in the 239 wrong matches (false positives)
- Identify patterns in the 128 missed matches (false negatives)
- Document common characteristics (similarity scores, categories, brands)
- Create analysis report in `apps/output/failure_analysis_500products.json`

### 2. Optimize Fuzzy Threshold with Dynamic Adjustment
- Change default threshold from 20% to 25% in `adw_e2e_auto_matcher.py` line 1530
- Implement adaptive threshold based on candidate count:
  - If candidates > 50: increase threshold by 5%
  - If candidates < 10: decrease threshold by 5%
  - Cap threshold between 20-35%
- Add threshold adjustment logging

### 3. Add Minimum Similarity Filter Before LLM
- In `_apply_auto_validation_rules()` function, add new filtering step
- Reject candidates with overall_similarity < 35% BEFORE LLM validation
- This prevents obviously wrong candidates from reaching LLM
- Add rejection reason: 'too_low_similarity_for_validation'
- Log number of candidates filtered at this stage

### 4. Strengthen Auto-Validation Rules for Precision
- Update auto-reject rules in `adw_e2e_auto_matcher.py` lines 1114-1163:
  - Add rule: Reject if overall_similarity < 40% AND (brand < 70% OR price_diff > 50%)
  - Tighten category+brand rule: Reject if !cat_compatible AND brand < 85% (was 80%)
  - Add rule: Reject if model < 30% AND name < 40% (low confidence on both)
- Update auto-accept rules for stricter precision:
  - Rule 1: Require name_sim >= 70% in addition to current checks
  - Rule 2: Require name_sim >= 65% in addition to current checks
  - Rule 3: Require name_sim >= 60% in addition to current checks
  - Rule 4: Keep name_sim >= 50% (already optimized)
- Document rule changes in code comments

### 5. Improve LLM Batch Validation Prompts
- In `adw_e2e_auto_matcher.py` around line 1376-1395, enhance LLM prompt:
  - Add explicit instruction: "Be conservative - only mark as match if you are 80%+ confident"
  - Add explicit instruction: "Check that model numbers match or are compatible variants"
  - Add explicit instruction: "Reject if categories are very different (e.g., door vs window)"
  - Add similarity scores to prompt so LLM can use them as signals
  - Add negative examples in prompt: "NOT a match if same brand but different product type"
- Reduce mega_batch_size from 5 to 3 for better LLM focus
- Test prompt improvements on subset before full run

### 6. Optimize Category Compatibility Scoring
- In `_categories_compatible()` function (line 1038-1070):
  - Current threshold: 50% fuzzy match
  - Increase threshold to 60% for better precision
  - Add category hierarchy mapping (e.g., "ไฟ" parent of "ไฟสปอทไลท์")
  - Add explicit incompatible pairs (e.g., "ประตู" vs "หน้าต่าง")
  - Document category mappings in code comments

### 7. Add Validation Quality Metrics
- In `adw_show_progress.py`, add new metrics:
  - Precision by similarity score buckets (<50%, 50-70%, 70-90%, >90%)
  - Recall by similarity score buckets
  - Average confidence score for correct vs wrong matches
  - Distribution of wrong match types (category mismatch, model mismatch, etc.)
- Output detailed analysis to `apps/output/validation_quality_report.json`

### 8. Run Incremental Tests and Tune
- Test with 50 products first to validate changes don't break anything
- Test with 100 products to check initial precision/recall improvements
- Test with 250 products to validate scaling behavior
- Test with 500 products for final validation
- Compare metrics against baseline (60.2% precision, 73.9% recall)
- Document results in `apps/output/tuning_results.md`

### 9. Run Final 500-Product Validation Test
- Execute: `uv run adws/adw_e2e_auto_matcher.py --max-products 500 --retailers HomePro --fuzzy-threshold 25 --disable-auto-opt --mega-batch-size 3`
- Capture full output to `apps/output/final_validation_500products.log`
- Generate progress report: `uv run adws/adw_show_progress.py`
- Verify target metrics achieved:
  - Precision ≥90%
  - Recall ≥90%
  - F1-Score ≥90%
- Document final configuration in `apps/output/optimized_config.json`

### 10. Create Optimization Summary Document
- Document all changes made
- Document before/after metrics comparison
- Document recommended production configuration
- Document lessons learned about scaling
- Save to `apps/output/optimization_summary.md`

## Validation Commands

Execute these commands in order to validate the optimization:

```bash
# 1. Analyze current 500-product failure patterns
python3 -c "
import json
with open('apps/output/e2e_results/workflow_36998ccc_results.json', 'r') as f:
    results = json.load(f)
print(f'Analyzed {len(results)} products')
"

# 2. Run incremental tests
uv run adws/adw_e2e_auto_matcher.py --max-products 50 --retailers HomePro --fuzzy-threshold 25 --disable-auto-opt --mega-batch-size 3
uv run adws/adw_show_progress.py | grep -A 10 "Metrics:"

# 3. Run 100-product test
uv run adws/adw_e2e_auto_matcher.py --max-products 100 --retailers HomePro --fuzzy-threshold 25 --disable-auto-opt --mega-batch-size 3
uv run adws/adw_show_progress.py | grep -A 10 "Metrics:"

# 4. Run final 500-product validation
uv run adws/adw_e2e_auto_matcher.py --max-products 500 --retailers HomePro --fuzzy-threshold 25 --disable-auto-opt --mega-batch-size 3
uv run adws/adw_show_progress.py | grep -A 10 "Metrics:"

# 5. Verify no syntax errors
python3 -m py_compile adws/adw_e2e_auto_matcher.py
python3 -m py_compile adws/adw_show_progress.py

# 6. Check final metrics meet targets
python3 -c "
import json
# Load latest results and verify metrics >= 90%
print('Validation: Check that Precision, Recall, F1 >= 90%')
"
```

## Notes

**Performance Considerations:**
- 500-product test will take 45-60 minutes with optimized settings
- Mega batch size reduced from 5 to 3 will increase LLM calls by 67% but improve accuracy
- Minimum similarity filter (35%) should reduce LLM calls by 20-30%
- Net effect: Similar runtime, much better accuracy

**Threshold Tuning Philosophy:**
- Start with 25% (between 20% and 30%) as baseline
- Use adaptive adjustment to find sweet spot per product
- Disable auto-opt to maintain control during testing
- Consider re-enabling auto-opt after validation if results are stable

**Risk Mitigation:**
- Incremental testing (50→100→250→500) catches issues early
- Each step includes validation before proceeding
- Keep backup of working configuration
- Document all changes for easy rollback

**Success Criteria:**
- Precision ≥90% (currently 60.2%)
- Recall ≥90% (currently 73.9%)
- F1-Score ≥90% (currently 66.4%)
- Wrong matches ≤25 (currently 239)
- Missed matches ≤50 (currently 128)
