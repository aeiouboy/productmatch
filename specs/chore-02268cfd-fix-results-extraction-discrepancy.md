# Chore: Fix Results Extraction Discrepancy

## Metadata
adw_id: `02268cfd`
prompt: `Fix results extraction discrepancy where evaluation report shows 4 matches found with 92-99% confidence but progress report shows 0 matches and 100% recall failure. Debug batch validation result parsing in adw_e2e_auto_matcher.py and adw_show_progress.py to ensure LLM-validated matches are properly saved to .auto_validated.json`

## Chore Description
There is a critical discrepancy between evaluation reports and progress reports in the E2E matching workflow. The evaluation report correctly shows 4 matches with high confidence (92-99%), but the progress report shows 0 matches and 100% recall failure. This indicates that LLM-validated match results from Claude Code are not being properly extracted, parsed, and saved to the output files.

**Root Cause Analysis:**
1. `adw_e2e_auto_matcher.py` stores batch validation results with `claude_response` (raw text) and empty `validations: {}` dict
2. The `claude_response` contains validation JSON in format `product_X_candidate_Y: {is_match, confidence, reasoning}`
3. This response is NEVER parsed to extract the actual match decisions
4. The workflow saves `fuzzy_results` dict with `auto_accepted`, `auto_rejected`, and `needs_review` candidates
5. But the LLM validations from `claude_response` are never merged into `validated_matches` field
6. The `.auto_validated.json` file gets `batch_results` with unparsed data
7. `adw_show_progress.py` tries to read `validated_matches` but finds empty lists
8. The workflow results file (`workflow_*_results.json`) contains the raw data but not the parsed match decisions

## Relevant Files
Use these files to complete the chore:

- `adws/adw_e2e_auto_matcher.py` - Main E2E workflow script that calls Claude Code for batch validation
  - Lines 1896-1904: Creates `batch_result` with `claude_response` and empty `validations: {}`
  - Lines 1956-1976: Saves `.auto_validated.json` with `batch_results` containing unparsed data
  - Lines 2018-2023: Saves `workflow_*_results.json` with `fuzzy_results` dict
  - **Missing**: Logic to parse `claude_response` and extract match decisions
  - **Missing**: Logic to merge parsed validations into `fuzzy_results` as `validated_matches`

- `adws/adw_show_progress.py` - Progress reporting script that reads validation results
  - Lines 42-126: `load_checkpoint()` function that reads E2E workflow results or `.auto_validated.json`
  - Lines 316-401: Classification logic that expects `auto_accepted` and `validated_matches` fields
  - **Issue**: Expects `validated_matches` to be populated but it's always empty

- `adws/convert_e2e_results.py` - Reference implementation for parsing validation JSON
  - Lines 13-36: `parse_validation_json()` - regex-based parser for extracting `product_X_candidate_Y` validations
  - Lines 38-106: Conversion logic that shows the expected data transformation
  - **Use as reference**: This shows the correct parsing logic that needs to be integrated into the main workflow

### New Files
None - this is a bug fix in existing workflow logic

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Validation Parsing Function to E2E Matcher
- Copy the `parse_validation_json()` function from `adws/convert_e2e_results.py` into `adws/adw_e2e_auto_matcher.py`
- Place it near the top of the file after imports, around line 200-300 (after helper functions)
- Ensure it extracts `is_match`, `confidence`, and `reasoning` from Claude's response text
- Add docstring explaining it parses format: `"product_X_candidate_Y": {is_match: bool, confidence: float, reasoning: str}`

### 2. Parse Batch Validation Results During Workflow Execution
- Locate Phase 5 batch validation loop (lines 1858-1923 in `adw_e2e_auto_matcher.py`)
- After successful Claude Code response (line 1895+), immediately parse the `claude_response`
- Replace empty `'validations': {}` with `'validations': parse_validation_json(response.output)`
- This ensures the `batch_result` dict contains parsed validations, not empty dict

### 3. Merge Validated Matches into Fuzzy Results
- After Phase 5 validation completes, add new Phase 5.5: "Merge Validations"
- For each batch in `validated_results`:
  - Get the batch's `products` list and `validations` dict
  - For each product in the batch (enumerate starting at 1):
    - Get `product_key` from product data
    - Get `needs_review` candidates from `fuzzy_results[product_key]`
    - For each candidate (enumerate starting at 1):
      - Look up validation using key `f"product_{product_idx}_candidate_{candidate_idx}"`
      - If validation exists and `is_match == True`:
        - Create validated match dict with: `{candidate: <candidate_data>, is_match: True, confidence: X, reasoning: "..."}`
        - Append to `fuzzy_results[product_key]['validated_matches']` list
- Ensure `fuzzy_results[product_key]` has both `auto_accepted` and `validated_matches` fields populated

### 4. Update Workflow Results File Format
- Modify lines 2018-2023 where `workflow_*_results.json` is saved
- Ensure each product in `fuzzy_results` dict has structure:
  ```python
  {
    'product': {...},
    'auto_accepted': [...],  # High-confidence auto-accepted matches
    'validated_matches': [...],  # LLM-validated matches with is_match=True
    'auto_rejected': [...],
    'needs_review': [...]  # Candidates not yet validated or is_match=False
  }
  ```
- Add counts to stats: `validated_match_count` = sum of len(validated_matches) across all products

