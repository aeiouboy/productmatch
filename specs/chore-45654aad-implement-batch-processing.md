# Chore: Implement Batch Processing for Hybrid Matcher

## Metadata
adw_id: `45654aad`
prompt: `Implement Batch Processing:   1. Creating a batch processing wrapper script or modifying run_workflow.sh
  2. Calling HybridMatcher.batch_find_matches() with all Thai Watsadu product keys
  3. Formatting the output to match expected JSON structure for downstream validation`

## Chore Description

Implement batch processing capability for the hybrid matcher to enable processing all Thai Watsadu products (5,179 products) in a single workflow run. Currently, the hybrid matcher (`apps/database/hybrid_matcher.py`) has a `batch_find_matches()` method implemented but is not integrated into the workflow script. The workflow script (`scripts/run_workflow.sh`) exits with an error when hybrid mode is run without a single `--product-key` argument.

This chore will create a new Python script that orchestrates batch processing by:
1. Loading all Thai Watsadu product keys from the product master file
2. Calling `HybridMatcher.batch_find_matches()` with all product keys
3. Transforming the batch results into the expected output format matching `apps/output/product_matches.json` structure (array of objects with `thaiwatsadu_product` and `matches` fields)
4. Saving results to the appropriate output file based on mode (hybrid vs hybrid-llm)
5. Integrating with the existing workflow script to enable full batch processing

The expected output format matches the structure used by `compare_matches.py`:
```json
[
  {
    "thaiwatsadu_product": { /* full product object */ },
    "matches": [
      {
        "retailer": "HomePro",
        "product": { /* matched product object */ },
        "similarity_score": 85.5,
        "confidence": "high",
        "field_scores": { /* individual field scores */ },
        /* hybrid-specific fields */
        "vector_similarity": 0.87,
        "fuzzy_score": 82.3,
        "hybrid_score": 85.5,
        "llm_score": null,
        "llm_validated": false
      }
    ]
  }
]
```

## Relevant Files

### Existing Files to Reference
- **`apps/database/hybrid_matcher.py`** - Contains `batch_find_matches()` method (lines 313-346) that needs to be called. Returns `Dict[str, List[Dict[str, Any]]]` mapping product_key to matches.
- **`apps/product_master/thaiwatsadu_products.json`** - Source file with 5,179 Thai Watsadu products. Each product has a `product_key` field.
- **`scripts/run_workflow.sh`** - Workflow orchestration script that currently exits with error for batch hybrid matching (lines 732-737). Needs modification to call the new batch script.
- **`apps/test_script/compare_matches.py`** - Validation script that expects specific JSON format (lines 146-167) - array of objects with `thaiwatsadu_product` and `matches` fields.
- **`apps/output/product_matches.json`** - Example output file showing expected structure for downstream validation.

### Existing Configuration
- **`apps/database/database_config.py`** - Contains hybrid matching configuration (weights, thresholds, limits)
- **`apps/matching_config.py`** - Contains general matching configuration and file paths
- **`apps/database/supabase_client.py`** - Database client used by hybrid matcher

### New Files

#### `apps/database/batch_hybrid_matcher.py`
New Python script to orchestrate batch processing:
- Load all Thai Watsadu products and extract product keys
- Initialize HybridMatcher with appropriate settings
- Call `batch_find_matches()` with all product keys
- Transform batch results from `Dict[product_key, matches]` to array format
- Enrich output with full Thai Watsadu product objects
- Save to output file with proper JSON formatting

## Step by Step Tasks

### 1. Create Batch Processing Script
- Create new file `apps/database/batch_hybrid_matcher.py`
- Add shebang, encoding, and comprehensive docstring explaining purpose
- Import required modules: `json`, `sys`, `os`, `logging`, `argparse`, `Path`
- Import `HybridMatcher` from `hybrid_matcher.py`
- Import configuration from `matching_config.py` and `database_config.py`
- Set up logging with INFO level and timestamp format

### 2. Implement Product Loading Function
- Create function `load_thaiwatsadu_products()` to load Thai Watsadu products
- Read from `apps/product_master/thaiwatsadu_products.json` with UTF-8 encoding
- Build lookup dictionary mapping `product_key` to full product object
- Return tuple of (product_keys_list, products_dict)
- Add error handling for file not found and JSON decode errors
- Log total products loaded

### 3. Implement Output Transformation Function
- Create function `transform_batch_results()` to convert batch results to expected format
- Input: `batch_results` (Dict[product_key, matches]), `tw_products_dict` (Dict[product_key, product])
- For each product_key in batch_results:
  - Get full Thai Watsadu product object from `tw_products_dict`
  - Get matches list for that product_key
  - Transform each match to include `retailer` and `product` fields at top level
  - Add hybrid-specific score fields: `vector_similarity`, `fuzzy_score`, `hybrid_score`
  - Map `hybrid_score` to `similarity_score` for compatibility
  - Determine `confidence` level based on hybrid_score (high: ≥70, medium: 50-70, low: <50)
  - Create object with `thaiwatsadu_product` and `matches` fields
- Return array of transformed objects
- Preserve all score metadata for observability

### 4. Implement Main Processing Function
- Create `run_batch_matching()` function with parameters:
  - `limit_per_product` (default: 5)
  - `min_confidence` (default: from config)
  - `use_llm` (default: False)
  - `max_products` (optional, for testing)
  - `output_file` (path to save results)
  - `verbose` (default: False)
- Load Thai Watsadu products and extract keys
- Optionally limit to first N products if `max_products` specified
- Initialize HybridMatcher with `enable_llm=use_llm`
- Log processing parameters (total products, limit per product, mode)
- Call `matcher.batch_find_matches()` with product keys and parameters
- Transform results using `transform_batch_results()`
- Save to output file with `ensure_ascii=False` and `indent=2`
- Log summary statistics (products processed, total matches, avg matches per product)
- Return path to output file

