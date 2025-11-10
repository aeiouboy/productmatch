# Chore: Verify Brand Classification with Master Data

## Metadata
adw_id: `8c3d788c`
prompt: `base on this chore spec: chore-6508f470-split-brand-matches.md we need to update the script: split_brand_matches.py to verify whether the product is house brand or cross brand by comparing with the master data : apps/product_master/boonthavorn_products.json, apps/product_master/dohome_products.json, apps/product_master/globalhouse_products.json, apps/product_master/homepro_products.json, apps/product_master/megahome_products.json, apps/product_master/thaiwatsadu_products.json`

## Chore Description

The existing `split_brand_matches.py` script (from chore-6508f470) currently classifies products as "same-brand" or "cross-brand" by simply comparing the `brand` field values within matched product groups. However, this approach has a critical limitation: it doesn't verify whether the brands actually exist in the master data for each retailer.

This chore will enhance the script to:

1. **Load master data** from all 6 retailer product catalogs (Thai Watsadu, HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome)
2. **Build a retailer-brand mapping** to understand which brands are actually carried by each retailer
3. **Verify brand validity** by checking if the brand listed in a match record actually exists in that retailer's master data
4. **Classify matches more accurately**:
   - **House brand match**: All matched products share the same brand AND that brand exists in all matching retailers' master data
   - **Cross-brand match**: Products have different brands OR the brand doesn't exist in the retailer's master data (potential data quality issue)
   - **Unverified match**: Brand information cannot be verified against master data

This approach will catch:
- Mismatched or corrupted brand data
- Products incorrectly attributed to retailers who don't carry that brand
- Data quality issues in the test_awnser.json file

## Relevant Files

**Existing Files:**
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Script to be updated with master data verification logic
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser.json` - Source data (16,306 product match records)
- `/Users/tachongrak/Projects/productmatch/specs/chore-6508f470-split-brand-matches.md` - Original chore specification

**Master Data Files:**
- `/Users/tachongrak/Projects/productmatch/apps/product_master/thaiwatsadu_products.json` - Thai Watsadu catalog (5,179 products)
- `/Users/tachongrak/Projects/productmatch/apps/product_master/homepro_products.json` - HomePro catalog (3,743 products)
- `/Users/tachongrak/Projects/productmatch/apps/product_master/dohome_products.json` - DoHome catalog (1,441 products)
- `/Users/tachongrak/Projects/productmatch/apps/product_master/boonthavorn_products.json` - Boonthavorn catalog (244 products)
- `/Users/tachongrak/Projects/productmatch/apps/product_master/globalhouse_products.json` - GlobalHouse catalog (264 products)
- `/Users/tachongrak/Projects/productmatch/apps/product_master/megahome_products.json` - MegaHome catalog (136 products)

**Output Files (existing):**
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_samebrand.json` - Will be updated with verified same-brand matches
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_crossbrand.json` - Will be updated with cross-brand matches

### New Files

- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/brand_verification_report.json` - Detailed report on brand verification results
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/unverified_brands.json` - Records where brand verification failed

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Master Data Loading Function

- Add function `load_all_master_data()` to load all 6 retailer product catalogs
- Return a dictionary mapping retailer names to their product lists
- Handle file loading errors gracefully
- Add logging for each master data file loaded
- Ensure proper UTF-8 encoding for Thai language support

### 2. Build Retailer-Brand Mapping

- Create function `build_retailer_brand_map(master_data: Dict)`
- For each retailer, extract all unique brands from their product catalog
- Normalize retailer names to match the format in test_awnser.json ("ThaiWatsadu", "HomePro", "DoHome", etc.)
- Return nested dictionary: `{retailer: {brand: True}}` for fast lookup
- Handle missing or null brand values in master data
- Log statistics: number of unique brands per retailer

### 3. Implement Brand Verification Logic

- Create function `verify_brand_for_retailer(brand: str, retailer: str, brand_map: Dict) -> bool`
- Check if the given brand exists in the specified retailer's catalog
- Handle case-insensitive matching for brand names
- Handle edge cases: empty brands, None values, whitespace variations
- Return True if brand is verified, False otherwise

### 4. Update Product Classification Logic

- Modify `split_by_brand_type()` function to accept the retailer-brand mapping
- For each product group, verify that the brand exists in each retailer's master data
- Add new classification logic:
  - **Verified same-brand**: All records have the same brand AND brand is verified in all retailers' master data
  - **Unverified same-brand**: All records have the same brand BUT brand cannot be verified in one or more retailers
  - **Cross-brand**: Records have different brands
  - **Invalid brand data**: Brand verification fails for one or more records
- Track verification statistics: verified count, unverified count, failed count

### 5. Add Enhanced Logging and Reporting

- Log brand verification failures with details (product_key, retailer, brand)
- Create detailed verification report with statistics:
  - Total products processed
  - Verified same-brand matches
  - Unverified same-brand matches
  - Cross-brand matches
  - Brand verification failures by retailer
  - List of unverified brands per retailer
- Save verification report to `save/brand_verification_report.json`
- Save unverified brand records to `save/unverified_brands.json`

### 6. Update Output Files

- Modify output records to include verification metadata:
  - Add `brand_verified: bool` field to each record
  - Add `verification_status: str` field ("verified", "unverified", "cross-brand")
- Save updated output to existing files:
  - `answer_samebrand.json` - Only verified same-brand matches
  - `answer_crossbrand.json` - Cross-brand and unverified matches
- Maintain backward compatibility with existing JSON structure

### 7. Update Summary Statistics

- Modify `print_summary()` to include brand verification statistics
- Display:
  - Total records processed
  - Verified same-brand matches (count and percentage)
  - Unverified same-brand matches (count and percentage)
  - Cross-brand matches (count and percentage)
  - Top 5 unverified brands by frequency
  - Retailers with most verification failures

### 8. Execute and Test the Updated Script

- Run the updated `split_brand_matches.py` script
- Verify all output files are created successfully
- Check that record counts remain consistent
- Spot-check sample records for correct verification status
- Review brand verification report for data quality insights

### 9. Validate Results

- Verify that `answer_samebrand.json` contains only verified same-brand matches
- Check that unverified matches are properly categorized
- Ensure total record count matches the source file (16,306 records)
- Validate JSON structure and UTF-8 encoding
- Review verification report for unexpected patterns or errors
- Compare results with previous version to understand impact of verification

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile /Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Verify Python syntax
- `python3 /Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Execute the updated script
- `ls -lh /Users/tachongrak/Projects/productmatch/apps/test_awnser/save/` - Verify all output files exist
- `python3 -c "import json; files=['answer_samebrand.json', 'answer_crossbrand.json', 'unverified_brands.json', 'brand_verification_report.json']; [print(f'{f}: {len(json.load(open(f\"/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/{f}\")))} records' if f.endswith('.json') and f != 'brand_verification_report.json' else print(f'{f}: exists')) for f in files]"` - Count records in output files
- `python3 -c "import json; d1=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_samebrand.json')); d2=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_crossbrand.json')); print(f'Same-brand: {len(d1)}, Cross-brand: {len(d2)}, Total: {len(d1)+len(d2)}, Expected: 16306')"` - Verify total record count
- `python3 -c "import json; report=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/brand_verification_report.json')); print('Verification Report:'); print(f'  Total: {report.get(\"total_records\", 0)}'); print(f'  Verified: {report.get(\"verified_count\", 0)}'); print(f'  Unverified: {report.get(\"unverified_count\", 0)}')"` - Display verification statistics
- `python3 -c "import json; d=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/answer_samebrand.json')); sample=d[0] if d else {}; print(f'Sample record has brand_verified: {\"brand_verified\" in sample}')"` - Verify metadata fields added

