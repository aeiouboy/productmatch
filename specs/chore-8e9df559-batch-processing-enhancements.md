# Chore: Batch Processing Enhancements with Future Features

## Metadata
adw_id: `8e9df559`
prompt: `Implement Batch Processing improvement with Future Enhancements
- Parallel processing across multiple workers for faster batch processing
- Checkpoint/resume capability for interrupted runs
- Incremental matching (only process new/updated products)
- Real-time progress reporting with ETA`

## Chore Description

Enhance the existing batch processing implementation in `apps/database/batch_hybrid_matcher.py` with advanced features identified as "Future Enhancements" in the original batch processing spec (chore-45654aad). The current implementation processes products sequentially, lacks resume capability, and doesn't support incremental updates. This chore will add production-ready features for large-scale batch processing:

1. **Parallel Processing**: Multi-worker processing using ProcessPoolExecutor to leverage multiple CPU cores and reduce total processing time from 5-15 minutes to 2-5 minutes for 5,179 products
2. **Checkpoint/Resume**: State management to save progress periodically and resume from interruptions (Ctrl+C, crashes, network failures)
3. **Incremental Matching**: Smart detection of new/updated products to avoid re-processing unchanged data
4. **Real-time Progress**: Enhanced progress reporting with ETA, throughput metrics, and remaining time estimates

These features will enable reliable, efficient batch processing at scale, especially critical for:
- Production runs processing thousands of products
- CI/CD pipelines with time constraints
- Cost-sensitive LLM operations where interruptions waste money
- Iterative development where only changed products need reprocessing

## Relevant Files

### Existing Files to Modify

**`apps/database/batch_hybrid_matcher.py`** (400 lines)
- Current implementation: Sequential processing without state management
- Will add: Parallel execution, checkpoint/resume, incremental detection, progress reporting
- Key sections to modify:
  - Lines 193-283: `run_batch_matching()` function - add parallel processing and state management
  - Lines 76-114: `load_thaiwatsadu_products()` - extend to detect changed products
  - Lines 117-191: `transform_batch_results()` - keep as-is, already works correctly
  - Lines 285-399: `main()` - add new CLI arguments for resume, workers, incremental mode

**`apps/matching_state.py`** (273 lines)
- Current implementation: StateManager and MatchingState for fuzzy/LLM matching
- Will extend: Add support for 'hybrid' mode with vector/fuzzy/LLM scores
- Key additions:
  - Update `_validate_state()` to handle hybrid mode configuration
  - Add methods for incremental processing state tracking
  - Store last processing timestamp for incremental detection

**`apps/database/database_config.py`** (existing)
- Current: Contains hybrid matching configuration (weights, thresholds)
- Will add: Batch processing performance configuration:
  - `BATCH_PARALLEL_WORKERS` (default: 4)
  - `BATCH_CHECKPOINT_INTERVAL` (default: 100)
  - `BATCH_ENABLE_INCREMENTAL` (default: True)
  - `BATCH_INCREMENTAL_TTL` (default: 86400 seconds = 24 hours)

### Files to Reference for Patterns

**`apps/product_matcher.py`** (1,385 lines)
- Reference implementation for parallel processing with ProcessPoolExecutor (lines 941-1040)
- Pattern: `_find_matches_parallel()` with worker function `_process_single_product_worker()`
- Reference for checkpoint/resume integration (lines 692-750, 782-936)
- Pattern: `_check_and_load_resume_state()`, `_save_checkpoint()`, `_validate_resume_config()`

**`apps/matching_config.py`** (lines 159-166)
- Reference for STATE_CONFIG structure:
  - `enabled`, `checkpoint_interval`, `state_dir`, `auto_resume`, `keep_old_states`

### New Files

**`apps/database/incremental_tracker.py`** (NEW)
- Utility module for detecting changed/new products
- Functions:
  - `calculate_product_hash(product: Dict) -> str` - Generate content hash for change detection
  - `load_product_hashes(file_path: str) -> Dict[str, str]` - Load previous hashes
  - `save_product_hashes(hashes: Dict[str, str], file_path: str)` - Save current hashes
  - `detect_changed_products(current_products: List[Dict], hash_file: str) -> List[str]` - Return changed product keys
- Storage: `.matching_state/product_hashes_hybrid.json` - Map of product_key → hash

