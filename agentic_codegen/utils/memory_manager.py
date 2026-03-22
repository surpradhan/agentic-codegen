"""
Memory management and cleanup utilities.
"""

import gc
import os
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Tuple

import psutil

from .logger import get_logger

logger = get_logger(__name__)


class MemoryManager:
    """Manages memory usage and cleanup operations."""

    def __init__(self, max_memory_mb: int = 500, cleanup_interval: int = 300):
        """
        Initialize memory manager.

        Args:
            max_memory_mb: Maximum memory usage before triggering cleanup
            cleanup_interval: Seconds between automatic cleanup checks
        """
        self.max_memory_mb = max_memory_mb
        self.cleanup_interval = cleanup_interval
        self.process = psutil.Process()
        self.last_cleanup = time.time()

        # Memory usage history for monitoring
        self.memory_history: List[Tuple[float, float]] = []
        self.max_history_size = 100

        logger.info(
            f"Memory manager initialized: max_memory={max_memory_mb}MB, "
            f"cleanup_interval={cleanup_interval}s"
        )

    def check_memory_usage(self) -> bool:
        """
        Check if memory usage is above threshold.

        Returns:
            True if cleanup was triggered, False otherwise
        """
        try:
            memory_mb = self.get_memory_usage_mb()

            # Store in history
            self.memory_history.append((time.time(), memory_mb))
            if len(self.memory_history) > self.max_history_size:
                self.memory_history.pop(0)

            if memory_mb > self.max_memory_mb:
                logger.warning(
                    f"Memory usage ({memory_mb:.1f}MB) exceeds threshold ({self.max_memory_mb}MB)"
                )
                self.force_cleanup()
                return True

            # Periodic cleanup
            if time.time() - self.last_cleanup > self.cleanup_interval:
                self.periodic_cleanup()
                self.last_cleanup = time.time()

            return False

        except Exception as e:
            logger.error(f"Memory check failed: {e}")
            return False

    def get_memory_usage_mb(self) -> float:
        """Get current memory usage in MB."""
        try:
            memory_bytes = self.process.memory_info().rss
            return float(memory_bytes) / (1024 * 1024)
        except Exception as e:
            logger.error(f"Failed to get memory usage: {e}")
            return 0.0

    def force_cleanup(self) -> None:
        """Force immediate cleanup operations."""
        logger.info("Performing forced memory cleanup")

        # Force garbage collection
        collected = gc.collect()
        logger.debug(f"Garbage collector freed {collected} objects")

        # Clear any cached data in agents (if implemented)
        self._clear_agent_caches()

        # Clean up temporary files
        self.cleanup_temp_files()

        # Log memory after cleanup
        after_memory = self.get_memory_usage_mb()
        logger.info(f"Memory after cleanup: {after_memory:.1f}MB")

    def periodic_cleanup(self) -> None:
        """Perform periodic cleanup operations."""
        logger.debug("Performing periodic cleanup")

        # Light garbage collection
        gc.collect(0)  # Only collect generation 0

        # Clean up old temp files
        self.cleanup_temp_files(max_age_hours=1)

    def _clear_agent_caches(self) -> None:
        """Clear any cached data in agents."""
        # This would be implemented when agents have caching
        # For now, it's a placeholder
        pass

    def cleanup_temp_files(self, max_age_hours: int = 24) -> None:
        """Clean up temporary files older than specified hours."""
        try:
            temp_dir = Path(tempfile.gettempdir())
            agentic_temp_pattern = "agentic_codegen_*"
            deleted_count = 0

            # Find and delete old temp files
            for temp_file in temp_dir.glob(agentic_temp_pattern):
                try:
                    # Check file age
                    file_age_hours = (time.time() - temp_file.stat().st_mtime) / 3600
                    if file_age_hours > max_age_hours:
                        temp_file.unlink()
                        deleted_count += 1
                        logger.debug(f"Deleted old temp file: {temp_file}")
                except Exception as e:
                    logger.debug(f"Failed to delete temp file {temp_file}: {e}")

            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} temporary files")

        except Exception as e:
            logger.error(f"Temp file cleanup failed: {e}")

    def get_memory_stats(self) -> Dict[str, float]:
        """Get detailed memory statistics."""
        try:
            mem_info = self.process.memory_info()
            mem_percent = self.process.memory_percent()

            return {
                "rss_mb": mem_info.rss / (1024 * 1024),
                "vms_mb": mem_info.vms / (1024 * 1024),
                "percent": mem_percent,
                "max_allowed_mb": self.max_memory_mb,
                "history_size": len(self.memory_history),
                "last_cleanup": self.last_cleanup,
            }
        except Exception as e:
            logger.error(f"Failed to get memory stats: {e}")
            return {}

    def get_memory_trend(self) -> Dict[str, object]:
        """Analyze memory usage trend."""
        if len(self.memory_history) < 2:
            return {"trend": "insufficient_data"}

        # Calculate trend over last 10 measurements
        recent = self.memory_history[-10:]
        if len(recent) < 2:
            return {"trend": "insufficient_data"}

        # Simple linear trend
        times, values = zip(*recent)
        time_span = times[-1] - times[0]
        value_change = values[-1] - values[0]

        if time_span > 0:
            trend_per_second = value_change / time_span
            trend_per_minute = trend_per_second * 60

            if abs(trend_per_minute) < 1:  # Less than 1MB/min change
                trend = "stable"
            elif trend_per_minute > 0:
                trend = "increasing"
            else:
                trend = "decreasing"
        else:
            trend = "unknown"

        return {
            "trend": trend,
            "change_per_minute": trend_per_minute if "trend_per_minute" in locals() else 0,
            "data_points": len(recent),
        }


