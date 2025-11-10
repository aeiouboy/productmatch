# Chore: Exclude House Brands from Brand Verification

## Metadata
adw_id: `51b54c20`
prompt: `base on this chore specs: chore-8c3d788c-verify-brand-classification.md it deos not work, all the product are same brand match with is incorrect, we meed to change approcah by exlucde these brands BAGGAGIO, CALINA, FONTE, GIANT KINGKONG, GIANT KINGKONG PRO, GIANTTECH, KARTEN, KASSA, KASSA HOME, KASSA HOTEL, LIAO, LUZINO, MONET, MURANO, SANDI, TSS/GIANT KINGKONG, ZAGIO out of test_awnser.json - please create a new file and keep original`

## Chore Description

The current brand verification implementation (from chore-8c3d788c) incorrectly classifies products as "same-brand" matches when they share retailer-exclusive house brands. House brands are private label brands that are exclusive to specific retailers and should NOT be considered valid matches across different retailers.

**Problem**: Products with house brands like "BAGGAGIO", "KASSA", "GIANT KINGKONG", etc. are being matched across different retailers as if they were the same product, when in reality these are different products that happen to share a house brand name.

**Example**:
- Thai Watsadu sells "KASSA" brand hammer
- HomePro sells "KASSA" brand screwdriver
- These are DIFFERENT products, not a cross-retailer match

**Solution**: Exclude records with house brands from the test answer dataset entirely, creating a filtered version for more accurate brand verification.

This chore will:
1. **Define a house brand exclusion list** with the specified brands
2. **Filter out all records** from `test_awnser.json` that have these house brands
3. **Create a new filtered file** (`test_awnser_filtered.json`) while preserving the original
4. **Update the split script** to work with both original and filtered datasets
5. **Generate a filtering report** showing what was excluded and why

## Relevant Files

**Existing Files:**
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser.json` - Original source data (16,306 records) - **PRESERVE, DO NOT MODIFY**
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py` - Script that needs to support filtered data
- `/Users/tachongrak/Projects/productmatch/specs/chore-8c3d788c-verify-brand-classification.md` - Previous chore spec (context)

**Master Data Files (for reference):**
- `/Users/tachongrak/Projects/productmatch/apps/product_master/thaiwatsadu_products.json`
- `/Users/tachongrak/Projects/productmatch/apps/product_master/homepro_products.json`
- `/Users/tachongrak/Projects/productmatch/apps/product_master/dohome_products.json`
- `/Users/tachongrak/Projects/productmatch/apps/product_master/boonthavorn_products.json`
- `/Users/tachongrak/Projects/productmatch/apps/product_master/globalhouse_products.json`
- `/Users/tachongrak/Projects/productmatch/apps/product_master/megahome_products.json`

### New Files

- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser_filtered.json` - Filtered dataset excluding house brands
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/filter_house_brands.py` - Script to create filtered dataset
- `/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/house_brand_filter_report.json` - Filtering statistics and excluded records

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create House Brand Filter Script

- Create new script `/Users/tachongrak/Projects/productmatch/apps/test_awnser/filter_house_brands.py`
- Define the house brand exclusion list (case-insensitive):
  - BAGGAGIO
  - CALINA
  - FONTE
  - GIANT KINGKONG
  - GIANT KINGKONG PRO
  - GIANTTECH
  - KARTEN
  - KASSA
  - KASSA HOME
  - KASSA HOTEL
  - LIAO
  - LUZINO
  - MONET
  - MURANO
  - SANDI
  - TSS/GIANT KINGKONG
  - ZAGIO
- Add logging configuration for visibility
- Add UTF-8 encoding support for Thai language

### 2. Implement Brand Normalization Function

- Create function `normalize_brand_for_matching(brand: str) -> str`
- Handle case-insensitive matching (convert to uppercase)
- Strip whitespace
- Handle None/empty values
- Return normalized brand string for comparison

### 3. Implement Filter Logic

- Create function `filter_house_brands(records: List[Dict], excluded_brands: Set[str]) -> Tuple`
- Iterate through all records in `test_awnser.json`
- For each record:
  - Normalize the brand value
  - Check if it matches any excluded house brand
  - If excluded: add to excluded_records list with reason
  - If not excluded: add to filtered_records list
- Track statistics:
  - Total records processed
  - Records filtered out (by brand)
  - Records retained
  - Breakdown by house brand (how many of each brand were excluded)
  - Breakdown by retailer (which retailers had exclusions)
- Return (filtered_records, excluded_records, statistics)

### 4. Create Filtering Report

- Generate detailed report with:
  - Total records: original count
  - Filtered out: count and percentage
  - Retained: count and percentage
  - Exclusions by house brand: {brand: count}
  - Exclusions by retailer: {retailer: count}
  - Sample excluded records (first 10) for verification
- Save report to `save/house_brand_filter_report.json`
- Log summary statistics to console

### 5. Save Filtered Dataset

- Save filtered records to `test_awnser_filtered.json`
- Ensure UTF-8 encoding
- Use proper JSON formatting (indent=2, ensure_ascii=False)
- Preserve all record fields exactly as they appear in original
- Log file path and size

### 6. Add Command-Line Interface

- Add argparse support to `filter_house_brands.py`
- Support arguments:
  - `--input`: Input file path (default: test_awnser.json)
  - `--output`: Output file path (default: test_awnser_filtered.json)
  - `--report-dir`: Directory for reports (default: save/)
  - `--dry-run`: Show what would be filtered without saving
- Add helpful usage examples in docstring

### 7. Update split_brand_matches.py to Support Both Datasets

