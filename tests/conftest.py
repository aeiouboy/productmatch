"""
Pytest configuration and shared fixtures.

This module provides common test fixtures and configuration
for all test suites across the project.

Fixtures:
    - project_root: Project root directory path
    - sample_products: Sample product data for testing
    - sample_config: Sample configuration dictionary
    - temp_output_dir: Temporary directory for test outputs

Markers:
    - slow: Mark test as slow running
    - integration: Mark test as integration test
    - e2e: Mark test as end-to-end test

Author: Project Setup
Date: 2025-11-07
"""

import json
import pytest
from pathlib import Path
from typing import Any, Dict, List

# ============================================================================
# PROJECT PATHS
# ============================================================================

# Project root (parent of tests directory)
PROJECT_ROOT = Path(__file__).parent.parent


# ============================================================================
# PATH FIXTURES
# ============================================================================

@pytest.fixture
def project_root() -> Path:
    """
    Provide project root directory path.

    Returns:
        Path to project root directory.

    Example:
        >>> def test_file_exists(project_root):
        ...     assert (project_root / "README.md").exists()
    """
    return PROJECT_ROOT


@pytest.fixture
def apps_dir(project_root: Path) -> Path:
    """
    Provide apps directory path.

    Args:
        project_root: Project root directory fixture.

    Returns:
        Path to apps directory.
    """
    return project_root / "apps"


@pytest.fixture
def fixtures_dir() -> Path:
    """
    Provide fixtures directory path.

    Returns:
        Path to test fixtures directory.
    """
    return Path(__file__).parent / "fixtures"


@pytest.fixture
def temp_output_dir(tmp_path: Path) -> Path:
    """
    Provide temporary directory for test outputs.

    Args:
        tmp_path: Pytest fixture providing temporary directory.

    Returns:
        Path to temporary output directory.

    Example:
        >>> def test_generates_output(temp_output_dir):
        ...     output_file = temp_output_dir / "result.json"
        ...     generate_output(output_file)
        ...     assert output_file.exists()
    """
    output_dir = tmp_path / "output"
    output_dir.mkdir(exist_ok=True)
    return output_dir


# ============================================================================
# DATA FIXTURES
# ============================================================================

@pytest.fixture
def sample_products() -> List[Dict[str, Any]]:
    """
    Provide sample product data for testing.

    Returns:
        List of product dictionaries with standard structure.

    Example:
        >>> def test_matching(sample_products):
        ...     result = match_products(sample_products)
        ...     assert len(result) > 0
    """
    return [
        {
            "id": "prod_001",
            "name": "ปูนซีเมนต์ตราเสือ",
            "description": "ปูนซีเมนต์ตราเสือ ถุง 50 กก.",
            "category": "วัสดุก่อสร้าง",
            "price": 150.00,
            "brand": "เสือ",
            "unit": "ถุง"
        },
        {
            "id": "prod_002",
            "name": "สีทาบ้าน TOA",
            "description": "สีทาบ้านภายนอก TOA สีขาว 5 ลิตร",
            "category": "สี",
            "price": 850.00,
            "brand": "TOA",
            "unit": "แกลลอน"
        },
        {
            "id": "prod_003",
            "name": "กระเบื้องหลังคา",
            "description": "กระเบื้องหลังคาลอนคู่ สีแดง",
            "category": "วัสดุก่อสร้าง",
            "price": 25.00,
            "brand": "ตราเพชร",
            "unit": "แผ่น"
        }
    ]


@pytest.fixture
def sample_config() -> Dict[str, Any]:
    """
    Provide sample configuration for testing.

    Returns:
        Dictionary containing test configuration.

    Example:
        >>> def test_with_config(sample_config):
        ...     matcher = ProductMatcher(sample_config)
        ...     assert matcher.threshold == 0.85
    """
    return {
        "threshold": 0.85,
        "max_matches": 5,
        "weights": {
            "name": 0.4,
            "description": 0.3,
            "category": 0.2,
            "brand": 0.1
        },
        "fuzzy_matching": {
            "algorithm": "token_sort_ratio",
            "min_score": 70
        }
    }


