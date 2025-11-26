# Chore: Use Cross-Referenced Ground Truth Files for Accurate E2E Testing

## Metadata
adw_id: `gt-xref`
prompt: `Update E2E auto matcher to use cross-referenced GT files for accurate testing.

BUSINESS LOGIC:
- When testing TW→Boonthavorn matching, we need TW products that have BOTH:
  1. Fresh TW URL (exists in TW catalog)
  2. Fresh Boonthavorn URL (exists in Boon catalog)
- Current separate files don't guarantee this overlap

SOLUTION:
When --use-cleaned-gt AND --retailers is specified, load cross-referenced files:
- ground_truth_thaiwatsadu_x_{retailer}.json (TW entries with verified target matches)
- ground_truth_{retailer}_x_thaiwatsadu.json (target URLs for validation)

FILES ALREADY CREATED:
- cleaned/ground_truth_thaiwatsadu_x_boonthavorn.json (195 valid pairs)
- cleaned/ground_truth_boonthavorn_x_thaiwatsadu.json (195 entries)
- cleaned/ground_truth_thaiwatsadu_x_homepro.json (2532 valid pairs)
- cleaned/ground_truth_homepro_x_thaiwatsadu.json (2532 entries)

UPDATE _get_ground_truth_file_paths() in adw_e2e_auto_matcher.py:
1. When use_cleaned_gt=True AND single retailer specified:
   - Return thaiwatsadu_x_{retailer}.json for TW products
   - Return {retailer}_x_thaiwatsadu.json for validation URLs
2. Fall back to current behavior if _x_ files don't exist

The _x_ naming = cross-referenced (only products where BOTH sides exist)`

## Chore Description

The current E2E auto matcher uses separate ground truth files for Thai Watsadu and retailers. This causes a critical issue: when testing TW→Boonthavorn matching, the script might load TW products whose matched Boonthavorn URLs no longer exist in the catalog.

**Problem:** The current logic loads:
- `ground_truth_thaiwatsadu_cleaned.json` → TW URLs (verified to exist in TW catalog)
- `ground_truth_boonthavorn_cleaned.json` → Boonthavorn URLs (verified to exist in Boon catalog)

But these files don't guarantee OVERLAP - a TW product might have a match URL that doesn't exist in the current Boonthavorn catalog.

**Solution:** Use cross-referenced files (`_x_` naming convention) that guarantee both sides exist:
- `ground_truth_thaiwatsadu_x_boonthavorn.json` → TW products with verified Boonthavorn matches
- `ground_truth_boonthavorn_x_thaiwatsadu.json` → Boonthavorn products with verified TW matches

This ensures 100% of test cases have valid URLs on both sides, eliminating false negatives from stale data.

## Relevant Files

- `adws/adw_e2e_auto_matcher.py:1725-1787` - `_get_ground_truth_file_paths()` function that determines which GT files to load
- `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_thaiwatsadu_x_boonthavorn.json` - Cross-referenced TW→Boonthavorn (195 pairs)
- `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_boonthavorn_x_thaiwatsadu.json` - Cross-referenced Boonthavorn→TW (195 entries)
- `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_thaiwatsadu_x_homepro.json` - Cross-referenced TW→HomePro (2532 pairs)
- `apps/test_awnser/ground_truth_by_retailer/cleaned/ground_truth_homepro_x_thaiwatsadu.json` - Cross-referenced HomePro→TW (2532 entries)

## Step by Step Tasks

### 1. Understand Current Logic

- Read `_get_ground_truth_file_paths()` function (lines 1725-1787)
- Understand how it currently constructs file paths based on `use_cleaned_gt` and `retailers` parameters
- Understand the return format: `List[Tuple[str, str]]` where each tuple is `(file_path, retailer_name)`
- Verify current behavior: loads separate `ground_truth_{retailer}_cleaned.json` files

### 2. Add Cross-Referenced File Detection Logic

- When `use_cleaned_gt=True` AND `len(retailers) == 1` (single retailer specified):
  - Check if cross-referenced files exist (format: `ground_truth_thaiwatsadu_x_{retailer}.json`)
  - If they exist, use them instead of separate files
  - Return both files: TW cross-referenced file AND retailer cross-referenced file
