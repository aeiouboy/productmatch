# Chore: Clean Ground Truth Validation Script

## Metadata
adw_id: `338a94e7`
prompt: `Create apps/clean_ground_truth.py script to validate and clean ground truth matches. The script should: 1) Load ground_truth_master.json and product catalogs (thaiwatsadu_products.json, homepro_products.json), 2) For each match entry, validate using rules: brand mismatch (extract using extract_brand_model_specs), price difference >100%, low name similarity (Jaccard <0.2), 3) Classify matches as valid/suspicious/invalid with confidence scores, 4) Generate detailed report showing: total valid/suspicious/invalid counts, invalid rate %, examples of invalid matches (first 10) with reasons and product details, 5) Support CLI flags: --auto-clean (save cleaned version to ground_truth_master_cleaned.json, marking invalid matches as has_homepro_match=false), --threshold (confidence threshold for auto-removal, default 0.8), --show-suspicious (display suspicious matches), 6) DO NOT modify original ground_truth_master.json, only create new file if --auto-clean is used, 7) Use existing imports from text_normalizer.py, 8) Add detailed docstring with usage examples. Output should clearly show validation results and statistics.`

## Chore Description

Create a validation and cleaning script (`apps/clean_ground_truth.py`) that analyzes ground truth match quality using brand/model/price validation rules. The script will load the ground truth master file and product catalogs, apply multiple validation rules to classify each match as valid/suspicious/invalid with confidence scores, generate detailed statistics reports, and optionally create a cleaned version of the ground truth file.

This addresses the need to ensure ground truth data quality by identifying problematic matches that may have been incorrectly labeled, using multiple validation signals (brand mismatch, extreme price differences, low name similarity).

## Relevant Files

Use these files to complete the chore:

- `apps/product_master/ground_truth_master.json` - Source ground truth data with match mappings (read-only)
- `apps/product_master/thaiwatsadu_products.json` - Thai Watsadu product catalog for full product details
- `apps/product_master/homepro_products.json` - HomePro product catalog for full product details
- `apps/text_normalizer.py` - Provides `extract_brand_model_specs()` for brand/model extraction and Jaccard similarity functions
- `apps/matching_config.py` - Provides configuration constants and validation thresholds if needed
- `apps/create_ground_truth_master.py` - Reference for loading ground truth structure and validation patterns

### New Files

- `apps/clean_ground_truth.py` - Main validation script to be created

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Script Structure and Imports

- Create `apps/clean_ground_truth.py` with comprehensive module docstring explaining purpose, validation rules, and CLI usage examples
- Add imports: `json`, `argparse`, `sys`, `os`, `typing`, `collections.defaultdict`
- Import from `text_normalizer`: `extract_brand_model_specs`, `normalize_brand_name`, `normalize_product_name`
- Import from `rapidfuzz.distance.Jaccard` for Jaccard similarity calculation
- Set up logging configuration for debug output

### 2. Implement Product Loading Functions

- Create `load_ground_truth(file_path: str) -> List[Dict[str, Any]]` function to load and validate ground truth master file structure
- Create `load_product_catalog(file_path: str, key_field: str) -> Dict[str, Dict[str, Any]]` function to load product catalogs and create hash_key -> product mappings for fast lookups
- Add error handling for missing files and invalid JSON with clear error messages
- Add validation that loaded files have expected fields (url, product_key, name, price)

### 3. Implement Validation Rule Functions

- Create `validate_brand_match(tw_product: Dict, hp_product: Dict) -> Tuple[bool, float, str]`
  - Extract brands using `extract_brand_model_specs()` from both products
  - Normalize brands using `normalize_brand_name()`
  - Return (is_valid, confidence_score, reason) where confidence 0.0-1.0
  - Invalid if brands exist and differ (case-insensitive comparison)
- Create `validate_price_difference(tw_product: Dict, hp_product: Dict) -> Tuple[bool, float, str]`
  - Calculate percentage price difference: `abs(price1 - price2) / min(price1, price2)`
  - Invalid if difference > 100% (more than double)
  - Return (is_valid, confidence_score, reason)
- Create `validate_name_similarity(tw_product: Dict, hp_product: Dict) -> Tuple[bool, float, str]`
  - Normalize names using `normalize_product_name()`
  - Calculate Jaccard similarity on character bigrams
  - Invalid if Jaccard < 0.2
  - Return (is_valid, confidence_score, reason)

### 4. Implement Match Classification Logic

- Create `classify_match(mapping: Dict, tw_products: Dict, hp_products: Dict) -> Dict[str, Any]` function
  - Skip if `has_homepro_match` is False (no match to validate)
  - Look up full product details from catalogs using hash keys
  - Apply all three validation rules: brand, price, name similarity
  - Aggregate results and calculate overall confidence score (average of all rule confidences)
  - Classify as: 'valid' (all rules pass), 'suspicious' (1-2 rules fail), 'invalid' (3 rules fail or very low confidence)
  - Return classification object with: `{status, confidence, failed_rules: List[str], reasons: List[str], tw_details, hp_details}`

### 5. Implement Report Generation

- Create `generate_validation_report(classifications: List[Dict], show_suspicious: bool = False) -> str` function
- Calculate statistics: total_matches, valid_count, suspicious_count, invalid_count, invalid_rate_percent
- Format report header with title and timestamp
- Display summary statistics table with counts and percentages
- Show breakdown by failure reason (brand mismatch: X, price diff: Y, low similarity: Z)
- Display first 10 invalid matches with:
  - Thai Watsadu product name and URL
  - HomePro product name and URL
  - Failed validation rules and reasons
  - Confidence score
