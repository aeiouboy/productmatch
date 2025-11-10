# Chore: Update Workflow Script to Support All Matching Modes

## Metadata
adw_id: `f66d019c`
prompt: `the script: /scripts/run_workflow.sh is OUTDATED. please update the workflow covers:   The E2E documentation describes 3 matching modes, but the workflow script only supports the old approach`

## Chore Description

The workflow script `scripts/run_workflow.sh` is outdated and does not support the new Supabase-based vector matching capabilities documented in `docs/E2E_PRODUCT_MATCHING_FLOW.md`. The script currently only supports:

1. **Mode 1: Fuzzy Matching** ✅ (via `apps/product_matcher.py`)
2. **Mode 2: Hybrid (Vector + Fuzzy)** ❌ **MISSING** (via `apps/database/hybrid_matcher.py`)
3. **Mode 3: Hybrid + LLM** ⚠️ **OUTDATED** (uses old `apps/llm_product_matcher.py` instead of new hybrid matcher)

Additionally, the workflow script is missing support for:
- **Vector Search** (`apps/database/vector_search.py`)
- **Hybrid Matcher** (`apps/database/hybrid_matcher.py`)
- **Multi-modal Search** (text + image embeddings)
- **Supabase Integration** (database-backed matching)

This chore will update the workflow script to support all 3 matching modes as documented, with proper integration of the new Supabase-based vector matching system.

## Relevant Files

### Existing Files to Update
- **`scripts/run_workflow.sh`** (lines 1-634) - Main workflow script to be updated
  - Current support: fuzzy matching via `product_matcher.py`, old LLM approach via `llm_product_matcher.py`
  - Needs: Support for vector search, hybrid matcher, multi-modal search

### Documentation Files to Reference
- **`docs/E2E_PRODUCT_MATCHING_FLOW.md`** - Complete documentation of all 3 matching modes
  - Mode 1: Fuzzy Matching (lines 27-84)
  - Mode 2: Hybrid Matching (Vector + Fuzzy) (lines 86-186)
  - Mode 3: Hybrid + LLM Validation (lines 188-228)

- **`CLAUDE.md`** (lines 68-128) - Command examples for Supabase vector matching

### Implementation Files to Integrate
- **`apps/database/hybrid_matcher.py`** - Hybrid matching implementation (vector + fuzzy + optional LLM)
- **`apps/database/vector_search.py`** - Vector similarity search implementation
- **`apps/database/supabase_client.py`** - Supabase database client
- **`apps/database/database_config.py`** - Database configuration and weights

### Configuration Files
- **`apps/database/database_config.py`** - Contains hybrid scoring weights, thresholds, and configuration
- **`apps/matching_config.py`** - Fuzzy matching configuration (existing)

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Analyze Current Workflow Structure
- Review the current workflow script structure and execution flow
- Identify all places where matching mode logic exists
- Document current command-line argument handling
- Note output file naming conventions
- Understand validation and reporting pipeline

### 2. Add New Command-Line Options
- Add `--mode` option support for: `fuzzy`, `hybrid`, `hybrid-llm`
  - `fuzzy`: Mode 1 (existing, via `product_matcher.py`)
  - `hybrid`: Mode 2 (new, via `hybrid_matcher.py` without LLM)
  - `hybrid-llm`: Mode 3 (new, via `hybrid_matcher.py` with `--use-llm`)
- Add `--multimodal` flag for multi-modal search (text + image embeddings)
- Add `--vector-only` flag for pure vector search testing
- Add `--product-key` option for single-product testing
- Add `--min-confidence` option for hybrid matching threshold
- Update `show_help()` function with new options and mode descriptions

### 3. Update Pre-flight Checks
- Add check for Supabase environment variables when using `hybrid` or `hybrid-llm` modes:
  - `NEXT_PUBLIC_SUPABASE_URL`
  - `NEXT_PUBLIC_SUPABASE_ANON_KEY`
- Add check for required Python packages (sentence-transformers, supabase)
- Add check for `apps/database/` scripts exist
- Add validation for mode compatibility (e.g., `--multimodal` requires hybrid mode)
- Verify database connection and table existence for hybrid modes

### 4. Refactor Product Matching Step (Step 1)
- Rename `run_product_matching()` to be more descriptive
- Add conditional logic based on `$MATCHING_MODE`:
  - **Mode: `fuzzy`** → Execute `apps/product_matcher.py` (existing logic)
  - **Mode: `hybrid`** → Execute `apps/database/hybrid_matcher.py` (NEW)
  - **Mode: `hybrid-llm`** → Execute `apps/database/hybrid_matcher.py --use-llm` (NEW)
  - **Mode: `vector`** → Execute `apps/database/vector_search.py` (NEW, for testing)