class TempFileManager:
    """Manages temporary files for the application."""

    def __init__(self, prefix: str = "agentic_codegen"):
        self.prefix = prefix
        self.temp_files: List[str] = []
        self.max_temp_files = 100

    def create_temp_file(self, suffix: str = "", content: str = "") -> str:
        """
        Create a temporary file.

        Args:
            suffix: File suffix (e.g., '.cpp', '.py')
            content: Initial content to write

        Returns:
            Path to the temporary file
        """
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=suffix, prefix=self.prefix, delete=False
            ) as f:
                if content:
                    f.write(content)
                temp_path = f.name

            self.temp_files.append(temp_path)

            # Clean up old temp files if we have too many
            if len(self.temp_files) > self.max_temp_files:
                self.cleanup_old_files(keep_recent=50)

            logger.debug(f"Created temp file: {temp_path}")
            return temp_path

        except Exception as e:
            logger.error(f"Failed to create temp file: {e}")
            raise

    def cleanup_old_files(self, keep_recent: int = 20) -> None:
        """Clean up old temporary files, keeping the most recent ones."""
        try:
            # Sort by modification time (newest first)
            sorted_files = sorted(
                self.temp_files,
                key=lambda x: os.path.getmtime(x) if os.path.exists(x) else 0,
                reverse=True,
            )

            # Keep only the most recent files
            files_to_delete = sorted_files[keep_recent:]

            deleted_count = 0
            for file_path in files_to_delete:
                try:
                    if os.path.exists(file_path):
                        os.unlink(file_path)
                        deleted_count += 1
                except Exception as e:
                    logger.debug(f"Failed to delete {file_path}: {e}")

            # Update our tracking list
            self.temp_files = sorted_files[:keep_recent]

            if deleted_count > 0:
                logger.info(f"Cleaned up {deleted_count} old temporary files")

        except Exception as e:
            logger.error(f"Temp file cleanup failed: {e}")

    def cleanup_all(self) -> None:
        """Clean up all tracked temporary files."""
        deleted_count = 0
        for file_path in self.temp_files:
            try:
                if os.path.exists(file_path):
                    os.unlink(file_path)
                    deleted_count += 1
            except Exception as e:
                logger.debug(f"Failed to delete {file_path}: {e}")

        self.temp_files.clear()
        logger.info(f"Cleaned up all {deleted_count} temporary files")


# Global instances
memory_manager = MemoryManager()
temp_file_manager = TempFileManager()


def get_memory_manager() -> MemoryManager:
    """Get the global memory manager instance."""
    return memory_manager


def get_temp_file_manager() -> TempFileManager:
    """Get the global temp file manager instance."""
    return temp_file_manager


def check_memory_threshold() -> bool:
    """Convenience function to check memory usage."""
    return memory_manager.check_memory_usage()


def create_temp_file(suffix: str = "", content: str = "") -> str:
    """Convenience function to create a temporary file."""
    return temp_file_manager.create_temp_file(suffix, content)