**`apps/database/progress_reporter.py`** (NEW)
- Real-time progress reporting with ETA calculation
- Class: `ProgressReporter`
  - Methods:
    - `__init__(total_items: int)` - Initialize with total count
    - `update(completed: int)` - Update progress
    - `get_eta() -> str` - Calculate and format ETA
    - `get_throughput() -> float` - Items per second
    - `print_progress()` - Print formatted progress line
  - Features: Moving average for throughput, ETA calculation, percentage complete

## Step by Step Tasks

### 1. Implement Incremental Tracking Module

- Create `apps/database/incremental_tracker.py` with docstring and imports
- Implement `calculate_product_hash()`:
  - Use `hashlib.sha256()` to hash product JSON (sorted keys, ensure_ascii=False)
  - Hash only relevant fields that affect matching: name, brand, model, category, description, dimensions, price
  - Return hex digest string (64 chars)
- Implement `load_product_hashes()`:
  - Read JSON file from state directory
  - Return dict mapping product_key → hash
  - Handle file not found (return empty dict for first run)
- Implement `save_product_hashes()`:
  - Write hashes dict to JSON file with indent=2
  - Use atomic write pattern (temp file + rename)
- Implement `detect_changed_products()`:
  - Load previous hashes
  - Calculate current hashes for all products
  - Compare hashes to find new/changed products
  - Return list of product_keys that need processing
  - Log statistics: total products, unchanged, changed, new
- Add comprehensive error handling and logging

### 2. Implement Progress Reporter Module

- Create `apps/database/progress_reporter.py` with docstring and imports
- Define `ProgressReporter` class:
  - Initialize with `total_items`, start time, completed count
  - Store last 10 update timestamps for moving average calculation
- Implement `update(completed: int)`:
  - Update completed count
  - Record timestamp for throughput calculation
  - Maintain sliding window of recent updates
- Implement `get_throughput()`:
  - Calculate items per second using recent timestamps
  - Use moving average over last 10 updates
  - Return float (items/second)
- Implement `get_eta()`:
  - Calculate remaining items
  - Divide by current throughput
  - Format as "HH:MM:SS" string
  - Handle edge cases (zero throughput, complete)
- Implement `print_progress()`:
  - Print formatted line: `Progress: [=====>    ] 45.2% (2,340/5,179) | 3.5 items/s | ETA: 00:13:24`
  - Use ANSI escape codes to overwrite same line (no spam)
  - Include percentage bar, count, throughput, ETA

### 3. Extend State Management for Hybrid Mode

- Edit `apps/matching_state.py`:
  - Update `_validate_state()` to accept `mode='hybrid'`
  - Add validation for hybrid-specific config fields:
    - `vector_weight`, `fuzzy_weight`, `llm_weight`
    - `min_confidence`, `limit_per_product`
  - Add new field to `MatchingState`: `last_processing_time` (ISO timestamp)
  - Add method `get_last_processing_time() -> Optional[datetime]`
  - Add method `set_last_processing_time(timestamp: datetime)`
- Update state file naming: `.matching_state_hybrid_*.json`
- Ensure state files are cleaned up after successful completion

### 4. Add Batch Processing Configuration

- Edit `apps/database/database_config.py`:
  - Add new section: `# Batch Processing Performance Configuration`
  - Add constants:
    ```python
    BATCH_PARALLEL_WORKERS = 4  # Number of parallel workers (set to CPU count)
    BATCH_CHECKPOINT_INTERVAL = 100  # Save checkpoint every N products
    BATCH_ENABLE_INCREMENTAL = True  # Enable incremental processing
    BATCH_INCREMENTAL_TTL = 86400  # Reprocess products older than 24 hours (seconds)
    BATCH_PROGRESS_UPDATE_INTERVAL = 10  # Update progress every N products
    ```
  - Add docstrings explaining each setting
  - Add comment about tuning workers based on database connection limits

### 5. Implement Parallel Worker Function

- Edit `apps/database/batch_hybrid_matcher.py`:
  - Add new function `_process_single_product_hybrid(args: Tuple) -> Optional[Tuple]`:
    - Unpack args: `(product_key, source_product, config_dict, product_id)`
    - Import HybridMatcher inside worker to avoid pickling issues
    - Create HybridMatcher instance with config from dict
    - Call `find_matches()` for single product
    - Transform result to expected format
    - Return `(result, product_id)` or `(None, product_id)` if no matches
  - Pattern matches `_process_single_product_worker()` from `product_matcher.py`
  - Handle both vector+fuzzy and hybrid-llm modes
  - Include proper error handling for database connection issues

### 6. Add Parallel Processing to Main Function

