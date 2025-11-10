# Chore: Fix Vector Search Multi-modal CLI Arguments

## Metadata
adw_id: `2e7acd89`
prompt: `resolve: Vector search failed: can't multiply sequence by non-int of type 'str'`

## Chore Description

The error "Vector search failed: can't multiply sequence by non-int of type 'str'" occurs because the `vector_search.py` CLI is missing implementation for multi-modal search arguments (`--multimodal`, `--text-weight`, `--image-weight`, `--image-url`) that are documented in CLAUDE.md but not actually implemented in the argparse configuration.

The documentation (CLAUDE.md lines 100-119) describes CLI commands for:
1. Image-based vector search (`--image-url`)
2. Multi-modal search (`--multimodal` flag)
3. Custom weight parameters (`--text-weight`, `--image-weight`)

However, the `main()` function in `apps/database/vector_search.py` (lines 479-573) only implements basic text and product-key search, without support for these advanced features.

This results in:
- Missing CLI arguments causing the documented commands to fail
- No way to invoke multi-modal or image-based search from CLI
- Documentation-code mismatch

## Relevant Files

- **apps/database/vector_search.py** (lines 479-573) - Main CLI entry point that needs new argparse arguments and logic to handle multi-modal/image search
- **apps/database/vector_search.py** (lines 235-313) - `find_similar_by_image()` method exists but not exposed via CLI
- **apps/database/vector_search.py** (lines 315-446) - `find_similar_multimodal()` method exists but not exposed via CLI
- **apps/database/database_config.py** (lines 68-71) - Configuration defaults for multimodal weights
- **CLAUDE.md** (lines 95-124) - Documentation with incorrect CLI examples that need to work

### New Files
None - this is a bug fix to existing CLI functionality.

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Missing CLI Arguments to argparse
- Add `--image-url` argument (type=str) for image-based search
- Add `--multimodal` argument (action='store_true') to enable multi-modal search mode
- Add `--text-weight` argument (type=float) for multi-modal text embedding weight
- Add `--image-weight` argument (type=float) for multi-modal image embedding weight
- Add help text for each new argument referencing the DatabaseConfig defaults

### 2. Add Input Validation Logic
- Ensure `--multimodal` cannot be used with `--image-url` (mutually exclusive modes)
- Ensure `--multimodal` requires `--product-key` (cannot use with `--query`)
- Ensure `--image-url` cannot be used with `--query` or `--product-key`
- Ensure `--text-weight` and `--image-weight` are only valid with `--multimodal` flag
- Add validation that weights are in valid range (0.0-1.0) if provided
- Update the existing validation logic (line 524-525) to handle new argument combinations

### 3. Implement Multi-modal Search Logic
- Add conditional branch to handle `--multimodal` flag
- Call `search.find_similar_multimodal()` with appropriate parameters
- Pass `text_weight` and `image_weight` from args if provided, otherwise use None (defaults to config)
- Pass `limit` and `min_similarity` parameters consistently
- Ensure results are returned in same format as other search methods

### 4. Implement Image-based Search Logic
- Add conditional branch to handle `--image-url` flag
- Call `search.find_similar_by_image()` with the provided image URL
- Pass `limit` and `min_similarity` parameters
- Handle case where image embeddings are disabled (DatabaseConfig.ENABLE_IMAGE_EMBEDDINGS = False)
- Ensure results display format includes `image_similarity` score

### 5. Update Results Display for Multi-modal Output
- Check if result has `multimodal_score` and display it prominently
- Display `text_similarity` and `image_similarity` breakdown for multi-modal results
- Display `image_similarity` for image-only search results
- Maintain backward compatibility with existing result display (similarity score)
- Add appropriate labels to distinguish search mode in output header

### 6. Test All CLI Argument Combinations
- Test basic text search: `--query "test"` (existing functionality)
- Test basic product search: `--product-key "key123"` (existing functionality)
- Test image search: `--image-url "https://example.com/img.jpg"`
- Test multi-modal search: `--product-key "key123" --multimodal`
- Test multi-modal with weights: `--product-key "key123" --multimodal --text-weight 0.6 --image-weight 0.4`
- Test validation errors for invalid combinations
- Verify error messages are clear and helpful

### 7. Verify CLAUDE.md Documentation Accuracy
- Manually test each command example from CLAUDE.md lines 95-124
- Ensure all documented commands now work without errors
- Update documentation if any discrepancies are found between documented behavior and actual implementation
- Add note about what to do if image embeddings are disabled

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/database/vector_search.py` - Verify Python syntax
- `python3 apps/database/vector_search.py --help` - Verify all new arguments appear in help text
- `python3 apps/database/vector_search.py --query "คีมล๊อค" --limit 5` - Test basic query (existing functionality)
- `python3 apps/database/vector_search.py --product-key "thaiwatsadu_12345" --multimodal --limit 5` - Test multimodal mode
- `python3 apps/database/vector_search.py --multimodal --query "test" 2>&1 | grep -i error` - Verify validation catches invalid combinations
- `python3 apps/database/vector_search.py --text-weight 0.6 2>&1 | grep -i error` - Verify weights require --multimodal flag

## Notes

**Root Cause**: The multi-modal search functionality was implemented in the VectorSearch class methods but never exposed through the CLI interface. The documentation was written assuming the CLI would support these features, creating a documentation-code gap.

**Type Safety Consideration**: The error message "can't multiply sequence by non-int of type 'str'" would only occur if weights were somehow passed as strings. With proper argparse `type=float` declaration, this should be prevented at the parsing stage.

**Feature Flag**: The implementation should respect `DatabaseConfig.ENABLE_IMAGE_EMBEDDINGS` and provide clear error messages when image-based features are requested but disabled.

**Backward Compatibility**: All existing CLI functionality (`--query`, `--product-key`, `--limit`, `--min-similarity`, filters) must continue to work exactly as before.
