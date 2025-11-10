"""
State management for product matching checkpoints and resume functionality.

This module provides checkpoint/resume capabilities for product matching processes,
allowing users to continue from where they left off if matching fails or is interrupted.
"""

import json
import os
import shutil
from dataclasses import dataclass, field, asdict
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional
import logging

logger = logging.getLogger(__name__)


@dataclass
class MatchingState:
    """
    Represents the state of a product matching session.

    Attributes:
        version: State file format version
        mode: Matching mode ('fuzzy', 'llm', 'hybrid')
        timestamp: ISO timestamp when state was saved
        config: Configuration used for matching
        progress: Progress information (products_processed, total_products, etc.)
        processed_product_ids: Set of product IDs that have been processed
        results: Matching results accumulated so far
        llm_stats: LLM usage statistics (for LLM/hybrid modes)
        api_usage: API usage tracking (for LLM/hybrid modes)
    """
    version: str = "1.0"
    mode: str = "fuzzy"
    timestamp: str = ""
    config: Dict[str, Any] = field(default_factory=dict)
    progress: Dict[str, int] = field(default_factory=dict)
    processed_product_ids: List[str] = field(default_factory=list)
    results: List[Dict[str, Any]] = field(default_factory=list)
    llm_stats: Dict[str, Any] = field(default_factory=dict)
    api_usage: Dict[str, Any] = field(default_factory=dict)
    last_processing_time: Optional[str] = None  # ISO timestamp for incremental detection

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary for JSON serialization."""
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'MatchingState':
        """Create MatchingState from dictionary."""
        return cls(**data)

    def get_last_processing_time(self) -> Optional[datetime]:
        """
        Get the last processing time as a datetime object.

        Returns:
            datetime object if last_processing_time is set, None otherwise
        """
        if self.last_processing_time:
            try:
                return datetime.fromisoformat(self.last_processing_time)
            except ValueError:
                logger.warning(f"Invalid last_processing_time format: {self.last_processing_time}")
                return None
        return None

    def set_last_processing_time(self, timestamp: Optional[datetime] = None) -> None:
        """
        Set the last processing time.

        Args:
            timestamp: datetime object to set (defaults to current time)
        """
        if timestamp is None:
            timestamp = datetime.now()
        self.last_processing_time = timestamp.isoformat()


class StateManager:
    """
    Manages checkpoint state for product matching processes.

    Provides methods to save, load, and clear checkpoint states, with support
    for atomic writes and state validation.
    """

    def __init__(self, state_dir: str, mode: str = "fuzzy"):
        """
        Initialize StateManager.

        Args:
            state_dir: Directory to store state files
            mode: Matching mode ('fuzzy', 'llm', 'hybrid')
        """
        self.state_dir = Path(state_dir)
        self.mode = mode
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def _get_state_filename(self, timestamp: Optional[str] = None) -> str:
        """
        Generate state filename based on mode and timestamp.

        Args:
            timestamp: Optional timestamp string (ISO format)

        Returns:
            State filename (without directory path)
        """
        if timestamp is None:
            timestamp = datetime.now().isoformat().replace(':', '-').replace('.', '-')
        else:
            # Clean timestamp for filename
            timestamp = timestamp.replace(':', '-').replace('.', '-')
        return f".matching_state_{self.mode}_{timestamp}.json"

    def _get_latest_state_file(self) -> Optional[Path]:
        """
        Find the most recent state file for the current mode.

        Returns:
            Path to latest state file, or None if no state files exist
        """
        pattern = f".matching_state_{self.mode}_*.json"
        state_files = list(self.state_dir.glob(pattern))

        if not state_files:
            return None

        # Sort by modification time (most recent first)
        state_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return state_files[0]

    def has_state(self) -> bool:
        """
        Check if a state file exists for the current mode.

        Returns:
            True if state file exists, False otherwise
        """
        return self._get_latest_state_file() is not None

    def save_state(self, state: MatchingState) -> Path:
        """
        Save matching state to file using atomic write.

        Writes to a temporary file first, then renames to prevent corruption
        if the process is interrupted during write.

        Args:
            state: MatchingState object to save

        Returns:
            Path to saved state file
        """
        # Update timestamp
        state.timestamp = datetime.now().isoformat()

        # Generate filename
        state_file = self.state_dir / self._get_state_filename(state.timestamp)
        temp_file = state_file.with_suffix('.tmp')

        try:
            # Write to temporary file
            with open(temp_file, 'w', encoding='utf-8') as f:
                json.dump(state.to_dict(), f, indent=2, ensure_ascii=False)

            # Atomic rename
            shutil.move(str(temp_file), str(state_file))

            logger.info(f"State saved to {state_file}")
            return state_file

        except Exception as e:
            logger.error(f"Failed to save state: {e}")
            # Clean up temp file if it exists
            if temp_file.exists():
                temp_file.unlink()
            raise

    def load_state(self) -> Optional[MatchingState]:
        """
        Load the most recent matching state for the current mode.

        Returns:
            MatchingState object if found and valid, None otherwise
        """
        state_file = self._get_latest_state_file()

        if state_file is None:
            logger.info(f"No state file found for mode: {self.mode}")
            return None

        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Validate state
            if not self._validate_state(data):
                logger.warning(f"Invalid state file: {state_file}")
                return None

            state = MatchingState.from_dict(data)
            logger.info(f"State loaded from {state_file}")
            logger.info(f"Progress: {state.progress.get('products_processed', 0)}/{state.progress.get('total_products', 0)} products")

            return state

        except Exception as e:
            logger.error(f"Failed to load state from {state_file}: {e}")
            return None

    def _validate_state(self, data: Dict[str, Any]) -> bool:
        """
        Validate loaded state data.

        Args:
            data: State data dictionary

        Returns:
            True if state is valid, False otherwise
        """
        required_fields = ['version', 'mode', 'timestamp', 'config', 'progress', 'processed_product_ids']

        # Check required fields
        for field in required_fields:
            if field not in data:
                logger.warning(f"Missing required field: {field}")
                return False

        # Check version compatibility
        if data['version'] != "1.0":
            logger.warning(f"Unsupported state version: {data['version']}")
            return False

        # Check mode matches
        if data['mode'] != self.mode:
            logger.warning(f"State mode mismatch: expected {self.mode}, got {data['mode']}")
            return False

        # Validate mode-specific config fields
        config = data.get('config', {})

        if data['mode'] == 'hybrid':
            # Hybrid mode requires vector, fuzzy, and potentially LLM weights
            hybrid_fields = ['min_confidence', 'limit_per_product']
            for field in hybrid_fields:
                if field not in config:
                    logger.debug(f"Hybrid config missing optional field: {field}")

            # Check for weight configuration (if present)
            if 'vector_weight' in config or 'fuzzy_weight' in config:
                weights = ['vector_weight', 'fuzzy_weight']
                if 'llm_weight' in config:
                    weights.append('llm_weight')

                for weight in weights:
                    if weight not in config:
                        logger.warning(f"Hybrid config incomplete: missing {weight}")
                        return False

        return True

    def clear_state(self, keep_old_states: bool = False) -> int:
        """
        Clear state files for the current mode.

        Args:
            keep_old_states: If False, delete all state files for this mode

        Returns:
            Number of files deleted
        """
        pattern = f".matching_state_{self.mode}_*.json"
        state_files = list(self.state_dir.glob(pattern))

        if not state_files:
            logger.info(f"No state files to clear for mode: {self.mode}")
            return 0

        deleted_count = 0
        for state_file in state_files:
            try:
                state_file.unlink()
                deleted_count += 1
                logger.info(f"Deleted state file: {state_file}")
            except Exception as e:
                logger.error(f"Failed to delete {state_file}: {e}")

        return deleted_count

    def get_state_info(self) -> Optional[Dict[str, Any]]:
        """
        Get information about the latest state without loading full state.

        Returns:
            Dictionary with state metadata, or None if no state exists
        """
        state_file = self._get_latest_state_file()

        if state_file is None:
            return None

        try:
            with open(state_file, 'r', encoding='utf-8') as f:
                data = json.load(f)

            return {
                'file': str(state_file),
                'timestamp': data.get('timestamp'),
                'mode': data.get('mode'),
                'progress': data.get('progress', {}),
                'config': data.get('config', {}),
            }
        except Exception as e:
            logger.error(f"Failed to read state info: {e}")
            return None