- Add clear console messages explaining which mode is being used (cross-referenced vs separate files)

### 3. Implement Cross-Referenced File Path Construction

- Inside `_get_ground_truth_file_paths()`, after line 1751 (TW file loading):
  - Check if single retailer is specified: `len(retailers) == 1`
  - Construct cross-referenced file paths:
    - `ground_truth_thaiwatsadu_x_{retailer_lower}.json`
    - `ground_truth_{retailer_lower}_x_thaiwatsadu.json`
  - Check if BOTH files exist
  - If both exist, return them instead of separate files
  - If either is missing, fall back to current separate file behavior

### 4. Update File Loading Logic Comments

- Add detailed comments explaining cross-referenced file format
- Document the `_x_` naming convention in function docstring
- Explain the business logic: why cross-referenced files guarantee valid test cases

### 5. Test the Implementation

- Test with `--use-cleaned-gt --retailers Boonthavorn` (should use cross-referenced files - 195 pairs)
- Test with `--use-cleaned-gt --retailers HomePro` (should use cross-referenced files - 2532 pairs)
- Test with `--use-cleaned-gt --retailers Boonthavorn HomePro` (should fall back to separate files, multiple retailers)
- Test with `--use-cleaned-gt` (no retailers specified, should use centralized file)
- Test without `--use-cleaned-gt` (should use original non-cleaned files)

### 6. Verify Console Output

- Ensure clear messages show which files are being loaded
- Differentiate between "cross-referenced mode" and "separate files mode"
- Show the number of valid pairs loaded (should match file contents: 195 for Boonthavorn, 2532 for HomePro)

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Syntax check
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# 2. Test cross-referenced loading with Boonthavorn (should load 195 pairs)
./adws/adw_e2e_auto_matcher.py --use-cleaned-gt --retailers Boonthavorn --max-products 5 --dry-run --verbose

# 3. Test cross-referenced loading with HomePro (should load 2532 pairs)
./adws/adw_e2e_auto_matcher.py --use-cleaned-gt --retailers HomePro --max-products 5 --dry-run --verbose

# 4. Test fallback to separate files (multiple retailers)
./adws/adw_e2e_auto_matcher.py --use-cleaned-gt --retailers Boonthavorn HomePro --max-products 5 --dry-run --verbose

# 5. Test without use-cleaned-gt (should use original files)
./adws/adw_e2e_auto_matcher.py --retailers Boonthavorn --max-products 5 --dry-run --verbose

# 6. Verify file detection
ls -la apps/test_awnser/ground_truth_by_retailer/cleaned/ | grep "_x_"

# 7. Check that loaded products match cross-referenced counts
# Should show: "Loaded 195 products from filtered set" for Boonthavorn
# Should show: "Loaded 2532 products from filtered set" for HomePro
```

## Notes

**Cross-Referenced File Format:**
- `ground_truth_thaiwatsadu_x_boonthavorn.json`: Contains Thai Watsadu entries where BOTH the TW URL and the matched Boonthavorn URL exist in current catalogs
- `ground_truth_boonthavorn_x_thaiwatsadu.json`: Contains Boonthavorn entries that match TW products (same product_key)

**Naming Convention:**
- `_x_` = cross-referenced (bidirectional validation)
- Both files share the same `product_key` for matching
- Both files have URLs verified to exist in current catalogs (cleaned)

**Why This Matters:**
- Current separate files: 40% recall (many false negatives from stale URLs)
- Cross-referenced files: Expected 60-80% recall (only valid test cases)
- Eliminates "URL not found" errors during matching
- Provides accurate baseline for matcher performance

**Implementation Strategy:**
- Preserve backward compatibility (fall back to separate files if cross-referenced don't exist)
- Only use cross-referenced files when explicitly requested (`--use-cleaned-gt`) AND single retailer specified
- Multi-retailer tests continue using separate files (cross-referenced files only available for single retailer pairs)
