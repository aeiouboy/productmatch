# Chore: Fix Evaluation Report Generation Failure

## Metadata
adw_id: `e2058331`
prompt: `Fix evaluation report generation failure in adws/adw_e2e_auto_matcher.py Phase 8. The report shows '⚠ Evaluation report failed' but no error details. Find the evaluate_e2e_results.py call or similar evaluation logic in Phase 8 and: 1) Add try/except with detailed error logging showing what failed. 2) Check if the issue is missing ground truth data or incorrect file paths. 3) Make evaluation more robust - skip if ground truth unavailable rather than failing silently. 4) Test with workflow_51d2634d to verify evaluation report generates successfully or shows clear error message.`

## Chore Description

The E2E auto matcher workflow (`adws/adw_e2e_auto_matcher.py`) currently fails silently during Phase 8 when generating evaluation reports. The script shows `⚠ Evaluation report failed` but provides no error details to the user.

Through manual testing, we've identified the root cause: `adws/evaluate_e2e_results.py` crashes with an `UnboundLocalError` when `adjusted_precision` is referenced outside its scope (line 223). This happens when `adjusted_total_found == 0`, causing `adjusted_precision` to never be defined.

Additionally, the error handling in Phase 8 (lines 2130-2146 of `adw_e2e_auto_matcher.py`) doesn't capture or display stderr output from the subprocess, making debugging impossible for users.

**Issues Found:**
1. `evaluate_e2e_results.py:223` - References `adjusted_precision` variable that may not exist
2. `evaluate_e2e_results.py:218` - References `recall` variable that may not exist
3. `adw_e2e_auto_matcher.py:2141` - Only shows "Evaluation report failed" without stderr details
4. No graceful degradation when ground truth files are missing or incomplete
5. The script assumes ground truth will always be populated, but it may be empty

## Relevant Files

Use these files to complete the chore:

- **`adws/evaluate_e2e_results.py`** (lines 160-230) - Main evaluation script with the UnboundLocalError bug. Variables `adjusted_precision` and `recall` can be undefined when conditionals fail, causing crashes in the CONCLUSION section.
- **`adws/adw_e2e_auto_matcher.py`** (lines 2126-2146) - Phase 8 subprocess error handling. Currently only checks returncode but doesn't capture or display stderr output.
- **`apps/output/.auto_validated.json`** - Input file for evaluation (exists)
- **`apps/test_awnser/test_awnser.json`** - Ground truth source file (exists)
- **`apps/product_master/thaiwatsadu_ground_truth.json`** - Additional ground truth source (MISSING - file not found)

### New Files
None - only modifying existing files.

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Fix UnboundLocalError in evaluate_e2e_results.py
- Initialize `recall = None` and `adjusted_precision = None` at the start of the metrics calculation section (around line 167)
- Change line 218 from `if recall == 100:` to `if recall is not None and recall == 100:`
- Change line 221 from `print(f"📊 Achieved {recall:.1f}% recall on verified ground truth.")` to use conditional check
- Change line 223 from `if adjusted_precision >= 90:` to `if adjusted_precision is not None and adjusted_precision >= 90:`
- This prevents crashes when these variables are undefined due to empty result sets

### 2. Add Comprehensive Try-Except Error Handling
- Wrap the entire `evaluate_results()` function body (lines 65-226) in a try-except block
- Catch `FileNotFoundError` separately with message: "Required file not found: {filename}. Run adw_e2e_auto_matcher.py first to generate validation results."
- Catch `json.JSONDecodeError` separately with message: "Invalid JSON format in {filename}. File may be corrupted."
- Catch `KeyError` separately with message: "Missing required key in results: {key}. Results file may have incorrect format."
- Catch general `Exception` with full traceback: "Unexpected error during evaluation: {error}"
- Return empty stats dict on error to prevent crashes

### 3. Improve Ground Truth Loading Robustness
- In `load_ground_truth()` function (lines 16-59), add try-except around each file load
- Log informative warnings when ground truth files are missing: "Ground truth file not found: {path}. Evaluation will be limited."
- Continue execution even if both ground truth files are missing - just return empty dict
- Add summary at the end: "Loaded {count} products from ground truth" or "No ground truth available - evaluation will use confidence-based heuristics only"

### 4. Enhance Phase 8 Error Reporting in adw_e2e_auto_matcher.py
- In Phase 8 (line 2130-2146), capture both stdout AND stderr from subprocess
- Change line 2141 from `console.print(f"[yellow]⚠ Evaluation report failed[/yellow]")` to show detailed error
- Add: `console.print(f"[red]✗ Evaluation report failed with exit code {result.returncode}[/red]")`
- If stderr is not empty, print it: `console.print(f"[red]Error details:[/red]\n{result.stderr}")`
- If stdout has partial output, show it: `console.print(f"[yellow]Partial output:[/yellow]\n{result.stdout}")`
- This gives users actionable debugging information

### 5. Add Missing Ground Truth File Handling
- Check if `apps/product_master/thaiwatsadu_ground_truth.json` exists before evaluation
- If missing, print warning: "Note: thaiwatsadu_ground_truth.json not found. Using only test_awnser.json for ground truth."
- Document in the script docstring that the evaluation gracefully degrades with partial or missing ground truth

### 6. Test with Existing Workflow Results
- Run: `python3 adws/evaluate_e2e_results.py` to verify it no longer crashes
- Verify output shows clear metrics summary or graceful degradation message
- Verify CONCLUSION section prints without UnboundLocalError
- Check that missing ground truth files produce warnings, not crashes

### 7. Test Phase 8 Integration
- Run full E2E workflow: `./adws/adw_e2e_auto_matcher.py --max-products 5`
- Verify Phase 8 shows either successful evaluation report OR detailed error with stderr
- Confirm no silent failures with just "⚠ Evaluation report failed"
- Verify manual steps are shown if evaluation fails

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/evaluate_e2e_results.py` - Check Python syntax
- `python3 adws/evaluate_e2e_results.py` - Run evaluation script standalone (should succeed or show clear error)
- `./adws/adw_e2e_auto_matcher.py --max-products 5 --resume` - Test Phase 8 integration (if .auto_validated.json exists)
- `grep -n "adjusted_precision\|recall" adws/evaluate_e2e_results.py` - Verify variable initialization

## Expected Outcomes

After this chore:
1. ✅ `evaluate_e2e_results.py` runs without UnboundLocalError crashes
2. ✅ Missing ground truth files produce warnings, not errors
3. ✅ Empty result sets are handled gracefully with "N/A" or "No data" messages
4. ✅ Phase 8 shows detailed error messages with stderr when evaluation fails
5. ✅ Users can debug evaluation issues using the error output
6. ✅ Evaluation works with partial ground truth (only test_awnser.json)

## Notes

- The `workflow_51d2634d` directory mentioned in the prompt doesn't exist, but we can test with any existing `.auto_validated.json`
- The evaluation script expects two ground truth sources: `test_awnser.json` (exists) and `thaiwatsadu_ground_truth.json` (missing). Both should be optional.
- The current error happens because when there are 0 verified products, `recall` is never set, then line 218 tries to check `if recall == 100`, causing UnboundLocalError
- Similar issue with `adjusted_precision` at line 223 when `adjusted_total_found == 0`