## Notes

### Retailer Name Normalization

The master data files use different retailer name formats than test_awnser.json:
- Master data: `"retailer": "Thai Watsadu"` (with space)
- Test data: `"retailer": "ThaiWatsadu"` (no space)

The script must normalize these names for proper matching:
- ThaiWatsadu ↔ Thai Watsadu
- HomePro ↔ HomePro (already consistent)
- DoHome ↔ DoHome (already consistent)
- Boonthavorn ↔ Boonthavorn (already consistent)
- GlobalHouse ↔ GlobalHouse (already consistent)
- MegaHome ↔ MegaHome (already consistent)

### Brand Verification Edge Cases

The verification logic must handle:
1. **Missing brand fields**: Some products may not have brand information
2. **Case variations**: "SOLO" vs "Solo" vs "solo"
3. **Whitespace**: "ECO DOOR" vs "ECO  DOOR" vs " ECO DOOR "
4. **Thai characters**: Proper UTF-8 handling for Thai brand names
5. **Empty strings**: `brand: ""` vs `brand: null`
6. **Brand not in master data**: Products in test_awnser.json with brands not found in master catalogs

### Performance Considerations

- Loading 6 JSON files (~11,000 total products) should complete in < 2 seconds
- Building brand mapping should use sets for O(1) lookup performance
- Total script execution should remain under 10 seconds
- Memory usage should stay under 500MB

### Data Quality Insights

This enhancement will reveal:
- How many matches have unverified brand data
- Which retailers have the most brand verification issues
- Common brands that appear in test data but not in master catalogs
- Potential data scraping or mapping errors

### Backward Compatibility

- Existing output files (answer_samebrand.json, answer_crossbrand.json) will be enhanced but remain compatible
- New metadata fields are additive (brand_verified, verification_status)
- Original record structure is preserved
- Existing validation scripts should continue to work
