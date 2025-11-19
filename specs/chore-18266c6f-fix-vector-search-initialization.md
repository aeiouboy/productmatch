# Chore: Fix Vector Search Initialization in E2E Auto Matcher

## Metadata
adw_id: `18266c6f`
prompt: `Fix vector search initialization in E2E auto matcher - Tier 2 vector search shows 'client not initialized' causing 100% fallback to Tier 3 fuzzy matching instead of expected 10%. Check Supabase client instantiation, environment variable loading, and error handling in adw_e2e_auto_matcher.py`

## Chore Description
The E2E auto matcher workflow (`adw_e2e_auto_matcher.py`) is experiencing 100% fallback to Tier 3 (fuzzy matching) instead of the expected 10% because Tier 2 (vector search) is showing "client not initialized" errors. The issue is that the VectorSearch client initialization is failing silently, causing `vector_search_client` to be `None`, which triggers the skip message in `try_vector_search()`.

**Root Cause Analysis:**
1. The `adw_e2e_auto_matcher.py` script is a uv single-file script that doesn't explicitly call `load_dotenv()`
2. The `database_config.py` module calls `load_dotenv()` when imported, but this may fail to find the `.env` file when running from a different working directory
3. When Supabase environment variables (`NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`) are not loaded, the `DatabaseConfig.validate()` raises a `ValueError`
4. The initialization error is caught in a generic `except Exception as e:` block (line 1593-1595), which suppresses the real error and sets `vector_search = None`
5. The suppressed error prevents debugging and causes 100% fallback to fuzzy matching

**Impact:**
- Tier 2 vector search is completely skipped (0% usage instead of expected 90%)
- All products fall back to slower Tier 3 fuzzy matching (100% usage instead of expected 10%)
- Matching quality degradation due to missing semantic similarity search
- Performance impact from relying solely on fuzzy matching

## Relevant Files
Use these files to complete the chore:

- `adws/adw_e2e_auto_matcher.py` (lines 1587-1595) - Vector search client initialization with overly broad exception handling that suppresses errors
- `adws/adw_e2e_auto_matcher.py` (lines 681-683) - `try_vector_search()` function that checks if `vector_search_client is None` and prints "client not initialized" warning
- `adws/adw_e2e_auto_matcher.py` (lines 1678-1690) - Tier 2 matching logic that calls `try_vector_search()`
- `adws/adw_e2e_auto_matcher.py` (lines 69-120) - Import section and module availability checks
- `apps/database/vector_search.py` (lines 31-35) - VectorSearch.__init__() that creates SupabaseClient and EmbeddingGenerator
- `apps/database/supabase_client.py` (lines 26-52) - SupabaseClient.__init__() that validates environment variables
- `apps/database/database_config.py` (lines 8-11) - `load_dotenv()` call and environment variable loading
- `apps/database/database_config.py` (lines 118-135) - `DatabaseConfig.validate()` that raises ValueError if env vars missing
- `.env` (lines 10-13) - Supabase configuration (URL and anon key are present, service role key is optional)

