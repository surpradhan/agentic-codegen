"""
Exception hierarchy for the Agentic Code Generator.

Provides a clear exception structure for different failure scenarios,
enabling proper error handling and recovery strategies.
"""

from typing import Optional, Dict, Any


class AgentException(Exception):
    """
    Base exception for all agent-related errors.

    All exceptions in this module inherit from this class to allow
    catching all agent-specific errors with a single except clause.
    """

    def __init__(self, message: str, context: Optional[Dict[str, Any]] = None):
        """
        Initialize the exception with message and context.

        Args:
            message: Error message describing what went wrong
            context: Optional dictionary with additional context (e.g., agent name, step)
        """
        self.message = message
        self.context = context or {}
        super().__init__(self.message)

    def __str__(self) -> str:
        """Return formatted error message with context if available."""
        if self.context:
            context_str = " | ".join(f"{k}={v}" for k, v in self.context.items())
            return f"{self.message} [{context_str}]"
        return self.message


class ValidationError(AgentException):
    """
    Raised when code validation fails.

    This includes:
    - Syntax errors in Python input code
    - Semantic errors that prevent analysis
    - Security validation failures (dangerous patterns)
    """
    pass


class AnalysisError(AgentException):
    """
    Raised when code analysis fails.

    This includes:
    - AST parsing failures
    - Type inference errors
    - Complexity analysis failures
    """
    pass


class TranslationError(AgentException):
    """
    Raised when code translation fails.

    This includes:
    - LLM generation failures
    - Template rendering failures
    - Language-specific translation errors
    """
    pass


class OptimizationError(AgentException):
    """
    Raised when code optimization fails.

    This includes:
    - Optimization strategy failures
    - Performance analysis failures
    """
    pass


class CompilationError(AgentException):
    """
    Raised when C++ (or target language) compilation fails.

    This includes:
    - Compiler errors (syntax, type mismatches)
    - Linker errors
    - Binary generation failures
    """
    pass


class ExecutionError(AgentException):
    """
    Raised when compiled code execution fails.

    This includes:
    - Runtime errors from generated code
    - Segmentation faults
    - Output validation failures
    """
    pass


class APIError(AgentException):
    """
    Raised when LLM API calls fail.

    This includes:
    - Authentication errors (invalid/missing API key)
    - Rate limiting (retry-able)
    - Timeout errors (retry-able)
    - Service unavailable errors (retry-able)
    - Invalid response format errors
    """

    def __init__(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        retryable: bool = False
    ):
        """
        Initialize API error with retry information.

        Args:
            message: Error message
            context: Additional context
            retryable: Whether this error should trigger a retry
        """
        super().__init__(message, context)
        self.retryable = retryable


class TimeoutError(AgentException):
    """
    Raised when an operation times out.

    This includes:
    - API call timeouts
    - Code execution timeouts
    - Compilation timeouts
    """
    pass


class ResourceError(AgentException):
    """
    Raised when resource limits are exceeded.

    This includes:
    - Out of memory errors
    - Disk space exhaustion
    - Process limit exceeded
    """
    pass


class ModelError(AgentException):
    """
    Raised when model-related errors occur.

    This includes:
    - Model not found
    - Model loading failures
    - Unsupported model architectures
    """
    pass


class VerificationError(AgentException):
    """
    Raised when verification/testing of generated code fails.

    This includes:
    - Test failures
    - Output mismatch
    - Behavior validation failures
    """
    pass


class RefinementError(AgentException):
    """
    Raised when code refinement fails.

    This includes:
    - Bug fixing failures
    - Optimization suggestion failures
    - Refactoring failures
    """
    pass


class CircuitBreakerError(AgentException):
    """
    Raised when circuit breaker is open.

    Indicates that an agent has failed repeatedly and is temporarily
    disabled to prevent cascading failures.
    """

    def __init__(
        self,
        message: str,
        context: Optional[Dict[str, Any]] = None,
        retry_after: Optional[float] = None
    ):
        """
        Initialize circuit breaker error.

        Args:
            message: Error message
            context: Additional context
            retry_after: Seconds to wait before retrying
        """
        super().__init__(message, context)
        self.retry_after = retry_after


# Exception grouping for error handling strategies

RETRYABLE_EXCEPTIONS = (
    APIError,
    TimeoutError,
)
"""Exceptions that might succeed if retried after a delay."""

FATAL_EXCEPTIONS = (
    ValidationError,
    AnalysisError,
    ResourceError,
)
"""Exceptions that likely won't succeed if simply retried."""

API_EXCEPTIONS = (
    APIError,
    ModelError,
)
"""Exceptions related to API calls and model operations."""

COMPILATION_EXCEPTIONS = (
    CompilationError,
    ExecutionError,
)
"""Exceptions related to code compilation and execution."""


def is_retryable(exception: Exception) -> bool:
    """
    Check if an exception is retryable.

    Args:
        exception: The exception to check

    Returns:
        True if the exception should trigger a retry
    """
    if isinstance(exception, APIError):
        return exception.retryable
    return isinstance(exception, RETRYABLE_EXCEPTIONS)


def get_exception_type_name(exception: Exception) -> str:
    """
    Get a human-readable exception type name.

    Args:
        exception: The exception

    Returns:
        The exception class name
    """
    return exception.__class__.__name__
