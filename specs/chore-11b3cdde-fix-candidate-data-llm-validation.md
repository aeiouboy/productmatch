# Chore: Fix candidate product data not passed to LLM validation

## Metadata
adw_id: `11b3cdde`
prompt: `Fix adws/adw_e2e_auto_matcher.py bug where candidate product data is not passed to LLM validation. The LLM receives empty candidate data (Unknown name, N/A brand/model, ฿0.00 price) instead of actual product details. Root cause: In Phase 5 (LLM Validation), when preparing batch data for Claude Code, the code creates candidate objects but doesn't populate them with the actual product data from HomePro products. Find where batch preparation happens (around 'Phase 4: Batch Preparation' or 'Phase 5: LLM Validation') and ensure that for each candidate in the batch, the full product data (name, brand, model, price, etc.) from the HomePro product is included in the candidate object sent to LLM. The candidate should have the same structure as the Thai Watsadu product with all fields populated from the matched HomePro product data. Test with 1 product to verify the LLM receives complete candidate data and can properly validate matches.`

## Chore Description

The E2E auto matcher has a bug where candidate product data is not correctly passed to LLM validation in Phase 5. When the LLM receives batch data, candidates appear with placeholder values ("Unknown name", "N/A" brand/model, "฿0.00" price) instead of actual HomePro product details.

**Root Cause:**
There's an inconsistency in how candidates are wrapped in the `_apply_auto_validation_rules` function (adws/adw_e2e_auto_matcher.py:848):

- **Auto-accepted candidates** (lines 938-946): Wrapped in dict with `'candidate'` key:
  ```python
  auto_accepted.append({
      'candidate': candidate,  # Wrapped
      'confidence': 0.90,
      'reason': 'high_similarity_brand_model_category',
      ...
  })
  ```

- **Auto-rejected candidates** (lines 890-920): Also wrapped with `'candidate'` key

- **Needs review candidates** (line 960): **NOT wrapped** - just raw candidate dict:
  ```python
  needs_review.append(candidate)  # Bug: should be wrapped like auto_accepted
  ```

The `_format_batch_prompt` function (line 1103) expects the wrapped format:
```python
cand = candidate.get('candidate', candidate)  # Tries to unwrap
```

This works for auto-accepted/auto-rejected (which are wrapped), but for needs_review items, there's no `'candidate'` key, so it falls back to using the raw dict. However, if there's any intermediate processing that expects the wrapped format, data could be lost or inaccessible.

The fix is to ensure consistent wrapping: all three lists (auto_accepted, auto_rejected, needs_review) should use the same data structure.

## Relevant Files

- **adws/adw_e2e_auto_matcher.py:848-966** - `_apply_auto_validation_rules` function where the bug exists
  - Line 960: `needs_review.append(candidate)` should wrap candidate like auto_accepted does
  - Lines 938-946: auto_accepted wrapping (correct pattern to follow)
  - Lines 890-920: auto_rejected wrapping (correct pattern to follow)

- **adws/adw_e2e_auto_matcher.py:1017-1170** - `_format_batch_prompt` function that formats data for LLM
  - Line 1103: `cand = candidate.get('candidate', candidate)` expects wrapped format
  - Lines 1105-1111: Accesses candidate fields (name, brand, model, price)

- **adws/adw_e2e_auto_matcher.py:1761-1804** - Phase 3 and Phase 4 where validation results are processed
  - Line 1769: Calls `_apply_auto_validation_rules`
  - Lines 1774-1779: Stores validation results in fuzzy_results
  - Lines 1798-1802: Collects products needing review for batching

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Fix needs_review candidate wrapping in `_apply_auto_validation_rules`

- Locate line 960 in `adws/adw_e2e_auto_matcher.py`
- Change `needs_review.append(candidate)` to wrap the candidate consistently with auto_accepted/auto_rejected
- Use the same structure as auto_accepted but with appropriate metadata for "needs review" status
- Example fix:
  ```python
  # Before:
  needs_review.append(candidate)

  # After:
  needs_review.append({
      'candidate': candidate,
      'confidence': None,  # Unknown, needs LLM validation
      'reason': 'needs_llm_validation',
  })
  ```

### 2. Verify data structure consistency across all validation paths

- Review lines 890-946 to confirm auto_rejected and auto_accepted use consistent wrapping
- Ensure all three lists (auto_accepted, auto_rejected, needs_review) have the same data structure
- Check that metadata fields (confidence, reason) are appropriate for each case

### 3. Test with minimal example (1 product)

- Run the E2E auto matcher with `--max-products 1` flag
- Verify that candidate data appears correctly in the LLM prompt
- Check output files in `apps/output/e2e_results/batch_001/` for the formatted prompt
- Confirm that candidate fields show actual data:
  - Name should not be "Unknown"
  - Brand/Model should not be "N/A"
  - Price should not be "฿0.00"
  - Similarity scores should be present

### 4. Verify the fix with debug output (optional)

- Add temporary debug print before line 1839 (`prompt = _format_batch_prompt(batch, batch_idx)`)
- Print the structure of the first candidate in the batch
- Confirm that `candidate['candidate']` exists and contains all product fields
- Remove debug output after verification

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is valid
- `./adws/adw_e2e_auto_matcher.py --max-products 1 --verbose` - Test with 1 product to see candidate data in output
- `cat apps/output/e2e_results/latest_results.json | jq '.batches[0].products[0].needs_review[0]'` - Inspect candidate structure in output
- `grep -A 5 "Candidate 1" apps/output/e2e_results/batch_001/*.md` - Check that candidate details are populated (if markdown output exists)

## Notes

- The bug affects all candidates that fall into the "needs review" category (not auto-accepted or auto-rejected)
- This is why LLM validation fails to make accurate decisions - it has no product data to work with
- The fix is minimal (1 line change) but critical for LLM validation accuracy
- After fixing, LLM should receive complete product details for proper match validation
- Consider adding validation/assertions to catch similar data structure inconsistencies in the future
