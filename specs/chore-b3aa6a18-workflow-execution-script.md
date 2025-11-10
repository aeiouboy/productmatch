# Chore: Create Bash Script to Execute Product Matching Workflow

## Metadata
adw_id: `b3aa6a18`
prompt: `Create a bash script to excute product match: product_matcher.py compare result: compare_matches.py and last: generate_html_report.py these will be the workflow from top to buttom`

## Chore Description
Create a bash script that orchestrates the complete product matching workflow in sequence. The script will execute three Python scripts in order: (1) product_matcher.py to generate product matches, (2) compare_matches.py to validate matches against ground truth data, and (3) generate_html_report.py to create a visual HTML report. The workflow ensures each step completes successfully before proceeding to the next, with proper error handling and status reporting.

## Relevant Files

### Existing Files
- `apps/product_matcher.py` - Main product matching script that compares Thai Watsadu products against competitors
- `apps/test_script/compare_matches.py` - Validation script that compares automated matches against ground truth answers
- `apps/report/generate_html_report.py` - HTML report generator that creates visual comparison reports
- `apps/matching_config.py` - Configuration file with matching parameters and file paths
- `apps/product_master/thaiwatsadu_products.json` - Thai Watsadu product master data
- `apps/product_master/*.json` - Competitor retailer product data files
- `apps/test_awnser/test_awnser.json` - Ground truth test answers for validation
- `apps/output/` - Output directory for generated files
- `README.md` - Project documentation

### New Files
- `scripts/run_workflow.sh` - Main workflow execution script that orchestrates all three steps
- `scripts/run_workflow_verbose.sh` - Alternative workflow script with verbose output enabled

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Scripts Directory
- Create `scripts/` directory in the project root if it doesn't exist
- This directory will contain all workflow automation scripts

### 2. Design Workflow Script Structure
- Plan script sections:
  - Header with description and usage instructions
  - Configuration variables (input/output paths, options)
  - Helper functions (error handling, status messages)
  - Main workflow steps (product matching → validation → report generation)
  - Exit status codes and cleanup
- Define color-coded output for better visibility (green=success, red=error, yellow=warning)
- Add timestamp logging for each step

### 3. Implement Basic Script Shell
- Create `scripts/run_workflow.sh` with proper shebang (`#!/bin/bash`)
- Add script description and usage documentation in header comments
- Set bash strict mode options:
  - `set -e` - Exit immediately if command fails
  - `set -u` - Treat unset variables as errors
  - `set -o pipefail` - Return exit code of failed command in pipeline
- Define color codes for terminal output (SUCCESS, ERROR, INFO, WARNING)

### 4. Add Configuration Section
- Define paths to Python scripts:
  - `MATCHER_SCRIPT="apps/product_matcher.py"`
  - `COMPARE_SCRIPT="apps/test_script/compare_matches.py"`
  - `REPORT_SCRIPT="apps/report/generate_html_report.py"`
- Define output paths:
  - `MATCHES_OUTPUT="apps/output/product_matches.json"`
  - `COMPARISON_OUTPUT="apps/output/comparison_report.json"`
  - `HTML_REPORT="apps/output/product_comparison_report.html"`
- Add command-line argument parsing for optional flags (--verbose, --threshold, --retailers, etc.)

### 5. Create Helper Functions
- `print_header()` - Display section headers with decorative borders
- `print_success()` - Print success messages in green
- `print_error()` - Print error messages in red
- `print_info()` - Print informational messages in blue
- `print_warning()` - Print warning messages in yellow
- `check_file_exists()` - Verify required files exist before execution
- `cleanup_on_error()` - Optional cleanup function for error handling

### 6. Implement Step 1: Product Matching
- Add section header: "Step 1/3: Running Product Matching"
- Construct Python command with appropriate arguments:
  - Base command: `python3 apps/product_matcher.py`
  - Add optional flags based on user input (--verbose, --threshold, --retailers)
- Execute the command with error checking
- Verify output file was created: `apps/output/product_matches.json`
- Display success message with file size and product count
- Handle errors: print error message and exit if matching fails

### 7. Implement Step 2: Match Validation
- Add section header: "Step 2/3: Validating Matches Against Ground Truth"
- Construct Python command: `python3 apps/test_script/compare_matches.py`
- Add optional flags (--verbose, --threshold, --retailers)
- Execute validation script
- Verify output files created:
  - `apps/output/comparison_report.json`
  - `apps/output/comparison_summary.txt`
- Extract and display key metrics from validation (precision, recall, F1-score)
- Handle errors: print error message and exit if validation fails