### 5. Update .auto_validated.json Format for Show Progress
- Modify lines 1956-1976 where `.auto_validated.json` is saved
- Change from saving `batch_results` (batch-oriented) to product-oriented format
- Transform `batch_results` into flat list where each item is:
  ```python
  {
    'product_key': '...',
    'auto_accepted': [...],  # From fuzzy_results
    'validated_matches': [...],  # From merged validations
    'product': {...}  # Original product data with URL
  }
  ```
- This matches the format `adw_show_progress.py` expects (lines 316-401)

### 6. Test Validation Parsing with Sample Data
- Run the E2E matcher with `--max-products 10` to generate a small test
- Check the console output during Phase 5 to see if Claude returns validation JSON
- Verify the parsed `validations` dict is not empty in batch results
- Check `apps/output/e2e_results/workflow_*_results.json` has `validated_matches` populated
- Verify product keys match between source and validated results

### 7. Verify Show Progress Report Accuracy
- Run `uv run adws/adw_show_progress.py` after the test workflow completes
- Check that "Match Summary" section shows non-zero counts for:
  - Products with matches found
  - Total matches (auto-accepted + LLM-validated)
- Verify "Recent Matches" section displays actual matched products
- Check ground truth comparison shows correct TP/FP/TN/FN classification
- Confirm recall percentage is not 100% failure (should match evaluation report)

### 8. Handle Edge Cases
- Test with products that have NO candidates (no `needs_review` list)
  - Should have empty `validated_matches` but not crash
- Test with validation failures (Claude returns error)
  - Should preserve the error in batch_results and skip validation merge
- Test with cached validation results (already processed batches)
  - Should still parse and merge validations from cache
- Test with is_match=False validations
  - Should NOT add to `validated_matches`, keep in `needs_review`

### 9. Update Documentation
- Add comments in `adw_e2e_auto_matcher.py` explaining the validation flow:
  - Phase 5: Batch validation calls Claude Code
  - Phase 5.5: Parse and merge validations into fuzzy_results
  - Phase 6: Results analysis with both auto-accepted and validated matches
- Document the data structure transformation in docstring:
  - Input: `batch_results` with `claude_response` text
  - Parse: Extract `product_X_candidate_Y` validations
  - Merge: Add validated matches to `fuzzy_results[product_key]['validated_matches']`
  - Output: Combined results in both files

### 10. Validate End-to-End Data Flow
- Run full workflow: `./adws/adw_e2e_auto_matcher.py --max-products 50 --validation-model haiku`
- Check all output files are consistent:
  - `apps/output/.auto_validated.json` has validated_matches
  - `apps/output/e2e_results/workflow_*_results.json` has validated_matches
  - Both files reference the same product_keys and candidate_keys
- Run show_progress and verify metrics match evaluation report
- Compare match counts across all reports to ensure no discrepancies

## Validation Commands
Execute these commands to validate the chore is complete:

```bash
# 1. Syntax check
python3 -m py_compile adws/adw_e2e_auto_matcher.py adws/adw_show_progress.py

# 2. Run small test workflow
./adws/adw_e2e_auto_matcher.py --max-products 10 --validation-model haiku

# 3. Check workflow results have validated_matches
python3 -c "import json; data = json.load(open('apps/output/e2e_results/workflow_ed19de05_results.json')); first_product = list(data.values())[0]; print('Has validated_matches:', 'validated_matches' in first_product); print('Validated count:', len(first_product.get('validated_matches', [])))"

# 4. Check auto_validated.json format
python3 -c "import json; data = json.load(open('apps/output/.auto_validated.json')); print('Top-level keys:', list(data.keys())); br = data.get('batch_results', []); print('First product has validated_matches:', 'validated_matches' in br[0] if br else False)"

# 5. Run show_progress and check for non-zero matches
uv run adws/adw_show_progress.py | grep -A 5 "Match Summary"

# 6. Verify no empty validated_matches when LLM was called
python3 -c "import json; data = json.load(open('apps/output/e2e_results/workflow_ed19de05_results.json')); empty_count = sum(1 for p in data.values() if not p.get('validated_matches', [])); print(f'Products with empty validated_matches: {empty_count} (should be 0 if LLM was called)')"

# 7. Compare match counts between files
python3 -c "import json; wf_data = json.load(open('apps/output/e2e_results/workflow_ed19de05_results.json')); auto_val_data = json.load(open('apps/output/.auto_validated.json')); wf_total = sum(len(p.get('validated_matches', [])) for p in wf_data.values()); av_total = sum(len(p.get('validated_matches', [])) for p in auto_val_data.get('batch_results', [])); print(f'Workflow file: {wf_total} matches'); print(f'Auto-validated file: {av_total} matches'); print(f'Match: {wf_total == av_total}')"
```

## Notes
- The core issue is that `claude_response` contains structured validation JSON that is never parsed
- The `validations: {}` dict is created but left empty, causing downstream reports to fail
- The fix requires integrating the parsing logic (already exists in `convert_e2e_results.py`) directly into the main workflow
- Both output files (`.auto_validated.json` and `workflow_*_results.json`) need the merged validated_matches
- The show_progress script expects product-level data with both `auto_accepted` and `validated_matches` fields populated
- Success criteria: Show progress report shows same match counts as evaluation report (4 matches with 92-99% confidence)