- Edit `run_batch_matching()` in `batch_hybrid_matcher.py`:
  - Add parameter: `parallel_workers: int = None`
  - Add parameter: `enable_resume: bool = True`
  - Add parameter: `force_resume: bool = False`
  - Add parameter: `enable_incremental: bool = True`
  - Initialize StateManager with mode='hybrid'
  - Check for existing state and offer resume (if enabled)
  - Load previous state if resuming:
    - Get `processed_product_ids` set
    - Get partial `results` list
    - Skip already processed products
  - Implement incremental mode:
    - If enabled and not resuming, detect changed products
    - Filter product_keys to only process changed/new products
    - Log: "Incremental mode: Processing X changed products (Y unchanged)"
  - Split execution into two paths:
    - Sequential mode: Process one at a time with state saving
    - Parallel mode: Use ProcessPoolExecutor with multiple workers
  - Add progress reporting every N products using ProgressReporter
  - Save checkpoints periodically (every 100 products)
  - Handle KeyboardInterrupt gracefully:
    - Save state before exiting
    - Print message: "Interrupted. Progress saved. Resume with --resume"
  - Clear state on successful completion (if configured)
  - Update product hashes at end (for incremental mode)

### 7. Implement Parallel Execution Logic

- Add method `_run_batch_parallel()` to `batch_hybrid_matcher.py`:
  - Get number of workers from config or parameter
  - Initialize ProgressReporter with total product count
  - Prepare worker arguments (filter out processed products)
  - Create ProcessPoolExecutor with max_workers
  - Submit all tasks and get futures
  - Use `as_completed()` to process results as they finish
  - Update progress reporter on each completion
  - Save checkpoint every N completions
  - Handle worker exceptions:
    - Log error with product_key
    - Continue processing other products
    - Save state on critical errors
  - Handle Ctrl+C:
    - Shutdown executor gracefully
    - Wait for current workers to finish
    - Save checkpoint state
    - Re-raise KeyboardInterrupt
  - Return results list

### 8. Implement Sequential Execution Logic

- Add method `_run_batch_sequential()` to `batch_hybrid_matcher.py`:
  - Initialize ProgressReporter with total product count
  - Initialize HybridMatcher once (reuse for all products)
  - Loop through products sequentially
  - Skip already processed products (for resume)
  - Update progress reporter every N products
  - Save checkpoint every N products
  - Handle exceptions:
    - Log error with product_key
    - Continue to next product
    - Save state on critical errors
  - Handle Ctrl+C:
    - Save checkpoint state
    - Re-raise KeyboardInterrupt
  - Return results list

### 9. Update CLI Arguments

- Edit `main()` in `batch_hybrid_matcher.py`:
  - Add argument: `--workers` (type=int, default=None) - Number of parallel workers (default: CPU count)
  - Add argument: `--sequential` (flag) - Force sequential processing (for debugging)
  - Add argument: `--resume` (flag) - Resume from previous checkpoint
  - Add argument: `--no-resume` (flag) - Start fresh, ignore checkpoints
  - Add argument: `--clear-state` (flag) - Clear all saved state and exit
  - Add argument: `--incremental` (flag, default=True) - Enable incremental processing
  - Add argument: `--no-incremental` (flag) - Process all products (disable incremental)
  - Add argument: `--checkpoint-interval` (type=int, default=100) - Products between checkpoints
  - Update help messages with clear descriptions
  - Add validation: `--resume` and `--no-resume` are mutually exclusive
  - Add validation: `--incremental` and `--no-incremental` are mutually exclusive
  - Add handler for `--clear-state`:
    - Initialize StateManager
    - Call `clear_state()`
    - Print count of deleted files
    - Exit with code 0

### 10. Add Progress Reporting Integration

- Edit `run_batch_matching()`:
  - Import and initialize ProgressReporter
  - Update progress on each product completion
  - Print progress line every N products (configurable)
  - Print final statistics:
    - Total time elapsed
    - Average throughput (products/second)
    - Total products processed
    - Total matches found
  - Clear progress line before printing final summary

### 11. Handle State File Management

- Ensure proper state file lifecycle:
  - Create state directory if not exists
  - Save state atomically (temp file + rename)
  - Load most recent state file for resume
  - Clear old state files on successful completion
  - Keep state files on error (for debugging)
- Add state file cleanup logic:
  - Delete states older than 7 days (configurable)
  - Prevent accumulation of old checkpoints
- Add validation:
  - Check state file version compatibility
  - Validate configuration matches (workers, mode, threshold)
  - Warn if config has changed significantly

