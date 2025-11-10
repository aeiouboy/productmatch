# Structure Guidelines for Agents and Developers

## Core Principle

**Every file, script, test, and document MUST follow the established project structure.**

When agents write code, they MUST ensure proper organization, documentation, and testing. This document provides mandatory guidelines for maintaining a well-structured codebase.

## Guidelines by Category

### 1. Writing Scripts (`scripts/`)

#### Location Rules
- All automation scripts → `scripts/`
- Workflow execution → `scripts/run_*.sh`
- Setup/initialization → `scripts/setup_*.sh`
- Utility functions → `scripts/utils/`

#### Script Standards

**File Header (MANDATORY)**
```bash
#!/bin/bash
# Script: script_name.sh
# Purpose: Brief description of what this script does
# Usage: ./script_name.sh [arguments]
# Dependencies: List any required tools or environment variables
# Author: Agent/Human name
# Date: YYYY-MM-DD

set -euo pipefail  # Exit on error, undefined vars, pipe failures
```

**Structure**
```bash
# 1. Constants and configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

# 2. Helper functions
function print_usage() {
    echo "Usage: $0 [options]"
    echo "Options:"
    echo "  -h, --help    Show this help message"
}

function log_info() {
    echo "[INFO] $1"
}

function log_error() {
    echo "[ERROR] $1" >&2
}

# 3. Argument parsing
while [[ $# -gt 0 ]]; do
    case $1 in
        -h|--help)
            print_usage
            exit 0
            ;;
        *)
            log_error "Unknown option: $1"
            print_usage
            exit 1
            ;;
    esac
    shift
done

# 4. Main logic
function main() {
    log_info "Starting script..."
    # Implementation here
    log_info "Script completed successfully"
}

# 5. Execute
main
```

**Best Practices**
- ✅ Use `set -euo pipefail` for error handling
- ✅ Include usage documentation in header
- ✅ Provide helpful error messages
- ✅ Make scripts idempotent (safe to run multiple times)
- ✅ Log important steps with timestamps
- ✅ Exit with appropriate codes (0=success, non-zero=error)
- ❌ Never hardcode sensitive data (use `.env` or arguments)
- ❌ Never ignore errors silently

#### Example: Good Script
```bash
#!/bin/bash
# Script: run_tests.sh
# Purpose: Run test suite with coverage reporting
# Usage: ./run_tests.sh [unit|integration|e2e|all]
# Dependencies: pytest, pytest-cov
# Author: ADW Agent
# Date: 2025-11-07

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
TEST_TYPE="${1:-all}"

function run_tests() {
    cd "$PROJECT_ROOT"

    case $TEST_TYPE in
        unit)
            echo "[INFO] Running unit tests..."
            pytest tests/unit/ -v --cov=apps --cov-report=html
            ;;
        integration)
            echo "[INFO] Running integration tests..."
            pytest tests/integration/ -v
            ;;
        e2e)
            echo "[INFO] Running end-to-end tests..."
            pytest tests/e2e/ -v
            ;;
        all)
            echo "[INFO] Running all tests..."
            pytest tests/ -v --cov=apps --cov-report=html
            ;;
        *)
            echo "[ERROR] Invalid test type: $TEST_TYPE"
            echo "Usage: $0 [unit|integration|e2e|all]"
            exit 1
            ;;
    esac
}

run_tests
echo "[SUCCESS] Tests completed!"
```

### 2. Writing Tests (`tests/`)

#### Test Organization

```
tests/
├── unit/                    # Fast, isolated tests (< 1s each)
│   ├── test_matcher.py
│   └── test_config.py
├── integration/             # Multi-component tests (< 10s each)
│   ├── test_llm_workflow.py
│   └── test_report_generation.py
├── e2e/                     # Full system tests (< 60s each)
│   └── test_complete_workflow.py
├── fixtures/                # Shared test data
│   ├── sample_products.json
│   └── expected_matches.json
├── conftest.py             # Pytest configuration
└── README.md               # Testing documentation
```

