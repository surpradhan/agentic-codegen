"""
Unit tests for retry logic and decorators.

Tests the retry decorator, circuit breaker, and fallback patterns
for resilient error handling.
"""

import pytest
import time
from unittest.mock import Mock, patch, call
from agentic_codegen.utils.retry import (
    RetryConfig,
    retry,
    CircuitBreaker,
    retry_with_fallback,
    retry_on_api_error,
    retry_on_transient_error,
)
from agentic_codegen.utils.exceptions import (
    APIError,
    TimeoutError as AgentTimeoutError,
    CircuitBreakerError,
)


class TestRetryConfig:
    """Test RetryConfig class for delay calculation."""

    def test_default_configuration(self):
        """Test default RetryConfig initialization."""
        config = RetryConfig()
        assert config.max_attempts == 3
        assert config.initial_delay == 1.0
        assert config.max_delay == 60.0
        assert config.backoff_factor == 2.0
        assert config.backoff_jitter is True
        assert config.exceptions == (Exception,)

    def test_custom_configuration(self):
        """Test custom RetryConfig initialization."""
        config = RetryConfig(
            max_attempts=5,
            initial_delay=0.5,
            max_delay=30.0,
            backoff_factor=1.5,
            backoff_jitter=False,
            exceptions=(ValueError, TypeError)
        )
        assert config.max_attempts == 5
        assert config.initial_delay == 0.5
        assert config.max_delay == 30.0
        assert config.backoff_factor == 1.5
        assert config.backoff_jitter is False
        assert ValueError in config.exceptions
        assert TypeError in config.exceptions

    def test_delay_calculation_without_jitter(self):
        """Test exponential backoff delay calculation without jitter."""
        config = RetryConfig(
            initial_delay=1.0,
            backoff_factor=2.0,
            backoff_jitter=False
        )

        # Attempt 0: 1.0 * 2^0 = 1.0
        assert config.get_delay(0) == 1.0

        # Attempt 1: 1.0 * 2^1 = 2.0
        assert config.get_delay(1) == 2.0

        # Attempt 2: 1.0 * 2^2 = 4.0
        assert config.get_delay(2) == 4.0

    def test_delay_respects_max_delay(self):
        """Test that delay doesn't exceed max_delay."""
        config = RetryConfig(
            initial_delay=10.0,
            max_delay=50.0,
            backoff_factor=2.0,
            backoff_jitter=False
        )

        # Without max_delay: 10 * 2^3 = 80
        # With max_delay: 50
        delay = config.get_delay(3)
        assert delay == 50.0

    def test_delay_with_jitter(self):
        """Test that jitter adds randomness to delay."""
        config = RetryConfig(
            initial_delay=10.0,
            backoff_factor=1.0,
            backoff_jitter=True,
            max_delay=100.0
        )

        # Get multiple delays to verify jitter
        delays = [config.get_delay(0) for _ in range(10)]

        # All should be around 10.0 ± 10% (1.0)
        for delay in delays:
            assert 10.0 <= delay <= 11.0

        # Should have some variation
        assert len(set(delays)) > 1