### 12. Test Incremental Mode

- Create test products file with known changes
- Run initial batch:
  ```bash
  python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 50 --verbose
  ```
- Verify product hashes are saved to `.matching_state/product_hashes_hybrid.json`
- Modify one product in the input file (change name or price)
- Run incremental batch:
  ```bash
  python3 apps/database/batch_hybrid_matcher.py --mode hybrid --incremental --verbose
  ```
- Verify only 1 product is processed (the changed one)
- Check logs for: "Incremental mode: Processing 1 changed products (49 unchanged)"
- Verify output still contains all 50 products (merged with previous results)

### 13. Test Checkpoint/Resume Functionality

- Start batch processing with limited products:
  ```bash
  python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 200 --verbose
  ```
- Interrupt with Ctrl+C after ~100 products processed
- Verify checkpoint file created in `.matching_state/`
- Check checkpoint contains:
  - `progress`: products_processed = ~100
  - `processed_product_ids`: list of ~100 IDs
  - `results`: partial results list
- Resume processing:
  ```bash
  python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 200 --resume --verbose
  ```
- Verify it continues from product 101
- Verify final output contains all 200 products
- Verify no duplicates in results

### 14. Test Parallel Processing Performance

- Run sequential benchmark:
  ```bash
  time python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 100 --sequential --verbose
  ```
- Note execution time (e.g., 300 seconds)
- Run parallel benchmark with 4 workers:
  ```bash
  time python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 100 --workers 4 --verbose
  ```
- Note execution time (e.g., 90 seconds)
- Calculate speedup: sequential_time / parallel_time (expect 2.5-3.5x)
- Verify results are identical (same matches, same scores)
- Test with different worker counts (1, 2, 4, 8) and plot performance curve

### 15. Test Progress Reporting

- Run batch with progress reporting:
  ```bash
  python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 500 --workers 4 --verbose
  ```
- Verify progress line updates every 10 products
- Verify progress line shows:
  - Progress bar `[=====>    ]`
  - Percentage: `45.2%`
  - Count: `(226/500)`
  - Throughput: `3.5 items/s`
  - ETA: `00:13:24`
- Verify ETA accuracy (compare predicted vs actual completion time)
- Verify final summary includes total time and average throughput

### 16. Test Full Integration with All Features

- Run complete batch with all enhancements:
  ```bash
  python3 apps/database/batch_hybrid_matcher.py \
    --mode hybrid \
    --workers 4 \
    --incremental \
    --checkpoint-interval 100 \
    --verbose
  ```
- Verify all features work together:
  - Incremental detection skips unchanged products
  - Parallel processing with 4 workers
  - Progress reporting with ETA
  - Checkpoints saved every 100 products
- Test interruption and resume:
  - Interrupt mid-run with Ctrl+C
  - Verify checkpoint saved
  - Resume with `--resume` flag
  - Verify completion without reprocessing

### 17. Update Documentation

- Update `apps/database/batch_hybrid_matcher.py` docstring:
  - Add examples for new features (parallel, resume, incremental)
  - Document performance expectations (speedup, memory usage)
  - Document state file locations and cleanup
- Update `apps/docs/README_PRODUCT_MATCHER.md`:
  - Add section "Batch Processing Enhancements"
  - Document parallel processing configuration
  - Document checkpoint/resume workflow
  - Document incremental processing mode
  - Add performance benchmarks
- Update `CLAUDE.md`:
  - Add new commands to "Supabase Vector Matching" section
  - Document batch processing best practices

### 18. Add Error Recovery Tests

- Test database connection failure during batch:
  - Stop Supabase instance mid-run
  - Verify checkpoint is saved
  - Verify error message is clear
  - Restart Supabase and resume
- Test out-of-memory scenarios:
  - Run with very large batch (10k+ products)
  - Monitor memory usage
  - Verify checkpoints prevent data loss
- Test corrupted state file:
  - Manually corrupt checkpoint JSON
  - Verify graceful fallback to fresh start
  - Verify warning message is logged

