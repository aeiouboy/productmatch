# Chore: Filter Test Answer Data by Allowed Retailers

## Metadata
adw_id: `d1e30598`
prompt: `exclude the data from this awnser data: test_awnser_filtered.json that not in these websites: TWD - https://www.thaiwatsadu.com/th, Homepro - https://www.homepro.co.th/, GlobalHouse - https://globalhouse.co.th/, DOHome - https://www.dohome.co.th/th/, Boonthavorn - https://www.boonthavorn.com/, MegaHome - https://www.megahome.co.th/ out of the list - create new file, keep original`

## Chore Description
Filter the test answer dataset (`apps/test_awnser/test_awnser_filtered.json`) to include only entries from the 6 specified retailer websites. The current dataset contains 12,618 entries from 19 different retailers. We need to filter it down to only the 6 core retailers that are part of the product matching system:

1. **ThaiWatsadu** (4,658 entries) - https://www.thaiwatsadu.com/th
2. **HomePro** (3,204 entries) - https://www.homepro.co.th/
3. **GlobalHouse** (1,232 entries) - https://globalhouse.co.th/
4. **DoHome** (1,348 entries) - https://www.dohome.co.th/th/
5. **Boonthavorn** (324 entries) - https://www.boonthavorn.com/
6. **MegaHome** (137 entries) - https://www.megahome.co.th/

Expected filtered count: 10,903 entries (down from 12,618)

The original file must be preserved, and a new filtered file should be created.

## Relevant Files

**Existing Files:**
- `apps/test_awnser/test_awnser_filtered.json` - Source data file containing 12,618 entries from 19 retailers. This file should remain unchanged.

**New Files:**

### New Files
- `apps/test_awnser/test_awnser_core_retailers.json` - New filtered file containing only entries from the 6 allowed retailers (approximately 10,903 entries)
- `scripts/filter_test_answer_retailers.py` - Python script to perform the filtering operation with validation and reporting

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Filtering Script
- Create `scripts/filter_test_answer_retailers.py` with proper script header (see `docs/templates/SCRIPT_TEMPLATE.sh` for guidance)
- Define the list of allowed retailers: `['ThaiWatsadu', 'HomePro', 'GlobalHouse', 'DoHome', 'Boonthavorn', 'MegaHome']`
- Implement JSON loading from `apps/test_awnser/test_awnser_filtered.json`
- Filter entries where `retailer` field matches one of the allowed retailers
- Add validation to ensure UTF-8 encoding (Thai language support)
- Include logging for:
  - Total entries in source file
  - Entries per retailer before filtering
  - Entries per retailer after filtering
  - Number of excluded entries
  - Success/failure status

### 2. Implement Output Generation
- Write filtered data to `apps/test_awnser/test_awnser_core_retailers.json`
- Ensure proper JSON formatting with UTF-8 encoding
- Preserve original data structure (all fields intact)
- Add error handling for file write operations
- Verify output file is created successfully

### 3. Add Validation and Reporting
- Verify source file exists before processing
- Validate JSON structure of input file
- Check that all filtered entries have valid `retailer` field
- Generate summary report showing:
  - Retailer distribution before filtering
  - Retailer distribution after filtering
  - List of excluded retailers with counts
- Confirm expected count (~10,903 entries)

### 4. Execute Filtering Script
- Run the script: `python3 scripts/filter_test_answer_retailers.py`
- Verify output file is created at `apps/test_awnser/test_awnser_core_retailers.json`
- Review console output for filtering statistics
- Confirm original file `test_awnser_filtered.json` remains unchanged

### 5. Validate Results
- Check that new file contains only 6 retailers
- Verify entry counts match expectations for each retailer
- Confirm UTF-8 encoding and Thai text integrity
- Validate JSON structure is intact

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 scripts/filter_test_answer_retailers.py` - Run the filtering script
- `python3 -c "import json; data = json.load(open('apps/test_awnser/test_awnser_core_retailers.json')); print(f'Total: {len(data)}'); retailers = {}; [retailers.update({item.get('retailer', 'Unknown'): retailers.get(item.get('retailer', 'Unknown'), 0) + 1}) for item in data]; [print(f'{k}: {v}') for k, v in sorted(retailers.items())]"` - Verify filtered file contains only 6 retailers
- `diff <(wc -l apps/test_awnser/test_awnser_filtered.json) <(echo "  239743 apps/test_awnser/test_awnser_filtered.json")` - Confirm original file is unchanged

## Notes
- The retailer field values are case-sensitive: use exact matches from the data analysis
- The filtering should be purely based on the `retailer` field, not URL validation
- All excluded retailers (BigC, Central, HardwareHouse, HomeOne, HomePaint, IndexLivingMall, Lazada, MakroPro, Misumi, NocNoc, PowerBuy, Shopee, Tops) will be removed, totaling approximately 1,715 entries
- UTF-8 encoding is critical for Thai language product names and descriptions
- Consider adding this script to the project documentation if retailer filtering becomes a common operation