class TestRetryDecorator:
    """Test the retry decorator."""

    def test_success_on_first_attempt(self):
        """Test function that succeeds on first attempt."""
        call_count = 0

        @retry(max_attempts=3, initial_delay=0.01)
        def successful_func():
            nonlocal call_count
            call_count += 1
            return "success"

        result = successful_func()
        assert result == "success"
        assert call_count == 1

    def test_retry_after_failures(self):
        """Test function that fails then succeeds."""
        call_count = 0

        @retry(max_attempts=3, initial_delay=0.01)
        def sometimes_fails():
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise ValueError("Temporary failure")
            return "success"

        result = sometimes_fails()
        assert result == "success"
        assert call_count == 2

    def test_exhausts_retries_and_raises(self):
        """Test that exception is raised after max attempts."""
        call_count = 0

        @retry(max_attempts=3, initial_delay=0.01)
        def always_fails():
            nonlocal call_count
            call_count += 1
            raise ValueError("Always fails")

        with pytest.raises(ValueError) as exc_info:
            always_fails()

        assert call_count == 3
        assert "Always fails" in str(exc_info.value)

    def test_selective_exception_handling(self):
        """Test that decorator only retries specified exceptions."""
        call_count = 0

        @retry(max_attempts=3, initial_delay=0.01, exceptions=(ValueError,))
        def selective_retry():
            nonlocal call_count
            call_count += 1
            raise TypeError("This should not be retried")

        with pytest.raises(TypeError):
            selective_retry()

        # Should fail immediately, not retry
        assert call_count == 1

    def test_on_retry_callback(self):
        """Test that on_retry callback is called."""
        retry_callback = Mock()
        call_count = 0

        @retry(
            max_attempts=3,
            initial_delay=0.01,
            on_retry=retry_callback
        )
        def failing_func():
            nonlocal call_count
            call_count += 1
            if call_count < 3:
                raise ValueError("Fail")
            return "success"

        result = failing_func()
        assert result == "success"
        assert retry_callback.call_count == 2

    def test_on_failure_callback(self):
        """Test that on_failure callback is called when all retries fail."""
        failure_callback = Mock()

        @retry(
            max_attempts=2,
            initial_delay=0.01,
            on_failure=failure_callback
        )
        def always_fails():
            raise ValueError("Always fails")

        with pytest.raises(ValueError):
            always_fails()

        assert failure_callback.call_count == 1

    def test_preserves_function_signature(self):
        """Test that decorator preserves function name and docstring."""
        @retry(max_attempts=3)
        def documented_func():
            """This is a documented function."""
            return "result"

        assert documented_func.__name__ == "documented_func"
        assert "documented" in documented_func.__doc__

    def test_with_function_arguments(self):
        """Test retry decorator with function arguments."""
        call_count = 0

        @retry(max_attempts=3, initial_delay=0.01)
        def func_with_args(a, b, c=None):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("First attempt fails")
            return a + b + (c or 0)

        result = func_with_args(1, 2, c=3)
        assert result == 6
        assert call_count == 2


class TestCircuitBreaker:
    """Test the CircuitBreaker pattern."""

    def test_successful_calls_keep_circuit_closed(self):
        """Test that successful calls don't open the circuit."""
        breaker = CircuitBreaker(failure_threshold=3, recovery_timeout=0.1)

        def success_func():
            return "success"

        # Multiple successful calls
        for _ in range(5):
            result = breaker.call(success_func)
            assert result == "success"
            assert breaker.is_open is False
            assert breaker.failure_count == 0

    def test_failures_open_circuit(self):
        """Test that repeated failures open the circuit."""
        breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)

        def failing_func():
            raise ValueError("Always fails")

        # First failure
        with pytest.raises(ValueError):
            breaker.call(failing_func)
        assert breaker.failure_count == 1
        assert breaker.is_open is False

        # Second failure opens circuit
        with pytest.raises(ValueError):
            breaker.call(failing_func)
        assert breaker.failure_count == 2
        assert breaker.is_open is True

    def test_open_circuit_prevents_calls(self):
        """Test that open circuit prevents function execution."""
        breaker = CircuitBreaker(failure_threshold=1, recovery_timeout=0.1)

        call_count = 0
        def sometimes_fails():
            nonlocal call_count
            call_count += 1
            raise ValueError("Fail")

        # First call opens circuit
        with pytest.raises(ValueError):
            breaker.call(sometimes_fails)
        assert call_count == 1

        # Second call should be blocked without executing function
        with pytest.raises(CircuitBreakerError):
            breaker.call(sometimes_fails)
        assert call_count == 1  # Function not called

    def test_circuit_recovery_after_timeout(self):
        """Test that circuit attempts recovery after timeout."""
        breaker = CircuitBreaker(failure_threshold=1, recovery_timeout=0.05)

        call_count = 0
        def eventually_succeeds():
            nonlocal call_count
            call_count += 1
            if call_count <= 1:
                raise ValueError("First fails")
            return "success"

        # Open circuit
        with pytest.raises(ValueError):
            breaker.call(eventually_succeeds)
        assert breaker.is_open is True

        # Wait for recovery timeout
        time.sleep(0.1)

        # Circuit should attempt recovery
        result = breaker.call(eventually_succeeds)
        assert result == "success"
        assert breaker.is_open is False

    def test_retry_after_attribute(self):
        """Test that CircuitBreakerError contains retry_after."""
        breaker = CircuitBreaker(failure_threshold=1, recovery_timeout=30.0)

        def failing_func():
            raise ValueError("Fail")

        # Open circuit
        with pytest.raises(ValueError):
            breaker.call(failing_func)

        # Check retry_after on next call
        with pytest.raises(CircuitBreakerError) as exc_info:
            breaker.call(failing_func)
        assert exc_info.value.retry_after == 30.0


