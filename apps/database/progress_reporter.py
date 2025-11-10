"""
Real-time Progress Reporter for Batch Processing

This module provides progress tracking with ETA calculation for long-running
batch operations. It uses a moving average for throughput calculation to provide
accurate time estimates even when processing speed varies.

Key Features:
- Real-time progress updates with percentage and count
- ETA calculation based on moving average throughput
- Visual progress bar with ANSI escape codes
- Throughput metrics (items per second)
- Handles variable processing speeds gracefully

Usage Example:
    reporter = ProgressReporter(total_items=5179)

    for i, item in enumerate(items):
        process(item)
        reporter.update(i + 1)
        if i % 10 == 0:
            reporter.print_progress()

    reporter.print_final_summary()
"""

import sys
import time
from collections import deque
from datetime import timedelta
from typing import Optional


class ProgressReporter:
    """
    Real-time progress reporter with ETA calculation.

    Tracks progress through a batch operation and provides:
    - Current completion percentage
    - Items processed / total items
    - Throughput (items per second) using moving average
    - Estimated time to completion (ETA)
    - Visual progress bar

    Attributes:
        total_items: Total number of items to process
        completed: Number of items completed so far
        start_time: Timestamp when processing started
        last_print_time: Last time progress was printed (for rate limiting)
    """

    def __init__(self, total_items: int):
        """
        Initialize progress reporter.

        Args:
            total_items: Total number of items to process
        """
        self.total_items = total_items
        self.completed = 0
        self.start_time = time.time()
        self.last_print_time = 0.0

        # Moving window for throughput calculation (last 10 updates)
        self.update_times = deque(maxlen=10)
        self.update_counts = deque(maxlen=10)

        # Record initial state
        self.update_times.append(self.start_time)
        self.update_counts.append(0)

    def update(self, completed: int) -> None:
        """
        Update progress with new completion count.

        Args:
            completed: Number of items completed (cumulative)
        """
        self.completed = completed
        current_time = time.time()

        # Record timestamp and count for throughput calculation
        self.update_times.append(current_time)
        self.update_counts.append(completed)

    def get_throughput(self) -> float:
        """
        Calculate current throughput (items per second) using moving average.

        Uses linear regression over the last N updates to smooth out variance
        in processing speed. More accurate than simple delta calculation.

        Returns:
            Items per second (float), or 0.0 if insufficient data
        """
        if len(self.update_times) < 2:
            return 0.0

        # Calculate throughput using first and last points in window
        time_delta = self.update_times[-1] - self.update_times[0]
        count_delta = self.update_counts[-1] - self.update_counts[0]

        if time_delta == 0:
            return 0.0

        return count_delta / time_delta

    def get_eta(self) -> str:
        """
        Calculate estimated time to completion.

        Returns:
            Formatted ETA string (HH:MM:SS), or "calculating..." if insufficient data
        """
        throughput = self.get_throughput()

        if throughput == 0:
            return "calculating..."

        remaining_items = self.total_items - self.completed
        if remaining_items <= 0:
            return "00:00:00"

        seconds_remaining = remaining_items / throughput
        eta_timedelta = timedelta(seconds=int(seconds_remaining))

        # Format as HH:MM:SS
        hours, remainder = divmod(int(seconds_remaining), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    def get_progress_bar(self, width: int = 20) -> str:
        """
        Generate visual progress bar.

        Args:
            width: Width of the progress bar in characters

        Returns:
            Progress bar string like "[=====>    ]"
        """
        if self.total_items == 0:
            return "[" + " " * width + "]"

        progress = self.completed / self.total_items
        filled = int(progress * width)

        if filled == 0:
            bar = " " * width
        elif filled >= width:
            bar = "=" * width
        else:
            bar = "=" * (filled - 1) + ">" + " " * (width - filled)

        return f"[{bar}]"

    def get_percentage(self) -> float:
        """
        Calculate completion percentage.

        Returns:
            Percentage complete (0.0 to 100.0)
        """
        if self.total_items == 0:
            return 100.0

        return (self.completed / self.total_items) * 100.0

    def print_progress(self, force: bool = False, min_interval: float = 0.5) -> None:
        """
        Print current progress to stdout (overwrites previous line).

        Uses ANSI escape codes to update the same line, avoiding spam.
        Rate-limited to avoid excessive I/O.

        Args:
            force: Force print even if min_interval hasn't elapsed
            min_interval: Minimum seconds between prints (default: 0.5s)
        """
        current_time = time.time()
        if not force and (current_time - self.last_print_time) < min_interval:
            return

        self.last_print_time = current_time

        progress_bar = self.get_progress_bar(width=20)
        percentage = self.get_percentage()
        throughput = self.get_throughput()
        eta = self.get_eta()

        # Format progress line
        progress_line = (
            f"\rProgress: {progress_bar} {percentage:5.1f}% "
            f"({self.completed:,}/{self.total_items:,}) | "
            f"{throughput:.1f} items/s | "
            f"ETA: {eta}"
        )

        # Print with carriage return to overwrite line
        sys.stdout.write(progress_line)
        sys.stdout.flush()

    def clear_progress_line(self) -> None:
        """
        Clear the current progress line (prepare for other output).
        """
        # Clear line with spaces, then return to start
        sys.stdout.write("\r" + " " * 100 + "\r")
        sys.stdout.flush()

    def print_final_summary(self) -> None:
        """
        Print final summary statistics after completion.
        """
        self.clear_progress_line()

        elapsed_time = time.time() - self.start_time
        avg_throughput = self.completed / elapsed_time if elapsed_time > 0 else 0

        # Format elapsed time as HH:MM:SS
        hours, remainder = divmod(int(elapsed_time), 3600)
        minutes, seconds = divmod(remainder, 60)
        time_str = f"{hours:02d}:{minutes:02d}:{seconds:02d}"

        print(f"\n{'='*60}")
        print(f"Batch Processing Complete")
        print(f"{'='*60}")
        print(f"Total items processed: {self.completed:,} / {self.total_items:,}")
        print(f"Total time: {time_str}")
        print(f"Average throughput: {avg_throughput:.2f} items/s")
        print(f"{'='*60}\n")

    def get_elapsed_time(self) -> str:
        """
        Get formatted elapsed time since start.

        Returns:
            Elapsed time as HH:MM:SS string
        """
        elapsed = time.time() - self.start_time
        hours, remainder = divmod(int(elapsed), 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def format_duration(seconds: float) -> str:
    """
    Format duration in seconds as human-readable string.

    Args:
        seconds: Duration in seconds

    Returns:
        Formatted string (e.g., "2h 15m 30s", "45m 12s", "23s")
    """
    if seconds < 60:
        return f"{int(seconds)}s"

    minutes, secs = divmod(int(seconds), 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"

    hours, mins = divmod(minutes, 60)
    return f"{hours}h {mins}m {secs}s"


# Example usage
if __name__ == "__main__":
    import random

    # Demo with 100 items, variable processing time
    reporter = ProgressReporter(total_items=100)

    print("Starting batch processing demo...\n")

    for i in range(100):
        # Simulate variable processing time
        time.sleep(random.uniform(0.01, 0.1))

        reporter.update(i + 1)
        reporter.print_progress()

    reporter.print_final_summary()
