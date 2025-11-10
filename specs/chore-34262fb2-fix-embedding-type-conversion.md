# Chore: Fix Embedding Type Conversion in Vector Search

## Metadata
adw_id: `34262fb2`
prompt: `resolve:error in the vector search code: can't multiply sequence by non-int of type 'str'. This is likely a type conversion issue with the embeddings. The embeddings are probably stored as strings instead of arrays`

## Chore Description

The vector search code fails with the error "can't multiply sequence by non-int of type 'str'" when calculating cosine similarity. This occurs because embeddings retrieved from Supabase are coming back as strings (JSON representation of the vector) instead of Python lists of floats.

The issue happens in `apps/database/vector_search.py` in the `_calculate_cosine_similarity()` method when performing mathematical operations like:
- `dot_product = sum(a * b for a, b in zip(vec1, vec2))` (line 136)
- `mag1 = sum(a * a for a in vec1) ** 0.5` (line 139)

When `vec1` or `vec2` are strings, the multiplication operator attempts to repeat the string, causing a TypeError.

**Root Cause**: Supabase's Python client returns pgvector `vector` column types as strings (e.g., `"[0.123, 0.456, ...]"`) rather than as Python lists. The code needs to parse these strings into float lists before performing calculations.

**Affected Methods**:
- `VectorSearch.find_similar_products()` - Uses combined_embedding
- `VectorSearch.find_similar_by_image()` - Uses image_embedding
- `VectorSearch.find_similar_multimodal()` - Uses both combined_embedding and image_embedding

## Relevant Files

- `apps/database/vector_search.py` (lines 121-149) - Contains `_calculate_cosine_similarity()` method that performs math on potentially string-type embeddings
- `apps/database/vector_search.py` (lines 50-120) - `find_similar_products()` method that retrieves embeddings from database
- `apps/database/vector_search.py` (lines 235-313) - `find_similar_by_image()` method
- `apps/database/vector_search.py` (lines 315-446) - `find_similar_multimodal()` method
- `apps/database/supabase_client.py` (lines 136-164) - `get_product()` method that retrieves product data with embeddings

### New Files
None required - this is a bug fix to existing code.

## Step by Step Tasks

### 1. Add Embedding Type Conversion Utility
- Add a new helper method `_ensure_float_list()` to the `VectorSearch` class
- Method should accept input that can be: string (JSON array), list, numpy array, or None
- Parse string embeddings using `json.loads()` if input is a string
- Convert numpy arrays to lists if needed
- Handle edge cases: empty input, malformed strings, wrong types
- Return a proper Python list of floats, or None if conversion fails
- Add appropriate error logging for conversion failures

### 2. Update `_calculate_cosine_similarity()` Method
- Add type conversion calls at the start of the method
- Convert both `vec1` and `vec2` using `_ensure_float_list()` before any calculations
- Update type hints to accept `Union[List[float], str, Any]` for vec1 and vec2 parameters
- Add validation to check if conversion succeeded before proceeding with math
- Return 0.0 if either vector fails conversion

### 3. Update All Embedding Retrieval Points
- In `find_similar_products()`: Convert `combined_emb` after retrieving from database (line 97)
- In `find_similar_by_product_key()`: Convert `query_embedding` after retrieval (line 178)
- In `find_similar_by_image()`: Convert `image_emb` after retrieval (line 293)
- In `find_similar_multimodal()`: Convert both `text_emb` and `image_emb` after retrieval (lines 410, 411)
- Ensure conversions happen before passing to `_calculate_cosine_similarity()`

### 4. Add Import Statements
- Add `import json` at the top of `vector_search.py`
- Add `from typing import Union, Any` to extend existing type imports

### 5. Add Debug Logging
- Add debug log statements in `_ensure_float_list()` to track input types
- Log when string-to-list conversion occurs
- Log conversion failures with sample of problematic data
- This will help diagnose future issues

### 6. Test the Fix
- Run vector search with text query to verify combined_embedding conversion works
- Run vector search with product key to verify query_embedding conversion works
- Run image-based search (if enabled) to verify image_embedding conversion works
- Run multi-modal search (if enabled) to verify both embedding types work
- Verify all searches return results without TypeError

## Validation Commands

Execute these commands to validate the chore is complete:

```bash
# 1. Validate Python syntax
python3 -m py_compile apps/database/vector_search.py

# 2. Test text-based vector search (requires Supabase connection)
python3 apps/database/vector_search.py --query "คีมล๊อคปากตรง" --limit 5

# 3. Test product key-based search (requires Supabase connection and valid product)
# Note: Replace with an actual product key from your database
python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --limit 5

# 4. Check for the error message in logs
# Should NOT see: "can't multiply sequence by non-int of type 'str'"
# Should see: Normal similarity scores and results

# 5. Run with verbose logging to verify type conversions
python3 apps/database/vector_search.py --query "test" --verbose --limit 3
```

## Notes

**Type Conversion Strategy**: The safest approach is to convert at retrieval time (right after database fetch) rather than only in `_calculate_cosine_similarity()`, because:
1. Makes the data type consistent throughout the codebase
2. Catches conversion errors early
3. Makes debugging easier with proper logging
4. Future methods can assume embeddings are already lists

**Alternative Approach**: Could also modify `SupabaseClient.get_product()` to automatically convert all `*_embedding` fields, but this couples database client to vector search logic. The current approach keeps concerns separated.

**Testing Note**: If you don't have Supabase configured or products ingested, the validation commands will fail with connection errors. The syntax check (`py_compile`) will still verify the code is valid Python.

**Performance Impact**: JSON parsing adds minimal overhead (microseconds per embedding) and is negligible compared to database query time (milliseconds).
