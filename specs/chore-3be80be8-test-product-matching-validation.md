# Chore: Test Product Matching System Against Answer Data

## Metadata
adw_id: `3be80be8`
prompt: `Test our product matching system by compare with aswnser data in this: /apps/test_awnser/test_awnser.json, to be sure the format may be difference compare to our data format but we can compare by using product keys and exclude products that we not found in ThaiWatsadu out of the list.`

## Chore Description

Create a comprehensive testing system to validate the product matching algorithm against known answer data from `/apps/test_awnser/test_awnser.json`. The test will compare matched products using `product_key` as the primary identifier and exclude products that are not found in Thai Watsadu's inventory.

The test answer data contains 16,306 records with a different data structure than our current product master files. The validation system must:
1. Map the test answer data format to our internal data format
2. Compare matched products using `product_key` as the unique identifier
3. Filter out products not found in Thai Watsadu's product list
4. Generate accuracy metrics and detailed comparison reports
5. Identify false positives, false negatives, and correctly matched products

## Relevant Files

### Existing Files

- **`apps/test_awnser/test_awnser.json`** - Contains 16,306 answer records with fields: `url`, `product_key`, `retailer`, `category`, `current_price`, `original_price`, `promotion_price`, `availability`, `promotion_text`, `scraped_at`, `error`, `price_change`, `price_change_percent`, `extraction_method`, `product_name`, `brand`, `sku`

- **`apps/product_matcher.py`** - Main product matching script that implements the weighted fuzzy matching algorithm. Contains the `ProductMatcher` class with methods for loading products, calculating match scores, and generating reports.

- **`apps/matching_config.py`** - Configuration module defining matching weights, thresholds, and algorithm parameters. Contains settings for fuzzy matching, normalization, and output configuration.

- **`apps/product_master/thaiwatsadu_products.json`** - Thai Watsadu product data (5,179 products) with fields: `name`, `retailer`, `url`, `current_price`, `original_price`, `product_key`, `brand`, `model`, `sku`, `category`, `volume`, `dimensions`, `material`, `color`, `images`, `description`, `scraped_at`, `has_discount`, `discount_percent`, `discount_amount`

- **`apps/product_master/homepro_products.json`** - HomePro competitor product data
- **`apps/product_master/dohome_products.json`** - DoHome competitor product data
- **`apps/product_master/boonthavorn_products.json`** - Boonthavorn competitor product data
- **`apps/product_master/globalhouse_products.json`** - GlobalHouse competitor product data
- **`apps/product_master/megahome_products.json`** - MegaHome competitor product data

### New Files

- **`apps/test_matcher.py`** - Validation test script that compares product matching results against answer data, generates accuracy metrics, and produces detailed comparison reports.

- **`apps/output/validation_report.json`** - JSON report containing detailed validation results including true positives, false positives, false negatives, accuracy metrics, and per-retailer breakdowns.

- **`apps/output/validation_summary.txt`** - Human-readable summary of the validation results with key metrics and statistics.

## Step by Step Tasks

### 1. Analyze Test Answer Data Structure
- Load and inspect the test answer data from `/apps/test_awnser/test_awnser.json`
- Identify unique `product_key` values and their distribution across retailers
- Map test answer fields to current product master fields
- Identify Thai Watsadu products in the test answer data
- Filter test answer data to only include products that exist in Thai Watsadu's product master

### 2. Create Data Mapping Utilities
- Build a function to convert test answer format to internal product format
- Create a lookup dictionary for Thai Watsadu products by `product_key`
- Build lookup dictionaries for competitor products by `product_key` and retailer
- Handle missing fields and data type conversions between formats

### 3. Implement Validation Test Script
- Create `apps/test_matcher.py` with the following components:
  - Load and parse test answer data
  - Filter test answers to only Thai Watsadu products in our product master
  - Run the product matching algorithm on Thai Watsadu products
  - Compare matching results with test answer expected matches
  - Calculate accuracy metrics (precision, recall, F1-score, accuracy)
  - Identify true positives, false positives, and false negatives
  - Generate per-retailer performance metrics

### 4. Build Comparison Logic
- Implement product match comparison using `product_key` as the primary identifier
- Handle cases where test answer uses different `product_key` values
- Compare matched retailers for each Thai Watsadu product
- Track confidence scores for each match
- Identify matching discrepancies and their causes

### 5. Generate Validation Reports
- Create detailed JSON report with:
  - Overall accuracy metrics (precision, recall, F1-score, accuracy rate)
  - True positives: correctly matched products
  - False positives: incorrectly matched products
  - False negatives: missed matches from test answers
  - Per-retailer performance breakdown
  - Confidence score distribution analysis
  - Common error patterns and causes
- Generate human-readable summary text with key findings
- Include sample cases for each category (TP, FP, FN)

### 6. Add Command-Line Interface
- Add argparse support for validation script
- Support options for:
  - Confidence threshold adjustment
  - Specific retailer filtering
  - Verbose output mode
  - Custom output directory
  - Sample size limitation for testing
- Display progress during validation
- Print summary statistics to console

### 7. Run Validation Tests
- Execute the validation script with default settings
- Review accuracy metrics and identify any issues
- Analyze false positives and false negatives for patterns
- Generate detailed reports and save to output directory
- Verify that excluded products (not in Thai Watsadu) are properly filtered

### 8. Document Validation Results
- Review validation report for insights
- Identify matching algorithm strengths and weaknesses
- Document any data quality issues discovered
- Provide recommendations for improving matching accuracy if needed
- Save all validation outputs to `apps/output/` directory

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 apps/test_matcher.py --verbose` - Run validation test with verbose output to see detailed progress and results
- `python3 apps/test_matcher.py --threshold 60` - Test validation with default confidence threshold
- `python3 apps/test_matcher.py --retailers HomePro DoHome` - Validate matching for specific retailers only
- `cat apps/output/validation_summary.txt` - Review human-readable validation summary
- `python3 -c "import json; print(json.dumps(json.load(open('apps/output/validation_report.json')), indent=2)[:500])"` - Verify validation report JSON structure
- `python3 -m py_compile apps/test_matcher.py` - Ensure the validation script compiles without syntax errors

## Notes

### Key Considerations

1. **Data Format Differences**: The test answer data uses `product_key` and `product_name` fields, while our product master uses `product_key` and `name`. Mapping logic must handle these differences.

2. **Product Key Matching**: Use `product_key` as the primary identifier for comparing products. This ensures accurate matching even if product names differ slightly.

3. **Retailer Filtering**: The test answer data includes products from multiple retailers. We must filter to only include Thai Watsadu products that exist in our product master.

4. **Exclusion Logic**: Products that appear in test answers but not in Thai Watsadu's product master should be excluded from validation calculations.

5. **Accuracy Metrics**:
   - **Precision**: Of the matches our system found, how many were correct?
   - **Recall**: Of the expected matches from test answers, how many did we find?
   - **F1-Score**: Harmonic mean of precision and recall
   - **Accuracy**: Overall percentage of correct matching decisions

6. **Performance Expectations**: The current matching algorithm uses weighted fuzzy matching with 60% confidence threshold. Expected accuracy should be evaluated against this baseline.

7. **Test Answer Data Size**: With 16,306 records, the validation may take several minutes. Progress reporting is essential.

8. **Multi-Retailer Matching**: Test answers may show the same Thai Watsadu product matched to multiple retailers. Our validation should handle one-to-many relationships.
