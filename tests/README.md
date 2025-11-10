# Testing Guide

## Overview

This directory contains the comprehensive test suite for the Product Match project. All tests follow pytest standards and are organized by test type.

## Directory Structure

```
tests/
├── unit/              # Fast, isolated unit tests (< 1s each)
├── integration/       # Multi-component integration tests (< 10s each)
├── e2e/              # End-to-end system tests (< 60s each)
├── fixtures/         # Shared test data and fixtures
├── conftest.py       # Pytest configuration and shared fixtures
└── README.md         # This file
```

## Test Categories

### Unit Tests (`unit/`)

Fast, isolated tests for individual functions and classes.

**Characteristics:**
- Test single functions/methods in isolation
- No external dependencies (use mocks)
- Very fast execution (< 1 second per test)
- High test coverage target (>80%)

**Example:**
```python
def test_match_score_calculation():
    """Test that match score is calculated correctly."""
    result = calculate_match_score("product A", "product A")
    assert result == 1.0
```

### Integration Tests (`integration/`)

Tests that verify multiple components work together correctly.

**Characteristics:**
- Test interactions between components
- May use real dependencies (files, configs)
- Moderate execution time (< 10 seconds per test)
- Focus on component interfaces

**Example:**
```python
def test_matching_pipeline():
    """Test complete matching pipeline with real config."""
    matcher = ProductMatcher(config)
    result = matcher.match_products(source, target)
    assert result["matches"] > 0
```

### End-to-End Tests (`e2e/`)

Complete workflow tests that simulate real usage scenarios.

**Characteristics:**
- Test entire system workflows
- Use real files and configurations
- Slower execution (< 60 seconds per test)
- Verify end-user scenarios

**Example:**
```python
def test_complete_matching_workflow():
    """Test full workflow from input files to output report."""
    run_matching_workflow(input_dir, output_dir)
    assert output_dir.exists()
    assert (output_dir / "report.html").exists()
```

## Running Tests

### Run All Tests
```bash
pytest tests/ -v
```

### Run Specific Test Categories
```bash
# Unit tests only
pytest tests/unit/ -v

# Integration tests only
pytest tests/integration/ -v

# End-to-end tests only
pytest tests/e2e/ -v
```

### Run with Coverage
```bash
# Generate coverage report
pytest tests/ --cov=apps --cov-report=html

# View coverage report
open htmlcov/index.html
```

### Run Specific Tests
```bash
# Run specific test file
pytest tests/unit/test_matcher.py -v

# Run specific test function
pytest tests/unit/test_matcher.py::test_function_name -v

# Run specific test class
pytest tests/unit/test_matcher.py::TestClassName -v
```

### Run with Markers
```bash
# Skip slow tests
pytest -m "not slow"

# Run only integration tests
pytest -m integration

# Run only e2e tests
pytest -m e2e
```

### Useful Options
```bash
# Show print statements
pytest -s

# Stop on first failure
pytest -x

# Show local variables on failure
pytest -l

# Run in parallel (requires pytest-xdist)
pytest -n auto

# Generate JUnit XML report
pytest --junitxml=report.xml
```

## Writing Tests

### Test File Naming
- Test files: `test_*.py`
- Test functions: `test_*`
- Test classes: `Test*`

### Test Structure (Arrange-Act-Assert)
```python
def test_example():
    """
    Test description.

    Given: [preconditions]
    When: [action]
    Then: [expected outcome]
    """
    # Arrange - Setup test data
    input_data = {"key": "value"}

    # Act - Execute the function
    result = function_under_test(input_data)

    # Assert - Verify the result
    assert result["status"] == "success"
```

### Using Fixtures
```python
def test_with_fixture(sample_data):
    """Test using fixture from conftest.py."""
    result = process(sample_data)
    assert result is not None
```

### Parametrized Tests
```python
@pytest.mark.parametrize("input_val,expected", [
    ("case1", "result1"),
    ("case2", "result2"),
])
def test_multiple_cases(input_val, expected):
    """Test with multiple parameter sets."""
    assert function(input_val) == expected
```

### Testing Exceptions
```python
def test_invalid_input_raises_error():
    """Test that invalid input raises ValueError."""
    with pytest.raises(ValueError, match="Invalid input"):
        function_that_should_raise("")
```

