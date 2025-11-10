# Chore: Filter Test Answer File to Include Only Products in Supabase

## Metadata
adw_id: `c952ba0d`
prompt: `from this original file: /Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser_core_retailers.json please exclude the product that we don't have it supabase but keep the format and original file the same`

## Chore Description
Create a script that reads the test answer file (`test_awnser_core_retailers.json`), queries Supabase to check which products exist in the database, and generates a filtered version of the file that only includes products present in Supabase. The output file should maintain the exact same JSON format and structure as the original file.

**Current State:**
- Test answer file contains 10,903 product entries
- Each entry has: url, product_key, retailer, category, prices, availability, etc.
- Not all products in the test file exist in Supabase database

**Goal:**
- Filter out products not present in Supabase
- Preserve original JSON format (array of product objects)
- Keep all fields intact for matched products
- Create a new filtered file alongside the original

## Relevant Files
Use these files to complete the chore:

- **apps/test_awnser/test_awnser_core_retailers.json** - Original test answer file with 10,903 entries (READ only, preserve original)
- **apps/database/supabase_client.py** - Supabase client with methods to query products (use `get_product()` method)
- **apps/database/database_config.py** - Database configuration and settings
- **.env** - Contains Supabase credentials (NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY)

### New Files
- **apps/test_awnser/filter_by_supabase.py** - New script to perform the filtering operation
- **apps/test_awnser/test_awnser_core_retailers_filtered.json** - Filtered output file

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Filtering Script
- Create `apps/test_awnser/filter_by_supabase.py` script
- Import necessary modules: json, logging, sys, SupabaseClient
- Set up logging with INFO level for progress visibility
- Add command-line argument support for input/output file paths

### 2. Implement Product Filtering Logic
- Load the original test answer JSON file (10,903 entries)
- Initialize SupabaseClient connection
- For each product entry in the JSON:
  - Extract `product_key` field
  - Query Supabase using `client.get_product(product_key)`
  - If product exists in Supabase, add to filtered list
  - If product does not exist, skip (log to debug)
- Track statistics: total processed, matched, excluded

### 3. Handle Batch Processing and Progress
- Process products in batches to show progress
- Log progress every 100 products (e.g., "Processed 100/10903 products...")
- Use batch queries if available to optimize performance
- Handle Supabase API rate limits and retries (already handled in SupabaseClient)

### 4. Write Filtered Output
- Write filtered product list to `test_awnser_core_retailers_filtered.json`
- Maintain exact same JSON structure (array of objects)
- Preserve all fields from original entries
- Use proper JSON formatting: `json.dump(filtered_data, f, ensure_ascii=False, indent=2)`
- `ensure_ascii=False` is critical for Thai UTF-8 characters

### 5. Add Summary Statistics
- Print summary statistics at the end:
  - Total products in original file
  - Products found in Supabase (included)
  - Products not found in Supabase (excluded)
  - Output file path
- Log percentage of products matched

### 6. Test the Script
- Run the script with verbose logging
- Verify output file has correct JSON format
- Check that Thai characters are properly preserved
- Validate that at least some products are included in filtered file
- Spot-check 3-5 products to ensure they exist in Supabase

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 apps/test_awnser/filter_by_supabase.py --verbose` - Run the filtering script
- `python3 -m py_compile apps/test_awnser/filter_by_supabase.py` - Verify Python syntax
- `python3 -c "import json; data=json.load(open('apps/test_awnser/test_awnser_core_retailers_filtered.json')); print(f'Filtered products: {len(data)}'); print(f'Sample product_key: {data[0][\"product_key\"]}')"` - Verify output JSON structure
- `file apps/test_awnser/test_awnser_core_retailers_filtered.json` - Confirm file encoding is UTF-8
- `diff <(python3 -c "import json; print(sorted(json.load(open('apps/test_awnser/test_awnser_core_retailers.json'))[0].keys()))") <(python3 -c "import json; print(sorted(json.load(open('apps/test_awnser/test_awnser_core_retailers_filtered.json'))[0].keys()))")` - Verify filtered file has same fields as original

## Notes
- The original file is 8.7MB and should NOT be modified
- Use `product_key` as the unique identifier for matching (same field used in Supabase)
- The SupabaseClient already has retry logic, so individual queries are safe
- Expected output size will be significantly smaller than 10,903 products (exact count depends on Supabase data)
- Consider adding `--dry-run` flag to preview statistics without writing output file
- May want to add `--output` flag to specify custom output file path