#### Test File Standards

**File Header**
```python
"""
Test module for [component/feature name].

This module tests [brief description of what is being tested].

Test Categories:
- Unit tests for [specific functions/classes]
- Edge cases: [list notable edge cases]
- Error handling: [list error scenarios]

Requirements:
- pytest >= 7.0.0
- Any other dependencies

Author: [Agent/Human name]
Date: YYYY-MM-DD
"""

import pytest
from typing import Any, Dict, List
```

**Test Structure**
```python
# 1. Fixtures (if needed)
@pytest.fixture
def sample_data():
    """Provide sample test data."""
    return {
        "key": "value"
    }

# 2. Test class (optional, for grouping)
class TestFeatureName:
    """Test suite for FeatureName functionality."""

    def test_basic_functionality(self, sample_data):
        """
        Test basic functionality works correctly.

        Given: [preconditions]
        When: [action being tested]
        Then: [expected outcome]
        """
        # Arrange
        expected = "value"

        # Act
        result = function_under_test(sample_data)

        # Assert
        assert result == expected

    def test_edge_case_empty_input(self):
        """Test handling of empty input."""
        with pytest.raises(ValueError, match="Input cannot be empty"):
            function_under_test("")

    def test_error_handling(self):
        """Test proper error handling for invalid input."""
        # Test implementation
        pass

# 3. Parametrized tests (for multiple scenarios)
@pytest.mark.parametrize("input_val,expected", [
    ("case1", "result1"),
    ("case2", "result2"),
    ("case3", "result3"),
])
def test_multiple_scenarios(input_val, expected):
    """Test function with multiple input scenarios."""
    assert function_under_test(input_val) == expected
```

**Test Best Practices**
- ✅ One test file per module: `test_module_name.py`
- ✅ Use descriptive test names: `test_feature_under_specific_condition`
- ✅ Include docstrings explaining what is tested
- ✅ Follow Arrange-Act-Assert pattern
- ✅ Use fixtures for common setup
- ✅ Test both success and failure cases
- ✅ Use `pytest.mark` for categorization
- ✅ Keep tests independent and idempotent
- ❌ No hard-coded paths (use `pytest.fixture` or `conftest.py`)
- ❌ No tests that depend on external services without mocks
- ❌ No slow tests in unit test suite

#### Example: conftest.py
```python
"""
Pytest configuration and shared fixtures.

This module provides common test fixtures and configuration
for all test suites.
"""

import pytest
import json
from pathlib import Path

# Project root
PROJECT_ROOT = Path(__file__).parent.parent

@pytest.fixture
def project_root():
    """Provide project root directory."""
    return PROJECT_ROOT

@pytest.fixture
def sample_products():
    """Load sample product data for testing."""
    fixture_path = PROJECT_ROOT / "tests" / "fixtures" / "sample_products.json"
    with open(fixture_path, "r", encoding="utf-8") as f:
        return json.load(f)

@pytest.fixture
def temp_output_dir(tmp_path):
    """Provide temporary directory for test outputs."""
    output_dir = tmp_path / "output"
    output_dir.mkdir()
    return output_dir

# Pytest configuration
def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "slow: mark test as slow running")
    config.addinivalue_line("markers", "integration: mark test as integration test")
    config.addinivalue_line("markers", "e2e: mark test as end-to-end test")
```

### 3. Writing Documentation (`docs/`)

#### Documentation Types

| Type | Location | Purpose |
|------|----------|---------|
| Project guides | `docs/*.md` | High-level documentation |
| API documentation | `docs/API_GUIDE.md` | API reference |
| Implementation reports | `docs/*_REPORT.md` | Feature implementation details |
| Templates | `docs/templates/` | Standard file templates |
| Application docs | `apps/docs/` | App-specific documentation |

#### Document Standards