### Using Mocks
```python
from unittest.mock import Mock, patch

@patch('module.external_api_call')
def test_with_mock(mock_api):
    """Test with mocked external dependency."""
    mock_api.return_value = {"status": "ok"}
    result = function_that_calls_api()
    assert mock_api.called
```

## Test Best Practices

### DO ✅

1. **Write descriptive test names**
   ```python
   def test_matching_returns_empty_list_for_no_matches():
   ```

2. **Include docstrings**
   ```python
   def test_example():
       """Test that function handles edge case correctly."""
   ```

3. **Test one thing per test**
   ```python
   # Good - focused test
   def test_calculate_returns_correct_sum():
       assert calculate(2, 3) == 5
   ```

4. **Use fixtures for common setup**
   ```python
   @pytest.fixture
   def sample_config():
       return {"threshold": 0.8}
   ```

5. **Test both success and failure cases**
   ```python
   def test_success_case():
       assert function("valid") == "result"

   def test_failure_case():
       with pytest.raises(ValueError):
           function("invalid")
   ```

### DON'T ❌

1. **Don't test implementation details**
   ```python
   # Bad - testing internal implementation
   assert obj._internal_method() == value

   # Good - testing public interface
   assert obj.public_method() == value
   ```

2. **Don't use hardcoded paths**
   ```python
   # Bad
   file_path = "/absolute/path/to/file"

   # Good
   file_path = fixtures_dir / "test_file.json"
   ```

3. **Don't write slow unit tests**
   ```python
   # Bad - slow operation in unit test
   def test_processing():
       time.sleep(5)  # Don't do this

   # Good - mark as slow or move to integration
   @pytest.mark.slow
   def test_slow_processing():
       time.sleep(5)
   ```

4. **Don't create interdependent tests**
   ```python
   # Bad - tests depend on execution order
   def test_step_1():
       global state
       state = "value"

   def test_step_2():
       assert state == "value"  # Depends on test_step_1
   ```

5. **Don't ignore test failures**
   - Fix failing tests immediately
   - Use `@pytest.mark.xfail` only for known issues with plans to fix

## Test Fixtures

Common fixtures are defined in `conftest.py`:

- `project_root`: Project root directory path
- `sample_products`: Sample product data for testing
- `temp_output_dir`: Temporary directory for test outputs
- `sample_config`: Sample configuration dictionary

See `conftest.py` for complete fixture list and usage.

## Test Markers

Available test markers (defined in `conftest.py`):

- `@pytest.mark.slow`: Slow-running tests (can be excluded)
- `@pytest.mark.integration`: Integration tests
- `@pytest.mark.e2e`: End-to-end tests

## Continuous Integration

Tests are run automatically on:
- Pull request creation
- Commits to main branch
- Scheduled nightly builds

CI requirements:
- All tests must pass
- Code coverage must be > 80%
- No failing tests allowed in main branch

## Troubleshooting

### Common Issues

**Issue: Tests can't find modules**
```bash
# Solution: Install package in development mode
pip install -e .
```

**Issue: Fixtures not found**
```bash
# Solution: Ensure conftest.py is in tests/ directory
# and pytest is discovering tests correctly
pytest --collect-only
```

**Issue: Tests pass locally but fail in CI**
```bash
# Solution: Check for environment-specific dependencies
# and ensure consistent Python versions
python --version
pytest --version
```

## Resources

### Templates
- [Test Template](../docs/templates/TEST_TEMPLATE.py) - Standard test file template

### Documentation
- [Structure Guidelines](../docs/STRUCTURE_GUIDELINES.md) - Testing standards
- [Pytest Documentation](https://docs.pytest.org/) - Official pytest docs

### Tools
- pytest: Test framework
- pytest-cov: Coverage reporting
- pytest-xdist: Parallel test execution
- pytest-mock: Enhanced mocking capabilities

## Contributing

When adding new tests:

1. Choose the appropriate test category (unit/integration/e2e)
2. Use the test template from `docs/templates/TEST_TEMPLATE.py`
3. Follow naming conventions
4. Include comprehensive docstrings
5. Add necessary fixtures to `conftest.py`
6. Ensure tests are fast and independent
7. Run tests locally before committing
8. Update this README if adding new conventions