- Update output file paths based on mode:
  - Fuzzy: `apps/output/product_matches.json`
  - Hybrid: `apps/output/hybrid_matches.json`
  - Hybrid+LLM: `apps/output/hybrid_llm_matches.json`
  - Vector: `apps/output/vector_search_results.json`
- Add support for batch processing multiple products (iterate through Thai Watsadu products)
- Display mode-specific statistics (vector similarity, fuzzy scores, hybrid scores)

### 5. Add Database Statistics Display
- Create new function: `display_database_stats()`
- Execute `apps/database/supabase_client.py` to show:
  - Total products in database
  - Products with text embeddings
  - Products with image embeddings
  - Retailer breakdown
- Only run when using hybrid modes
- Display before product matching step

### 6. Update Match Validation Step (Step 2)
- Modify `run_match_validation()` to handle different output file formats
- Pass correct match file path based on matching mode
- Update comparison logic to handle hybrid scoring fields:
  - `vector_similarity` (0.0-1.0)
  - `fuzzy_score` (0-100)
  - `hybrid_score` (0-100)
  - `llm_score` (0-100, optional)
  - `confidence` (low/medium/high)
- Ensure backward compatibility with fuzzy-only output format

### 7. Update Retailer Analysis Step (Step 2.5)
- Keep existing `run_retailer_analysis()` function
- Pass matching mode as parameter for context
- Update to handle hybrid matching output format
- Display mode-specific performance metrics

### 8. Update HTML Report Generation (Step 4)
- Modify `run_html_report_generation()` to detect matching mode
- Pass mode information to report generator
- Update report to include hybrid-specific metrics:
  - Vector similarity distribution
  - Fuzzy vs vector score correlation
  - LLM validation statistics (if enabled)
  - Multi-modal performance (if enabled)

### 9. Add Multi-modal Support
- Add `--multimodal` flag handling
- Pass `--multimodal` to `hybrid_matcher.py` when enabled
- Add `--text-weight` and `--image-weight` options (default: 0.6/0.4)
- Display multi-modal statistics in output
- Show image embedding coverage in pre-flight checks

### 10. Add Single-Product Testing Mode
- Add `--product-key` option for testing single product
- When provided, skip batch processing and run single match
- Display detailed output for debugging:
  - Source product details
  - Top 10 matches with full scoring breakdown
  - Vector similarity, fuzzy score, hybrid score for each match
- Useful for validating configuration changes

### 11. Update Output File Management
- Update `MATCHES_OUTPUT` variable logic to handle all modes
- Create mode-specific subdirectories if needed: `apps/output/{mode}/`
- Add cleanup option: `--clean-output` to remove old outputs before running
- Document output file locations in summary

### 12. Improve Error Handling
- Add mode-specific error messages
- Handle Supabase connection errors gracefully
- Check for empty results from vector search
- Validate hybrid scoring weights sum to 1.0
- Provide troubleshooting hints based on failure type

### 13. Update Workflow Summary
- Modify `display_summary()` to show mode-specific information
- Display key metrics based on matching mode:
  - **Fuzzy**: Precision, Recall, F1-score
  - **Hybrid**: Vector similarity avg, Fuzzy score avg, Hybrid score avg, F1-score
  - **Hybrid+LLM**: Same as Hybrid + LLM cost, API calls, validation rate
- Show performance comparison vs baseline (fuzzy)
- Display timing breakdown by step

### 14. Add Example Usage Section
- Update `show_help()` with comprehensive examples:
  - Run fuzzy matching (Mode 1)
  - Run hybrid matching (Mode 2)
  - Run hybrid with LLM (Mode 3)
  - Run with multi-modal enabled
  - Test single product with hybrid mode
  - Run with custom confidence thresholds
- Include expected F1-score ranges for each mode

### 15. Add Configuration Display
- Create new function: `display_configuration()`
- Show active configuration before running:
  - Matching mode
  - Thresholds (vector, fuzzy, confidence)
  - Hybrid weights (vector, fuzzy, LLM)
  - Multi-modal settings (if enabled)
  - Retailers to process
- Load values from `database_config.py` for hybrid modes

### 16. Update Documentation Comments
- Update script header comments to reflect new capabilities
- Document all new command-line options
- Add section explaining matching modes
- Include configuration file references
- Update exit codes and troubleshooting section

### 17. Add Backward Compatibility
- Ensure existing usage without `--mode` defaults to fuzzy (Mode 1)
- Maintain compatibility with existing scripts/CI that call this workflow
- Deprecation warning if using old `llm_product_matcher.py` approach
- Suggest migrating to new hybrid modes