- Add command-line argument `--input-file` to specify which dataset to use
- Default to `test_awnser.json` (original behavior)
- Update help text to mention the filtered option
- Update logging to show which input file is being processed
- Ensure all downstream functions work with either dataset

### 8. Execute Filter Script

- Run `filter_house_brands.py` on `test_awnser.json`
- Verify that `test_awnser_filtered.json` is created
- Verify that original `test_awnser.json` remains unchanged
- Review the filtering report for accuracy
- Check that record counts make sense

### 9. Test with Both Datasets

- Run `split_brand_matches.py` with original data (baseline)
- Run `split_brand_matches.py --input-file test_awnser_filtered.json` with filtered data
- Compare results to verify filtering improved accuracy
- Check that verification statistics differ as expected
- Verify output files are created for both runs

### 10. Validate Results

- Verify file integrity:
  - `test_awnser.json` unchanged (original preserved)
  - `test_awnser_filtered.json` created with expected record count
  - All JSON files valid and UTF-8 encoded
- Verify filtering logic:
  - All house brands properly excluded
  - No false positives (correct brands not excluded)
  - Statistics add up correctly (filtered + retained = original)
- Verify script functionality:
  - Both scripts run without errors
  - Output files created in correct locations
  - Reports contain meaningful statistics

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# Verify Python syntax for new script
python3 -m py_compile /Users/tachongrak/Projects/productmatch/apps/test_awnser/filter_house_brands.py

# Run the filter script
python3 /Users/tachongrak/Projects/productmatch/apps/test_awnser/filter_house_brands.py

# Verify original file is unchanged
python3 -c "import json; data=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser.json')); print(f'Original file: {len(data)} records (should be 16,306)')"

# Verify filtered file was created
python3 -c "import json; data=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser_filtered.json')); print(f'Filtered file: {len(data)} records')"

# Check filtering report
python3 -c "import json; report=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/house_brand_filter_report.json')); print(f'Filtered out: {report[\"filtered_out_count\"]} ({report[\"filtered_out_percentage\"]:.1f}%)'); print(f'Retained: {report[\"retained_count\"]} ({report[\"retained_percentage\"]:.1f}%)')"

# Verify record count integrity
python3 -c "import json; orig=len(json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser.json'))); filt=len(json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser_filtered.json'))); report=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/save/house_brand_filter_report.json')); excl=report['filtered_out_count']; print(f'Original: {orig}, Filtered: {filt}, Excluded: {excl}, Sum check: {filt+excl} (should equal {orig})')"

# Run brand split on original data
python3 /Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py

# Run brand split on filtered data
python3 /Users/tachongrak/Projects/productmatch/apps/test_awnser/split_brand_matches.py --input-file test_awnser_filtered.json

# List all output files
ls -lh /Users/tachongrak/Projects/productmatch/apps/test_awnser/save/

# Verify no house brands in filtered dataset
python3 -c "import json; data=json.load(open('/Users/tachongrak/Projects/productmatch/apps/test_awnser/test_awnser_filtered.json')); house_brands={'BAGGAGIO','CALINA','FONTE','GIANT KINGKONG','GIANT KINGKONG PRO','GIANTTECH','KARTEN','KASSA','KASSA HOME','KASSA HOTEL','LIAO','LUZINO','MONET','MURANO','SANDI','TSS/GIANT KINGKONG','ZAGIO'}; found=[r for r in data if r.get('brand','').upper() in house_brands]; print(f'House brands found in filtered data: {len(found)} (should be 0)')"
```

## Notes

### House Brands Background

House brands (also called private label brands or store brands) are exclusive to specific retailers:
- **KASSA/KASSA HOME/KASSA HOTEL**: Thai Watsadu house brands
- **GIANT KINGKONG/GIANTTECH**: HomePro house brands
- **BAGGAGIO, CALINA, FONTE, LIAO, LUZINO, MONET, MURANO, SANDI, ZAGIO**: Other retailer-exclusive brands

These brands cannot be used for cross-retailer product matching because:
1. Each retailer uses different product lines under these brand names
2. The same brand name doesn't indicate product equivalence across retailers
3. Including them creates false "same-brand" matches in the dataset

### Filtering Strategy

We exclude these brands entirely rather than treating them as "cross-brand" because:
1. **Data quality**: They introduce noise in brand verification metrics
2. **Accuracy**: They create false matches that skew results
3. **Clarity**: Removing them makes the dataset focus on genuine cross-retailer matches
4. **Preservation**: We keep the original file intact for reference

### Expected Impact

After filtering, we expect:
- **Reduced dataset size**: Likely 30-50% smaller (rough estimate based on house brand prevalence)
- **Higher verification accuracy**: Fewer false "same-brand" matches
- **Cleaner statistics**: Verification metrics will better reflect actual cross-retailer matches
- **Improved downstream analysis**: Any ML models or matching algorithms will work with higher quality data

### Backward Compatibility

This approach maintains full backward compatibility:
- Original `test_awnser.json` unchanged (can still run original analysis)
- `split_brand_matches.py` works with both datasets via command-line flag
- New filtered dataset is opt-in via `--input-file` argument
- All existing scripts and workflows continue to function

### Performance Considerations

- Filtering script should complete in < 5 seconds for 16,306 records
- File I/O is the main bottleneck (reading/writing large JSON)
- Memory usage should stay under 200MB
- Set-based lookups ensure O(1) brand checking

### Data Quality Insights

The filtering report will reveal:
- How prevalent house brands are in the dataset
- Which retailers contribute most house brand records
- Distribution of house brands across retailers
- Validation that filtering logic is working correctly
