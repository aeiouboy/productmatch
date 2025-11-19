# Chore: Update adw_show_progress.py to use ground_truth_master.json

## Metadata
adw_id: `ceba9431`
prompt: `Update adw_show_progress.py to use ground_truth_master.json instead of ground_truth_cleaned.json. Change line 19 GROUND_TRUTH_FILE constant from 'apps/test_awnser/ground_truth_cleaned.json' to 'apps/product_master/ground_truth_master.json'. Then update build_ground_truth_lookup() function (lines 74-117) to work with new format where each entry has {thaiwatsadu_hash_key, thaiwatsadu_url, has_homepro_match, homepro_hash_key, homepro_url}. Build two lookups: 1) hash_lookup mapping thaiwatsadu_hash_key to entry, 2) url_lookup mapping thaiwatsadu_url to entry. Return both lookups so line 237 can find products by hash first, then URL fallback. The new lookup should return dict with {has_homepro_match: bool, expected_urls: set of homepro URLs, tw_url: thaiwatsadu URL}.`

## Chore Description

Update the `adw_show_progress.py` script to use the new `ground_truth_master.json` file instead of `ground_truth_cleaned.json`. The new ground truth format is simpler and more direct:

**Old format** (`ground_truth_cleaned.json`):
- Flat list of products from all retailers
- Grouped by `product_key` (product name)
- Each entry has: `url`, `product_key`, `retailer`, and other product details
- Requires grouping by `product_key` to find matches

**New format** (`ground_truth_master.json`):
- Each entry represents a Thai Watsadu product and its HomePro match (if any)
- Direct structure: `{thaiwatsadu_hash_key, thaiwatsadu_url, has_homepro_match, homepro_hash_key, homepro_url}`
- No grouping needed - matches are explicit

The script needs to:
1. Change the file path constant
2. Rebuild the lookup logic to work with the new format
3. Support both hash-based and URL-based lookups
4. Return the same data structure for backward compatibility

## Relevant Files

- `adws/adw_show_progress.py` - Script to update (lines 19, 74-117, 237)
  - Line 19: `GROUND_TRUTH_FILE` constant
  - Lines 74-117: `build_ground_truth_lookup()` function
  - Line 237: Lookup usage (hash first, then URL fallback)
- `apps/product_master/ground_truth_master.json` - New ground truth file (target)
- `apps/test_awnser/ground_truth_cleaned.json` - Old ground truth file (reference for comparison)

## Step by Step Tasks

### 1. Update Ground Truth File Path
- Change line 19 `GROUND_TRUTH_FILE` constant from `'apps/test_awnser/ground_truth_cleaned.json'` to `'apps/product_master/ground_truth_master.json'`
- Update the docstring comment on line 38 to reflect the new file being used

### 2. Rewrite build_ground_truth_lookup() Function
- Replace the entire function (lines 74-117) to work with new format
- Build TWO lookups:
  1. `hash_lookup`: Maps `thaiwatsadu_hash_key` → ground truth entry
  2. `url_lookup`: Maps `thaiwatsadu_url` → ground truth entry
- For each entry in ground_truth_master.json:
  - Extract: `thaiwatsadu_hash_key`, `thaiwatsadu_url`, `has_homepro_match`, `homepro_url`
  - Create lookup dict with:
    - `has_homepro_match`: bool
    - `expected_urls`: set of HomePro URLs (empty set if no match, otherwise {homepro_url})
    - `tw_url`: Thai Watsadu URL
  - Store in both `hash_lookup[thaiwatsadu_hash_key]` and `url_lookup[thaiwatsadu_url]`
- Return both lookups: `return hash_lookup, url_lookup`

### 3. Update Function Signature and Usage
- Change line 130 to unpack both return values: `hash_lookup, url_lookup = build_ground_truth_lookup(ground_truth)`
- Update line 237 to try hash lookup first, then URL fallback:
  ```python
  gt_info = hash_lookup.get(product_key) or url_lookup.get(product_url)
  ```
- Update line 306 (in no-candidates section) similarly:
  ```python
  gt_info = hash_lookup.get(product_key) or url_lookup.get(product_url)
  ```

### 4. Update Docstring
- Update the function docstring (lines 75-84) to describe new format and dual lookup strategy
- Document that it now builds both hash-based and URL-based lookups
- Explain the fallback strategy (hash first, URL second)

### 5. Validate the Changes
- Run the script to ensure it loads the new ground truth correctly
- Verify that lookups work with both hash keys and URLs
- Check that metrics calculation still works correctly

## Validation Commands

Execute these commands to validate the chore is complete:

- `uv run python -m py_compile adws/adw_show_progress.py` - Verify syntax is correct
- `uv run adws/adw_show_progress.py` - Run script to test loading new ground truth file
- `grep -n "ground_truth_master.json" adws/adw_show_progress.py` - Verify file path updated
- `grep -n "hash_lookup, url_lookup" adws/adw_show_progress.py` - Verify dual lookup implementation

## Notes

- The new format is simpler because matches are explicit (no grouping needed)
- Hash-based lookup is preferred (line 237) because it's more reliable than URL matching
- URL fallback ensures compatibility with products that may only have URLs
- The returned data structure (`has_homepro_match`, `expected_urls`, `tw_url`) remains the same for backward compatibility with the rest of the script
- `expected_urls` will now be a set with 0 or 1 URL (either empty or {homepro_url})
- The new format only supports HomePro matches (no other retailers), which matches the script's current focus
