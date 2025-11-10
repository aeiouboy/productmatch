# Chore: Update LLM Model to Gemini 2.5 Flash Lite

## Metadata
adw_id: `a18eee83`
prompt: `change LLms model for product matching to google/gemini-2.5-flash-lite`

## Chore Description
Update the LLM product matching system to use Google's newer `google/gemini-2.5-flash-lite` model instead of the current `google/gemini-flash-1.5-8b`. This change affects the LLM-enhanced matching functionality that validates and re-scores product matches using AI.

The new model (Gemini 2.5 Flash Lite) offers:
- Improved performance and speed (lite version)
- Lower cost per API call
- Updated capabilities from the Gemini 2.5 generation
- Better accuracy for product matching tasks

## Relevant Files
Use these files to complete the chore:

- `apps/matching_config.py:122` - **PRIMARY**: Contains `LLM_CONFIG['model']` setting that needs to be updated from `google/gemini-flash-1.5-8b` to `google/gemini-2.5-flash-lite`
- `apps/llm_matcher.py:56` - Contains default model parameter in `LLMMatcher.__init__()` that should be updated for consistency
- `apps/llm_product_matcher.py:75` - References the model in help text, should be updated for documentation accuracy
- `apps/docs/gemini-integration-guide.md` - Documentation that may reference the model name and should be updated
- `CLAUDE.md:286` - Project documentation that references LLM matching and may need model name update
- `apps/openrouter_client.py` - Client implementation (review to ensure compatibility with new model)

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Update Primary Configuration
- Update `apps/matching_config.py:122` to change `'model': 'google/gemini-flash-1.5-8b'` to `'model': 'google/gemini-2.5-flash-lite'`
- Verify that the comment on line 119 still accurately describes the model (update if needed)
- Ensure no other references to the old model exist in this file

### 2. Update LLMMatcher Default Parameter
- Update `apps/llm_matcher.py:56` to change the default parameter `model: str = "google/gemini-flash-1.5-8b"` to `model: str = "google/gemini-2.5-flash-lite"`
- Update the docstring in the same file (around lines 70-71) if it mentions the specific model name
- Update module docstring (lines 3-4) if it specifically mentions "Gemini Flash 2.5" or the old model

### 3. Update CLI Help Text and Documentation
- Update `apps/llm_product_matcher.py:75` in the argument parser help text to reference the new model
- Review and update the module docstring (lines 3-5) if it mentions the specific model
- Update `apps/docs/gemini-integration-guide.md` with the new model name in all relevant sections

### 4. Update Project Documentation
- Update `CLAUDE.md` if it contains references to the specific Gemini model being used
- Search for any other documentation files that might reference the old model name

### 5. Verify OpenRouter Client Compatibility
- Review `apps/openrouter_client.py` to ensure it doesn't have any hardcoded model-specific logic
- Confirm that the client will work with the new model identifier without code changes

### 6. Test Configuration Loading
- Run `python3 apps/matching_config.py` to validate configuration and ensure no errors
- Verify that `LLM_CONFIG['model']` returns the correct new model name

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 apps/matching_config.py` - Validate configuration loads correctly without errors
- `python3 -m py_compile apps/matching_config.py apps/llm_matcher.py apps/llm_product_matcher.py` - Verify Python syntax is correct
- `grep -r "gemini-flash-1.5-8b" apps/ docs/ *.md` - Ensure no references to old model remain
- `grep -r "gemini-2.5-flash-lite" apps/matching_config.py apps/llm_matcher.py` - Verify new model is referenced in key files
- `python3 apps/llm_product_matcher.py --help` - Check that help text displays correctly with new model info

## Notes
- The model change should be backward compatible as both models use the same OpenRouter API interface
- This is a configuration-only change; no algorithmic changes are required
- The change affects LLM-enhanced matching but does not impact standard fuzzy matching
- Consider testing with a small dataset after implementation to verify the new model works correctly
- The new "lite" model may have slightly different token costs - monitor initial runs to verify cost expectations
