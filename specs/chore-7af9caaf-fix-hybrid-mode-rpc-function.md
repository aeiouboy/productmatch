# Chore: Fix Hybrid Mode - Create Missing Supabase RPC Function

## Metadata
adw_id: `7af9caaf`
prompt: `read this file: FIX_HYBRID_MODE.md and implement is nessesory`

## Chore Description

The hybrid matching system is currently failing with HTTP 500 timeouts because the `find_similar_products` RPC function doesn't exist in the Supabase database. The code expects this function to perform optimized vector similarity searches using pgvector's native `<=>` operator with HNSW indexes, but when the function is missing, it falls back to fetching ALL products (10,000+) and calculating similarity in Python, which causes timeouts.

**Root Cause:**
- The RPC function exists in the schema file (`apps/database/supabase_schema.sql` lines 119-152)
- But it was never executed in the actual Supabase database
- The vector_search.py code properly calls the RPC (line 151) but gracefully falls back to Python calculation when it fails
- The fallback method fetches all products, which times out with large datasets

**Expected Fix:**
Create the `find_similar_products` RPC function in Supabase so vector search uses optimized pgvector queries instead of Python-based fallback.

## Relevant Files

Use these files to complete the chore:

- `FIX_HYBRID_MODE.md` - Problem description and step-by-step fix instructions
- `apps/database/supabase_schema.sql` - Contains the complete SQL schema including RPC function definition (lines 119-152)
- `apps/database/vector_search.py` - Vector search implementation that calls the RPC function (line 151) with fallback logic (lines 196-211)
- `apps/database/batch_hybrid_matcher.py` - Batch matching script that uses vector search and is currently timing out
- `apps/database/supabase_client.py` - Supabase client wrapper for database operations
- `apps/docs/SUPABASE_SETUP.md` - Supabase setup documentation that should be updated with RPC creation instructions

### New Files

No new files needed - we will update existing documentation.

## Step by Step Tasks

IMPORTANT: Execute every step in order, top to bottom.

### 1. Extract RPC Function SQL from Schema

- Read the complete `find_similar_products` RPC function definition from `apps/database/supabase_schema.sql` (lines 119-152)
- Verify the function signature matches what `vector_search.py` expects:
  - Parameters: `query_embedding vector(384)`, `match_threshold float`, `match_count int`, `excluded_retailer text`
  - Returns: TABLE with fields `product_key`, `retailer`, `name`, `brand`, `model`, `category`, `similarity`
- Confirm the function uses pgvector's `<=>` cosine distance operator for optimized similarity search

### 2. Create SQL Migration Script

- Create a new migration file: `apps/database/migrations/create_rpc_function_find_similar_products.sql`
- Copy the RPC function definition from `supabase_schema.sql` with additional safety checks:
  - Use `CREATE OR REPLACE FUNCTION` (already in schema)
  - Add migration header comments explaining purpose and date
  - Include verification query to check function exists after creation
- The migration should be idempotent (safe to run multiple times)

### 3. Update Setup Documentation

- Update `apps/docs/SUPABASE_SETUP.md` to include RPC function creation as a required setup step
- Add a new section "Creating RPC Functions" with:
  - Instructions to run the migration script in Supabase SQL Editor
  - Verification query: `SELECT proname FROM pg_proc WHERE proname = 'find_similar_products';`
  - Test query using dummy embedding to confirm function works
  - Troubleshooting section for common issues (permissions, pgvector extension not enabled)
- Link to the migration file location

### 4. Update CLAUDE.md Project Instructions

- Add RPC function verification to the "Supabase Vector Matching" section
- Include command to check if RPC function exists before running batch matching
- Add troubleshooting note about the fallback behavior and timeout symptoms

### 5. Create Verification Script

- Create `apps/database/verify_rpc_functions.py` to programmatically check if required RPC functions exist
- The script should:
  - Connect to Supabase using the client
  - Query `pg_proc` table to check for existence of all required RPC functions:
    - `find_similar_products` (text embeddings)
    - `match_products_by_image_embedding` (image embeddings)
    - `match_products_multimodal` (multi-modal)
    - `get_product_statistics` (statistics)
  - Print status (✓ exists / ✗ missing) for each function
  - Return exit code 0 if all exist, 1 if any missing
  - Include instructions for creating missing functions
- Add usage instructions to CLAUDE.md

### 6. Test RPC Function Creation

- Manually verify the migration script can be run in Supabase SQL Editor
- Check for syntax errors or missing dependencies
- Ensure the function signature matches the Python code expectations
- Verify the function returns expected columns in correct order

## Validation Commands

Execute these commands to validate the chore is complete:

1. **Check Python syntax for new script:**
   ```bash
   python3 -m py_compile apps/database/verify_rpc_functions.py
   ```

2. **Check SQL syntax (if psql available):**
   ```bash
   # Optional if PostgreSQL client installed locally
   psql --version && echo "Run: psql -f apps/database/migrations/create_rpc_function_find_similar_products.sql --dry-run"
   ```

3. **Verify migration file exists:**
   ```bash
   ls -lh apps/database/migrations/create_rpc_function_find_similar_products.sql
   ```

4. **Verify verification script exists:**
   ```bash
   ls -lh apps/database/verify_rpc_functions.py
   ```

5. **Check documentation updates:**
   ```bash
   grep -n "find_similar_products" apps/docs/SUPABASE_SETUP.md
   grep -n "verify_rpc_functions" CLAUDE.md
   ```

6. **Run verification script (requires Supabase connection):**
   ```bash
   python3 apps/database/verify_rpc_functions.py
   ```

7. **Test batch matching after RPC creation (manual in Supabase):**
   ```bash
   # After creating RPC function in Supabase SQL Editor:
   python3 apps/database/batch_hybrid_matcher.py --max-products 5 --verbose
   ```

## Notes

### Why This Happened

The RPC function was defined in the schema file but never executed in the database. This is a common issue when:
- Schema files are used as templates but not run automatically
- Manual database setup steps are missed during initialization
- Documentation doesn't clearly specify which SQL scripts must be executed

### Prevention Strategy

To prevent this in the future:
1. Create a verification script that checks all required database objects exist
2. Add RPC function checks to the batch matching script startup validation
3. Update setup documentation with explicit "run this SQL" instructions
4. Consider creating a setup script that automatically creates all required functions

### Performance Impact

**Before (broken):**
- Python fetches ALL 10,000+ products
- Calculates similarity in Python memory
- Result: Timeout (>60 seconds)

**After (fixed):**
- pgvector native `<=>` operator with HNSW index
- Database returns only top 50 matches
- Result: Fast query (5-10 seconds)

This is a **100x+ performance improvement** for vector similarity search.

### Other RPC Functions

The schema file also defines these RPC functions that should be verified:
- `match_products_by_image_embedding` - Image-based similarity search
- `match_products_multimodal` - Multi-modal (text + image) search
- `get_product_statistics` - Database statistics

The verification script will check all of these.