## Validation Commands

Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/database/batch_hybrid_matcher.py` - Verify Python syntax
- `python3 -m py_compile apps/database/incremental_tracker.py` - Verify Python syntax
- `python3 -m py_compile apps/database/progress_reporter.py` - Verify Python syntax
- `python3 apps/database/batch_hybrid_matcher.py --help` - Verify new CLI arguments
- `python3 apps/database/batch_hybrid_matcher.py --max-products 10 --workers 2 --verbose --mode hybrid` - Test parallel mode
- `python3 apps/database/batch_hybrid_matcher.py --max-products 10 --sequential --verbose --mode hybrid` - Test sequential mode
- `python3 apps/database/batch_hybrid_matcher.py --incremental --max-products 20 --verbose --mode hybrid` - Test incremental mode
- `python3 apps/database/batch_hybrid_matcher.py --clear-state` - Test state cleanup
- `ls apps/output/.matching_state/` - Verify state files are created
- `python3 -c "import json; s = json.load(open(max(glob.glob('apps/output/.matching_state/.matching_state_hybrid_*.json')))); print(f\"State: {s['progress']['products_processed']}/{s['progress']['total_products']}\")` - Validate state structure
- `time python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 100 --workers 4` - Benchmark parallel
- `time python3 apps/database/batch_hybrid_matcher.py --mode hybrid --max-products 100 --sequential` - Benchmark sequential
- `pytest tests/integration/test_batch_processing.py -v` - Run integration tests (if created)

## Notes

### Performance Expectations

**Sequential Processing**:
- ~5-15 minutes for 5,179 products (vector search is bottleneck at 50-200ms per product)
- Memory usage: ~500MB for product data + results
- Single thread utilization: ~30% (waiting on database I/O)

**Parallel Processing (4 workers)**:
- ~2-5 minutes for 5,179 products (2.5-3.5x speedup)
- Memory usage: ~800MB (multiple matcher instances)
- Multi-thread utilization: ~80% (better I/O parallelization)
- Speedup limited by database connection pool (Supabase free tier: 15 connections)

**Incremental Processing**:
- First run: Full processing (5-15 minutes)
- Subsequent runs: Only changed products (typically <5% = 30 seconds)
- Hash calculation overhead: ~1 second for 5,179 products
- Ideal for: Daily updates, iterative development, CI/CD

### State File Management

**Checkpoint Frequency**:
- Too frequent (every 10): High I/O overhead, slower processing
- Too infrequent (every 1000): Large data loss on interruption
- Recommended: 100 products (~30 seconds of work)

**State File Size**:
- ~5KB per 100 products processed
- ~250KB for full 5,179 products
- Compressed: ~50KB (if gzip used)

**Cleanup Policy**:
- Delete on successful completion (default)
- Keep for debugging (use `--keep-old-states`)
- Auto-cleanup files older than 7 days

### Database Connection Pooling

**Supabase Free Tier Limits**:
- Max connections: 15
- Recommendation: Set workers ≤ 4 to avoid connection exhaustion
- Consider connection pooling for production

**Error Handling**:
- Connection timeout: Retry up to 3 times with exponential backoff
- Connection pool exhausted: Log warning and reduce workers
- Network failure: Save checkpoint and exit gracefully

### Incremental Processing Strategy

**Hash-based Detection**:
- Pro: Fast comparison (O(n) hash calculation)
- Pro: Detects any field change (price, description, dimensions)
- Con: No timestamp-based filtering (processes all changes, even old ones)

**Alternative: Timestamp-based**:
- Pro: Can filter by "updated since last run"
- Con: Requires `updated_at` field in products (not currently available)
- Future enhancement: Combine both approaches

### Progress Reporting Accuracy

**ETA Calculation**:
- Use moving average of last 10 completions
- Handles variable processing time (LLM calls are slower)
- More accurate after first 50-100 products processed
- Reset on resume (new throughput baseline)

**Throughput Variance**:
- Vector search: 5-10 products/second (fast)
- Fuzzy matching: 3-5 products/second (medium)
- LLM validation: 0.5-1 product/second (slow, API limited)

### Future Enhancements (Phase 2)

**Advanced Parallelization**:
- Ray or Dask for distributed processing across multiple machines
- GPU acceleration for CLIP image embeddings
- Async I/O for database queries (aiopg, asyncpg)

**Smarter Incremental Processing**:
- Delta-based: Only reprocess products with field changes affecting matching
- Dependency tracking: Reprocess if competitor products changed
- Timestamp-based: Process only products updated in last N hours

**Cost Optimization for LLM**:
- Budget-aware scheduling: Process high-confidence matches first
- Dynamic batching: Group similar products to reduce API calls
- Caching strategy: Persist LLM responses across runs

**Production Monitoring**:
- Prometheus metrics export (throughput, errors, latency)
- Grafana dashboard for real-time monitoring
- Alert on failures, slow processing, cost overruns
