# Chore: Fix Vector Search Retailer Filtering Bug

## Metadata
adw_id: `dd230bae`
prompt: `Fix vector search retailer filtering bug: When --retailers flag is specified, vector search (Tier 2) should only return products from the specified retailers. Currently it returns products from ALL retailers which causes false matches. Fix by: 1) Add target_retailers parameter to try_vector_search() function around line 869, 2) Filter vector search results to only include products where retailer is in target_retailers list, 3) Update both call sites at lines 2258 and 2318 to pass the target_retailers from the --retailers argument`

## Chore Description
The E2E auto matcher (`adws/adw_e2e_auto_matcher.py`) has a bug where the `--retailers` flag is not respected by Tier 2 vector search. When users specify specific retailers (e.g., `--retailers HomePro DoHome`), the vector search still returns products from ALL retailers in the database, not just the specified ones. This causes false matches and incorrect validation results.

The fix requires:
1. Adding a `target_retailers` parameter to the `try_vector_search()` function
2. Filtering vector search results to only include products from the specified retailers
3. Updating both call sites (line 2258 and line 2318) to pass the retailers list from the command-line argument

## Relevant Files
Use these files to complete the chore:

- **`adws/adw_e2e_auto_matcher.py`** (lines 869-944, 2258-2263, 2318-2323) - Main file to fix:
  - Line 869: `try_vector_search()` function definition - add `target_retailers` parameter
  - Lines 910-930: Vector search result processing - add retailer filtering logic
  - Line 2258: First call site (union mode) - pass `target_retailers` argument
  - Line 2318: Second call site (early-exit mode) - pass `target_retailers` argument
  - Line 2023-2024: Where `retailers` CLI argument is processed into `retailer_map`

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add target_retailers parameter to try_vector_search() function
- Locate the `try_vector_search()` function definition at line 869
- Add new parameter `target_retailers: Optional[Tuple[str]] = None` to the function signature
- Update the docstring to document the new parameter:
  - Add to Args section: "target_retailers: Optional tuple of retailer names to filter results (e.g., ('HomePro', 'DoHome'))"
  - Update Returns section to mention filtering: "List of match candidates from vector search filtered by retailer (empty if no matches or on error)"

### 2. Implement retailer filtering in vector search results
- Locate the result processing loop at lines 910-930 where candidates are built from vector search results
- After building the candidate dict (line 919-930), add filtering logic:
  - Check if `target_retailers` is specified and not empty
  - Extract the retailer from `product_data` (key: 'retailer')
  - Skip candidates where retailer is not in `target_retailers`
  - Add debug logging to show how many candidates were filtered out
- Example logic:
  ```python
  # Filter by target retailers if specified
  if target_retailers:
      retailer = product_data.get('retailer', '')
      if retailer not in target_retailers:
          continue  # Skip this candidate
  ```

### 3. Update first call site (union mode) at line 2258
- Locate the vector search call in union mode (around line 2258)
- Extract the target retailers from `retailer_map.keys()` which contains the filtered retailer names
- Pass as argument: `target_retailers=tuple(retailer_map.keys()) if retailer_map else None`
- This ensures vector search respects the `--retailers` CLI flag

### 4. Update second call site (early-exit mode) at line 2318
- Locate the vector search call in early-exit mode (around line 2318)
- Use the same logic as step 3: pass `target_retailers=tuple(retailer_map.keys()) if retailer_map else None`
- Ensure both call sites use identical parameter passing for consistency

### 5. Validate the fix
- Test with specific retailers flag to ensure filtering works
- Test without retailers flag to ensure all retailers are still matched (backward compatibility)
- Verify debug output shows correct filtering behavior

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is correct
- `grep -A 5 "def try_vector_search" adws/adw_e2e_auto_matcher.py | head -10` - Verify parameter added
- `grep -B 2 -A 2 "target_retailers" adws/adw_e2e_auto_matcher.py | head -30` - Verify all uses of new parameter
- `./adws/adw_e2e_auto_matcher.py --retailers HomePro --max-products 5 --dry-run` - Test with specific retailer (dry run)
- `./adws/adw_e2e_auto_matcher.py --max-products 5 --dry-run` - Test without retailer filter (dry run)

## Notes
- The `retailer_map` at line 2023-2024 already filters retailers based on the `--retailers` CLI argument
- If no `--retailers` flag is specified, `retailer_map` contains all retailers
- The filtering should be optional: if `target_retailers=None` or empty, return all results (backward compatible)
- Vector search client's `find_similar_by_product_key()` method returns products with 'retailer' field in the result dict
- The filtering happens after vector search returns results, not in the database query itself
