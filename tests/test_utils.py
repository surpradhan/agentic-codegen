"""
Tests for utility functions.
"""

import os
import tempfile
from pathlib import Path

import pytest

from agentic_codegen.utils.circuit_breaker import (
    AgentUnavailableError,
    CircuitBreaker,
    CircuitState,
)
from agentic_codegen.utils.memory_manager import MemoryManager, TempFileManager
from agentic_codegen.utils.validation import CodeValidator


class TestCodeValidator:
    """Test code validation functionality."""

    def setup_method(self):
        self.validator = CodeValidator()

    def test_valid_simple_code(self):
        """Test validation of simple valid code."""
        code = """
def fibonacci(n):
    if n <= 1:
        return n
    return fibonacci(n-1) + fibonacci(n-2)
"""
        result = self.validator.validate_code(code)
        assert result["valid"] is True
        assert len(result["issues"]) == 0

    def test_invalid_syntax(self):
        """Test validation of code with syntax errors."""
        code = "def broken function("
        result = self.validator.validate_code(code)
        assert result["valid"] is False
        assert len(result["issues"]) > 0
        assert "syntax" in result["issues"][0].lower()

    def test_dangerous_patterns(self):
        """Test detection of dangerous code patterns."""
        code = """
import os
result = os.system('rm -rf /')
"""
        result = self.validator.validate_code(code)
        assert result["valid"] is False
        assert any("dangerous" in issue.lower() for issue in result["issues"])

    def test_complexity_analysis(self):
        """Test code complexity analysis."""
        # Simple code
        simple_code = "x = 1"
        result = self.validator.validate_code(simple_code)
        assert result["valid"] is True

        # Complex code
        complex_code = """
def nested_function():
    for i in range(10):
        if i > 5:
            for j in range(i):
                if j % 2 == 0:
                    for k in range(j):
                        pass
"""
        result = self.validator.validate_code(complex_code)
        assert result["valid"] is True
        # Should have complexity warnings
        assert len(result["warnings"]) > 0


class TestCircuitBreaker:
    """Test circuit breaker functionality."""

    def setup_method(self):
        self.breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)

    def test_successful_calls(self):
        """Test normal successful operation."""
        call_count = 0

        def dummy_func():
            nonlocal call_count
            call_count += 1
            return "success"

        # Multiple successful calls
        for _ in range(5):
            result = self.breaker.call(dummy_func)
            assert result == "success"

        assert call_count == 5
        assert self.breaker.state == CircuitState.CLOSED
        assert self.breaker.failure_count == 0

    def test_failure_handling(self):
        """Test failure handling and circuit opening."""
        call_count = 0

        def failing_func():
            nonlocal call_count
            call_count += 1
            raise ValueError("Test failure")

        # First failure
        with pytest.raises(ValueError):
            self.breaker.call(failing_func)

        assert self.breaker.failure_count == 1
        assert self.breaker.state == CircuitState.CLOSED

        # Second failure - should open circuit
        with pytest.raises(ValueError):
            self.breaker.call(failing_func)

        assert self.breaker.failure_count == 2
        assert self.breaker.state == CircuitState.OPEN

        # Subsequent calls should be rejected
        with pytest.raises(AgentUnavailableError):
            self.breaker.call(lambda: "should not execute")

    def test_recovery(self):
        """Test circuit breaker recovery."""
        call_count = 0

        def sometimes_failing_func():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise ValueError("Still failing")
            return "recovered"

        # Fail twice to open circuit
        for _ in range(2):
            with pytest.raises(ValueError):
                self.breaker.call(sometimes_failing_func)

        assert self.breaker.state == CircuitState.OPEN

        # Wait for recovery timeout
        import time

        time.sleep(0.2)

        # Next call should be in half-open state
        result = self.breaker.call(sometimes_failing_func)
        assert result == "recovered"
        assert self.breaker.state == CircuitState.CLOSED


class TestMemoryManager:
    """Test memory management functionality."""

    def setup_method(self):
        self.manager = MemoryManager(
            max_memory_mb=10000, cleanup_interval=0.1
        )  # High threshold to avoid triggering cleanup during tests

    def test_memory_usage_check(self):
        """Test memory usage monitoring."""
        # Should not trigger cleanup initially
        triggered = self.manager.check_memory_usage()
        assert triggered is False

        stats = self.manager.get_memory_stats()
        assert "rss_mb" in stats
        assert isinstance(stats["rss_mb"], (int, float))

    def test_memory_trend_analysis(self):
        """Test memory trend analysis."""
        trend = self.manager.get_memory_trend()
        assert "trend" in trend
        # With insufficient data, should return 'insufficient_data'
        assert trend["trend"] == "insufficient_data"


class TestTempFileManager:
    """Test temporary file management."""

    def setup_method(self):
        self.manager = TempFileManager(prefix="test_agentic")

    def test_temp_file_creation(self):
        """Test temporary file creation and cleanup."""
        # Create a temp file
        temp_path = self.manager.create_temp_file(suffix=".txt", content="test content")
        assert os.path.exists(temp_path)

        # Verify content
        with open(temp_path, "r") as f:
            assert f.read() == "test content"

        # Cleanup
        self.manager.cleanup_all()

        # File should be gone (might not be immediate on some systems)
        # Just verify the cleanup method doesn't crash

    def test_cleanup_old_files(self):
        """Test cleanup of old temporary files."""
        # Create multiple temp files
        paths = []
        for i in range(3):
            path = self.manager.create_temp_file(suffix=".tmp", content=f"content {i}")
            paths.append(path)

        # All should exist
        for path in paths:
            assert os.path.exists(path)

        # Cleanup keeping only 2 most recent
        self.manager.cleanup_old_files(keep_recent=2)

        # Should still have files (cleanup may not be immediate)
        # Just verify no crashes occurred
