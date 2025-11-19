# Chore: Create Multi-Configuration E2E Matcher Tester Script

## Metadata
adw_id: `29ad0a61`
prompt: `Create adws/adw_multi_config_tester.py - a uv single-file script that tests multiple E2E matcher configurations in parallel and compares results. The script should: 1) Define 6 test configurations with different combinations of model (haiku/sonnet), fuzzy_threshold (3/5/10), and max_candidates (35/50), 2) Run tests in parallel using ThreadPoolExecutor (max 3 workers), 3) Each test calls adw_e2e_auto_matcher.py with --max-products 10, --retailers HomePro, --disable-auto-validation, --product-sampling random, and the config-specific parameters, 4) Parse output to extract recall, precision, F1-score metrics, 5) Print real-time progress as tests complete, 6) Generate summary table sorted by recall (descending), 7) Highlight best configuration, 8) Save results to apps/output/multi_config_test_results.json with timestamp, config details, and all metrics. Use same uv script header as adw_e2e_auto_matcher.py with dependencies: rich, concurrent.futures. Add timeout of 600s per test. Make it executable and follow ADW naming conventions.`

## Chore Description
Create a parallel configuration testing script that systematically evaluates multiple parameter combinations for the E2E product matcher to identify optimal settings for recall/precision tradeoffs. The script runs 6 test configurations in parallel (3 workers) using ThreadPoolExecutor, calls the E2E matcher for each configuration, extracts metrics from output or evaluation reports, displays real-time progress with Rich console, generates a summary comparison table sorted by recall, and saves comprehensive results to JSON with timestamps.

This script enables rapid A/B testing of matcher configurations to find the optimal balance between recall (finding all matches) and precision (avoiding false positives) without manually running multiple tests sequentially.

## Relevant Files

### Existing Files to Reference

- **`adws/adw_e2e_auto_matcher.py`** (1628 lines)
  - Main E2E matching workflow script that will be called by the tester
  - CLI arguments to use: `--max-products`, `--retailers`, `--disable-auto-validation`, `--product-sampling`, `--validation-model`, `--fuzzy-threshold`, `--max-candidates`
  - Output: Generates `apps/output/.auto_validated.json` and calls evaluation scripts
  - Uses uv script header with dependencies

- **`adws/adw_show_progress.py`** (~150+ lines)
  - Shows validation progress and metrics
  - Called by E2E matcher at end to display results
  - Outputs recall, precision, F1-score to stdout

- **`adws/evaluate_e2e_results.py`**
  - Generates detailed evaluation report with metrics
  - Called by E2E matcher to produce metrics
  - Outputs precision, recall, F1 to stdout

- **`apps/output/.auto_validated.json`**
  - Output file from E2E matcher workflow
  - Contains batch results and statistics
  - Read by progress/evaluation scripts

### New Files

#### `adws/adw_multi_config_tester.py`
- Parallel configuration testing script
- Defines 6 test configurations with parameter combinations
- Runs E2E matcher for each config using subprocess
- Parses stdout/stderr to extract metrics
- Displays real-time progress using Rich console
- Generates comparison table and saves JSON results

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create Script Header and Imports
- Create `adws/adw_multi_config_tester.py` with uv script header (same format as `adw_e2e_auto_matcher.py`)
- Add dependencies: `rich`, `click` (concurrent.futures is stdlib, no need to specify)
- Add requires-python: `>=3.10`
- Add docstring explaining script purpose, usage examples, and expected output
- Import required modules:
  - `subprocess` (for calling E2E matcher)
  - `json` (for saving results)
  - `re` (for parsing metrics from output)
  - `time` (for timing tests)
  - `datetime` (for timestamps)
  - `concurrent.futures.ThreadPoolExecutor` (for parallel execution)
  - `pathlib.Path` (for file operations)
  - `rich.console.Console`, `rich.table.Table`, `rich.progress.Progress`, `rich.panel.Panel` (for output)
  - `click` (for CLI arguments)

### 2. Define Configuration Structure
- Create `Config` dataclass with fields:
  - `name: str` (e.g., "haiku_t3_c35")
  - `validation_model: str` ("haiku" or "sonnet")
  - `fuzzy_threshold: float` (3, 5, or 10)
  - `max_candidates: int` (35 or 50)
- Create constant `TEST_CONFIGS` list with 6 configurations:
  1. `{"name": "haiku_t3_c35", "validation_model": "haiku", "fuzzy_threshold": 3, "max_candidates": 35}`
  2. `{"name": "haiku_t5_c50", "validation_model": "haiku", "fuzzy_threshold": 5, "max_candidates": 50}`
  3. `{"name": "haiku_t10_c35", "validation_model": "haiku", "fuzzy_threshold": 10, "max_candidates": 35}`
  4. `{"name": "sonnet_t3_c50", "validation_model": "sonnet", "fuzzy_threshold": 3, "max_candidates": 50}`
  5. `{"name": "sonnet_t5_c35", "validation_model": "sonnet", "fuzzy_threshold": 5, "max_candidates": 35}`
  6. `{"name": "sonnet_t10_c50", "validation_model": "sonnet", "fuzzy_threshold": 10, "max_candidates": 50}`
