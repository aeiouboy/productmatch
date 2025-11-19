# Chore: Filter Ground Truth to Create Master Mapping File

## Metadata
adw_id: `0beec492`
prompt: `Create a new ground truth file by filtering ground_truth_cleaned.json to only include products that exist in product master files. The script should: 1) Load apps/product_master/thaiwatsadu_products.json and apps/product_master/homepro_products.json, 2) Load apps/test_awnser/ground_truth_cleaned.json, 3) Map products by URL (normalize URLs by removing query params and trailing slashes), 4) Filter ground_truth to only keep entries where URL exists in product master files (98.4% Thai Watsadu, 94.2% HomePro coverage), 5) Create new mapping file apps/product_master/ground_truth_master.json with structure: [{"thaiwatsadu_url": "...", "thaiwatsadu_hash_key": "...", "thaiwatsadu_name": "...", "has_homepro_match": true/false, "homepro_url": "...", "homepro_hash_key": "...", "homepro_name": "...", "match_verified": true, "source": "ground_truth_cleaned"}], 6) Generate statistics: total products, products with matches, products without matches, match rate, 7) Save filtered products to apps/product_master/ground_truth_master.json. This creates a clean ground truth that uses hash-based product_key from master files, includes only validated products that exist in both sources, and provides URL+hash mapping for the matcher to use.`

## Chore Description

Create a comprehensive ground truth mapping file that bridges the gap between the manually verified product matches in `ground_truth_cleaned.json` and the actual product master files. This mapping will enable accurate evaluation of the product matching system by:

1. **Validating product existence**: Only include products that exist in both ground truth and product master files
2. **URL-based mapping**: Use normalized URLs to match products across datasets
3. **Hash key enrichment**: Add hash-based `product_key` values from master files for matcher compatibility
4. **Match verification**: Mark which products have verified HomePro matches vs. no-match products
5. **Statistics generation**: Provide coverage metrics and data quality insights

The output file `ground_truth_master.json` will serve as the authoritative source for E2E testing and validation, ensuring all test products actually exist in the product catalogs.

## Relevant Files

**Input Files:**
- `apps/test_awnser/ground_truth_cleaned.json` - Manually verified product matches with URL-based identifiers. This is the source of truth for which products should match.
- `apps/product_master/thaiwatsadu_products.json` - 5,179 Thai Watsadu products with hash-based `product_key` values (e.g., "198ae7bee322")
- `apps/product_master/homepro_products.json` - 3,743 HomePro products with hash-based `product_key` values (e.g., "daf7ddabbd89")

**Reference Files:**
- `apps/filter_ground_truth_products.py` - Existing filter script for reference on URL matching patterns and file structure

**Output Files:**
- `apps/product_master/ground_truth_master.json` - New comprehensive mapping file with both URL and hash-based keys

### New Files
- `apps/create_ground_truth_master.py` - Main script to perform filtering and mapping

## Step by Step Tasks

### 1. Create URL Normalization Utility
- Implement function to normalize URLs by:
  - Removing query parameters (everything after `?`)
  - Removing URL fragments (everything after `#`)
  - Removing trailing slashes
  - Converting to lowercase for case-insensitive matching
- Add unit tests for edge cases (URLs with/without params, with/without trailing slash)

### 2. Load and Index Product Master Files
- Load `thaiwatsadu_products.json` and create URL → product mapping
- Load `homepro_products.json` and create URL → product mapping
- Use normalized URLs as dictionary keys
- Store full product objects as values for later enrichment
- Log count of products loaded from each file

### 3. Load Ground Truth Data
- Load `ground_truth_cleaned.json`
- Group entries by `product_key` (product name) to identify match pairs
- Separate Thai Watsadu entries from HomePro entries
- Log total entries and unique product_key values

