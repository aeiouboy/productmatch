# Chore: Fix Environment Variable Loading in Workflow Script

## Metadata
adw_id: `a904b8f9`
prompt: `fix error when run: ./scripts/run_workflow.sh --mode hybrid-llm  .env did not load: ✓ Python 3 found: Python 3.13.7
✓ All required scripts found
✗ ERROR: NEXT_PUBLIC_SUPABASE_URL environment variable not set
✗ ERROR: Hybrid mode requires Supabase database setup
ℹ See: apps/docs/SUPABASE_SETUP.md for setup instructions`

## Chore Description
The workflow script `./scripts/run_workflow.sh` fails when running in hybrid or hybrid-llm mode because it cannot access environment variables defined in the `.env` file. The `.env` file exists and contains the required Supabase configuration variables (`NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY`), but bash scripts do not automatically load `.env` files.

The error occurs during pre-flight checks (lines 459-472 in `run_workflow.sh`) where the script checks for Supabase environment variables but they are undefined because the `.env` file was never sourced.

## Root Cause
Bash scripts do not automatically load environment variables from `.env` files. The script needs to explicitly source the `.env` file or use a function to load environment variables before checking for their existence.

## Relevant Files

- **scripts/run_workflow.sh** - Main workflow script that needs to load `.env` file before pre-flight checks (around line 434, before `preflight_checks()` function)
- **.env** - Contains Supabase configuration (already exists with correct values)
- **.env.sample** - Template file showing required variables (reference only)

### Similar Patterns in Codebase
- **scripts/monitor_ingestion.sh** (line 38) - Uses Python's `load_dotenv()` to load `.env` file, but this is a Python approach, not applicable to bash scripts

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Environment Variable Loading Function
- Add a new function `load_env_file()` after the helper functions section (around line 174, after `format_size()` function)
- Function should:
  - Check if `.env` file exists
  - Read and export variables from `.env` file using `set -a` and `source .env` pattern
  - Handle comments (lines starting with `#`)
  - Handle empty lines
  - Skip lines without `=` sign
  - Print info message if verbose mode enabled

### 2. Call Environment Loading Function in Main
- In the `main()` function (around line 1049), add call to `load_env_file()` BEFORE `preflight_checks()`
- Should be called after parsing arguments but before any checks
- Order should be: parse_arguments → load_env_file → preflight_checks

### 3. Update Pre-flight Checks for Better Error Messages
- In `preflight_checks()` function (lines 459-472), update error messages to indicate that `.env` file should be checked
- Add suggestion to copy from `.env.sample` if `.env` doesn't exist
- Make error messages more actionable

## Validation Commands
Execute these commands to validate the chore is complete:

```bash
# Test 1: Verify script syntax is valid
bash -n scripts/run_workflow.sh

# Test 2: Run with hybrid mode to verify env vars are loaded
./scripts/run_workflow.sh --mode hybrid --product-key "test_123" --verbose 2>&1 | head -20

# Test 3: Verify env vars are accessible after loading (should not show errors about missing SUPABASE vars in pre-flight checks)
./scripts/run_workflow.sh --mode hybrid-llm --help

# Test 4: Test with temporarily renamed .env to ensure proper error handling
mv .env .env.backup && ./scripts/run_workflow.sh --mode hybrid 2>&1 | grep -i "env" && mv .env.backup .env
```

## Implementation Notes

**Best Practice for Loading .env in Bash:**
```bash
load_env_file() {
    local env_file=".env"

    if [[ ! -f "$env_file" ]]; then
        print_warning ".env file not found. Using environment variables from shell."
        print_info "To use .env file: cp .env.sample .env (and fill in values)"
        return 0
    fi

    if [[ -n "$VERBOSE_FLAG" ]]; then
        print_info "Loading environment variables from ${env_file}"
    fi

    # Export all variables from .env file
    # Using set -a to automatically export all variables
    set -a
    source "$env_file"
    set +a

    if [[ -n "$VERBOSE_FLAG" ]]; then
        print_success "Environment variables loaded from ${env_file}"
    fi
}
```

**Why this approach:**
1. `set -a` enables automatic export of all variables
2. `source .env` reads and executes the file
3. `set +a` disables automatic export after loading
4. Gracefully handles missing `.env` file
5. Provides user feedback in verbose mode

## Expected Behavior After Fix

**Before Fix:**
```
✓ Python 3 found: Python 3.13.7
✓ All required scripts found
✗ ERROR: NEXT_PUBLIC_SUPABASE_URL environment variable not set
```

**After Fix:**
```
✓ Python 3 found: Python 3.13.7
✓ All required scripts found
ℹ Loading environment variables from .env
✓ Environment variables loaded from .env
✓ Supabase environment variables found
```

## Notes
- The `.env` file already exists with correct Supabase values, so no configuration changes needed
- This fix will make the workflow script work consistently across different shell environments
- The loading function should be called early in the main() execution flow
- Consider adding a check to warn users if `.env` file doesn't exist but `.env.sample` does
