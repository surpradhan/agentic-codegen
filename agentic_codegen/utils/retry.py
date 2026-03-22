"""
Retry logic and decorators for handling transient failures.

Implements exponential backoff with jitter for resilient API calls
and operation retries.
"""

import functools
import logging
import random
import time
from typing import Any, Callable, Optional, Tuple, Type

logger = logging.getLogger(__name__)


class RetryConfig:
    """Configuration for retry behavior."""

    def __init__(
        self,
        max_attempts: int = 3,
        initial_delay: float = 1.0,
        max_delay: float = 60.0,
        backoff_factor: float = 2.0,
        backoff_jitter: bool = True,
        exceptions: Tuple[Type[Exception], ...] = (Exception,),
    ):
        """
        Initialize retry configuration.

        Args:
            max_attempts: Maximum number of retry attempts (including initial)
            initial_delay: Initial delay in seconds between retries
            max_delay: Maximum delay in seconds between retries
            backoff_factor: Multiplier for exponential backoff
            backoff_jitter: Whether to add random jitter to delays
            exceptions: Tuple of exception types to catch and retry
        """
        self.max_attempts = max_attempts
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.backoff_factor = backoff_factor
        self.backoff_jitter = backoff_jitter
        self.exceptions = exceptions

    def get_delay(self, attempt: int) -> float:
        """
        Calculate delay for the given attempt number.

        Args:
            attempt: Attempt number (0-indexed)

        Returns:
            Delay in seconds
        """
        # Exponential backoff: initial_delay * (backoff_factor ^ attempt)
        delay = self.initial_delay * (self.backoff_factor**attempt)
        delay = min(delay, self.max_delay)

        # Add jitter to prevent thundering herd
        if self.backoff_jitter:
            jitter = random.uniform(0, delay * 0.1)  # Up to 10% jitter
            delay += jitter

        return delay


def retry(
    max_attempts: int = 3,
    initial_delay: float = 1.0,
    max_delay: float = 60.0,
    backoff_factor: float = 2.0,
    backoff_jitter: bool = True,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
    on_retry: Optional[Callable[[int, Exception], None]] = None,
    on_failure: Optional[Callable[[Exception], None]] = None,
) -> Callable[..., Any]:
    """
    Decorator for retrying functions with exponential backoff.

    Args:
        max_attempts: Maximum number of retry attempts (including initial)
        initial_delay: Initial delay in seconds between retries
        max_delay: Maximum delay in seconds between retries
        backoff_factor: Multiplier for exponential backoff
        backoff_jitter: Whether to add random jitter to delays
        exceptions: Tuple of exception types to catch and retry
        on_retry: Optional callback called before each retry (attempt_num, exception)
        on_failure: Optional callback called if all retries fail (exception)

    Returns:
        Decorator function

    Example:
        @retry(
            max_attempts=3,
            initial_delay=1.0,
            exceptions=(APIError, TimeoutError)
        )
        def call_llm_api(prompt: str) -> str:
            return client.chat.completions.create(...)
    """
    config = RetryConfig(
        max_attempts=max_attempts,
        initial_delay=initial_delay,
        max_delay=max_delay,
        backoff_factor=backoff_factor,
        backoff_jitter=backoff_jitter,
        exceptions=exceptions,
    )

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            last_exception = None

            for attempt in range(config.max_attempts):
                try:
                    return func(*args, **kwargs)

                except config.exceptions as e:
                    last_exception = e

                    # Check if this is the last attempt
                    if attempt >= config.max_attempts - 1:
                        logger.error(
                            f"All {config.max_attempts} attempts failed for {func.__name__}: {e}"
                        )
                        if on_failure:
                            on_failure(e)
                        raise

                    # Calculate delay and log
                    delay = config.get_delay(attempt)
                    logger.warning(
                        f"Attempt {attempt + 1}/{config.max_attempts} failed "
                        f"for {func.__name__}: {e}. "
                        f"Retrying in {delay:.2f}s..."
                    )

                    if on_retry:
                        on_retry(attempt + 1, e)

                    time.sleep(delay)

            # This should not be reached, but just in case
            if last_exception:
                raise last_exception

        return wrapper

    return decorator


class CircuitBreaker:
    """
    Circuit breaker pattern for preventing cascading failures.

    Tracks failures for a service and temporarily disables calls
    when failure rate exceeds threshold.
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        expected_exception: Type[Exception] = Exception,
    ):
        """
        Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before attempting recovery
            expected_exception: Exception type to track
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception

        self.failure_count = 0
        self.last_failure_time: Optional[float] = None
        self.is_open = False

    def call(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """
        Execute function through circuit breaker.

        Args:
            func: Function to execute
            *args: Function arguments
            **kwargs: Function keyword arguments

        Returns:
            Function return value

        Raises:
            CircuitBreakerError: If circuit is open
        """
        from .exceptions import CircuitBreakerError

        # Check if we should attempt recovery
        if self.is_open:
            if self._should_attempt_recovery():
                logger.info(f"Attempting recovery for {func.__name__}")
                self.is_open = False
                self.failure_count = 0
            else:
                raise CircuitBreakerError(
                    f"Circuit breaker open for {func.__name__}",
                    retry_after=self.recovery_timeout,
                )

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result

        except self.expected_exception:
            self._on_failure()
            raise

    def _on_success(self) -> None:
        """Called when function succeeds."""
        self.failure_count = 0

    def _on_failure(self) -> None:
        """Called when function fails."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.failure_count >= self.failure_threshold:
            logger.error(f"Circuit breaker opened after {self.failure_count} failures")
            self.is_open = True

    def _should_attempt_recovery(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if self.last_failure_time is None:
            return True
        return time.time() - self.last_failure_time >= self.recovery_timeout


def retry_with_fallback(
    fallback_func: Callable[..., Any],
    max_attempts: int = 2,
    exceptions: Tuple[Type[Exception], ...] = (Exception,),
) -> Callable[..., Any]:
    """
    Decorator for retrying with a fallback function.

    Args:
        fallback_func: Function to call if primary fails
        max_attempts: Maximum retry attempts for primary
        exceptions: Exceptions to catch

    Returns:
        Decorator function

    Example:
        @retry_with_fallback(fallback_func=use_fallback_model)
        def use_primary_model(prompt: str) -> str:
            return client.chat.completions.create(...)
    """

    def decorator(func: Callable[..., Any]) -> Callable[..., Any]:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            # Try primary function
            for attempt in range(max_attempts):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt < max_attempts - 1:
                        logger.warning(f"Primary function failed (attempt {attempt + 1}): {e}")
                        time.sleep(2**attempt)  # Exponential backoff
                    else:
                        logger.warning(f"Primary failed, using fallback: {e}")

            # Use fallback
            return fallback_func(*args, **kwargs)

        return wrapper

    return decorator


# Convenience functions for common retry patterns


def retry_on_api_error(func: Callable[..., Any]) -> Callable[..., Any]:
    """Retry on API errors with exponential backoff."""
    from .exceptions import APIError, TimeoutError

    result: Callable[..., Any] = retry(
        max_attempts=3,
        initial_delay=1.0,
        backoff_factor=2.0,
        exceptions=(APIError, TimeoutError),
    )(func)
    return result


def retry_on_transient_error(func: Callable[..., Any]) -> Callable[..., Any]:
    """Retry on any retryable error."""
    from .exceptions import RETRYABLE_EXCEPTIONS

    result: Callable[..., Any] = retry(
        max_attempts=3,
        initial_delay=1.0,
        backoff_factor=2.0,
        exceptions=RETRYABLE_EXCEPTIONS,
    )(func)
    return result
