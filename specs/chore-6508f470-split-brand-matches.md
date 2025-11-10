# Chore: Split Product Matches by Brand Type

## Metadata
adw_id: `6508f470`
prompt: `The information from the result mixed with product match that is the same brand and product match that is different brands. We should separate these two types to get the match of the same product and brand from this file information, help to convert to JSON file and split between Black Match with same brand and Match with cross-brand. original file: /Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser.json save result to save folder with aswnser_samebrand.json and awnser_crossbrand.json`

## Chore Description
The `test_awnser.json` file contains 16,306 product match records from multiple retailers (ThaiWatsadu, HomePro, DoHome, MegaHome, etc.). These records are currently mixed, containing both:
1. **Same-brand matches**: Products with the same `product_key` that share the same `brand`
2. **Cross-brand matches**: Products with the same `product_key` but different `brand` values

This chore will:
- Create a Python script to parse and categorize the records
- Group records by `product_key` to identify product groups
- Within each product group, check if all records have the same `brand`
- Split into two separate JSON files:
  - `answer_samebrand.json`: Product matches where all variants share the same brand
  - `answer_crossbrand.json`: Product matches where variants have different brands
- Save results to a new `save` folder in the `apps/test_awnser/` directory

## Relevant Files

- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser.json` - Source data file (16,306 records, ~14MB)
- `/Users/tachongrak/Projects/productmatch/apps/matching_config.py` - Reference for understanding matching logic
- `/Users/tachongrak/Projects/productmatch/apps/product_matcher.py` - Reference for understanding product matching patterns

### New Files

- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Python script to split the matches
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/` - Output directory for results
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_samebrand.json` - Same-brand matches output
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_crossbrand.json` - Cross-brand matches output

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Output Directory Structure
- Create `save` folder in `/Users/tachongrak/Projects/productmatch/apps/test_awnser/`
- Ensure proper permissions for writing files

### 2. Implement Brand Match Splitter Script
- Create `split_brand_matches.py` in `/Users/tachongrak/Projects/productmatch/apps/test_awnser/`
- Load the source JSON file (`test_awnser.json`) with UTF-8 encoding
- Group all records by `product_key` field
- For each product group:
  - Extract all unique `brand` values
  - If all records have the same brand (or only one brand exists), categorize as **same-brand**
  - If multiple different brands exist, categorize as **cross-brand**
  - Handle edge cases: missing brand fields, null values, empty strings
- Create two separate lists for same-brand and cross-brand matches
- Write results to JSON files in the `save` folder with proper formatting (indent=2, ensure_ascii=False)
- Add logging to track:
  - Total records processed
  - Number of same-brand matches
  - Number of cross-brand matches
  - Any errors or warnings

### 3. Add Error Handling and Validation
- Handle file not found errors
- Handle JSON parsing errors
- Validate input data structure
- Handle missing or malformed `brand` fields
- Add summary statistics output

### 4. Execute the Script
- Run `split_brand_matches.py` to process the data
- Verify output files are created successfully
- Check file sizes and record counts

### 5. Validate Output Files
- Verify `answer_samebrand.json` contains only same-brand matches
- Verify `answer_crossbrand.json` contains only cross-brand matches
- Ensure total records in both files equal source file records
- Spot-check sample records in each file for correctness
- Verify JSON structure and UTF-8 encoding (Thai characters displayed correctly)

## Validation Commands
Execute these commands to validate the chore is complete:

- `ls -lh /Users/tachongrak/Projects/productmatch/apps/test_awnser/save/` - Verify output directory and files exist
- `python3 -m py_compile /Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Verify Python syntax is correct
- `python3 /Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Execute the script
- `wc -l /Users/tachongrak/Projects/productmatch/apps/test_awnser/save/*.json` - Count records in output files
- `python3 -c "import json; d1=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_samebrand.json')); d2=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_crossbrand.json')); print(f'Same-brand: {len(d1)}, Cross-brand: {len(d2)}, Total: {len(d1)+len(d2)}')"` - Verify record counts match source

## Notes

- The original file contains product matches from retailers: ThaiWatsadu, HomePro, DoHome, MegaHome, Boonthavorn, GlobalHouse
- Products are grouped by `product_key` which represents the product name
- Same-brand matches indicate true product matches across retailers (e.g., same ECO DOOR product sold by ThaiWatsadu and HomePro)
- Cross-brand matches may indicate similar products with different manufacturers or potential data quality issues
- File naming follows user's request: `answer_samebrand.json` and `answer_crossbrand.json` (note: user wrote "aswnser" and "awnser" but likely meant "answer")
- All output files must use UTF-8 encoding to properly handle Thai language characters
- The script should be reusable for future similar splitting tasks