### New Files
None - this is a bug fix in existing code

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Explicit Environment Variable Loading
- Add `python-dotenv` to the uv script dependencies in `adw_e2e_auto_matcher.py` (it's currently missing from the dependencies list)
- Add `from dotenv import load_dotenv` import at the top of the script (around line 70)
- Add `load_dotenv()` call early in the script, before any database imports (around line 88, before the lazy imports)
- Ensure the dotenv loading happens from the project root directory by using `Path(__file__).parent.parent / '.env'`

### 2. Improve Error Handling in Vector Search Initialization
- Replace the generic `except Exception as e:` block (lines 1593-1595) with specific exception handling
- Catch `ValueError` separately to detect missing environment variables and provide clear error message
- Catch `ImportError` separately to detect missing dependencies (supabase-py, sentence-transformers)
- Log the actual exception type and message to help debugging
- Add validation to check if environment variables are loaded before attempting VectorSearch initialization
- Print a clear, actionable warning message that specifies:
  - What environment variables are missing (NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_ANON_KEY)
  - Where to configure them (.env file)
  - What the impact is (Tier 2 vector search will be skipped)

### 3. Enhance Vector Search Availability Check
- Add a pre-flight check before VectorSearch initialization that validates:
  - `VECTOR_SEARCH_AVAILABLE` flag is True
  - Required environment variables are present (check `os.getenv()` values)
  - Database configuration is valid (call `DatabaseConfig.validate()` in try/except)
- If pre-flight check fails, skip VectorSearch initialization entirely and print detailed reason
- Update the tier statistics reporting to show "Why" Tier 2 was skipped (missing deps vs missing config vs disabled)

### 4. Add Defensive Checks in try_vector_search()
- Update `try_vector_search()` function (line 681-683) to provide more detailed skip reason
- Instead of generic "client not initialized", specify the actual reason from initialization phase
- Pass the skip reason as a parameter or use a module-level variable to track initialization state
- Consider adding a `--debug-vector-search` CLI flag to enable verbose vector search debugging

### 5. Test and Validate the Fix
- Run the E2E auto matcher with vector search enabled: `./adws/adw_e2e_auto_matcher.py --max-products 5 --verbose`
- Verify that:
  - Environment variables are loaded successfully
  - VectorSearch client initializes without errors
  - Tier 2 vector search is attempted (not skipped with "client not initialized")
  - If Tier 2 still fails, error message clearly identifies the issue (missing RPC functions, database connection, etc.)
- Test with missing .env file to ensure error message is helpful
- Test with invalid Supabase credentials to ensure connection errors are caught and reported

### 6. Update Configuration Documentation
- Check if CLAUDE.md or README.md documents the Supabase setup requirements
- Ensure documentation mentions that NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY are required for vector search
- Add troubleshooting section for "Tier 2 vector search skipped" error

## Validation Commands
Execute these commands to validate the chore is complete:

```bash
# 1. Syntax check
python3 -m py_compile adws/adw_e2e_auto_matcher.py

# 2. Test with valid environment variables (should initialize vector search successfully)
./adws/adw_e2e_auto_matcher.py --max-products 2 --verbose

# 3. Test with missing .env file (should show clear error about missing config)
mv .env .env.backup && ./adws/adw_e2e_auto_matcher.py --max-products 1 --dry-run; mv .env.backup .env

# 4. Check that Tier 2 is actually being used (not 100% fallback to Tier 3)
# Run with 10 products and check the tier statistics in the output
./adws/adw_e2e_auto_matcher.py --max-products 10 --verbose | grep -A 5 "Tier Distribution"

# 5. Verify error messages are helpful by temporarily breaking the config
# (manually check that error message mentions .env file and specific variables)
```

## Notes

**Why the initialization fails:**
- uv single-file scripts run in isolation and may have different working directory context
- `load_dotenv()` in `database_config.py` is called during import, but the .env file search may fail
- The current error handling is too broad (`except Exception`), which masks the actual problem

**Why explicit load_dotenv() is needed:**
- The adw_e2e_auto_matcher.py script should be self-contained and explicitly load its dependencies
- Relying on imported modules to load .env is fragile and makes debugging harder
- Explicit loading with proper path resolution (project root) is more reliable

**Alternative solutions considered:**
- Using environment variables directly (os.getenv) - rejected because .env file is the standard config method
- Passing Supabase client as CLI argument - rejected because it's too invasive and breaks the current API
- Moving vector search to a separate service - rejected as over-engineering for this issue

**Expected outcome after fix:**
- Tier 1 (Exact): ~5-10% of products
- Tier 2 (Vector): ~85-90% of products (main matching path)
- Tier 3 (Fuzzy): ~5-10% of products (fallback only)
- Clear error messages if environment is misconfigured
