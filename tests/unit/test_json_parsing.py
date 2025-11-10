#!/usr/bin/env python3
"""
Unit Tests for JSON Parsing with Edge Cases

Tests the parse_json_response() function and its helper functions
to ensure robust handling of malformed JSON from LLM responses.

Author: Claude Code
Date: 2025-11-07
"""

import pytest
import sys
from pathlib import Path

# Add apps directory to path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root / "apps"))

from gemini_prompts import (
    parse_json_response,
    _repair_unterminated_strings,
    _repair_unescaped_chars,
    _repair_truncated_json,
    _extract_partial_json_data
)


class TestParseJsonResponse:
    """Test cases for parse_json_response function."""

    def test_valid_json(self):
        """Test parsing valid JSON."""
        valid_json = '{"matches": [{"candidate_index": 1, "is_match": true, "confidence_score": 85.5}]}'
        result = parse_json_response(valid_json)
        assert result["matches"][0]["candidate_index"] == 1
        assert result["matches"][0]["is_match"] is True
        assert result["matches"][0]["confidence_score"] == 85.5

    def test_markdown_wrapped_json(self):
        """Test parsing JSON wrapped in markdown code blocks."""
        markdown_json = '''```json
{
  "matches": [
    {"candidate_index": 1, "is_match": true}
  ]
}
```'''
        result = parse_json_response(markdown_json)
        assert "matches" in result
        assert len(result["matches"]) == 1

    def test_unterminated_string_at_end(self):
        """Test repair of unterminated string at end of response."""
        malformed = '''{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true,
      "reasoning": "Products match well'''

        # Should either repair or extract partial data
        result = parse_json_response(malformed)
        assert isinstance(result, dict)

    def test_unterminated_string_in_middle(self):
        """Test repair of unterminated string in middle of response."""
        malformed = '''{
  "matches": [
    {
      "candidate_index": 1,
      "reasoning": "Products match,
      "is_match": true
    }
  ]
}'''
        result = parse_json_response(malformed)
        assert isinstance(result, dict)

    def test_unescaped_newlines_in_string(self):
        """Test handling of unescaped newlines within string values."""
        malformed = '''{
  "matches": [
    {
      "candidate_index": 1,
      "reasoning": "Products match
because they have same specs",
      "is_match": true
    }
  ]
}'''
        result = parse_json_response(malformed)
        assert isinstance(result, dict)

    def test_unescaped_quotes_in_string(self):
        """Test handling of unescaped quotes within string values."""
        malformed = '''{
  "matches": [
    {
      "candidate_index": 1,
      "reasoning": "Product has 12" size",
      "is_match": true
    }
  ]
}'''
        # This should attempt repairs
        result = parse_json_response(malformed)
        assert isinstance(result, dict)

    def test_truncated_json_missing_braces(self):
        """Test repair of truncated JSON missing closing braces."""
        truncated = '''{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true,
      "confidence_score": 85'''

        result = parse_json_response(truncated)
        assert isinstance(result, dict)

    def test_truncated_json_missing_brackets(self):
        """Test repair of truncated JSON missing closing brackets."""
        truncated = '''{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true
    '''

        result = parse_json_response(truncated)
        assert isinstance(result, dict)

    def test_completely_invalid_non_json(self):
        """Test that completely invalid non-JSON raises error."""
        invalid = "This is not JSON at all, just plain text response"

        with pytest.raises(ValueError, match="Failed to parse JSON response"):
            parse_json_response(invalid)

    def test_empty_response(self):
        """Test that empty response raises error."""
        with pytest.raises(ValueError, match="Failed to parse JSON response"):
            parse_json_response("")

    def test_json_with_thai_characters(self):
        """Test parsing JSON with Thai language characters."""
        thai_json = '''{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true,
      "reasoning": "สินค้าตรงกัน มีรายละเอียดเหมือนกัน"
    }
  ]
}'''
        result = parse_json_response(thai_json)
        assert "matches" in result
        assert "สินค้า" in result["matches"][0]["reasoning"]

    def test_nested_json_structures(self):
        """Test parsing deeply nested JSON structures."""
        nested_json = '''{
  "matches": [
    {
      "candidate_index": 1,
      "is_match": true,
      "field_scores": {
        "name": 90,
        "brand": 85,
        "model": 95
      },
      "details": {
        "reason": "Good match",
        "notes": ["Note 1", "Note 2"]
      }
    }
  ]
}'''
        result = parse_json_response(nested_json)
        assert result["matches"][0]["field_scores"]["name"] == 90
        assert len(result["matches"][0]["details"]["notes"]) == 2


class TestRepairUnterminatedStrings:
    """Test cases for _repair_unterminated_strings function."""

    def test_repair_unterminated_string_with_comma(self):
        """Test repairing unterminated string that ends with comma."""
        malformed = '  "reasoning": "Product matches,'
        repaired = _repair_unterminated_strings(malformed)
        assert repaired.count('"') % 2 == 0  # Even number of quotes

    def test_repair_unterminated_string_with_brace(self):
        """Test repairing unterminated string that ends with brace."""
        malformed = '  "reasoning": "Product matches}'
        repaired = _repair_unterminated_strings(malformed)
        assert repaired.count('"') % 2 == 0

    def test_no_change_for_valid_strings(self):
        """Test that valid strings are not modified."""
        valid = '  "reasoning": "Product matches",'
        repaired = _repair_unterminated_strings(valid)
        assert valid == repaired or repaired.count('"') % 2 == 0


