# Chore: Implement Resume Feature for Product Matching

## Metadata
adw_id: `6c729545`
prompt: `implement resume feature when product matching fail or accident stop user can resume`

## Chore Description
Implement a robust resume/checkpoint system for product matching that allows users to continue matching from where they left off if the process fails or is accidentally stopped. This feature will:

1. Periodically save matching progress to a state file
2. Detect existing state files and offer to resume
3. Support both fuzzy and LLM matching modes
4. Track which products have been processed
5. Merge results from resumed sessions
6. Clean up state files after successful completion

## Relevant Files
Use these files to complete the chore:

- `apps/product_matcher.py` - Main fuzzy matching engine (lines 608-784: find_matches methods)
- `apps/llm_matcher.py` - LLM-enhanced matching engine (lines 439-527: find_matches method)
- `apps/llm_product_matcher.py` - CLI for LLM matching (lines 48-185: main function)
- `apps/matching_config.py` - Configuration (lines 91-109: OUTPUT_PATHS and PERFORMANCE settings)

### New Files

- `apps/matching_state.py` - State management module for checkpointing
- `apps/output/.matching_state/` - Directory for storing state files (gitignored)

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Create State Management Module
- Create `apps/matching_state.py` with the following components:
  - `MatchingState` dataclass to store checkpoint data (products_processed, results, config, timestamp, mode)
  - `StateManager` class with methods: `save_state()`, `load_state()`, `clear_state()`, `has_state()`
  - Support for both fuzzy and LLM matching modes
  - JSON serialization/deserialization
  - Atomic file writes to prevent corruption
  - State file naming: `.matching_state_{mode}_{timestamp}.json`

### 2. Update Configuration
- Add state management settings to `apps/matching_config.py`:
  - `STATE_CONFIG` dictionary with: `enabled`, `checkpoint_interval`, `state_dir`, `auto_resume`, `keep_old_states`
  - Default checkpoint interval: 100 products
  - State directory: `apps/output/.matching_state/`
  - Auto-resume: prompt user by default

### 3. Integrate Resume into Fuzzy Matcher
- Modify `ProductMatcher.find_matches()` in `apps/product_matcher.py`:
  - Check for existing state at start
  - Load previous results if resuming
  - Save checkpoint every N products (configurable)
  - Handle both sequential and parallel processing modes
  - Skip already-processed products
  - Merge new results with loaded results
  - Clean up state file on successful completion
  - Ensure state is saved on exception/interruption

### 4. Integrate Resume into LLM Matcher
- Modify `LLMMatcher.find_matches()` in `apps/llm_matcher.py`:
  - Check for existing state at start
  - Load previous results and statistics if resuming
  - Save checkpoint every N products
  - Track LLM API usage across resume sessions
  - Restore cost tracking from saved state
  - Skip already-processed products
  - Merge new results with loaded results
  - Clean up state file on successful completion
  - Handle cache state across resumes

### 5. Update CLI for Resume Support
- Modify `apps/product_matcher.py` main function:
  - Add `--resume` flag to force resume
  - Add `--no-resume` flag to start fresh
  - Add `--clear-state` flag to remove old state
  - Prompt user if state exists (unless flags specified)
  - Display progress: "Resuming from product X/Y"

- Modify `apps/llm_product_matcher.py` main function:
  - Add same resume flags
  - Display cost info from previous session if resuming
  - Warn if resuming with different config

### 6. Add Error Handling and Recovery
- Add try-catch blocks in find_matches methods:
  - Catch KeyboardInterrupt (Ctrl+C) → save state and exit gracefully
  - Catch exceptions → save state before re-raising
  - Add cleanup handlers for parallel processing failures
  - Log state save operations
  - Validate loaded state (check version, mode, config compatibility)

### 7. Update .gitignore
- Add `apps/output/.matching_state/` to `.gitignore`
- Ensure state files are not committed to git

### 8. Write Unit Tests
- Create `tests/unit/test_matching_state.py`:
  - Test state save/load functionality
  - Test state file naming and directory creation
  - Test atomic writes and corruption handling
  - Test resume detection
  - Test state cleanup
  - Test state validation

### 9. Write Integration Tests
- Create `tests/integration/test_resume_feature.py`:
  - Test fuzzy matcher resume with sample products
  - Test LLM matcher resume with sample products
  - Test resume after simulated failure
  - Test resume with different configurations
  - Test parallel processing resume
  - Test state merging logic

### 10. Update Documentation
- Update `apps/docs/README_PRODUCT_MATCHER.md`:
  - Add section "Resume Feature" explaining the functionality
  - Document CLI flags: `--resume`, `--no-resume`, `--clear-state`
  - Document state file format
  - Document checkpoint interval configuration
  - Add troubleshooting for resume issues

- Update `CLAUDE.md`:
  - Add resume feature examples to "Running the Application" section
  - Document state management configuration options

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/matching_state.py` - Verify state module compiles
- `python3 -m py_compile apps/product_matcher.py` - Verify matcher compiles
- `python3 -m py_compile apps/llm_matcher.py` - Verify LLM matcher compiles
- `pytest tests/unit/test_matching_state.py -v` - Run state management unit tests
- `pytest tests/integration/test_resume_feature.py -v` - Run resume integration tests
- `python3 apps/product_matcher.py --help` - Verify CLI flags are present
- `python3 apps/llm_product_matcher.py --help` - Verify CLI flags are present
- `python3 apps/product_matcher.py --clear-state` - Test state cleanup
- Manual test: Run matching, interrupt with Ctrl+C, verify state saved, resume and verify completion

## Notes

**State File Structure:**
```json
{
  "version": "1.0",
  "mode": "fuzzy|llm|hybrid",
  "timestamp": "2025-11-07T10:30:00",
  "config": {
    "threshold": 50.0,
    "retailers": ["HomePro", "DoHome"],
    "parallel_processing": true
  },
  "progress": {
    "products_processed": 1500,
    "total_products": 5179,
    "products_with_matches": 450
  },
  "processed_product_ids": ["TW001", "TW002", ...],
  "results": [...],
  "llm_stats": {...},
  "api_usage": {...}
}
```

**Implementation Considerations:**
- State files should use atomic writes (write to temp, then rename) to prevent corruption
- State should include product IDs to track what's been processed
- Resume should validate that config hasn't changed significantly (warn user if it has)
- Parallel processing resume requires careful handling of partial batches
- LLM resume must restore API cost tracking to avoid exceeding limits
- Cache directory should be preserved across resumes for LLM mode
- Consider edge case: user changes threshold mid-resume (should start fresh)
- Progress reporting should show: "Resuming: 1500/5179 already processed"