### 8. Implement Step 3: HTML Report Generation
- Add section header: "Step 3/3: Generating HTML Report"
- Construct Python command: `python3 apps/report/generate_html_report.py`
- Add optional flags (--verbose, --title, --output)
- Execute report generation script
- Verify HTML report file was created
- Display success message with file path and file size
- Handle errors: print error message and exit if generation fails

### 9. Add Workflow Summary Section
- Display final summary after all steps complete:
  - Total execution time
  - Success status for all three steps
  - Paths to all generated files:
    - Product matches JSON
    - Comparison report JSON
    - Comparison summary text
    - HTML report
- Provide next steps or recommendations
- Add command to open HTML report in browser (optional)

### 10. Create Verbose Version Script
- Create `scripts/run_workflow_verbose.sh` that automatically adds `--verbose` flag to all commands
- This provides an easy way to run workflow with detailed logging

### 11. Add Error Handling and Validation
- Add pre-flight checks before execution:
  - Verify Python 3 is installed
  - Check all required Python scripts exist
  - Verify input data files exist (thaiwatsadu_products.json, test_awnser.json, etc.)
  - Check output directory exists and is writable
- Add trap for script interruption (Ctrl+C) to display cleanup message
- Ensure proper exit codes (0=success, 1=error)

### 12. Make Scripts Executable and Test
- Set execute permissions: `chmod +x scripts/run_workflow.sh scripts/run_workflow_verbose.sh`
- Run the workflow script to test complete execution
- Verify all three steps execute in sequence
- Check that output files are generated correctly
- Test error handling by simulating failures (e.g., temporarily rename input file)
- Validate that script stops on error and provides clear error messages

## Validation Commands
Execute these commands to validate the chore is complete:

- `ls -la scripts/` - Verify scripts directory and files were created
- `file scripts/run_workflow.sh` - Verify script is a bash script
- `head -20 scripts/run_workflow.sh` - Review script header and documentation
- `bash -n scripts/run_workflow.sh` - Check bash syntax without executing
- `test -x scripts/run_workflow.sh && echo "Script is executable" || echo "Script is not executable"` - Verify execute permission
- `cd /Users/tachongrak/Projects/productmatch && ./scripts/run_workflow.sh` - Execute complete workflow
- `ls -la apps/output/` - Verify all output files were generated
- `grep -c "thaiwatsadu_product" apps/output/product_matches.json | head -1` - Verify matches JSON has content
- `test -f apps/output/product_comparison_report.html && echo "HTML report exists" || echo "HTML report missing"` - Check HTML report
- `wc -l apps/output/comparison_summary.txt` - Verify comparison summary was generated
- `echo "Exit code: $?"` - Verify script exited with code 0 (success)

## Notes

### Workflow Dependencies
The workflow has strict dependencies:
1. **Step 1 (product_matcher.py)** must complete first and generate `product_matches.json`
2. **Step 2 (compare_matches.py)** depends on `product_matches.json` existing
3. **Step 3 (generate_html_report.py)** depends on `product_matches.json` existing

### Command-Line Arguments
Each Python script supports various command-line arguments that should be passed through:
- `--verbose` or `-v` - Enable verbose output (all scripts)
- `--threshold` or `-t` - Set confidence threshold (product_matcher.py, compare_matches.py)
- `--retailers` or `-r` - Filter by specific retailers (all scripts)
- `--output` or `-o` - Custom output path (generate_html_report.py)
- `--title` - Custom report title (generate_html_report.py)

### Error Handling Best Practices
- Use `set -e` to exit on first error
- Check file existence before and after each step
- Provide clear error messages indicating which step failed
- Include timestamp in error messages for debugging
- Consider adding retry logic for transient failures (optional)

### Performance Considerations
- Product matching can take several minutes for large datasets
- Add progress indicators or estimated time remaining (optional)
- Consider parallel execution if scripts are independent (not applicable here due to dependencies)
- Log execution time for each step to identify bottlenecks

### Output Files Summary
After successful execution, the following files will be created:
- `apps/output/product_matches.json` - Detailed product matches with confidence scores
- `apps/output/price_comparison_report.json` - Price comparison statistics
- `apps/output/price_comparison_summary.txt` - Human-readable price summary
- `apps/output/comparison_report.json` - Validation metrics and analysis
- `apps/output/comparison_summary.txt` - Human-readable validation summary
- `apps/output/product_comparison_report.html` - Visual HTML report

### Future Enhancements
Consider adding:
- Dry-run mode (`--dry-run`) to show what would be executed without running
- Skip steps option (`--skip-validation`) to run only specific parts
- Email notification on completion (optional)
- Automatic backup of previous results before overwriting
- Integration with CI/CD pipelines
- Logging to file in addition to console output
