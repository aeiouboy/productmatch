"""
Unit tests for matching state management module.

Tests the checkpoint/resume functionality for product matching.
"""

import pytest
import json
import tempfile
import shutil
from pathlib import Path
from datetime import datetime

# Add apps directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent.parent / 'apps'))

from matching_state import StateManager, MatchingState


@pytest.fixture
def temp_state_dir():
    """Create a temporary directory for state files."""
    temp_dir = tempfile.mkdtemp()
    yield temp_dir
    shutil.rmtree(temp_dir, ignore_errors=True)


@pytest.fixture
def state_manager(temp_state_dir):
    """Create a StateManager instance with temp directory."""
    return StateManager(state_dir=temp_state_dir, mode='fuzzy')


@pytest.fixture
def sample_state():
    """Create a sample MatchingState for testing."""
    return MatchingState(
        version="1.0",
        mode="fuzzy",
        config={
            'threshold': 50.0,
            'retailers': ['HomePro', 'DoHome'],
            'parallel_processing': True
        },
        progress={
            'products_processed': 100,
            'total_products': 500,
            'products_with_matches': 30
        },
        processed_product_ids=['TW001', 'TW002', 'TW003'],
        results=[
            {'thaiwatsadu_product': {'name': 'Product 1'}, 'matches': []},
            {'thaiwatsadu_product': {'name': 'Product 2'}, 'matches': []}
        ]
    )


class TestMatchingState:
    """Tests for MatchingState dataclass."""

    def test_state_creation(self, sample_state):
        """Test creating a MatchingState instance."""
        assert sample_state.version == "1.0"
        assert sample_state.mode == "fuzzy"
        assert sample_state.config['threshold'] == 50.0
        assert sample_state.progress['products_processed'] == 100
        assert len(sample_state.processed_product_ids) == 3
        assert len(sample_state.results) == 2

    def test_state_to_dict(self, sample_state):
        """Test converting state to dictionary."""
        state_dict = sample_state.to_dict()
        assert isinstance(state_dict, dict)
        assert state_dict['version'] == "1.0"
        assert state_dict['mode'] == "fuzzy"
        assert 'config' in state_dict
        assert 'progress' in state_dict
        assert 'processed_product_ids' in state_dict
        assert 'results' in state_dict

    def test_state_from_dict(self, sample_state):
        """Test creating state from dictionary."""
        state_dict = sample_state.to_dict()
        new_state = MatchingState.from_dict(state_dict)

        assert new_state.version == sample_state.version
        assert new_state.mode == sample_state.mode
        assert new_state.config == sample_state.config
        assert new_state.progress == sample_state.progress
        assert new_state.processed_product_ids == sample_state.processed_product_ids

    def test_state_serialization_round_trip(self, sample_state):
        """Test that state can be serialized and deserialized without loss."""
        # Convert to dict, then to JSON, then back
        state_dict = sample_state.to_dict()
        json_str = json.dumps(state_dict)
        loaded_dict = json.loads(json_str)
        new_state = MatchingState.from_dict(loaded_dict)

        assert new_state.version == sample_state.version
        assert new_state.config == sample_state.config
        assert new_state.progress == sample_state.progress


