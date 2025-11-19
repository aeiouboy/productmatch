# Chore: Fix Ground Truth File Path in Evaluation Report

## Metadata
adw_id: `36d6a67f`
prompt: `Fix ground truth file path in evaluation report - currently looking for thaiwatsadu_ground_truth.json which doesn't exist, should use ground_truth_master.json instead. Update evaluate_e2e_results.py to use correct path`

## Chore Description
The evaluation script `adws/evaluate_e2e_results.py` is attempting to load ground truth data from a non-existent file `thaiwatsadu_ground_truth.json`. The correct file is `ground_truth_master.json` which contains the verified product matches. This causes the evaluation to display warnings and prevents proper metrics calculation.

The script needs to be updated to:
1. Use the correct file path: `apps/product_master/ground_truth_master.json`
2. Parse the correct data structure from `ground_truth_master.json`
3. Extract the appropriate fields (`thaiwatsadu_hash_key` instead of `product_key`)

## Relevant Files
Use these files to complete the chore:

- **adws/evaluate_e2e_results.py** (lines 57-72) - Main file to update
  - Currently references non-existent `apps/product_master/thaiwatsadu_ground_truth.json`
  - Needs to use `apps/product_master/ground_truth_master.json` instead
  - Needs to adapt to the new JSON structure with `thaiwatsadu_hash_key` and `has_homepro_match` fields

- **apps/product_master/ground_truth_master.json** - Reference file to understand structure
  - Contains products with `thaiwatsadu_hash_key`, `has_homepro_match`, and `match_verified` fields
  - This is the authoritative source for ground truth data

- **adws/adw_e2e_auto_matcher.py** - Reference for correct usage pattern
  - Already uses `ground_truth_master.json` correctly
  - Can serve as a reference for proper data loading

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Update File Path Reference
- Change line 57 in `adws/evaluate_e2e_results.py` from `'apps/product_master/thaiwatsadu_ground_truth.json'` to `'apps/product_master/ground_truth_master.json'`
- Update the warning message on line 72 to reference the correct filename

### 2. Update Data Structure Parsing
- Modify the data parsing logic (lines 59-68) to work with the `ground_truth_master.json` structure
- Extract `thaiwatsadu_hash_key` field instead of `product_key`
- Use the `has_homepro_match` field to determine if a product should have matches
- Consider the `match_verified` field for validation

### 3. Update Ground Truth Loading Logic
- Ensure the `ground_truth` dictionary is properly populated with hash keys
- Map `thaiwatsadu_hash_key` to `has_homepro_match` boolean value
- Handle cases where products may not have all fields

### 4. Verify Comments and Documentation
- Update any comments in the file that reference `thaiwatsadu_ground_truth.json`
- Ensure docstrings accurately reflect the current implementation

### 5. Test the Changes
- Run the evaluation script to ensure it loads ground truth correctly
- Verify no warnings about missing files appear
- Confirm metrics are calculated properly

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/evaluate_e2e_results.py` - Verify Python syntax is correct
- `python3 adws/evaluate_e2e_results.py` - Run the script to ensure ground truth loads without warnings
- `grep -n "thaiwatsadu_ground_truth.json" adws/evaluate_e2e_results.py` - Should return no results (file path fully replaced)
- `grep -n "ground_truth_master.json" adws/evaluate_e2e_results.py` - Should show the updated references

## Notes
- The `ground_truth_master.json` file structure differs from what was previously expected
- Products use `thaiwatsadu_hash_key` as the primary identifier
- The `has_homepro_match` field indicates whether a product should have matches
- Multiple files in the codebase already use `ground_truth_master.json` correctly (e.g., `adw_e2e_auto_matcher.py`, `adw_show_progress.py`)
- This fix will improve evaluation accuracy by using the correct, comprehensive ground truth dataset
