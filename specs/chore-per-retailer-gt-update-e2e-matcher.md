# Chore: Update E2E Auto Matcher to Use Per-Retailer Ground Truth Files

## Metadata
adw_id: `per-retailer-gt`
prompt: `Update E2E auto matcher to use per-retailer ground truth files:

1. Add --use-cleaned-gt flag to use cleaned GT files (URLs verified to exist in catalog)
2. Update ground truth loading logic in adw_e2e_auto_matcher.py to:
   - When --retailers is specified, load from apps/test_awnser/ground_truth_by_retailer/ground_truth_{retailer}.json
   - When --use-cleaned-gt is specified, load from apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_{retailer}_cleaned.json
   - Fall back to original ground_truth_cleaned.json if per-retailer file not found
3. Update console output to show which GT file is being used
4. Remove the complex filtering logic since per-retailer files are already filtered

Files to update:
- adws/adw_e2e_auto_matcher.py (main changes)

New GT file structure created:
- apps/test_awnser/ground_truth_by_retailer/ground_truth_{retailer}.json (all entries)
- apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_{retailer}_cleaned.json (only URLs that exist in catalog)

Available retailers: HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome, ThaiWatsadu, etc.`

## Chore Description

The E2E auto matcher currently loads the centralized `ground_truth_cleaned.json` file and performs complex filtering logic to extract matches for selected retailers. This approach is inefficient and error-prone.

A new directory structure has been created with per-retailer ground truth files:
- `apps/test_awnser/ground_truth_by_retailer/ground_truth_{retailer}.json` - All ground truth entries for a specific retailer
- `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_{retailer}_cleaned.json` - Only entries where URLs exist in the product catalog

This chore updates the E2E auto matcher to:
1. Load per-retailer ground truth files directly when `--retailers` is specified
2. Add a new `--use-cleaned-gt` flag to use cleaned versions (verified URLs)
3. Simplify the ground truth loading logic by removing complex filtering (since per-retailer files are pre-filtered)
4. Improve observability by showing which GT file(s) are being loaded

## Relevant Files

### Files to Modify
- `adws/adw_e2e_auto_matcher.py` (lines 1726-2018) - Update CLI arguments, ground truth loading logic, and console output
  - Add `--use-cleaned-gt` flag to click options (around line 1726)
  - Replace centralized ground truth loading with per-retailer file loading (lines 1952-1994)
  - Simplify filtering logic since per-retailer files are already filtered
  - Update console output to show which GT files are being loaded

### Reference Files (Read-only)
- `apps/test_awnser/ground_truth_by_retailer/ground_truth_*.json` - Per-retailer ground truth files (all entries)
- `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_*_cleaned.json` - Cleaned per-retailer files (verified URLs only)
- `apps/test_awnser/ground_truth_cleaned.json` - Original centralized ground truth file (fallback)

## Step by Step Tasks

### 1. Add CLI Argument for Cleaned Ground Truth
- Add `--use-cleaned-gt` flag to click command options in `adw_e2e_auto_matcher.py` (around line 1726)
- Add the parameter to the main function signature
- Update the docstring to document the new flag

### 2. Update Ground Truth File Path Logic
- Create a helper function `_get_ground_truth_file_path(retailers, use_cleaned_gt)` to determine which GT file(s) to load
- If `--retailers` is specified:
  - For each retailer, construct path: `apps/test_awnser/ground_truth_by_retailer/ground_truth_{retailer}.json`
  - If `--use-cleaned-gt` is specified, use: `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_{retailer}_cleaned.json`
  - Check if file exists, fallback to centralized `ground_truth_cleaned.json` if not found
- If `--retailers` is not specified, use centralized `ground_truth_cleaned.json`

### 3. Simplify Ground Truth Loading Logic
- Replace the complex filtering logic (lines 1962-1994) with simple per-retailer file loading
- Remove the `match_groups` logic that groups by product_key
- Remove the filtering logic that extracts ThaiWatsadu URLs with matches
- Load ground truth entries directly from per-retailer files (already filtered)
- Extract ThaiWatsadu URLs directly from the loaded ground truth data

### 4. Update Console Output for Observability
- Show which ground truth file(s) are being loaded (full path)
- Display whether cleaned or uncleaned version is being used
- Show fallback messages if per-retailer file not found
- Update statistics output to reflect per-retailer loading:
  - Number of entries loaded from each file
  - Total unique ThaiWatsadu products in the loaded ground truth
  - Match rate calculation (if applicable)

### 5. Test the Changes
- Run with `--retailers HomePro` to verify per-retailer loading
- Run with `--retailers HomePro --use-cleaned-gt` to verify cleaned file loading
- Run with `--retailers NonExistent` to verify fallback behavior
- Run without `--retailers` to verify backward compatibility with centralized file
- Verify console output shows correct file paths and statistics

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# Test Python syntax
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# Test per-retailer loading (uncleaned)
./adws/adw_e2e_auto_matcher.py --retailers HomePro --max-products 5 --dry-run

# Test per-retailer loading (cleaned)
./adws/adw_e2e_auto_matcher.py --retailers HomePro --use-cleaned-gt --max-products 5 --dry-run

# Test multiple retailers
./adws/adw_e2e_auto_matcher.py --retailers HomePro DoHome --use-cleaned-gt --max-products 5 --dry-run

# Test fallback to centralized file (no --retailers flag)
./adws/adw_e2e_auto_matcher.py --max-products 5 --dry-run

# Verify console output shows correct GT file paths
./adws/adw_e2e_auto_matcher.py --retailers HomePro --use-cleaned-gt --max-products 5 --dry-run | grep "ground_truth"
```

## Notes

**Key Design Principles:**
1. **Per-retailer files are pre-filtered** - No need for complex filtering logic in the script
2. **Cleaned files have verified URLs** - Use `--use-cleaned-gt` for higher quality ground truth
3. **Fallback to centralized file** - Maintains backward compatibility if per-retailer files are missing
4. **Clear observability** - Console output shows exactly which files are being loaded

**Expected Behavior:**
- `--retailers HomePro` → Load `ground_truth_homepro.json`
- `--retailers HomePro --use-cleaned-gt` → Load `ground_truth_homepro_cleaned.json`
- `--retailers HomePro DoHome` → Load both `ground_truth_homepro.json` and `ground_truth_dohome.json`
- No `--retailers` flag → Load centralized `ground_truth_cleaned.json` (backward compatible)
- Missing per-retailer file → Fallback to centralized file with warning message

**Performance Impact:**
- Faster loading time (smaller files)
- Reduced memory usage (only load relevant retailer data)
- Simpler code (no filtering logic needed)
- Better observability (clear which files are loaded)
