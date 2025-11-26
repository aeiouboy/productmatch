# Chore: Fix ground truth filtering to respect --retailers flag

## Metadata
adw_id: `gt-filter`
prompt: `Fix ground truth filtering to respect --retailers flag. Current bug: When running with --retailers Boonthavorn, the ground truth filtering (lines 1962-1973) selects products that have matches with ANY retailer, but we only search in Boonthavorn. Fix by: 1) Pass the selected retailers to the ground truth filtering, 2) Change line 1967 to only count matches from selected retailers: other_retailers = [e for e in entries if e['retailer'] in selected_retailers], 3) This requires moving the retailer_map and retailers filtering BEFORE the ground truth loading block`

## Chore Description

There is a critical bug in `adws/adw_e2e_auto_matcher.py` where the ground truth filtering does not respect the `--retailers` command-line flag.

**Current Behavior:**
When running with `--retailers Boonthavorn`, the script:
1. Loads ground truth data and identifies ThaiWatsadu products that have matches with ANY retailer (line 1967)
2. Later filters to only search Boonthavorn products (lines 2027-2051)
3. This creates a mismatch: we're testing products that supposedly have matches, but we're only searching in Boonthavorn, leading to false negatives

**Expected Behavior:**
When running with `--retailers Boonthavorn`, the script should:
1. First determine which retailers to search (Boonthavorn only)
2. Filter ground truth to ONLY products with matches in those specific retailers
3. Then search only in those retailers

**Root Cause:**
The retailer_map initialization and filtering (lines 2027-2036) happens AFTER the ground truth loading (lines 1945-1987), so the ground truth filtering doesn't know which retailers were selected.

## Relevant Files

- **adws/adw_e2e_auto_matcher.py** (lines 1945-2051) - Main file with the bug
  - Lines 1945-1987: Ground truth loading and filtering (currently uses ALL retailers)
  - Lines 2027-2036: Retailer map initialization and filtering (happens too late)
  - Line 1967: Critical line that needs to filter by selected retailers

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Move retailer_map initialization before ground truth loading

- Locate the retailer_map initialization block (lines 2027-2036)
- Move this entire block to occur BEFORE the ground truth loading (before line 1945)
- Keep the same logic for filtering based on the `retailers` parameter
- Store the selected retailer names in a variable for use in ground truth filtering

### 2. Update ground truth filtering to use selected retailers

- Modify line 1967 in the ground truth filtering logic
- Change from: `other_retailers = [e for e in entries if e['retailer'] != 'ThaiWatsadu']`
- Change to: `other_retailers = [e for e in entries if e['retailer'] in selected_retailers]`
- Where `selected_retailers` is the set of retailer names from the filtered retailer_map

### 3. Update console output to reflect retailer filtering

- Update the console print statements (lines 1975-1977) to indicate which retailers are being used
- Add a message showing: "Filtering ground truth to matches in: {', '.join(selected_retailers)}"

### 4. Validate the fix with test runs

- Run the script with `--retailers Boonthavorn --max-products 10`
- Verify that the console output shows filtering for Boonthavorn only
- Verify that only products with Boonthavorn matches are selected
- Run without `--retailers` flag to verify all retailers still work

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is correct
- `./adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --max-products 5 --dry-run` - Test Boonthavorn-only filtering (if dry-run mode exists)
- `./adws/adw_e2e_auto_matcher.py --retailers HomePro DoHome --max-products 5` - Test multi-retailer filtering
- `./adws/adw_e2e_auto_matcher.py --max-products 5` - Test that all retailers still work without flag
- Review console output to verify ground truth filtering messages show correct retailers

## Notes

**Key Implementation Points:**

1. **Variable Naming**: Create a `selected_retailers` variable that contains the set of retailer names after filtering:
   ```python
   selected_retailers = set(retailer_map.keys())
   ```

2. **Order of Operations**: The new flow should be:
   - Initialize full retailer_map
   - Filter retailer_map based on --retailers flag
   - Extract selected_retailers from filtered retailer_map
   - Load ground truth and filter using selected_retailers
   - Load competitor products (already filtered by retailer_map)

3. **Edge Cases**:
   - If no --retailers flag is provided, selected_retailers should contain all 5 retailers
   - If --retailers contains invalid retailer names, they should be ignored (existing behavior)

4. **Impact**: This fix will ensure that when testing specific retailers, we only consider products that actually have matches in those retailers, preventing false negatives in recall calculations.