**File Header**
```markdown
# Document Title

**Status:** [Draft | In Review | Approved | Deprecated]
**Last Updated:** YYYY-MM-DD
**Author:** [Agent/Human name]

## Overview

Brief description of what this document covers (2-3 sentences).

## Table of Contents

- [Section 1](#section-1)
- [Section 2](#section-2)
```

**Structure for Implementation Reports**
```markdown
# [Feature Name] Implementation Report

**Status:** Completed
**Date:** YYYY-MM-DD
**Author:** ADW Agent
**Related Spec:** specs/chore-XXX-feature-name.md

## Executive Summary

Brief overview of what was implemented and why.

## Implementation Details

### Architecture Changes
- List structural changes
- New modules/files created
- Modified components

### Key Components

#### Component 1: [Name]
**Location:** `path/to/file.py:123`
**Purpose:** What it does
**Implementation:**
```python
# Code example
```

#### Component 2: [Name]
...

### Technical Decisions

1. **Decision:** [What was decided]
   - **Rationale:** Why this approach
   - **Alternatives considered:** Other options
   - **Trade-offs:** Pros and cons

### Dependencies

- New dependencies added
- Version requirements
- Configuration changes

## Testing

### Test Coverage
- Unit tests: [X files, Y tests]
- Integration tests: [X files, Y tests]
- Manual testing performed

### Test Results
```
[Paste test results]
```

## Usage Examples

### Basic Usage
```python
# Code example
```

### Advanced Usage
```python
# Code example
```

## Performance Considerations

- Performance metrics
- Optimization opportunities
- Known limitations

## Future Improvements

- [ ] Improvement 1
- [ ] Improvement 2

## References

- Related documentation
- External resources
- Spec files
```

### 4. Writing Application Code (`apps/`)

#### Module Structure

```python
"""
Module: module_name.py
Purpose: Brief description of module purpose

This module provides [functionality description].

Key Components:
- ClassName: [description]
- function_name: [description]

Dependencies:
- dependency1: For [purpose]
- dependency2: For [purpose]

Author: [Name]
Date: YYYY-MM-DD
"""

# 1. Standard library imports
import json
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional

# 2. Third-party imports
import anthropic
from dotenv import load_dotenv

# 3. Local imports
from apps.matching_config import MatchingConfig

# 4. Constants
DEFAULT_THRESHOLD = 0.85
MAX_RETRIES = 3

# 5. Logger setup
logger = logging.getLogger(__name__)

# 6. Classes and functions
class FeatureName:
    """
    Brief class description.

    This class handles [specific responsibility].

    Attributes:
        attr1 (type): Description
        attr2 (type): Description

    Example:
        >>> feature = FeatureName()
        >>> result = feature.process()
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize FeatureName.

        Args:
            config: Configuration dictionary containing [keys]

        Raises:
            ValueError: If config is invalid
        """
        self.config = config
        self._validate_config()

    def _validate_config(self) -> None:
        """Validate configuration parameters."""
        required_keys = ["key1", "key2"]
        for key in required_keys:
            if key not in self.config:
                raise ValueError(f"Missing required config key: {key}")

    def process(self, data: List[Dict]) -> Dict[str, Any]:
        """
        Process input data and return results.

        Args:
            data: List of data items to process

        Returns:
            Dictionary containing processed results

        Raises:
            ProcessingError: If processing fails

        Example:
            >>> result = feature.process([{"id": 1}])
            >>> print(result["status"])
            "success"
        """
        try:
            # Implementation
            return {"status": "success"}
        except Exception as e:
            logger.error(f"Processing failed: {e}")
            raise


def utility_function(param: str) -> str:
    """
    Brief function description.

    Args:
        param: Description of parameter

    Returns:
        Description of return value

    Example:
        >>> result = utility_function("input")
        >>> print(result)
        "output"
    """
    return f"processed_{param}"
```