class TestStateManager:
    """Tests for StateManager class."""

    def test_state_manager_creation(self, state_manager, temp_state_dir):
        """Test creating a StateManager instance."""
        assert state_manager.state_dir == Path(temp_state_dir)
        assert state_manager.mode == 'fuzzy'
        assert state_manager.state_dir.exists()

    def test_state_dir_created_if_not_exists(self, temp_state_dir):
        """Test that state directory is created if it doesn't exist."""
        state_dir = Path(temp_state_dir) / 'nested' / 'dir'
        manager = StateManager(state_dir=str(state_dir), mode='fuzzy')
        assert state_dir.exists()

    def test_has_state_returns_false_when_no_state(self, state_manager):
        """Test has_state returns False when no state files exist."""
        assert state_manager.has_state() is False

    def test_save_and_load_state(self, state_manager, sample_state):
        """Test saving and loading state."""
        # Save state
        saved_path = state_manager.save_state(sample_state)
        assert saved_path.exists()

        # Load state
        loaded_state = state_manager.load_state()
        assert loaded_state is not None
        assert loaded_state.version == sample_state.version
        assert loaded_state.mode == sample_state.mode
        assert loaded_state.config == sample_state.config
        assert loaded_state.progress == sample_state.progress
        assert loaded_state.processed_product_ids == sample_state.processed_product_ids

    def test_has_state_returns_true_after_save(self, state_manager, sample_state):
        """Test has_state returns True after saving state."""
        state_manager.save_state(sample_state)
        assert state_manager.has_state() is True

    def test_save_state_updates_timestamp(self, state_manager, sample_state):
        """Test that save_state updates the timestamp."""
        original_timestamp = sample_state.timestamp
        state_manager.save_state(sample_state)

        loaded_state = state_manager.load_state()
        assert loaded_state.timestamp != original_timestamp
        assert loaded_state.timestamp != ""

    def test_state_filename_format(self, state_manager):
        """Test that state filenames follow expected format."""
        timestamp = datetime.now().isoformat()
        filename = state_manager._get_state_filename(timestamp)
        assert filename.startswith('.matching_state_fuzzy_')
        assert filename.endswith('.json')

    def test_load_state_returns_none_when_no_state(self, state_manager):
        """Test that load_state returns None when no state exists."""
        loaded_state = state_manager.load_state()
        assert loaded_state is None

    def test_clear_state(self, state_manager, sample_state):
        """Test clearing state files."""
        # Save multiple states
        state_manager.save_state(sample_state)
        state_manager.save_state(sample_state)

        # Clear states
        deleted_count = state_manager.clear_state()
        assert deleted_count == 2
        assert state_manager.has_state() is False

    def test_clear_state_returns_zero_when_no_state(self, state_manager):
        """Test that clear_state returns 0 when no state files exist."""
        deleted_count = state_manager.clear_state()
        assert deleted_count == 0

    def test_get_state_info(self, state_manager, sample_state):
        """Test getting state info without loading full state."""
        state_manager.save_state(sample_state)

        info = state_manager.get_state_info()
        assert info is not None
        assert 'file' in info
        assert 'timestamp' in info
        assert 'mode' in info
        assert 'progress' in info
        assert 'config' in info
        assert info['mode'] == 'fuzzy'
        assert info['progress']['products_processed'] == 100

    def test_get_state_info_returns_none_when_no_state(self, state_manager):
        """Test that get_state_info returns None when no state exists."""
        info = state_manager.get_state_info()
        assert info is None

    def test_atomic_write(self, state_manager, sample_state, temp_state_dir):
        """Test that state is written atomically."""
        # Save state
        state_manager.save_state(sample_state)

        # Check that no .tmp files exist
        tmp_files = list(Path(temp_state_dir).glob('*.tmp'))
        assert len(tmp_files) == 0

        # Check that state file exists
        assert state_manager.has_state() is True

    def test_multiple_modes_independent(self, temp_state_dir, sample_state):
        """Test that different modes use separate state files."""
        fuzzy_manager = StateManager(state_dir=temp_state_dir, mode='fuzzy')
        llm_manager = StateManager(state_dir=temp_state_dir, mode='llm')

        # Save state for fuzzy mode
        fuzzy_manager.save_state(sample_state)

        # LLM mode should not see fuzzy state
        assert fuzzy_manager.has_state() is True
        assert llm_manager.has_state() is False

    def test_load_latest_state(self, state_manager, sample_state):
        """Test that load_state loads the most recent state."""
        # Save first state
        sample_state.progress['products_processed'] = 100
        state_manager.save_state(sample_state)

        # Wait a moment and save another state
        import time
        time.sleep(0.01)
        sample_state.progress['products_processed'] = 200
        state_manager.save_state(sample_state)

        # Load state should get the latest one
        loaded_state = state_manager.load_state()
        assert loaded_state.progress['products_processed'] == 200


class TestStateValidation:
    """Tests for state validation."""

    def test_validate_valid_state(self, state_manager, sample_state):
        """Test that valid state passes validation."""
        state_manager.save_state(sample_state)
        loaded_state = state_manager.load_state()
        assert loaded_state is not None

    def test_validate_rejects_wrong_mode(self, state_manager, sample_state, temp_state_dir):
        """Test that state with wrong mode is rejected."""
        # Save state with LLM mode
        llm_manager = StateManager(state_dir=temp_state_dir, mode='llm')
        llm_state = sample_state
        llm_state.mode = 'llm'
        llm_manager.save_state(llm_state)

        # Try to load with fuzzy mode manager
        fuzzy_manager = StateManager(state_dir=temp_state_dir, mode='fuzzy')
        loaded_state = fuzzy_manager.load_state()
        # Should not load state from different mode
        assert loaded_state is None

    def test_validate_handles_missing_fields(self, state_manager, temp_state_dir):
        """Test that validation handles missing fields gracefully."""
        # Create invalid state file manually
        invalid_state = {
            'version': '1.0',
            'mode': 'fuzzy',
            # Missing other required fields
        }

        state_file = Path(temp_state_dir) / '.matching_state_fuzzy_test.json'
        with open(state_file, 'w') as f:
            json.dump(invalid_state, f)

        # Should return None for invalid state
        loaded_state = state_manager.load_state()
        assert loaded_state is None


class TestStateManagerEdgeCases:
    """Tests for edge cases and error handling."""

    def test_handles_corrupted_state_file(self, state_manager, temp_state_dir):
        """Test handling of corrupted state file."""
        # Create corrupted state file
        state_file = Path(temp_state_dir) / '.matching_state_fuzzy_test.json'
        with open(state_file, 'w') as f:
            f.write('{ invalid json content')

        # Should handle gracefully
        loaded_state = state_manager.load_state()
        assert loaded_state is None

    def test_handles_empty_state_file(self, state_manager, temp_state_dir):
        """Test handling of empty state file."""
        # Create empty state file
        state_file = Path(temp_state_dir) / '.matching_state_fuzzy_test.json'
        state_file.touch()

        # Should handle gracefully
        loaded_state = state_manager.load_state()
        assert loaded_state is None

    def test_save_state_with_large_data(self, state_manager):
        """Test saving state with large amounts of data."""
        large_state = MatchingState(
            version="1.0",
            mode="fuzzy",
            config={'threshold': 50.0},
            progress={'products_processed': 1000, 'total_products': 5000},
            processed_product_ids=[f'TW{i:05d}' for i in range(1000)],
            results=[
                {'thaiwatsadu_product': {'name': f'Product {i}'}, 'matches': []}
                for i in range(500)
            ]
        )

        # Should handle large state
        saved_path = state_manager.save_state(large_state)
        assert saved_path.exists()

        loaded_state = state_manager.load_state()
        assert loaded_state is not None
        assert len(loaded_state.processed_product_ids) == 1000
        assert len(loaded_state.results) == 500


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