- Add common parameters dict:
  - `max_products: 10`
  - `retailers: ["HomePro"]`
  - `disable_auto_validation: True`
  - `product_sampling: "random"`

### 3. Implement E2E Matcher Execution Function
- Create `run_single_test(config: dict, output_dir: Path) -> dict` function:
  - Build command as list: `["uv", "run", "adws/adw_e2e_auto_matcher.py"]`
  - Add common arguments: `--max-products 10`, `--retailers HomePro`, `--disable-auto-validation`, `--product-sampling random`
  - Add config-specific arguments: `--validation-model {model}`, `--fuzzy-threshold {threshold}`, `--max-candidates {candidates}`
  - Create config-specific output directory: `apps/output/multi_config_test/{config_name}/`
  - Run subprocess with:
    - `subprocess.run(cmd, capture_output=True, text=True, timeout=600)` (10 minute timeout)
    - Capture stdout and stderr
  - Parse stdout/stderr for metrics using regex:
    - Pattern for recall: `r'Recall:\s*([\d.]+)%?'`
    - Pattern for precision: `r'Precision:\s*([\d.]+)%?'`
    - Pattern for F1: `r'F1[- ]?score:\s*([\d.]+)%?'`
  - Return dict with:
    - `config`: Original config dict
    - `metrics`: `{"recall": float, "precision": float, "f1_score": float}`
    - `execution_time`: Duration in seconds
    - `success`: True/False
    - `stdout`: Captured stdout (truncated to last 500 chars)
    - `stderr`: Captured stderr (truncated to last 500 chars)
    - `error`: Error message if failed (None if success)
  - Handle exceptions (timeout, subprocess errors) and return error dict

### 4. Implement Parallel Execution Logic
- Create `run_all_tests(configs: list, max_workers: int = 3) -> list` function:
  - Create `apps/output/multi_config_test/` directory
  - Initialize Rich console
  - Display configuration panel with:
    - Number of test configurations
    - Max parallel workers
    - Common parameters (max_products, retailers, etc.)
    - Expected runtime estimate
  - Use `ThreadPoolExecutor(max_workers=max_workers)` as executor:
    - Submit all configs: `futures = {executor.submit(run_single_test, cfg, output_dir): cfg for cfg in configs}`
    - Use Rich Progress bar to track completion
    - As each future completes:
      - Display result in real-time (config name, metrics, success/failure)
      - Collect results in list
  - Return list of all results (dict objects)

### 5. Implement Metrics Parsing Functions
- Create `parse_metrics_from_output(stdout: str, stderr: str) -> dict` function:
  - Search for metrics in stdout first, then stderr
  - Use regex patterns to extract:
    - Recall: Look for "Recall: 85.5%" or "recall = 0.855"
    - Precision: Look for "Precision: 75.2%" or "precision = 0.752"
    - F1-score: Look for "F1-score: 80.0%" or "f1 = 0.800"
  - Convert percentages to floats (divide by 100 if value > 1.0)
  - If metrics not found in output, try reading from:
    - `apps/output/.auto_validated.json` (check 'stats' section)
    - Look for files matching `apps/output/e2e_results/workflow_*_results.json`
  - Return dict: `{"recall": float or None, "precision": float or None, "f1_score": float or None}`
  - Handle missing metrics gracefully (return None for missing values)

### 6. Implement Results Display Function
- Create `display_results_table(results: list)` function:
  - Sort results by recall (descending), then F1-score, then precision
  - Create Rich Table with columns:
    - "Rank" (1, 2, 3...)
    - "Configuration" (config name)
    - "Model" (haiku/sonnet)
    - "Threshold" (fuzzy_threshold)
    - "Candidates" (max_candidates)
    - "Recall %" (green if > 70%, yellow if 50-70%, red if < 50%)
    - "Precision %" (green if > 60%, yellow if 40-60%, red if < 40%)
    - "F1-score %" (green if > 65%, yellow if 45-65%, red if < 45%)
    - "Time (s)" (execution time)
    - "Status" (✓ Success / ✗ Failed)
  - Highlight best configuration (rank 1) with bold green
  - Display table using `console.print(table)`
  - Show summary statistics:
    - Best recall configuration
    - Best precision configuration
    - Best F1-score configuration
    - Average metrics across all successful tests

