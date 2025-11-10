# Chore: Product Match Comparison Script

## Metadata
adw_id: `8e29abbe`
prompt: `Create a script to 'apps/test_script to compare the product matching result from out matching system: 'apps/output/product_matches.json' against the answers that we got from eye ball check here:'/apps/test_awnser/test_awnser.json' .`

## Chore Description
Create a validation script in the `apps/test_script` directory that compares the automated product matching results (from our matching system's output) against manually verified "ground truth" answers. The script will:

1. Load the product matching results from `apps/output/product_matches.json`
2. Load the eyeball-checked answers from `apps/test_awnser/test_awnser.json`
3. Compare the two datasets to determine accuracy metrics
4. Generate a comprehensive validation report showing:
   - True positives (correct matches)
   - False positives (incorrect matches)
   - False negatives (missed matches)
   - Precision, recall, F1-score, and accuracy metrics
   - Per-retailer performance breakdown
   - Confidence score distribution analysis
5. Save results to output files for review

## Relevant Files
Use these files to complete the chore:

- **apps/test_awnser/test_awnser.json** - Contains the manually verified "ground truth" product matches from eyeball checking. This serves as the answer key for validation.

- **apps/output/product_matches.json** - Contains the automated product matching results from our matching system that need to be validated.

- **apps/product_matcher.py** - The main product matching script that generates the matches. Understanding its data structures and matching algorithm is essential for proper validation.

- **apps/matching_config.py** - Configuration file that defines matching weights, thresholds, and retailers. The validation script should use the same configuration.

### New Files

- **apps/test_script/compare_matches.py** - New validation script that will compare automated matches against ground truth answers and generate accuracy metrics.

Note: The file `apps/test_script/test_matcher.py` already exists and appears to be a validation script, but based on the prompt, we need to create a new comparison script. We should review the existing script to understand its approach and potentially reuse components or create a complementary script.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Analyze Existing Test Script and Data Formats
- Read and understand the existing `apps/test_script/test_matcher.py` to see what validation approach is already implemented
- Analyze the data format in `apps/test_awnser/test_awnser.json` to understand how ground truth answers are structured
- Analyze the data format in `apps/output/product_matches.json` to understand the output structure
- Identify the key differences between the two data formats and how to map between them
- Determine if we need a new script or should enhance the existing one

### 2. Design Comparison Logic
- Define how to match products between the two datasets (by product_key, SKU, or name)
- Design the validation metrics to calculate:
  - True Positives: Matches that exist in both datasets (correct predictions)
  - False Positives: Matches in automated results but not in ground truth (incorrect predictions)
  - False Negatives: Matches in ground truth but not in automated results (missed predictions)
  - Precision: TP / (TP + FP) - accuracy of positive predictions
  - Recall: TP / (TP + FN) - coverage of all actual matches
  - F1-Score: 2 * (Precision * Recall) / (Precision + Recall) - harmonic mean
  - Accuracy: TP / (TP + FP + FN) - overall correctness
- Design per-retailer breakdown to identify which retailers have better/worse matching performance
- Design confidence score analysis to understand confidence distribution for correct vs incorrect matches

### 3. Implement Comparison Script
- Create `apps/test_script/compare_matches.py` with clear documentation
- Implement functions to load both JSON files
- Implement product matching logic to align products between datasets
- Implement validation metrics calculation
- Implement per-retailer breakdown analysis
- Implement confidence score distribution analysis
- Handle edge cases (missing products, different product keys, mismatched retailers)
- Add verbose logging option for debugging

### 4. Implement Output Generation
- Generate a JSON report with:
  - Overall validation metrics
  - Per-retailer breakdown
  - List of true positives (with examples)
  - List of false positives (with examples)
  - List of false negatives (with examples)
  - Confidence score distribution
  - Timestamp and configuration used
- Generate a human-readable summary text file with:
  - Executive summary of validation results
  - Key metrics highlighted
  - Top issues identified
  - Recommendations for improvement
- Save outputs to `apps/output/` directory with clear naming

### 5. Add Command-Line Interface
- Implement argparse for command-line arguments:
  - `--threshold`: Confidence threshold to use (default from config)
  - `--retailers`: Specific retailers to validate (default: all)
  - `--verbose`: Enable detailed logging
  - `--output-dir`: Specify output directory
- Add usage documentation and examples in docstring
- Add help text for all arguments
- Validate input arguments

### 6. Test the Comparison Script
- Run the script with default settings
- Verify it correctly loads both JSON files
- Verify it produces accurate validation metrics
- Verify output files are generated correctly
- Test with different command-line options (threshold, retailers, verbose)
- Check edge cases (missing files, malformed JSON, empty datasets)
- Review sample outputs to ensure they make sense

### 7. Document Usage and Results
- Add comprehensive docstring to the script explaining:
  - Purpose and usage
  - Input file formats
  - Output file formats
  - Example commands
- Add inline comments explaining key logic sections
- Update any relevant README if necessary
- Ensure the script has executable permissions

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/test_script/compare_matches.py` - Verify Python syntax is valid
- `python3 apps/test_script/compare_matches.py --help` - Verify CLI help text displays correctly
- `python3 apps/test_script/compare_matches.py --verbose` - Run with verbose logging to verify it executes successfully
- `ls -la apps/output/` - Verify output files are created (validation_report.json, validation_summary.txt)
- `head -20 apps/output/validation_summary.txt` - Preview the summary output to verify format
- `python3 -c "import json; json.load(open('apps/output/validation_report.json'))"` - Verify JSON output is valid

## Notes

### Existing Test Script
The file `apps/test_script/test_matcher.py` already exists and appears to implement product matching validation. We should:
1. Review if it already meets the requirements
2. If it does, we may just need to verify it works correctly
3. If it doesn't, we should create a new complementary script or enhance the existing one

### Data Format Considerations
- The test answer file uses `product_key` as the product name (Thai text), while the product master uses hashed keys
- We need to map between these different identifier systems
- Test answers group products by `product_key` where ThaiWatsadu entries are source products and other retailers are expected matches

### Key Metrics to Focus On
- **Precision**: How accurate are our matches? (What % of predicted matches are correct?)
- **Recall**: How complete is our matching? (What % of actual matches did we find?)
- **F1-Score**: Balanced metric combining precision and recall
- **Per-retailer breakdown**: Which retailers have better/worse matching performance?

### Output Requirements
- JSON report for programmatic analysis
- Text summary for human review
- Both should be timestamped and include configuration used
- Include sample examples (not just counts) to aid in debugging