@pytest.fixture
def sample_match_result() -> Dict[str, Any]:
    """
    Provide sample match result for testing.

    Returns:
        Dictionary containing sample match result structure.

    Example:
        >>> def test_process_result(sample_match_result):
        ...     processed = process_match(sample_match_result)
        ...     assert processed["status"] == "success"
    """
    return {
        "source_id": "prod_001",
        "source_name": "ปูนซีเมนต์ตราเสือ",
        "matches": [
            {
                "target_id": "comp_001",
                "target_name": "ปูนซีเมนต์ตราเสือ ถุง 50กก",
                "match_score": 0.95,
                "price_diff": -5.00,
                "retailer": "HomePro"
            },
            {
                "target_id": "comp_002",
                "target_name": "ปูนซีเมนต์ เสือ 50 กก.",
                "match_score": 0.92,
                "price_diff": 0.00,
                "retailer": "DoHome"
            }
        ]
    }


# ============================================================================
# FILE FIXTURES
# ============================================================================

@pytest.fixture
def sample_products_file(tmp_path: Path, sample_products: List[Dict]) -> Path:
    """
    Create temporary JSON file with sample products.

    Args:
        tmp_path: Pytest temporary directory fixture.
        sample_products: Sample products data fixture.

    Returns:
        Path to created JSON file.

    Example:
        >>> def test_load_products(sample_products_file):
        ...     products = load_products(sample_products_file)
        ...     assert len(products) > 0
    """
    products_file = tmp_path / "products.json"
    with open(products_file, "w", encoding="utf-8") as f:
        json.dump(sample_products, f, ensure_ascii=False, indent=2)
    return products_file


@pytest.fixture
def sample_config_file(tmp_path: Path, sample_config: Dict) -> Path:
    """
    Create temporary JSON file with sample configuration.

    Args:
        tmp_path: Pytest temporary directory fixture.
        sample_config: Sample configuration fixture.

    Returns:
        Path to created JSON file.

    Example:
        >>> def test_load_config(sample_config_file):
        ...     config = load_config(sample_config_file)
        ...     assert config["threshold"] == 0.85
    """
    config_file = tmp_path / "config.json"
    with open(config_file, "w", encoding="utf-8") as f:
        json.dump(sample_config, f, ensure_ascii=False, indent=2)
    return config_file


# ============================================================================
# PYTEST CONFIGURATION
# ============================================================================

def pytest_configure(config):
    """
    Configure pytest with custom markers.

    This function is called by pytest during initialization
    to register custom markers used throughout the test suite.

    Args:
        config: Pytest configuration object.
    """
    # Register custom markers
    config.addinivalue_line(
        "markers",
        "slow: mark test as slow running (> 1 second)"
    )
    config.addinivalue_line(
        "markers",
        "integration: mark test as integration test"
    )
    config.addinivalue_line(
        "markers",
        "e2e: mark test as end-to-end test"
    )
    config.addinivalue_line(
        "markers",
        "requires_api: mark test as requiring external API access"
    )


def pytest_collection_modifyitems(config, items):
    """
    Modify test collection to add markers based on location.

    This automatically adds markers to tests based on their
    directory location.

    Args:
        config: Pytest configuration object.
        items: List of collected test items.
    """
    for item in items:
        # Add integration marker for tests in integration/
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)

        # Add e2e marker for tests in e2e/
        if "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)


# ============================================================================
# HELPER FUNCTIONS
# ============================================================================

def load_fixture_data(fixture_name: str) -> Any:
    """
    Load data from fixture file.

    Args:
        fixture_name: Name of fixture file (without extension).

    Returns:
        Loaded data from fixture file.

    Raises:
        FileNotFoundError: If fixture file doesn't exist.

    Example:
        >>> data = load_fixture_data("sample_data")
    """
    fixtures_dir = Path(__file__).parent / "fixtures"
    fixture_path = fixtures_dir / f"{fixture_name}.json"

    if not fixture_path.exists():
        raise FileNotFoundError(f"Fixture not found: {fixture_path}")

    with open(fixture_path, "r", encoding="utf-8") as f:
        return json.load(f)


def create_test_file(directory: Path, filename: str, content: str) -> Path:
    """
    Create a test file with given content.

    Args:
        directory: Directory to create file in.
        filename: Name of file to create.
        content: Content to write to file.

    Returns:
        Path to created file.

    Example:
        >>> test_file = create_test_file(tmp_path, "test.txt", "content")
    """
    file_path = directory / filename
    file_path.write_text(content, encoding="utf-8")
    return file_path