### 7. Implement JSON Results Export
- Create `save_results_to_json(results: list, output_path: Path)` function:
  - Build comprehensive results dict:
    - `timestamp`: ISO format datetime
    - `test_summary`:
      - `total_configs`: Number of configs tested
      - `successful_tests`: Count of successful tests
      - `failed_tests`: Count of failed tests
      - `total_execution_time`: Sum of all execution times
    - `common_parameters`:
      - `max_products`, `retailers`, `disable_auto_validation`, `product_sampling`
    - `test_results`: List of all result dicts (sorted by recall descending)
    - `best_configurations`:
      - `best_recall`: Config with highest recall
      - `best_precision`: Config with highest precision
      - `best_f1_score`: Config with highest F1
  - Save to `apps/output/multi_config_test_results.json` with `indent=2`, `ensure_ascii=False`
  - Create backup with timestamp: `multi_config_test_results_{timestamp}.json`

### 8. Implement Main CLI Function
- Create `main()` function with Click decorators:
  - `@click.command()`
  - `@click.option("--max-workers", type=int, default=3, help="Max parallel workers")`
  - `@click.option("--output-file", type=click.Path(), default="apps/output/multi_config_test_results.json", help="Output JSON file")`
  - `@click.option("--dry-run", is_flag=True, help="Show configs without running")`
  - `@click.option("--verbose", is_flag=True, help="Show detailed output")`
- Main logic:
  - Display welcome panel with script description
  - If dry-run: Display all configurations and exit
  - Call `run_all_tests(TEST_CONFIGS, max_workers)`
  - Call `display_results_table(results)`
  - Call `save_results_to_json(results, output_file)`
  - Display completion panel with:
    - Total tests run
    - Success/failure counts
    - Best configuration recommendation
    - Output file path
- Add `if __name__ == "__main__": main()` block

### 9. Add Error Handling and Logging
- Add try-except blocks around:
  - Subprocess execution (handle timeout, CalledProcessError, FileNotFoundError)
  - Metrics parsing (handle regex failures, missing data)
  - File I/O (handle permission errors, disk full)
- Log errors to stderr with Rich console
- Include error details in results JSON
- Add retry logic for transient subprocess failures (retry once with 10s delay)
- Add cleanup logic to remove partial output files on failure

### 10. Make Script Executable and Test
- Make script executable: `chmod +x adws/adw_multi_config_tester.py`
- Verify uv script header format matches `adw_e2e_auto_matcher.py`
- Add usage examples in docstring:
  - Basic run: `./adws/adw_multi_config_tester.py`
  - Custom workers: `./adws/adw_multi_config_tester.py --max-workers 2`
  - Dry run: `./adws/adw_multi_config_tester.py --dry-run`
  - Verbose: `./adws/adw_multi_config_tester.py --verbose`
- Test script syntax: `python3 -m py_compile adws/adw_multi_config_tester.py`
- Run dry-run to verify configuration display: `./adws/adw_multi_config_tester.py --dry-run`

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile adws/adw_multi_config_tester.py` - Verify script compiles without syntax errors
- `./adws/adw_multi_config_tester.py --dry-run` - Test dry-run mode shows all 6 configurations
- `./adws/adw_multi_config_tester.py --help` - Verify CLI help displays all options
- `ls -la adws/adw_multi_config_tester.py` - Confirm file is executable (rwxr-xr-x)
- `head -n 20 adws/adw_multi_config_tester.py` - Verify uv script header format matches adw_e2e_auto_matcher.py

## Notes

**Performance Expectations:**
- Each test runs for ~3-5 minutes (10 products with LLM validation)
- With 3 parallel workers: Total runtime ~6-10 minutes (2 batches of 3 tests)
- Sequential execution would take ~18-30 minutes

**Configuration Rationale:**
- 6 test configurations chosen to explore parameter space:
  - Model: haiku (faster, cheaper) vs sonnet (more accurate)
  - Fuzzy threshold: 3 (high recall), 5 (balanced), 10 (high precision)
  - Max candidates: 35 (focused), 50 (comprehensive)
- Random sampling ensures different products tested each run for robustness

**Error Scenarios to Handle:**
- E2E matcher crashes (exit code != 0)
- Timeout after 600s (10 minutes)
- Missing metrics in output (parsing failure)
- Concurrent access to shared files (use temporary directories per config)

**Output Structure:**
```
apps/output/
├── multi_config_test_results.json          # Latest results
├── multi_config_test_results_20250117_143022.json  # Timestamped backup
└── multi_config_test/                      # Per-config output directories
    ├── haiku_t3_c35/
    ├── haiku_t5_c50/
    ├── haiku_t10_c35/
    ├── sonnet_t3_c50/
    ├── sonnet_t5_c35/
    └── sonnet_t10_c50/
```

**Dependencies Justification:**
- `rich`: Progress bars, tables, panels (same as adw_e2e_auto_matcher.py)
- `click`: CLI argument parsing (consistent with other ADW scripts)
- `concurrent.futures`: Built-in (Python 3.10+), no need to specify in dependencies
