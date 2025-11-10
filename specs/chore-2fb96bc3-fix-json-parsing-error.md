# Chore: Fix LLM JSON Parsing Error - Unterminated String Handling

## Metadata
adw_id: `2fb96bc3`
prompt: `resolve: error come during call llm: ERROR:llm_matcher:LLM API call failed: Failed to parse JSON response: Unterminated string starting at: line 139 column 9 (char 5915)`

## Chore Description
The LLM matcher is failing when parsing JSON responses from the Gemini API due to unterminated strings in the response. The error occurs at line 139, character 5915, indicating that the LLM is returning malformed JSON with an unterminated string literal. This causes the entire matching process to fail and fall back to fuzzy matching.

The root cause is that the `parse_json_response()` function in `apps/gemini_prompts.py` doesn't handle cases where:
1. The LLM response contains unterminated strings (missing closing quotes)
2. The JSON contains unescaped special characters or newlines within string values
3. The response is truncated mid-string due to token limits
4. The LLM generates partially complete JSON

## Relevant Files
- `apps/gemini_prompts.py` - Contains `parse_json_response()` function that needs robust error handling (lines 372-410)
- `apps/llm_matcher.py` - Calls `parse_json_response()` and needs better error handling for malformed responses (line 341)
- `apps/openrouter_client.py` - Returns raw JSON responses that may be malformed (line 209)

### New Files
- `tests/unit/test_json_parsing.py` - Unit tests for JSON parsing with edge cases

## Step by Step Tasks
IMPORTANT: Execute every step in order, top to bottom.

### 1. Add Robust JSON Repair Logic
- Enhance `parse_json_response()` in `apps/gemini_prompts.py` to handle unterminated strings
- Add logic to detect and repair unterminated strings by adding closing quotes
- Add logic to handle unescaped newlines and special characters within strings
- Add logic to handle truncated JSON by attempting to close all open structures
- Add fallback to extract partial data from malformed JSON using regex patterns

### 2. Improve Error Handling in LLM Matcher
- Update `_score_with_llm()` in `apps/llm_matcher.py` to catch JSON parsing errors specifically
- Add detailed logging for parsing failures with the raw response text (first 1000 chars)
- Implement graceful degradation when JSON parsing fails (return fuzzy scores)
- Add retry logic with modified prompts if parsing fails repeatedly
- Track parsing failure statistics in `self.stats`

### 3. Add Response Validation Before Parsing
- Add response validation in `openrouter_client.py` after receiving API response
- Check for minimum response length and valid JSON structure markers
- Log warnings for suspiciously short or long responses
- Add max_tokens validation to ensure responses aren't being truncated

### 4. Add Comprehensive Unit Tests
- Create `tests/unit/test_json_parsing.py` with test cases for:
  - Unterminated string at end of response
  - Unterminated string in middle of response
  - Unescaped newlines within string values
  - Unescaped quotes within string values
  - Truncated JSON (missing closing braces)
  - Valid JSON (baseline test)
  - Markdown-wrapped JSON (existing functionality)
  - Completely invalid non-JSON responses

### 5. Add Configuration for Max Tokens
- Update `apps/matching_config.py` to add LLM response configuration
- Set appropriate `max_tokens` values to prevent truncation (recommend 3000+ for product matching)
- Document recommended token limits for different prompt types

### 6. Validate Fixes with Real Data
- Run the LLM matcher on a small sample (10 products) with verbose logging
- Check that JSON parsing errors are caught and handled gracefully
- Verify that statistics track parsing failures
- Ensure fallback to fuzzy matching works correctly when LLM fails

## Validation Commands
Execute these commands to validate the chore is complete:

- `python3 -m py_compile apps/gemini_prompts.py` - Verify syntax of updated file
- `python3 -m py_compile apps/llm_matcher.py` - Verify syntax of updated file
- `pytest tests/unit/test_json_parsing.py -v` - Run unit tests for JSON parsing
- `python3 -c "from apps.gemini_prompts import parse_json_response; print('Import successful')"` - Test import
- `python3 apps/llm_product_matcher.py --max-cost 0.1 --verbose 2>&1 | grep -i "json\|parse\|error"` - Test with small sample and check for parsing errors

## Notes
- The error happens during actual LLM API calls, so the fix must handle real-world malformed responses
- Priority is graceful degradation - never let a parsing error crash the entire matching process
- The cache may contain malformed responses, so consider adding cache validation or clearing corrupt cache entries
- Consider adding a response length check before attempting to parse (very short responses are likely errors)
- The current implementation only tries basic cleanup (removing markdown blocks) before parsing
- Thai language characters in JSON strings should be properly handled with ensure_ascii=False