class TestRetryWithFallback:
    """Test the retry_with_fallback decorator."""

    def test_primary_succeeds(self):
        """Test fallback not called when primary succeeds."""
        fallback_mock = Mock(return_value="fallback")

        @retry_with_fallback(
            fallback_func=fallback_mock,
            max_attempts=2
        )
        def primary():
            return "primary"

        result = primary()
        assert result == "primary"
        fallback_mock.assert_not_called()

    def test_primary_fails_fallback_called(self):
        """Test fallback called when primary fails."""
        fallback_mock = Mock(return_value="fallback")
        call_count = 0

        @retry_with_fallback(
            fallback_func=fallback_mock,
            max_attempts=2
        )
        def primary():
            nonlocal call_count
            call_count += 1
            raise ValueError("Primary failed")

        result = primary()
        assert result == "fallback"
        assert call_count == 2  # Retried twice
        fallback_mock.assert_called_once()

    def test_fallback_with_arguments(self):
        """Test fallback receives same arguments as primary."""
        fallback_mock = Mock(return_value="fallback")

        @retry_with_fallback(fallback_func=fallback_mock)
        def primary(a, b, c=None):
            raise ValueError("Fail")

        result = primary(1, 2, c=3)
        assert result == "fallback"
        fallback_mock.assert_called_once_with(1, 2, c=3)


class TestConvenienceFunctions:
    """Test convenience functions for common retry patterns."""

    def test_retry_on_api_error(self):
        """Test retry_on_api_error decorator."""
        call_count = 0

        @retry_on_api_error
        def api_call():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise APIError("Rate limited", retryable=True)
            return "success"

        result = api_call()
        assert result == "success"
        assert call_count == 2

    def test_retry_on_api_error_with_timeout(self):
        """Test retry_on_api_error with timeout."""
        call_count = 0

        @retry_on_api_error
        def api_call():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise AgentTimeoutError("Timeout")
            return "success"

        result = api_call()
        assert result == "success"
        assert call_count == 2

    def test_retry_on_transient_error(self):
        """Test retry_on_transient_error decorator."""
        call_count = 0

        @retry_on_transient_error
        def transient_fail():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise APIError("Temporary error", retryable=True)
            return "success"

        result = transient_fail()
        assert result == "success"
        assert call_count == 2


class TestRetryIntegration:
    """Integration tests for retry patterns."""

    def test_retry_with_timing(self):
        """Test that retry decorator respects timing."""
        start_time = time.time()

        @retry(max_attempts=2, initial_delay=0.05)
        def fails_once():
            if time.time() - start_time < 0.02:
                raise ValueError("Fail")
            return "success"

        result = fails_once()
        assert result == "success"
        elapsed = time.time() - start_time
        # Should have waited at least the initial_delay
        assert elapsed >= 0.05

    def test_circuit_breaker_with_retry(self):
        """Test circuit breaker combined with retry logic."""
        breaker = CircuitBreaker(failure_threshold=2, recovery_timeout=0.1)
        call_count = 0

        @retry(max_attempts=2, initial_delay=0.01)
        def flaky_operation():
            nonlocal call_count
            call_count += 1
            if call_count <= 2:
                raise ValueError("Temporary failure")
            return "success"

        # First attempt through breaker should eventually succeed
        result = breaker.call(flaky_operation)
        assert result == "success"
        assert breaker.is_open is False

    def test_multiple_exception_types(self):
        """Test retry with multiple exception types."""
        call_count = 0

        @retry(
            max_attempts=3,
            initial_delay=0.01,
            exceptions=(ValueError, TypeError, RuntimeError)
        )
        def multi_error():
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise ValueError("First error")
            elif call_count == 2:
                raise TypeError("Second error")
            return "success"

        result = multi_error()
        assert result == "success"
        assert call_count == 3
