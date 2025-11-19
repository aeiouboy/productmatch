# Chore: Update E2E Auto Matcher to Use ground_truth_master.json

## Metadata
adw_id: `cf842cfd`
prompt: `Update adw_e2e_auto_matcher.py to use ground_truth_master.json instead of ground_truth_cleaned.json. Change Phase 1 product loading to: 1) Load apps/product_master/ground_truth_master.json, 2) Extract thaiwatsadu_hash_key values, 3) Load full product data from apps/product_master/thaiwatsadu_products.json by matching product_key (hash), 4) Use has_homepro_match field from ground_truth_master for validation expectations, 5) Keep HomePro loading from apps/product_master/homepro_products.json unchanged. The ground_truth_master.json has structure: {thaiwatsadu_hash_key, has_homepro_match, homepro_hash_key}, so use thaiwatsadu_hash_key to load full product details (name, brand, model, description) from thaiwatsadu_products.json where product_key matches the hash. This ensures fuzzy matching has all required fields while using verified ground truth for validation.`

## Chore Description

Refactor the E2E auto matcher to use `ground_truth_master.json` as the single source of truth for product loading and validation. Currently, the script uses `ground_truth_cleaned.json` which contains full product data for all retailers. The new approach separates concerns:

- **ground_truth_master.json**: Contains minimal metadata (5,179 entries) with hash keys and match flags
- **thaiwatsadu_products.json**: Contains full product details (name, brand, model, description, images, etc.)
- **Validation approach**: Use `has_homepro_match` field from ground_truth_master to determine expected matches

This ensures:
1. Fuzzy matching has all required product fields (name, brand, model, description)
2. Validation uses verified ground truth expectations
3. Consistent data sources across the project

## Relevant Files

- **adws/adw_e2e_auto_matcher.py** (lines 964-1015): Phase 1 product loading logic that currently loads from `ground_truth_cleaned.json`. Needs to be updated to load from `ground_truth_master.json` + `thaiwatsadu_products.json`.

- **apps/product_master/ground_truth_master.json**: New source of truth with structure:
  ```json
  {
    "thaiwatsadu_hash_key": "625aac4e0f37",
    "thaiwatsadu_name": "...",
    "has_homepro_match": false,
    "match_verified": true,
    "source": "ground_truth_cleaned",
    "homepro_hash_key": "daf7ddabbd89" // optional, only if has_homepro_match=true
  }
  ```

- **apps/product_master/thaiwatsadu_products.json**: Full product data with structure:
  ```json
  {
    "name": "...",
    "product_key": "198ae7bee322", // matches thaiwatsadu_hash_key
    "brand": "SOLO",
    "model": "2000",
    "description": "...",
    "images": [...],
    "current_price": 255,
    "category": "เครื่องมือช่าง"
  }
  ```

- **apps/product_master/homepro_products.json**: Unchanged, used for competitor product loading in Phase 2.

## Step by Step Tasks

### 1. Update ground_truth_file path
- Change `ground_truth_file` variable from `"apps/test_awnser/ground_truth_cleaned.json"` to `"apps/product_master/ground_truth_master.json"` (line 969)

### 2. Load ground_truth_master.json for metadata
- Update loading logic to parse ground_truth_master.json structure (lines 976-995)
- Extract list of `thaiwatsadu_hash_key` values from ground_truth_master entries
- Build set of hash keys where `has_homepro_match == true` for validation expectations
- Store this as `ground_truth_products` set (used later for metrics)

### 3. Load full product data from thaiwatsadu_products.json
- Add new loading step to read `apps/product_master/thaiwatsadu_products.json`
- Filter products where `product_key` matches any `thaiwatsadu_hash_key` from ground_truth_master
- Store filtered products as `all_products` list
- Update console output to reflect new loading approach

### 4. Update validation expectations
- Ensure `ground_truth_products` set contains hash keys with `has_homepro_match == true`
- This set is used later for recall/precision calculation (lines 1000-1013)
- Update console messages to clarify ground truth source

### 5. Verify HomePro loading remains unchanged
- Confirm lines 1024-1050 (Phase 2: Fuzzy Matching) still load HomePro from `apps/product_master/homepro_products.json`
- No changes needed to competitor product loading logic

### 6. Update console output messages
- Update log messages to reflect new data source (e.g., "Loaded from ground_truth_master.json")
- Clarify that product details come from thaiwatsadu_products.json
- Update warning messages if ground_truth_master.json is missing

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -c "import json; gt=json.load(open('apps/product_master/ground_truth_master.json')); print(f'GT entries: {len(gt)}'); tw=json.load(open('apps/product_master/thaiwatsadu_products.json')); print(f'TW products: {len(tw)}'); hashes=set(e['thaiwatsadu_hash_key'] for e in gt); keys=set(p['product_key'] for p in tw); matched=hashes&keys; print(f'Matching hashes: {len(matched)}/{len(hashes)}')"` - Verify data files exist and hash keys match

- `uv run ./adws/adw_e2e_auto_matcher.py --dry-run --max-products 10` - Test dry run with new loading logic

- `grep -n "ground_truth_master.json" adws/adw_e2e_auto_matcher.py` - Confirm file path updated

- `grep -n "thaiwatsadu_products.json" adws/adw_e2e_auto_matcher.py` - Confirm new product loading added

- `uv run ./adws/adw_e2e_auto_matcher.py --max-products 5 --verbose` - Run small test to verify end-to-end loading works

## Notes

- The ground_truth_master.json file contains 5,179 entries (confirmed via `wc -l`)
- Each entry has minimal fields: hash keys, match flag, verification status
- The thaiwatsadu_products.json file contains full product details with `product_key` as the join field
- The `product_key` in thaiwatsadu_products.json matches `thaiwatsadu_hash_key` in ground_truth_master.json
- This separation ensures ground truth metadata is separate from full product catalogs
- Validation expectations are driven by `has_homepro_match` boolean field
- The refactor improves maintainability by using consistent data sources across the project
