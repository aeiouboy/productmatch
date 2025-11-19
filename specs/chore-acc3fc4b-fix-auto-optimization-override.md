# Chore: Fix auto-optimization override bug in E2E auto matcher

## Metadata
adw_id: `acc3fc4b`
prompt: `Fix adws/adw_e2e_auto_matcher.py auto-optimization override bug. Despite setting fuzzy_threshold=25.0 in args and adding --disable-auto-opt flag, auto-optimization still runs and can override the user-specified threshold. The code around lines 1574-1625 has conditional logic 'if not disable_auto_opt and fuzzy_threshold == default_threshold' but it's not working. Fix by: 1) Check if disable_auto_opt variable is properly read from args. 2) Ensure the conditional logic respects both the flag AND when user provides explicit --fuzzy-threshold value (not default). 3) Add console output showing 'Auto-optimization SKIPPED (user specified threshold: X%)' when bypassed. Test with --fuzzy-threshold 25 to verify auto-opt doesn't run and uses 25%.`

## Chore Description
The E2E auto matcher script has a bug where auto-optimization runs even when users explicitly specify a fuzzy threshold or use the `--disable-auto-opt` flag. The issue is in the conditional logic at line 1588, which checks `if not disable_auto_opt and fuzzy_threshold == 25.0`. This condition has a fundamental flaw: it uses a hardcoded value (25.0) that happens to be the default, so when a user explicitly sets `--fuzzy-threshold 25`, the system can't distinguish between "user chose 25" vs "user accepted default 25", causing auto-optimization to run unexpectedly.

The fix requires:
1. Verifying that `disable_auto_opt` is properly read from CLI arguments (it appears to be correct based on code inspection)
2. Tracking whether the user explicitly provided a threshold value vs accepting the default
3. Updating the conditional logic to respect both the flag AND explicit user input
4. Adding clear console output when auto-optimization is skipped due to user specification
5. Testing to ensure `--fuzzy-threshold 25` bypasses auto-optimization

## Relevant Files
Use these files to complete the chore:

- `adws/adw_e2e_auto_matcher.py:1233-1240` - CLI argument definitions including `--disable-auto-opt` and `--fuzzy-threshold`
- `adws/adw_e2e_auto_matcher.py:1242-1262` - `main()` function signature showing parameter definitions
- `adws/adw_e2e_auto_matcher.py:1583-1640` - Auto-optimization logic that needs fixing (lines 1588, 1631-1634, 1637)
- `adws/adw_e2e_auto_matcher.py:1587-1588` - Variable initialization for threshold tracking

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add threshold tracking mechanism
- Modify the `@click.option` for `--fuzzy-threshold` to use `click.option(..., is_flag=False)` pattern that allows detecting if value was explicitly provided
- Add a new parameter `fuzzy_threshold_explicit` or use `click.Context` to track whether user provided the value
- Alternative approach: Use `callback` in click.option to set a flag when user provides the value
- Simplest approach: Add a hidden parameter that gets set when `--fuzzy-threshold` is provided via callback

### 2. Update conditional logic for auto-optimization
- Replace line 1588 condition from `if not disable_auto_opt and fuzzy_threshold == 25.0:` to properly check if threshold was user-specified
- New logic should be: `if not disable_auto_opt and not threshold_was_explicitly_set:`
- Ensure the condition respects both `disable_auto_opt` flag AND explicit threshold input
- Update lines 1631-1634 to handle all three cases:
  - Auto-optimization disabled via flag
  - User specified explicit threshold (including if it happens to be 25.0)
  - Using default threshold (auto-optimization runs)

### 3. Add clear console output messages
- When auto-optimization is skipped due to `--disable-auto-opt`, print: `"Auto-optimization SKIPPED (disabled via --disable-auto-opt, using threshold: X%)"`
- When skipped due to explicit threshold, print: `"Auto-optimization SKIPPED (user specified threshold: X%)"`
- When auto-optimization runs, keep existing message or add: `"Auto-optimization ENABLED (using default threshold)"`
- Ensure messages use Rich console formatting with appropriate colors (cyan for info, yellow for warnings)

### 4. Update lines 1637 conditional check
- Line 1637 checks `if not disable_auto_opt and fuzzy_threshold == 25.0 and 'best_avg_candidates' in locals()...`
- Update this to also check if threshold was explicitly set: `if not disable_auto_opt and not threshold_was_explicitly_set and 'best_avg_candidates' in locals()...`
- This prevents max_candidates adjustment when user specified their own threshold

### 5. Validate the fix
- Test with `--fuzzy-threshold 25` to ensure auto-optimization is skipped and exact 25% is used
- Test with `--fuzzy-threshold 30` to ensure auto-optimization is skipped and exact 30% is used
- Test with `--disable-auto-opt` to ensure auto-optimization is skipped
- Test with no flags to ensure auto-optimization runs as expected (default behavior)
- Test with `--disable-auto-opt --fuzzy-threshold 20` to ensure flag takes precedence
- Verify console output shows appropriate messages for each test case

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_e2e_auto_matcher.py` - Verify Python syntax is valid
- `./adws/adw_e2e_auto_matcher.py --dry-run --max-products 5 --fuzzy-threshold 25 2>&1 | grep -i "auto-optimization"` - Verify auto-opt is skipped with explicit threshold
- `./adws/adw_e2e_auto_matcher.py --dry-run --max-products 5 --fuzzy-threshold 30 2>&1 | grep -i "auto-optimization"` - Verify auto-opt is skipped with non-default threshold
- `./adws/adw_e2e_auto_matcher.py --dry-run --max-products 5 --disable-auto-opt 2>&1 | grep -i "auto-optimization"` - Verify auto-opt is skipped with flag
- `./adws/adw_e2e_auto_matcher.py --dry-run --max-products 5 2>&1 | grep -i "auto-optimization"` - Verify auto-opt runs with default settings
- `./adws/adw_e2e_auto_matcher.py --help | grep -A2 "disable-auto-opt"` - Verify help text is clear

## Notes
- The bug occurs because the code can't distinguish between "user explicitly chose 25.0" vs "user accepted default 25.0"
- Click library provides multiple ways to detect explicit parameter provision: callbacks, is_eager, Context.get_parameter_source()
- The recommended approach is using `ctx.get_parameter_source()` to check if parameter came from default vs command line
- Consider using `click.pass_context` decorator and checking `ctx.get_parameter_source('fuzzy_threshold') != click.core.ParameterSource.DEFAULT`
- This is a common CLI UX bug pattern - always distinguish between "default value" and "user chose the default value"