**Code Best Practices**
- ✅ Type hints for all functions
- ✅ Docstrings for all public functions/classes
- ✅ Clear error messages
- ✅ Logging for important operations
- ✅ Configuration via files/environment variables
- ✅ Defensive programming (validate inputs)
- ❌ No hardcoded credentials or API keys
- ❌ No print statements (use logging)
- ❌ No overly complex functions (max 50 lines)

### 5. Writing Agent Workflows (`adws/`)

#### Workflow Standards

**File naming:** `adw_action_description.py`
**Format:** uv single-file script

```python
#!/usr/bin/env python3
"""
ADW: [Workflow Name]
Purpose: [Brief description]

This workflow orchestrates [description of what the workflow does].

Phases:
1. [Phase 1 name]: [description]
2. [Phase 2 name]: [description]

Usage:
    python adws/adw_workflow_name.py

Environment Variables:
    ANTHROPIC_API_KEY: Claude API key

Author: ADW Agent
Date: YYYY-MM-DD
"""

# /// script
# dependencies = [
#     "anthropic",
#     "python-dotenv",
# ]
# ///

import os
import sys
from pathlib import Path
from typing import Dict, Any

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from adws.adw_modules.agent import execute_agent


def main():
    """Execute workflow."""
    print("[ADW] Starting workflow: [Name]")

    # Phase 1: [Description]
    print("[ADW] Phase 1: [Name]")
    phase1_result = execute_agent(
        agent_name="phase1",
        prompt_file="prompts/phase1.txt",
        output_dir=PROJECT_ROOT / "agents" / "workflow_id" / "phase1"
    )

    if phase1_result["status"] != "success":
        print(f"[ERROR] Phase 1 failed: {phase1_result['error']}")
        sys.exit(1)

    # Phase 2: [Description]
    print("[ADW] Phase 2: [Name]")
    # Implementation

    print("[ADW] Workflow completed successfully!")


if __name__ == "__main__":
    main()
```

## Agent Responsibilities

When an agent writes any code, it MUST:

### 1. Choose Correct Location
- ✅ Application logic → `apps/`
- ✅ Agent workflows → `adws/`
- ✅ Tests → `tests/[unit|integration|e2e]/`
- ✅ Scripts → `scripts/`
- ✅ Documentation → `docs/` or `apps/docs/`

### 2. Follow File Standards
- ✅ Include proper file headers
- ✅ Add comprehensive docstrings
- ✅ Use type hints
- ✅ Follow naming conventions

### 3. Create Supporting Files
- ✅ Write tests for new code
- ✅ Update relevant documentation
- ✅ Create usage examples

### 4. Maintain Structure
- ✅ Don't create unnecessary directories
- ✅ Reuse existing patterns
- ✅ Keep related files together

### 5. Document Changes
- ✅ Update README files
- ✅ Create implementation reports for significant changes
- ✅ Update PROJECT_STRUCTURE.md if adding new conventions

## Pre-Commit Checklist

Before committing code, verify:

- [ ] Files are in correct directories per structure
- [ ] All files have proper headers and docstrings
- [ ] Tests are written and passing
- [ ] Documentation is updated
- [ ] No hardcoded secrets or credentials
- [ ] Code follows style guidelines
- [ ] Error handling is implemented
- [ ] Logging is appropriate

## Quality Standards

### Code Quality
- Clean, readable code
- Proper error handling
- Comprehensive logging
- Type safety

### Test Quality
- Good coverage (>80%)
- Fast unit tests (<1s each)
- Independent tests
- Clear test names

### Documentation Quality
- Complete and accurate
- Code examples work
- Up-to-date with implementation
- Easy to understand

## Conclusion

This structure ensures:
- ✅ Consistent, maintainable codebase
- ✅ Easy onboarding for new agents/developers
- ✅ Clear separation of concerns
- ✅ Comprehensive testing
- ✅ Excellent documentation

**Every agent MUST follow these guidelines. No exceptions.**
