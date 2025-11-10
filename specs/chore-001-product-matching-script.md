# Chore: Product Matching Script for Thai Watsadu vs Competitors

## Metadata
adw_id: `001`
prompt: `create a product matching script to /Users/tachongrak/Projects/productmatch/apps

this matching will bases on our retails which is thaiwatsadu,Compare against to other retailers.
use the information in the /apps/product_master by product details, there are various information such as:
- Product name
- Product description
- Model
- Unit
- Price  We need to compare the prices from Thai website materials compared with retail of all and see how much.

By each field that we give the weight in matching from different information that makes it possible to match`

## Chore Description
Create a product matching script that compares Thai Watsadu products against competitor retailers (HomePro, DoHome, Boonthavorn, GlobalHouse, MegaHome) to identify similar products and analyze price differences. The matching algorithm will use weighted scoring based on multiple product attributes including product name, description, model, brand, category, dimensions, and material. The output will show matched products with their confidence scores and price comparison analysis.

## Relevant Files

### Existing Files
- `apps/product_master/thaiwatsadu_products.json` - Source product catalog from Thai Watsadu (base for comparison)
- `apps/product_master/homepro_products.json` - HomePro competitor product data
- `apps/product_master/dohome_products.json` - DoHome competitor product data
- `apps/product_master/boonthavorn_products.json` - Boonthavorn competitor product data
- `apps/product_master/globalhouse_products.json` - GlobalHouse competitor product data
- `apps/product_master/megahome_products.json` - MegaHome competitor product data
- `README.md` - Project documentation to understand structure

### New Files
- `apps/product_matcher.py` - Main matching script with weighted algorithm
- `apps/matching_config.py` - Configuration file for matching weights and thresholds
- `apps/output/product_matches.json` - Output file with matched products and scores
- `apps/output/price_comparison_report.json` - Price analysis report
- `apps/output/price_comparison_summary.txt` - Human-readable price comparison summary

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Matching Configuration Module
- Create `apps/matching_config.py` with configurable weights for each matching field
- Define weight percentages: product name (30%), brand (15%), model (15%), category (10%), description (10%), dimensions (10%), material (5%), color (5%)
- Set minimum confidence threshold for matches (e.g., 60%)
- Define fuzzy matching settings (algorithm type, similarity thresholds)

### 2. Implement Product Matching Algorithm
- Create `apps/product_matcher.py` with main matching logic
- Implement data loading functions for all JSON product files
- Create fuzzy string matching functions using libraries like `fuzzywuzzy` or `rapidfuzz`
- Implement weighted scoring algorithm that:
  - Compares each Thai Watsadu product against all competitor products
  - Calculates similarity scores for each attribute (name, brand, model, etc.)
  - Applies configured weights to each score
  - Aggregates to final confidence score (0-100%)
- Filter matches based on minimum confidence threshold

### 3. Build Price Comparison Analysis
- Add price comparison logic to extract matched product pairs
- Calculate price differences (absolute and percentage)
- Identify products where Thai Watsadu is cheaper/more expensive
- Generate statistics: average price difference, min/max differences, distribution
- Handle edge cases (missing prices, discount prices vs original prices)

### 4. Create Output Generation Functions
- Implement JSON output writer for detailed match results with scores
- Create structured output format:
  - Thai Watsadu product info
  - Array of matches with retailer, product info, confidence score, price comparison
- Generate human-readable summary report showing:
  - Total products analyzed
  - Total matches found per retailer
  - Price comparison statistics
  - Top price differences (both cheaper and more expensive)

### 5. Add Command Line Interface
- Implement argparse for command-line arguments
- Add options for: input file paths, output directory, confidence threshold override
- Add verbose mode for debugging
- Include progress indicators for long-running matches
- Add option to filter by specific retailers or categories

### 6. Create Output Directory and Test Script
- Create `apps/output/` directory for results
- Run the matching script on sample data
- Verify output files are generated correctly
- Check that matches make logical sense (manual spot-check)
- Validate price comparison calculations

### 7. Add Documentation and Usage Examples
- Add docstrings to all functions explaining parameters and return values
- Create usage examples in script comments showing common use cases
- Document the matching algorithm and weight configuration
- Include example output snippets

### 8. Validate and Test Complete Workflow
- Run full matching process on all retailers
- Review matching accuracy on sample products
- Verify price comparison calculations are correct
- Check performance on large product sets
- Ensure output files are properly formatted and complete

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/product_matcher.py` - Verify Python syntax is valid
- `python3 -m py_compile apps/matching_config.py` - Verify config module syntax
- `cd /Users/tachongrak/Projects/productmatch && python3 apps/product_matcher.py --help` - Verify CLI interface works
- `cd /Users/tachongrak/Projects/productmatch && python3 apps/product_matcher.py` - Run matching script
- `ls -la apps/output/` - Verify output files were created
- `head -50 apps/output/price_comparison_summary.txt` - Review summary report
- `python3 -c "import json; data=json.load(open('apps/output/product_matches.json')); print(f'Total matches: {len(data)}'); print('Sample:', data[0] if data else 'No matches')"` - Validate JSON output structure

## Notes
- Use Thai language text processing carefully - ensure UTF-8 encoding throughout
- The product data contains Thai language fields (name, description, category) that need proper fuzzy matching
- Consider using `python-Levenshtein` for faster string matching on large datasets
- Some products may have null/missing fields - handle gracefully in matching logic
- Price comparison should consider both `current_price` and `original_price` fields
- The `product_key` field in each product can be used as unique identifier
- Brand and model matching should be case-insensitive and handle variations
- Dimensions and volume fields may have different formats across retailers - normalize before comparing
- Consider implementing caching for repeated matching runs to improve performance
