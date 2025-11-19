# Chore: Fix E2E Auto-Improver to Use Ground-Truth-Based Recall Calculation

## Metadata
adw_id: `477a7047`
prompt: `Fix adw_e2e_auto_improver.py to use ground-truth-based recall calculation instead of parsing output text. Copy the recall calculation logic from /tmp/analyze_e2e_results_simple.py which directly analyzes workflow results files against ground_truth_master.json. The improver currently parses text output to extract recall metrics, but should instead load the workflow results JSON file and calculate recall the same way: load results from apps/output/e2e_results/workflow_*_results.json, load ground truth from apps/product_master/ground_truth_master.json, build gt_map from thaiwatsadu_hash_key to homepro_url, count true positives (found correct URL), false negatives (missed expected URL), calculate recall as tp/(tp+fn)*100. This ensures the auto-improver gets accurate metrics and benefits from all the fixes we made to auto-validation thresholds.`

## Chore Description

The `adw_e2e_auto_improver.py` script currently extracts recall metrics by parsing text output from the E2E matcher workflow using the `parse_metrics_from_output()` function (lines 212-258). This approach is fragile and unreliable because:

1. It depends on specific text formatting in stdout
2. It doesn't directly validate against ground truth data
3. It can't benefit from improvements made to auto-validation thresholds
4. It may parse incorrect or incomplete metrics

The solution is to replace this text-parsing approach with the same ground-truth-based recall calculation used in `/tmp/analyze_e2e_results_simple.py`. This script:

1. Loads workflow results from JSON files (`apps/output/e2e_results/workflow_*_results.json`)
2. Loads ground truth from `apps/product_master/ground_truth_master.json`
3. Builds a ground truth map: `thaiwatsadu_hash_key` → `homepro_url`
4. Iterates through workflow results to find matches
5. Counts true positives (correct URL found in auto_accepted or validated_matches)
6. Counts false negatives (expected URL not found)
7. Calculates recall as `tp/(tp+fn) * 100`

This ensures the auto-improver gets accurate, verifiable metrics based on actual ground truth data.

## Relevant Files

- `adws/adw_e2e_auto_improver.py` (lines 154-258) - Current implementation that needs fixing
  - Line 154-210: `run_e2e_matcher()` - Runs the matcher and calls `parse_metrics_from_output()`
  - Line 212-258: `parse_metrics_from_output()` - **REPLACE THIS** with ground-truth-based calculation
  - Line 261-290: `analyze_failures()` - Uses metrics from parsing, will use new calculation

- `/tmp/analyze_e2e_results_simple.py` - Reference implementation with correct logic
  - Lines 8-97: Complete ground-truth-based recall calculation
  - Lines 9-22: Load workflow results JSON
  - Lines 14-22: Load ground truth and build gt_map
  - Lines 24-58: Iterate and count TP/FP/FN
  - Lines 60-62: Calculate recall/precision/F1

- `apps/product_master/ground_truth_master.json` - Ground truth data source
  - Structure: Array of objects with `thaiwatsadu_hash_key`, `has_homepro_match`, `homepro_url`
  - Only entries with `has_homepro_match: true` have expected matches

- `apps/output/e2e_results/workflow_*_results.json` - Workflow results structure
  - Format: `{ "product_key": { "product": {...}, "auto_accepted": [...], "auto_rejected": [...], "validated_matches": [...] } }`
  - Each match contains `candidate` with `url` field

### New Files

None - only modifying existing file.

## Step by Step Tasks

### 1. Add Ground Truth Loading Function
- Add a new function `load_ground_truth()` based on `/tmp/analyze_e2e_results_simple.py` lines 14-22
- Function should load `apps/product_master/ground_truth_master.json`
- Build and return a dictionary mapping `thaiwatsadu_hash_key` → `homepro_url` for entries with `has_homepro_match: true`
- Place this function before `run_e2e_matcher()`

### 2. Add Ground-Truth-Based Metrics Calculation Function
- Add a new function `calculate_metrics_from_results(workflow_id: str) -> Dict`
- Function should find the workflow results file: `apps/output/e2e_results/workflow_{workflow_id}_results.json`
- Load the results JSON file
- Call `load_ground_truth()` to get ground truth map
- Iterate through results and count:
  - TP: Products where expected URL is in `auto_accepted` or `validated_matches`
  - FN: Products with ground truth that weren't matched correctly
  - FP: Products with matches to wrong URLs
- Calculate recall: `tp / (tp + fn) * 100`
- Calculate precision: `tp / (tp + fp) * 100`
- Calculate F1-score: `2 * precision * recall / (precision + recall)`
- Return metrics dictionary matching the current structure (with keys: `recall`, `precision`, `f1_score`, `correct_matches`, `missed_matches`, `wrong_matches`, `total_products`)

### 3. Update run_e2e_matcher to Return Workflow ID
- Modify `run_e2e_matcher()` function to capture the workflow ID from the E2E matcher output
- The workflow ID should be in the format `workflow_{id}` and appears in the output
- Parse the workflow ID from stdout or stderr
- Return both the workflow ID and call the new `calculate_metrics_from_results()` function
- Remove the call to `parse_metrics_from_output()` (lines 198-202)

### 4. Remove Old Text Parsing Function
- Delete the `parse_metrics_from_output()` function entirely (lines 212-258)
- This function is no longer needed and will be replaced by ground-truth-based calculation

### 5. Update Error Handling
- Add error handling for cases where workflow results file doesn't exist
- Add error handling for malformed ground truth data
- Add logging to show which workflow results file is being analyzed
- Ensure the improver gracefully handles missing or incomplete data

### 6. Test the Changes
- Run a test iteration with `--max-products 5` to verify the new calculation works
- Compare metrics with manual verification using `/tmp/analyze_e2e_results_simple.py`
- Verify that recall calculation matches between the two approaches
- Ensure the improvement loop still works correctly

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Verify Python syntax
uv run python -m py_compile adws/adw_e2e_auto_improver.py

# 2. Run a quick test with 5 products to verify it works
uv run adws/adw_e2e_auto_improver.py --max-products 5 --max-iterations 1 --quick-mode

# 3. Manually verify the recall calculation by comparing with the reference script
# (After running the improver, find the workflow ID and compare)
# Example:
# python3 /tmp/analyze_e2e_results_simple.py apps/output/e2e_results/workflow_XXXXX_results.json

# 4. Run with verbose output to see the ground-truth-based metrics
uv run adws/adw_e2e_auto_improver.py --max-products 10 --max-iterations 2 --target-recall 80

# 5. Check that improvement history is saved correctly
cat apps/output/.improvement_history.json
```

## Notes

- The workflow ID extraction from E2E matcher output may require parsing the output to find the workflow identifier. Look for patterns like "workflow_XXXXXXXX" in the stdout.
- The new approach provides more reliable metrics because it directly validates against ground truth instead of relying on text parsing.
- This change will make the auto-improver benefit from all the auto-validation threshold improvements made in previous work.
- The metrics structure should remain compatible with existing code in `analyze_failures()` and `display_progress_dashboard()`.
- Consider adding a `--workflow-id` parameter to allow manual testing with specific workflow IDs.
