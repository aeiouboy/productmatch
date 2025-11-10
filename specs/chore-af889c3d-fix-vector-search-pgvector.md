# Chore: Fix vector search to use proper pgvector operators

## Metadata
adw_id: `af889c3d`
prompt: `Fix the vector search query to use proper pgvector`

## Chore Description
The current `vector_search.py` implementation fetches all products from the database and calculates cosine similarity in Python, which is highly inefficient. The code has a comment acknowledging this issue: "Note: In production, this should use pgvector's native similarity function. For now, we calculate it in Python."

This chore fixes the vector search to use pgvector's native cosine distance operator (`<=>`) in SQL queries, leveraging the existing HNSW indexes for fast approximate nearest neighbor search.

**Current Problem:**
- `find_similar_products()` fetches ALL products with `select("*")`
- Calculates cosine similarity in Python for each product
- Ignores the optimized HNSW indexes defined in the schema
- Extremely slow and memory-intensive for large product catalogs

**Expected Solution:**
- Use pgvector's `<=>` (cosine distance) operator in SQL `ORDER BY` clause
- Leverage HNSW indexes for fast similarity search
- Filter by minimum similarity threshold in SQL (`WHERE`)
- Return only top N results efficiently

## Relevant Files
Use these files to complete the chore:

- `apps/database/vector_search.py` - Main file to fix. Contains `find_similar_products()`, `find_similar_by_image()`, and `find_similar_multimodal()` methods that need refactoring
- `apps/database/supabase_schema.sql` - Reference for correct pgvector query patterns. Lines 143-149 show the proper usage: `1 - (p.combined_embedding <=> query_embedding) AS similarity`
- `apps/database/database_config.py` - Configuration reference for vector dimensions and thresholds
- `apps/database/supabase_client.py` - Database client for query execution (already has retry logic)
- `apps/database/hybrid_matcher.py` - Consumer of VectorSearch class, verify no breaking changes

### New Files
None. This is a refactoring chore.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Analyze current implementation and pgvector SQL patterns
- Read `apps/database/vector_search.py` lines 101-176 (current `find_similar_products()` implementation)
- Read `apps/database/supabase_schema.sql` lines 119-150 (reference SQL function `find_similar_products`)
- Document the differences between current Python approach and proper pgvector approach
- Note: pgvector uses `<=>` for cosine distance (returns 0 for identical, 2 for opposite)
- Note: Similarity score = `1 - (embedding <=> query_embedding)` (converts distance to 0-1 similarity)

### 2. Refactor `find_similar_products()` to use pgvector operators
- Replace `query.execute()` followed by Python similarity calculation with proper SQL query
- Use `.order()` with the raw SQL expression for pgvector distance: `combined_embedding.cosine_distance(query_embedding)`
- Apply minimum similarity filter in SQL: convert threshold to max distance (`max_distance = 1 - min_similarity`)
- Use `.limit()` to restrict results server-side
- Remove Python-based `_calculate_cosine_similarity()` loop
- Keep the `_ensure_float_list()` conversion for the query embedding only
- Return results with `similarity` field calculated as `1 - distance`

**Implementation approach:**
```python
# Convert embedding to proper format for RPC call
# Use Supabase RPC to call the find_similar_products() function
# OR use raw SQL query with cosine distance operator
# Supabase Python client supports: .order('combined_embedding.cosine_distance(query_embedding)')
```

### 3. Update `find_similar_by_image()` for image embeddings
- Apply same refactoring pattern as step 2
- Use `image_embedding` column instead of `combined_embedding`
- Use pgvector's `<=>` operator for image similarity
- Verify image embedding dimension matches schema (512 for CLIP)

### 4. Update `find_similar_multimodal()` for multi-modal search
- This is more complex: needs to combine text and image similarity scores
- Option A: Fetch candidates using text embedding, then calculate weighted score in Python (hybrid approach)
- Option B: Use SQL expression for weighted sum of similarities (pure SQL approach)
- Recommended: Option A for maintainability and flexibility
- Use pgvector for text similarity search (primary filter)
- Then calculate weighted multi-modal scores in Python for top N*2 candidates
- Sort and limit to final N results

### 5. Add helper method for Supabase pgvector queries
- Create `_vector_similarity_query()` helper method
- Accepts: table_name, embedding_column, query_embedding, limit, min_similarity, filters
- Returns: Supabase query builder configured with pgvector operators
- Centralize the pgvector query logic for DRY principle
- Handle embedding conversion and dimension validation

### 6. Update `_calculate_cosine_similarity()` method
- Mark as deprecated with docstring warning
- Keep for backward compatibility and multi-modal scoring
- Add comment: "This method is deprecated for database queries. Use pgvector's native <=> operator instead."
- Still needed for: multi-modal weighted scoring, in-memory similarity calculations

### 7. Test the refactored implementation
- Run manual test: `python3 apps/database/vector_search.py --query "คีมล๊อคปากตรง SOLO" --limit 10 --verbose`
- Verify results are similar to old implementation but much faster
- Check that similarity scores are in 0-1 range (not distances)
- Test image search: `python3 apps/database/vector_search.py --image-url "https://example.com/image.jpg" --limit 5`
- Test multi-modal: `python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --multimodal --limit 10`

### 8. Verify no breaking changes to consumers
- Read `apps/database/hybrid_matcher.py` to check VectorSearch usage
- Confirm the response format remains unchanged (still returns list of dicts with 'similarity' field)
- Check that all existing arguments are still supported
- Run hybrid matcher test: `python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --verbose`

### 9. Performance validation
- Add debug logging to measure query execution time
- Compare old approach (fetch all + Python calc) vs new approach (pgvector)
- Expected improvement: 10-100x faster for large catalogs
- Log: Number of products processed, query time, results returned

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/database/vector_search.py` - Verify Python syntax is valid
- `python3 apps/database/vector_search.py --query "สว่านไฟฟ้า" --limit 5 --verbose` - Test text search
- `python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --limit 10` - Test product similarity search
- `python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --multimodal --limit 5` - Test multi-modal search (if image embeddings enabled)
- `python3 apps/database/hybrid_matcher.py --product-key "thaiwatsadu_12345" --limit 10 --verbose` - Verify hybrid matcher still works

## Notes

**Important Considerations:**

1. **Supabase Python Client Limitations:**
   - The `supabase-py` client may not support raw pgvector operators directly
   - May need to use `.rpc()` to call the existing SQL function `find_similar_products()`
   - Alternative: Use PostgREST query syntax if supported
   - Last resort: Execute raw SQL via `client.postgrest.rpc()`

2. **Embedding Format:**
   - pgvector expects embeddings as Python lists: `[0.1, 0.2, ..., 0.384]`
   - Supabase may serialize as JSON array string in storage
   - Ensure `_ensure_float_list()` properly converts for both input and output

3. **Distance vs Similarity:**
   - pgvector `<=>` returns cosine distance (0 = identical, 2 = opposite)
   - Our API returns similarity (1 = identical, 0 = opposite)
   - Always convert: `similarity = 1 - distance`

4. **Backward Compatibility:**
   - Keep `_calculate_cosine_similarity()` for multi-modal scoring
   - Maintain same response format (list of dicts with 'similarity' key)
   - Preserve all method signatures and arguments

5. **Error Handling:**
   - Handle cases where embedding column is NULL
   - Validate embedding dimensions match schema (384 for text, 512 for image)
   - Graceful fallback if pgvector query fails

6. **Testing Strategy:**
   - Compare results between old and new implementation (should be nearly identical)
   - Verify performance improvement (measure query execution time)
   - Test edge cases: empty results, no embeddings, dimension mismatch