### 18. Test and Validate
- Run script with `--help` to verify help text displays correctly
- Test each matching mode:
  ```bash
  # Mode 1: Fuzzy
  ./scripts/run_workflow.sh --mode fuzzy --verbose

  # Mode 2: Hybrid
  ./scripts/run_workflow.sh --mode hybrid --verbose

  # Mode 3: Hybrid + LLM
  ./scripts/run_workflow.sh --mode hybrid-llm --max-cost 5.0 --verbose

  # Multi-modal
  ./scripts/run_workflow.sh --mode hybrid --multimodal --verbose

  # Single product test
  ./scripts/run_workflow.sh --mode hybrid --product-key "thaiwatsadu_12345" --verbose
  ```
- Verify all output files are created correctly
- Check summary displays accurate metrics
- Validate error handling for missing environment variables
- Test with various combinations of flags

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Verify script has execute permissions
ls -la scripts/run_workflow.sh

# 2. Verify help text shows all new options
./scripts/run_workflow.sh --help | grep -E "(mode|multimodal|hybrid|vector)"

# 3. Test Mode 1: Fuzzy Matching (should work as before)
./scripts/run_workflow.sh --mode fuzzy --threshold 70 --verbose --max-products 10

# 4. Test Mode 2: Hybrid Matching (requires Supabase setup)
./scripts/run_workflow.sh --mode hybrid --verbose --max-products 10

# 5. Test Mode 3: Hybrid + LLM (requires Supabase + OpenRouter API key)
./scripts/run_workflow.sh --mode hybrid-llm --max-cost 1.0 --verbose --max-products 5

# 6. Test Multi-modal (requires Supabase with image embeddings)
./scripts/run_workflow.sh --mode hybrid --multimodal --verbose --max-products 10

# 7. Test Single Product Mode
./scripts/run_workflow.sh --mode hybrid --product-key "thaiwatsadu_12345" --verbose

# 8. Verify output files exist and have correct format
ls -lh apps/output/hybrid_matches.json apps/output/hybrid_llm_matches.json

# 9. Verify backward compatibility (no --mode flag, should default to fuzzy)
./scripts/run_workflow.sh --threshold 70 --max-products 10

# 10. Test error handling (missing environment variables)
unset NEXT_PUBLIC_SUPABASE_URL
./scripts/run_workflow.sh --mode hybrid
# Should fail with clear error message about missing Supabase credentials
```

## Notes

### Important Considerations

1. **Backward Compatibility**: The script must maintain backward compatibility. When no `--mode` is specified, it should default to fuzzy matching (Mode 1) to avoid breaking existing usage.

2. **Environment Variables**: Hybrid modes require Supabase credentials. The pre-flight checks should clearly indicate missing credentials and provide setup instructions (point to `apps/docs/SUPABASE_SETUP.md`).

3. **Output File Organization**: Different modes produce different output formats. The script should handle this gracefully and update downstream steps (validation, reporting) accordingly.

4. **Performance Expectations**:
   - Fuzzy: 2-5s per product (baseline)
   - Hybrid: 50-200ms per product (20-100x faster)
   - Hybrid+LLM: 500-2000ms per product (slower but more accurate)

5. **Cost Management**: Mode 3 (Hybrid+LLM) has API costs. The `--max-cost` option should be respected and total cost should be displayed in summary.

6. **Multi-modal Requirements**: Multi-modal mode requires CLIP image embeddings to be available in Supabase. The script should check image embedding coverage before enabling multi-modal and warn if coverage is low.

7. **Batch Processing**: For production use, the script should support batch processing of all Thai Watsadu products (5,179), not just single products. Consider adding progress bar for long-running operations.

8. **Testing Strategy**: Add `--max-products` option to limit processing for testing purposes (e.g., test with 10 products before running full 5,179 product set).

### Configuration Reference

The script should reference these configuration files:

- **`apps/database/database_config.py`**: Hybrid matching configuration
  - `HYBRID_VECTOR_WEIGHT` = 0.4
  - `HYBRID_FUZZY_WEIGHT` = 0.4
  - `HYBRID_LLM_WEIGHT` = 0.2
  - `MINIMUM_CONFIDENCE_THRESHOLD` = 50.0
  - `VECTOR_SIMILARITY_THRESHOLD` = 0.7

- **`apps/matching_config.py`**: Fuzzy matching configuration
  - Default threshold = 70.0
  - Field weights for name, description, category, brand

### Deprecation Plan

The old `apps/llm_product_matcher.py` approach should be considered deprecated in favor of the new hybrid matcher:

**Old Approach** (to be deprecated):
```bash
python3 apps/llm_product_matcher.py --mode hybrid
```

**New Approach** (recommended):
```bash
./scripts/run_workflow.sh --mode hybrid-llm
```

The script should detect if users are trying to use old approach and suggest migration to new hybrid modes.