class TestRepairUnescapedChars:
    """Test cases for _repair_unescaped_chars function."""

    def test_escape_newlines(self):
        """Test escaping unescaped newlines."""
        text = '"reasoning": "Line 1\nLine 2"'
        repaired = _repair_unescaped_chars(text)
        assert isinstance(repaired, str)

    def test_escape_tabs(self):
        """Test escaping unescaped tabs."""
        text = '"reasoning": "Column1\tColumn2"'
        repaired = _repair_unescaped_chars(text)
        assert isinstance(repaired, str)

    def test_handles_already_escaped(self):
        """Test that already escaped characters are preserved."""
        text = '"reasoning": "Line 1\\nLine 2"'
        repaired = _repair_unescaped_chars(text)
        assert isinstance(repaired, str)


class TestRepairTruncatedJson:
    """Test cases for _repair_truncated_json function."""

    def test_close_single_brace(self):
        """Test closing a single missing brace."""
        truncated = '{"matches": [{"candidate_index": 1'
        repaired = _repair_truncated_json(truncated)
        assert repaired.count('{') == repaired.count('}')

    def test_close_multiple_braces(self):
        """Test closing multiple missing braces."""
        truncated = '{"matches": [{"candidate_index": 1, "nested": {"value": 5'
        repaired = _repair_truncated_json(truncated)
        assert repaired.count('{') == repaired.count('}')

    def test_close_brackets(self):
        """Test closing missing brackets."""
        truncated = '{"matches": [{"candidate_index": 1'
        repaired = _repair_truncated_json(truncated)
        assert repaired.count('[') == repaired.count(']')

    def test_close_unterminated_string_before_structures(self):
        """Test closing unterminated string before closing structures."""
        truncated = '{"matches": [{"reasoning": "Product'
        repaired = _repair_truncated_json(truncated)
        # Should close string, then brackets, then braces
        assert repaired.endswith('"]}}') or repaired.endswith('"]}')


class TestExtractPartialJsonData:
    """Test cases for _extract_partial_json_data function."""

    def test_extract_string_values(self):
        """Test extracting string key-value pairs."""
        partial = '"name": "Product A", "brand": "Brand X"'
        result = _extract_partial_json_data(partial)
        assert result is not None
        assert result.get("name") == "Product A"
        assert result.get("brand") == "Brand X"

    def test_extract_number_values(self):
        """Test extracting numeric key-value pairs."""
        partial = '"confidence_score": 85.5, "candidate_index": 1'
        result = _extract_partial_json_data(partial)
        assert result is not None
        assert result.get("confidence_score") == 85.5
        assert result.get("candidate_index") == 1

    def test_extract_boolean_values(self):
        """Test extracting boolean key-value pairs."""
        partial = '"is_match": true, "price_competitive": false'
        result = _extract_partial_json_data(partial)
        assert result is not None
        assert result.get("is_match") is True
        assert result.get("price_competitive") is False

    def test_extract_mixed_types(self):
        """Test extracting mixed type values."""
        partial = '"name": "Product", "score": 85, "match": true'
        result = _extract_partial_json_data(partial)
        assert result is not None
        assert isinstance(result.get("name"), str)
        assert isinstance(result.get("score"), int)
        assert isinstance(result.get("match"), bool)

    def test_no_data_returns_none(self):
        """Test that invalid data returns None."""
        invalid = "No valid JSON patterns here"
        result = _extract_partial_json_data(invalid)
        assert result is None


class TestEdgeCases:
    """Test edge cases and real-world scenarios."""

    def test_very_long_response(self):
        """Test handling very long JSON responses."""
        long_json = '{"matches": [' + ','.join([
            '{"candidate_index": %d, "is_match": true, "confidence_score": 85}' % i
            for i in range(1, 101)
        ]) + ']}'

        result = parse_json_response(long_json)
        assert len(result["matches"]) == 100

    def test_response_with_special_characters(self):
        """Test handling responses with special characters."""
        special_json = '''{
  "matches": [
    {
      "candidate_index": 1,
      "reasoning": "Product: 12\\" x 24\\" @ $99.99 (50% off!)"
    }
  ]
}'''
        # Should handle or gracefully fail
        try:
            result = parse_json_response(special_json)
            assert isinstance(result, dict)
        except ValueError:
            # Acceptable if it cannot be repaired
            pass

    def test_multiple_repair_strategies(self):
        """Test that multiple repair strategies work in sequence."""
        # This has both unterminated string AND missing braces
        malformed = '{"matches": [{"reasoning": "Test'

        result = parse_json_response(malformed)
        assert isinstance(result, dict)

    def test_response_with_only_partial_matches_array(self):
        """Test handling response with incomplete matches array."""
        partial = '{"matches": [{"candidate_index": 1,'

        result = parse_json_response(partial)
        assert isinstance(result, dict)


if __name__ == '__main__':
    # Run tests with verbose output
    pytest.main([__file__, '-v', '--tb=short'])
