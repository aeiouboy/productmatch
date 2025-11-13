"""Git safety module to prevent accidental mass deletions during agent execution."""

import subprocess
import os
import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict
from datetime import datetime


@dataclass
class GitSnapshot:
    """Snapshot of git state before agent execution."""
    timestamp: str
    stash_ref: Optional[str]
    deleted_files: List[str]
    modified_files: List[str]
    untracked_files: List[str]
    working_dir: str


@dataclass
class GitSafetyResult:
    """Result of git safety check."""
    safe: bool
    message: str
    deleted_count: int
    modified_count: int
    deleted_files: List[str]


class GitSafetyGuard:
    """Git safety guard to prevent accidental mass deletions."""

    # Safety thresholds
    MAX_DELETIONS_ALLOWED = 10  # Maximum number of file deletions allowed
    MAX_DELETION_PERCENTAGE = 0.15  # Maximum 15% of tracked files can be deleted

    def __init__(self, working_dir: Optional[str] = None):
        """Initialize git safety guard.

        Args:
            working_dir: Working directory (defaults to current directory)
        """
        self.working_dir = working_dir or os.getcwd()

    def _run_git_command(self, args: List[str]) -> Tuple[bool, str]:
        """Run a git command and return success status and output.

        Args:
            args: Git command arguments

        Returns:
            Tuple of (success, output)
        """
        try:
            result = subprocess.run(
                ["git"] + args,
                cwd=self.working_dir,
                capture_output=True,
                text=True,
                timeout=30
            )
            return result.returncode == 0, result.stdout.strip()
        except Exception as e:
            return False, str(e)

    def is_git_repo(self) -> bool:
        """Check if working directory is a git repository."""
        success, _ = self._run_git_command(["rev-parse", "--git-dir"])
        return success

    def get_tracked_file_count(self) -> int:
        """Get total number of tracked files in repository."""
        success, output = self._run_git_command(["ls-files"])
        if not success:
            return 0
        return len([line for line in output.split("\n") if line.strip()])

    def create_snapshot(self) -> Optional[GitSnapshot]:
        """Create a snapshot of current git state.

        Returns:
            GitSnapshot object or None if not a git repository
        """
        if not self.is_git_repo():
            return None

        # Get current status
        success, status_output = self._run_git_command(["status", "--short"])
        if not success:
            return None

        deleted_files = []
        modified_files = []
        untracked_files = []

        for line in status_output.split("\n"):
            if not line.strip():
                continue

            status = line[:2]
            filepath = line[3:].strip()

            if "D" in status:
                deleted_files.append(filepath)
            elif "M" in status or "A" in status:
                modified_files.append(filepath)
            elif "?" in status:
                untracked_files.append(filepath)

        # Create a stash to save current state (including untracked files)
        stash_ref = None
        success, output = self._run_git_command([
            "stash", "push", "--include-untracked",
            "-m", f"ADW Safety Snapshot {datetime.now().isoformat()}"
        ])
        if success and "No local changes to save" not in output:
            # Get the stash reference
            success, stash_list = self._run_git_command(["stash", "list"])
            if success and stash_list:
                # Parse the most recent stash ref
                first_line = stash_list.split("\n")[0]
                stash_ref = first_line.split(":")[0].strip()

        return GitSnapshot(
            timestamp=datetime.now().isoformat(),
            stash_ref=stash_ref,
            deleted_files=deleted_files,
            modified_files=modified_files,
            untracked_files=untracked_files,
            working_dir=self.working_dir
        )

    def check_safety(self, snapshot: Optional[GitSnapshot] = None) -> GitSafetyResult:
        """Check if current git state is safe (no mass deletions).

        Args:
            snapshot: Optional previous snapshot to compare against

        Returns:
            GitSafetyResult with safety status
        """
        if not self.is_git_repo():
            return GitSafetyResult(
                safe=True,
                message="Not a git repository - skipping safety check",
                deleted_count=0,
                modified_count=0,
                deleted_files=[]
            )

        # Get current deletions
        success, status_output = self._run_git_command(["status", "--short"])
        if not success:
            return GitSafetyResult(
                safe=True,
                message="Could not check git status",
                deleted_count=0,
                modified_count=0,
                deleted_files=[]
            )

        deleted_files = []
        modified_files = []

        for line in status_output.split("\n"):
            if not line.strip():
                continue

            status = line[:2]
            filepath = line[3:].strip()

            if "D" in status:
                deleted_files.append(filepath)
            elif "M" in status or "A" in status:
                modified_files.append(filepath)

        # Calculate new deletions (if we have a snapshot)
        if snapshot:
            new_deletions = [f for f in deleted_files if f not in snapshot.deleted_files]
        else:
            new_deletions = deleted_files

        deleted_count = len(new_deletions)
        total_tracked = self.get_tracked_file_count()
        deletion_percentage = deleted_count / total_tracked if total_tracked > 0 else 0

        # Check safety thresholds
        if deleted_count == 0:
            return GitSafetyResult(
                safe=True,
                message="No file deletions detected",
                deleted_count=0,
                modified_count=len(modified_files),
                deleted_files=[]
            )

        if deleted_count > self.MAX_DELETIONS_ALLOWED:
            return GitSafetyResult(
                safe=False,
                message=f"⚠️  DANGER: {deleted_count} files staged for deletion (limit: {self.MAX_DELETIONS_ALLOWED})",
                deleted_count=deleted_count,
                modified_count=len(modified_files),
                deleted_files=new_deletions
            )

        if deletion_percentage > self.MAX_DELETION_PERCENTAGE:
            return GitSafetyResult(
                safe=False,
                message=f"⚠️  DANGER: {deletion_percentage:.1%} of tracked files deleted (limit: {self.MAX_DELETION_PERCENTAGE:.1%})",
                deleted_count=deleted_count,
                modified_count=len(modified_files),
                deleted_files=new_deletions
            )

        return GitSafetyResult(
            safe=True,
            message=f"✓ Safe: {deleted_count} file(s) deleted (within limits)",
            deleted_count=deleted_count,
            modified_count=len(modified_files),
            deleted_files=new_deletions
        )

    def rollback_to_snapshot(self, snapshot: GitSnapshot) -> bool:
        """Rollback to a previous snapshot state.

        Args:
            snapshot: Previous snapshot to restore

        Returns:
            True if rollback successful
        """
        if not self.is_git_repo():
            return False

        # First, reset any staged changes
        self._run_git_command(["reset", "HEAD"])

        # Restore all tracked files to HEAD state
        self._run_git_command(["restore", "--staged", "--worktree", "."])

        # If we have a stash, restore it
        if snapshot.stash_ref:
            success, _ = self._run_git_command(["stash", "pop", snapshot.stash_ref])
            if not success:
                # Try applying without popping
                self._run_git_command(["stash", "apply", snapshot.stash_ref])

        return True

    def save_snapshot_to_file(self, snapshot: GitSnapshot, filepath: str) -> None:
        """Save snapshot to JSON file for audit trail.

        Args:
            snapshot: Snapshot to save
            filepath: Path to save JSON file
        """
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        with open(filepath, "w") as f:
            json.dump(asdict(snapshot), f, indent=2)


def create_safety_guard(working_dir: Optional[str] = None) -> GitSafetyGuard:
    """Factory function to create a git safety guard.

    Args:
        working_dir: Working directory (defaults to current directory)

    Returns:
        GitSafetyGuard instance
    """
    return GitSafetyGuard(working_dir)