- If `show_suspicious=True`, add section showing suspicious matches (same format as invalid)
- Return formatted report string

### 6. Implement Auto-Clean Functionality

- Create `clean_ground_truth(mappings: List[Dict], classifications: List[Dict], threshold: float) -> List[Dict]` function
- Iterate through mappings and classifications together
- For matches with confidence < threshold:
  - Set `has_homepro_match = false`
  - Remove HomePro fields: `homepro_url`, `homepro_hash_key`, `homepro_name`
  - Add metadata: `cleaned_by = "clean_ground_truth.py"`, `original_confidence = X`
- Return new cleaned mappings list (deep copy to avoid mutation)
- DO NOT modify original mappings object

### 7. Implement CLI Argument Parsing

- Create `parse_arguments()` function with argparse
- Add argument: `--auto-clean` (flag, default=False) - Save cleaned version to ground_truth_master_cleaned.json
- Add argument: `--threshold` (float, default=0.8) - Confidence threshold for auto-removal in range 0.0-1.0
- Add argument: `--show-suspicious` (flag, default=False) - Display suspicious matches in report
- Add argument: `--verbose` (flag, default=False) - Enable debug logging
- Add argument: `--input` (str, default='apps/product_master/ground_truth_master.json') - Input ground truth file
- Add argument: `--output` (str, default='apps/product_master/ground_truth_master_cleaned.json') - Output file for cleaned version
- Validate that threshold is between 0.0 and 1.0

### 8. Implement Main Execution Flow

- Create `main()` function with following flow:
  1. Parse CLI arguments
  2. Configure logging based on --verbose flag
  3. Load ground truth master file
  4. Load Thai Watsadu and HomePro product catalogs
  5. Classify all matches using validation rules
  6. Generate and print validation report
  7. If --auto-clean flag is set:
     - Clean ground truth using threshold
     - Save to output file with proper JSON formatting (indent=2, ensure_ascii=False)
     - Print confirmation with file path and cleaning statistics
  8. Exit with appropriate status code (0 for success)
- Add `if __name__ == '__main__'` guard to call main()
- Wrap in try-except for graceful error handling

### 9. Add Comprehensive Documentation

- Write detailed module docstring with:
  - Purpose and validation methodology
  - Validation rules explanation (brand, price, similarity)
  - CLI usage examples (5+ examples covering all flags)
  - Input/output file format descriptions
  - Confidence scoring explanation
- Add docstrings to all functions with Args, Returns, Examples sections
- Add inline comments for complex logic (especially in validation rules)
- Document threshold sensitivity: lower threshold = more aggressive cleaning

### 10. Test and Validate Implementation

- Run script without flags to generate validation report: `python3 apps/clean_ground_truth.py`
- Verify report shows correct statistics and invalid examples
- Run with --show-suspicious to verify suspicious matches display
- Run with --auto-clean --threshold 0.7 to test cleaning functionality
- Verify output file created and has correct structure
- Verify original ground_truth_master.json is not modified
- Run Python syntax check: `python3 -m py_compile apps/clean_ground_truth.py`
- Test with verbose flag: `python3 apps/clean_ground_truth.py --verbose`

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/clean_ground_truth.py` - Verify Python syntax is valid
- `python3 apps/clean_ground_truth.py --help` - Display help message with all CLI options
- `python3 apps/clean_ground_truth.py` - Run validation report generation (dry run)
- `python3 apps/clean_ground_truth.py --show-suspicious` - Run with suspicious matches displayed
- `python3 apps/clean_ground_truth.py --auto-clean --threshold 0.7` - Test cleaning functionality
- `ls -la apps/product_master/ground_truth_master_cleaned.json` - Verify output file created
- `python3 -c "import json; data=json.load(open('apps/product_master/ground_truth_master_cleaned.json')); print(f'Loaded {len(data)} entries')"` - Verify output file is valid JSON

## Notes

**Important Implementation Details:**

1. **Jaccard Similarity Calculation**: Use `rapidfuzz.distance.Jaccard.normalized_similarity()` on character bigrams for name comparison. This is more robust than simple token matching for Thai text.

2. **Brand Extraction Edge Cases**: Handle cases where `extract_brand_model_specs()` returns `None` for brand - these should not automatically fail validation (many products don't have explicit brands).

3. **Price Difference Handling**: Some products may have missing prices (None). Skip price validation rule if either price is missing or zero.

4. **Confidence Score Aggregation**: Calculate overall confidence as the average of all applicable rule confidences. If a rule is skipped (e.g., missing data), don't penalize the score.

5. **Classification Thresholds**:
   - Valid: All rules pass (confidence ≥ 0.6 per rule)
   - Suspicious: 1-2 rules fail or overall confidence 0.4-0.6
   - Invalid: 3 rules fail or overall confidence < 0.4

6. **Performance**: For 3,000+ matches, validation should complete in < 30 seconds. Use dict lookups (O(1)) instead of list iterations (O(n)).

7. **UTF-8 Encoding**: All file operations must use `encoding='utf-8'` for Thai language support.

8. **Non-Destructive Design**: The original ground truth file must NEVER be modified. All cleaning operations create new files only.

9. **Audit Trail**: Cleaned entries should include metadata (`cleaned_by`, `original_confidence`) for traceability.

10. **Validation Logic Reference**: Use `apps/create_ground_truth_master.py` as reference for ground truth data structure and validation patterns. The hash keys are 12-character hex strings (e.g., "625aac4e0f37").