### 5. Implement CLI Interface
- Create `main()` function with argparse configuration
- Add arguments:
  - `--limit-per-product` (default: 5) - max matches per product
  - `--min-confidence` (default: from config) - minimum confidence threshold
  - `--use-llm` (flag) - enable LLM validation for uncertain matches
  - `--max-products` (optional) - limit number of products for testing
  - `--output` (default: auto-determined) - output file path
  - `--verbose` (flag) - enable verbose logging
  - `--mode` (choices: hybrid, hybrid-llm) - matching mode, determines output filename
- Determine output filename based on mode if not specified:
  - `hybrid` → `apps/output/hybrid_matches.json`
  - `hybrid-llm` → `apps/output/hybrid_llm_matches.json`
- Call `run_batch_matching()` with parsed arguments
- Print success message with output file path
- Return exit code 0 on success, 1 on error

### 6. Update Workflow Script Integration
- Edit `scripts/run_workflow.sh` in the batch hybrid matching section (lines 732-737)
- Replace error exit with call to new batch processing script
- Configure script execution:
  ```bash
  script_to_run="apps/database/batch_hybrid_matcher.py"
  script_args="--mode $MATCHING_MODE $VERBOSE_FLAG $MIN_CONFIDENCE $MAX_PRODUCTS_FLAG"
  if [[ "$MATCHING_MODE" == "hybrid-llm" ]]; then
      script_args="$script_args --use-llm $MAX_COST"
  fi
  ```
- Remove the "not yet implemented" error block (lines 733-737)
- Update the mode check to allow both single-product and batch modes
- Add comment explaining batch mode execution

### 7. Test Single Product Mode
- Verify existing single-product mode still works:
  ```bash
  ./scripts/run_workflow.sh --mode hybrid --product-key "198ae7bee322" --verbose
  ```
- Confirm it uses `hybrid_matcher.py` directly
- Verify output is created and formatted correctly

### 8. Test Batch Mode with Limited Products
- Test batch processing with limited products first:
  ```bash
  ./scripts/run_workflow.sh --mode hybrid --max-products 10 --verbose
  ```
- Verify batch script is called
- Confirm output file is created at `apps/output/hybrid_matches.json`
- Validate JSON structure matches expected format
- Check that products are correctly matched

### 9. Test Full Batch Mode
- Run full batch processing (5,179 products):
  ```bash
  ./scripts/run_workflow.sh --mode hybrid --verbose
  ```
- Monitor progress and timing
- Verify output file size and structure
- Check total matches count
- Validate that downstream validation can load the file

### 10. Test Batch Mode with LLM Validation
- Test hybrid-llm mode with limited products:
  ```bash
  ./scripts/run_workflow.sh --mode hybrid-llm --max-products 10 --max-cost 1.0 --verbose
  ```
- Verify LLM validation is enabled
- Check that LLM scores are populated in output
- Confirm cost tracking works

### 11. Validate Complete Workflow
- Run complete workflow end-to-end in batch mode:
  ```bash
  ./scripts/run_workflow.sh --mode hybrid --verbose
  ```
- Ensure all 4 workflow steps complete successfully:
  1. Product matching (batch processing)
  2. Match validation (compare_matches.py)
  3. Per-retailer F1 analysis
  4. HTML report generation
- Verify that validation script correctly processes batch output
- Check that F1 scores are calculated and reported
- Confirm HTML report is generated

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/database/batch_hybrid_matcher.py` - Verify Python syntax
- `python3 apps/database/batch_hybrid_matcher.py --help` - Test CLI help message
- `python3 apps/database/batch_hybrid_matcher.py --max-products 5 --verbose --mode hybrid` - Test with 5 products
- `python3 -c "import json; data = json.load(open('apps/output/hybrid_matches.json')); print(f'Loaded {len(data)} products'); print('Keys:', list(data[0].keys()) if data else 'Empty')"` - Validate output structure
- `./scripts/run_workflow.sh --mode hybrid --max-products 10 --verbose` - Test batch mode via workflow
- `./scripts/run_workflow.sh --mode hybrid --product-key "198ae7bee322" --verbose` - Test single-product mode still works
- `python3 apps/test_script/compare_matches.py --verbose` - Verify validation script can process batch output
- `grep -n "Batch hybrid matching not yet implemented" scripts/run_workflow.sh` - Should return empty (error removed)

## Notes

### Performance Considerations
- Batch processing of 5,179 products will take significant time (estimated 5-15 minutes depending on DB latency)
- Vector search is the bottleneck (50-200ms per product)
- Consider adding progress bar for user feedback
- May want to add checkpoint/resume capability for very large batches

### Output Format Compatibility
The transformation function must ensure compatibility with:
- `compare_matches.py` - expects array format with `thaiwatsadu_product` and `matches` fields
- `generate_html_report.py` - uses same format as validation
- Existing fuzzy matcher output - maintains same structure

### Hybrid-Specific Fields
Batch output includes additional fields not in fuzzy matcher output:
- `vector_similarity` (0-1 float)
- `fuzzy_score` (0-100 float)
- `hybrid_score` (0-100 float)
- `llm_score` (0-100 float or null)
- `llm_validated` (boolean)
- `field_scores` (dict of individual field scores)

### Error Handling
- Handle cases where product_key exists but no matches found (empty matches array)
- Handle database connection errors gracefully
- Provide clear error messages for missing files or invalid configurations
- Log warnings for products that fail to match

### Future Enhancements
- Parallel processing across multiple workers for faster batch processing
- Checkpoint/resume capability for interrupted runs
- Incremental matching (only process new/updated products)
- Real-time progress reporting with ETA
