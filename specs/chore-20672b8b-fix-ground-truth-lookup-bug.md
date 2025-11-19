# Chore: Fix Ground Truth Lookup Bug in adw_show_progress.py

## Metadata
adw_id: `20672b8b`
prompt: `Fix adws/adw_show_progress.py ground truth lookup bug: The script loads .auto_validated.json which has minimal batch_results format (only product_key + validated_matches) WITHOUT product URLs, causing 'Ground Truth: NOT AVAILABLE' for all products. Fix by: 1) In load_checkpoint(), ALWAYS prefer E2E workflow results (workflow_*_results.json) which has complete product data. 2) Only fall back to .auto_validated.json if no E2E results exist. 3) Test by running: uv run adws/adw_show_progress.py and verify ground truth shows has_homepro_match=True and correct recall metrics for the 20 products from workflow_ec811175.`

## Chore Description

The `adw_show_progress.py` script currently has a data format mismatch bug that prevents ground truth comparison from working correctly:

**Current Behavior:**
- `load_checkpoint()` loads from `.auto_validated.json` which has minimal format: `{batch_results: [{product_key, validated_matches}]}`
- This format does NOT include product URLs, only product_key
- Without URLs, the ground truth lookup fails (both hash_lookup and url_lookup return None)
- Result: "Ground Truth: NOT AVAILABLE" for all products, metrics show 0% recall

**Root Cause:**
- E2E workflow results (`workflow_*_results.json`) have complete product data including URLs: `{product_key: {product: {url, name, ...}, auto_accepted, ...}}`
- Auto-validator results (`.auto_validated.json`) have minimal data without nested product objects
- The script tries to extract URLs from results (lines 214-224) but fails with `.auto_validated.json` because there's no nested `product` key

**Expected Behavior:**
- `load_checkpoint()` should ALWAYS prefer E2E workflow results when available (they're in `apps/output/e2e_results/workflow_*_results.json`)
- Only fall back to `.auto_validated.json` if no workflow results exist
- With workflow results, product URLs will be extracted correctly and ground truth lookup will work

## Relevant Files

### Existing Files to Modify

- **`adws/adw_show_progress.py`** (lines 40-122): The main file with the bug
  - `load_checkpoint()` function currently has logic to prefer E2E results but STILL falls back to `.auto_validated.json` even when workflow results exist
  - Lines 41-83: Already has logic to find latest workflow file, but doesn't properly enforce it
  - Lines 85-90: Falls back to `RESULTS_FILE` (`.auto_validated.json`) too early
  - Lines 214-224: URL extraction logic expects nested `product` key that doesn't exist in `.auto_validated.json`

### Reference Files (No Changes)

- **`apps/output/e2e_results/workflow_ec811175_results.json`**: Example of correct E2E format with complete product data
- **`apps/output/.auto_validated.json`**: Example of minimal batch_results format without URLs
- **`apps/product_master/ground_truth_master.json`**: Ground truth file used for validation

## Step by Step Tasks

### 1. Fix load_checkpoint() to Strictly Prefer E2E Workflow Results

**Current Issue:** Lines 76-81 load the selected workflow file BUT then reset `results_path = Path(RESULTS_FILE)` on exception, losing the preference.

**Changes:**
- Remove premature fallback to `RESULTS_FILE` at line 81
- Only use `RESULTS_FILE` as fallback if NO workflow files exist at all (line 83)
- Ensure that if a workflow file is selected, it is ALWAYS used (even if empty or has errors - we want to see those errors, not silently fall back)

### 2. Improve Error Handling for Workflow File Loading

**Current Issue:** Line 76-78 catches exceptions but provides minimal diagnostics

**Changes:**
- Add more detailed error messages when workflow file loading fails
- Show the user which file was attempted and why it failed
- Only fall back to `.auto_validated.json` if workflow directory doesn't exist OR is empty

### 3. Add Diagnostic Output for Ground Truth Lookup

**Current Issue:** When ground truth lookup fails, there's no clear indication WHY (missing hash_key? missing URL? not in ground truth?)

**Changes:**
- At lines 322-330 (where `gt_info` is None), add debug output showing:
  - Product key attempted
  - URL attempted (if available)
  - Whether hash_lookup was tried
  - Whether url_lookup was tried
- This helps diagnose future issues without needing to modify code

### 4. Update Documentation Comments

**Changes:**
- Line 21: Update comment to clarify that E2E workflow results are ALWAYS preferred
- Line 36: Update `RESULTS_FILE` comment to indicate it's a fallback only
- Lines 40-47: Update docstring to be more explicit about priority order

### 5. Test the Fix

**Validation:**
- Run `uv run adws/adw_show_progress.py`
- Verify it loads from `workflow_ec811175_results.json` (should see message: "Loading most recent E2E workflow from last 24h: workflow_ec811175_results.json")
- Verify ground truth lookup works:
  - Check that products show correct `has_homepro_match` values (not all "NOT AVAILABLE")
  - Check that recall metrics are non-zero (should be ~50-60% based on recent runs)
  - Check that "Recent Matches" section shows product details with URLs
- Run with only `.auto_validated.json` available (temporarily rename workflow directory):
  - Should fall back gracefully
  - Should show warning about missing URLs
  - Should trigger Supabase fallback (lines 263-286)

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Test with workflow results available (primary use case)
uv run adws/adw_show_progress.py
# Expected: Should load workflow_ec811175_results.json and show ground truth metrics

# 2. Verify the loaded file is correct
uv run adws/adw_show_progress.py 2>&1 | grep "Loading most recent E2E workflow"
# Expected: Should show "workflow_ec811175_results.json" or similar recent workflow

# 3. Check that ground truth lookup works
uv run adws/adw_show_progress.py 2>&1 | grep -A 10 "Ground Truth Comparison"
# Expected: Should show non-zero values for "Correct Matches", "Missed Matches", etc.

# 4. Verify recall is non-zero
uv run adws/adw_show_progress.py 2>&1 | grep "Recall:"
# Expected: Should show "Recall: XX.X%" where XX.X > 0

# 5. Test fallback behavior (temporarily rename workflow directory)
mv apps/output/e2e_results apps/output/e2e_results.bak
uv run adws/adw_show_progress.py 2>&1 | grep "Supabase"
# Expected: Should fall back to .auto_validated.json and trigger Supabase lookup
mv apps/output/e2e_results.bak apps/output/e2e_results

# 6. Syntax check
python3 -m py_compile adws/adw_show_progress.py
```

## Notes

- The bug exists because `.auto_validated.json` is generated by a batch validator that only stores minimal data (product_key + matches) to save space
- E2E workflow results store complete product objects because they're meant to be comprehensive test reports
- The current code ALREADY has logic to prefer workflow results (lines 48-83) but it's not strict enough
- The fix is mainly about making the preference ABSOLUTE rather than falling back too easily
- This is a critical bug because without ground truth comparison, we can't measure matching accuracy improvements