### 4. Build Ground Truth Master Mapping
- For each unique product in ground truth:
  - Find Thai Watsadu entry by normalized URL
  - If found, extract: `url`, `product_key` (hash), `name`
  - Check if product has HomePro match in ground truth
  - If has match, find HomePro entry by normalized URL
  - If found, extract: `url`, `product_key` (hash), `name`
  - Create mapping object with structure:
    ```json
    {
      "thaiwatsadu_url": "https://www.thaiwatsadu.com/th/sku/60272160",
      "thaiwatsadu_hash_key": "198ae7bee322",
      "thaiwatsadu_name": "คีมล๊อคปากตรง SOLO รุ่น 2000 ขนาด 10 นิ้ว สีเงิน",
      "has_homepro_match": true,
      "homepro_url": "https://www.homepro.co.th/p/1099141",
      "homepro_hash_key": "daf7ddabbd89",
      "homepro_name": "บัววงกบ ECO-DOOR ขอบร่อง 7X220X1.5 ซม. สีขาว",
      "match_verified": true,
      "source": "ground_truth_cleaned"
    }
    ```
  - For no-match products, set `has_homepro_match: false` and omit HomePro fields

### 5. Generate Statistics
- Calculate and log:
  - Total Thai Watsadu products in ground truth
  - Thai Watsadu products found in master file (coverage %)
  - Thai Watsadu products NOT found (missing URLs)
  - Total HomePro matches in ground truth
  - HomePro matches found in master file (coverage %)
  - HomePro matches NOT found (missing URLs)
  - Overall match rate (products with matches / total products)
  - Number of no-match products
- Display as formatted table or summary report

### 6. Save Output File
- Write mapping objects to `apps/product_master/ground_truth_master.json`
- Use UTF-8 encoding with `ensure_ascii=False` for Thai language support
- Use `indent=2` for readable JSON formatting
- Log output file path and size

### 7. Validate Output
- Verify output file exists and is valid JSON
- Check that all entries have required fields
- Verify hash keys match format (12 hex characters)
- Confirm no duplicate URLs in output
- Log validation results

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# Verify script syntax
python3 -m py_compile apps/create_ground_truth_master.py

# Run the script
python3 apps/create_ground_truth_master.py

# Verify output file was created
ls -lh apps/product_master/ground_truth_master.json

# Check output file structure (first 2 entries)
python3 -c "import json; data=json.load(open('apps/product_master/ground_truth_master.json')); print(json.dumps(data[:2], indent=2, ensure_ascii=False))"

# Verify entry count matches expected coverage
python3 -c "import json; data=json.load(open('apps/product_master/ground_truth_master.json')); print(f'Total entries: {len(data)}'); print(f'With matches: {sum(1 for x in data if x[\"has_homepro_match\"])}'); print(f'Without matches: {sum(1 for x in data if not x[\"has_homepro_match\"])}')"

# Validate all hash keys are 12 hex characters
python3 -c "import json, re; data=json.load(open('apps/product_master/ground_truth_master.json')); invalid=[x for x in data if not re.match(r'^[a-f0-9]{12}$', x['thaiwatsadu_hash_key'])]; print(f'Invalid hash keys: {len(invalid)}')"

# Check for duplicates
python3 -c "import json; data=json.load(open('apps/product_master/ground_truth_master.json')); urls=[x['thaiwatsadu_url'] for x in data]; print(f'Total: {len(urls)}, Unique: {len(set(urls))}, Duplicates: {len(urls)-len(set(urls))}')"
```

## Notes

**URL Normalization Strategy:**
- The ground truth file uses full URLs from web scraping (may include query params)
- Product master files use clean URLs without params
- Normalization must handle both formats to ensure matching
- Test with sample URLs from both datasets to verify normalization works

**Data Quality Expectations:**
- Target 98.4% coverage for Thai Watsadu (per prompt)
- Target 94.2% coverage for HomePro (per prompt)
- Any significant deviation should be investigated
- Missing products may indicate data freshness issues or URL format changes

**Hash Key Format:**
- Product master files use 12-character hex hashes as `product_key`
- Ground truth uses product names as `product_key`
- The mapping file bridges these two identifier systems
- Hash keys are required for E2E matcher compatibility

**UTF-8 Encoding:**
- Critical for Thai language support
- All file operations must specify `encoding='utf-8'`
- Use `ensure_ascii=False` in json.dump() to preserve Thai characters

**Error Handling:**
- Script should be idempotent (safe to run multiple times)
- Log warnings for missing products rather than failing
- Provide actionable error messages with file paths and line numbers
