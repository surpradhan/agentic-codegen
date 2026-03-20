"""
Unit tests for exception hierarchy module.

Tests the exception classes and helper functions for proper error handling
and context tracking throughout the agent pipeline.
"""

import pytest
from agentic_codegen.utils.exceptions import (
    AgentException,
    ValidationError,
    AnalysisError,
    TranslationError,
    OptimizationError,
    CompilationError,
    ExecutionError,
    APIError,
    TimeoutError,
    ResourceError,
    ModelError,
    VerificationError,
    RefinementError,
    CircuitBreakerError,
    RETRYABLE_EXCEPTIONS,
    FATAL_EXCEPTIONS,
    API_EXCEPTIONS,
    COMPILATION_EXCEPTIONS,
    is_retryable,
    get_exception_type_name,
)


class TestAgentExceptionBase:
    """Test the base AgentException class."""

    def test_basic_initialization(self):
        """Test basic exception initialization."""
        exc = AgentException("Test error message")
        assert exc.message == "Test error message"
        assert exc.context == {}

    def test_initialization_with_context(self):
        """Test initialization with context dictionary."""
        context = {"agent": "analyzer", "step": 1, "code_length": 100}
        exc = AgentException("Analysis failed", context)
        assert exc.message == "Analysis failed"
        assert exc.context == context

    def test_string_representation_without_context(self):
        """Test string representation without context."""
        exc = AgentException("Simple error")
        assert str(exc) == "Simple error"

    def test_string_representation_with_context(self):
        """Test string representation with context."""
        context = {"agent": "translator", "iteration": 2}
        exc = AgentException("Translation failed", context)
        str_repr = str(exc)
        assert "Translation failed" in str_repr
        assert "agent=translator" in str_repr
        assert "iteration=2" in str_repr

    def test_inheritance_from_exception(self):
        """Test that AgentException inherits from Exception."""
        exc = AgentException("Test")
        assert isinstance(exc, Exception)

    def test_can_be_raised_and_caught(self):
        """Test that exception can be raised and caught."""
        with pytest.raises(AgentException) as exc_info:
            raise AgentException("Test error")
        assert exc_info.value.message == "Test error"

    def test_context_modification(self):
        """Test that context can be modified after creation."""
        exc = AgentException("Test", {"initial": "value"})
        exc.context["new_key"] = "new_value"
        assert "initial" in exc.context
        assert "new_key" in exc.context
        assert exc.context["new_key"] == "new_value"


class TestSpecificExceptionTypes:
    """Test specific exception types."""

    def test_validation_error(self):
        """Test ValidationError exception."""
        exc = ValidationError("Code has syntax errors")
        assert isinstance(exc, AgentException)
        assert exc.message == "Code has syntax errors"

    def test_analysis_error(self):
        """Test AnalysisError exception."""
        exc = AnalysisError("AST parsing failed")
        assert isinstance(exc, AgentException)

    def test_translation_error(self):
        """Test TranslationError exception."""
        exc = TranslationError("LLM generation failed")
        assert isinstance(exc, AgentException)

    def test_optimization_error(self):
        """Test OptimizationError exception."""
        exc = OptimizationError("Optimization strategy failed")
        assert isinstance(exc, AgentException)

    def test_compilation_error(self):
        """Test CompilationError exception."""
        exc = CompilationError("C++ compilation failed")
        assert isinstance(exc, AgentException)

    def test_execution_error(self):
        """Test ExecutionError exception."""
        exc = ExecutionError("Runtime error in generated code")
        assert isinstance(exc, AgentException)

    def test_timeout_error(self):
        """Test TimeoutError exception."""
        exc = TimeoutError("API call timed out after 30s")
        assert isinstance(exc, AgentException)

    def test_resource_error(self):
        """Test ResourceError exception."""
        exc = ResourceError("Out of memory")
        assert isinstance(exc, AgentException)

    def test_model_error(self):
        """Test ModelError exception."""
        exc = ModelError("Model not found")
        assert isinstance(exc, AgentException)

    def test_verification_error(self):
        """Test VerificationError exception."""
        exc = VerificationError("Output verification failed")
        assert isinstance(exc, AgentException)

    def test_refinement_error(self):
        """Test RefinementError exception."""
        exc = RefinementError("Refinement failed")
        assert isinstance(exc, AgentException)


class TestAPIError:
    """Test APIError exception with special handling."""

    def test_api_error_retryable_true(self):
        """Test APIError with retryable=True."""
        exc = APIError("Rate limited", retryable=True)
        assert exc.retryable is True
        assert exc.message == "Rate limited"

    def test_api_error_retryable_false(self):
        """Test APIError with retryable=False."""
        exc = APIError("Invalid API key", retryable=False)
        assert exc.retryable is False

    def test_api_error_default_retryable(self):
        """Test APIError default retryable is False."""
        exc = APIError("Generic API error")
        assert exc.retryable is False

    def test_api_error_with_context_and_retryable(self):
        """Test APIError with both context and retryable."""
        context = {"provider": "openai", "model": "gpt-4"}
        exc = APIError("API call failed", context=context, retryable=True)
        assert exc.context == context
        assert exc.retryable is True

    def test_api_error_string_representation(self):
        """Test APIError string representation."""
        context = {"provider": "groq"}
        exc = APIError("Timeout", context=context, retryable=True)
        str_repr = str(exc)
        assert "Timeout" in str_repr
        assert "provider=groq" in str_repr


class TestCircuitBreakerError:
    """Test CircuitBreakerError with retry information."""

    def test_circuit_breaker_error_basic(self):
        """Test basic CircuitBreakerError."""
        exc = CircuitBreakerError("Circuit is open")
        assert exc.message == "Circuit is open"
        assert exc.retry_after is None

    def test_circuit_breaker_error_with_retry_after(self):
        """Test CircuitBreakerError with retry_after."""
        exc = CircuitBreakerError("Circuit is open", retry_after=30.0)
        assert exc.retry_after == 30.0

    def test_circuit_breaker_error_with_context(self):
        """Test CircuitBreakerError with context."""
        context = {"agent": "translator", "failures": 5}
        exc = CircuitBreakerError("Circuit open", context=context, retry_after=60.0)
        assert exc.context == context
        assert exc.retry_after == 60.0

    def test_circuit_breaker_error_string_with_context(self):
        """Test CircuitBreakerError string representation."""
        context = {"provider": "openai"}
        exc = CircuitBreakerError("Service unavailable", context=context)
        str_repr = str(exc)
        assert "Service unavailable" in str_repr
        assert "provider=openai" in str_repr


class TestExceptionGrouping:
    """Test exception grouping constants."""

    def test_retryable_exceptions_tuple(self):
        """Test RETRYABLE_EXCEPTIONS tuple."""
        assert APIError in RETRYABLE_EXCEPTIONS
        assert TimeoutError in RETRYABLE_EXCEPTIONS
        assert len(RETRYABLE_EXCEPTIONS) == 2

    def test_fatal_exceptions_tuple(self):
        """Test FATAL_EXCEPTIONS tuple."""
        assert ValidationError in FATAL_EXCEPTIONS
        assert AnalysisError in FATAL_EXCEPTIONS
        assert ResourceError in FATAL_EXCEPTIONS

    def test_api_exceptions_tuple(self):
        """Test API_EXCEPTIONS tuple."""
        assert APIError in API_EXCEPTIONS
        assert ModelError in API_EXCEPTIONS

    def test_compilation_exceptions_tuple(self):
        """Test COMPILATION_EXCEPTIONS tuple."""
        assert CompilationError in COMPILATION_EXCEPTIONS
        assert ExecutionError in COMPILATION_EXCEPTIONS


class TestIsRetryable:
    """Test the is_retryable helper function."""

    def test_api_error_retryable_true(self):
        """Test is_retryable returns True for retryable APIError."""
        exc = APIError("Rate limited", retryable=True)
        assert is_retryable(exc) is True

    def test_api_error_retryable_false(self):
        """Test is_retryable returns False for non-retryable APIError."""
        exc = APIError("Invalid API key", retryable=False)
        assert is_retryable(exc) is False

    def test_timeout_error_is_retryable(self):
        """Test is_retryable returns True for TimeoutError."""
        exc = TimeoutError("Operation timed out")
        assert is_retryable(exc) is True

    def test_validation_error_not_retryable(self):
        """Test is_retryable returns False for ValidationError."""
        exc = ValidationError("Syntax error")
        assert is_retryable(exc) is False

    def test_compilation_error_not_retryable(self):
        """Test is_retryable returns False for CompilationError."""
        exc = CompilationError("Compilation failed")
        assert is_retryable(exc) is False

    def test_generic_exception_not_retryable(self):
        """Test is_retryable returns False for generic Exception."""
        exc = ValueError("Generic error")
        assert is_retryable(exc) is False


class TestGetExceptionTypeName:
    """Test the get_exception_type_name helper function."""

    def test_agent_exception_name(self):
        """Test getting name of AgentException."""
        exc = AgentException("Test")
        assert get_exception_type_name(exc) == "AgentException"

    def test_validation_error_name(self):
        """Test getting name of ValidationError."""
        exc = ValidationError("Error")
        assert get_exception_type_name(exc) == "ValidationError"

    def test_api_error_name(self):
        """Test getting name of APIError."""
        exc = APIError("Error")
        assert get_exception_type_name(exc) == "APIError"

    def test_circuit_breaker_error_name(self):
        """Test getting name of CircuitBreakerError."""
        exc = CircuitBreakerError("Error")
        assert get_exception_type_name(exc) == "CircuitBreakerError"

    def test_custom_exception_name(self):
        """Test getting name of custom exception."""
        exc = ValueError("Custom error")
        assert get_exception_type_name(exc) == "ValueError"


class TestExceptionHierarchy:
    """Test the complete exception hierarchy."""

    def test_all_agent_exceptions_inherit_from_base(self):
        """Test all specific exceptions inherit from AgentException."""
        exception_classes = [
            ValidationError,
            AnalysisError,
            TranslationError,
            OptimizationError,
            CompilationError,
            ExecutionError,
            APIError,
            TimeoutError,
            ResourceError,
            ModelError,
            VerificationError,
            RefinementError,
            CircuitBreakerError,
        ]

        for exc_class in exception_classes:
            exc = exc_class("Test")
            assert isinstance(exc, AgentException)

    def test_exception_chaining(self):
        """Test that exceptions can be chained with 'from'."""
        try:
            try:
                raise ValueError("Original error")
            except ValueError as e:
                raise TranslationError("Translation failed") from e
        except TranslationError as e:
            assert e.__cause__.__class__.__name__ == "ValueError"
            assert str(e.__cause__) == "Original error"

    def test_catching_all_agent_exceptions(self):
        """Test catching all AgentExceptions with single handler."""
        exceptions_to_test = [
            ValidationError("Error 1"),
            AnalysisError("Error 2"),
            APIError("Error 3", retryable=True),
            CompilationError("Error 4"),
        ]

        for exc in exceptions_to_test:
            with pytest.raises(AgentException):
                raise exc

    def test_selective_exception_catching(self):
        """Test selectively catching specific exception types."""
        # APIError should be caught by API-specific handler
        with pytest.raises(APIError):
            raise APIError("API error")

        # ValidationError should not be caught by retry handler
        with pytest.raises(ValidationError):
            raise ValidationError("Validation error")


class TestExceptionUseCases:
    """Test realistic use cases for exceptions."""

    def test_validation_pipeline(self):
        """Test exception flow through validation step."""
        def validate_code(code: str):
            if not code:
                raise ValidationError("Code cannot be empty")
            if "import os" in code:
                raise ValidationError("Dangerous import detected")
            return True

        # Should succeed
        assert validate_code("def hello(): print('hi')")

        # Should fail
        with pytest.raises(ValidationError) as exc_info:
            validate_code("")
        assert "empty" in str(exc_info.value).lower()

    def test_api_call_pipeline(self):
        """Test exception flow through API calls."""
        def call_api(provider: str, retryable: bool):
            if provider == "unavailable":
                raise APIError(
                    "Service temporarily unavailable",
                    context={"provider": provider},
                    retryable=True
                )
            elif provider == "invalid":
                raise APIError(
                    "Invalid API key",
                    context={"provider": provider},
                    retryable=False
                )
            return "success"

        # Check retryable error
        with pytest.raises(APIError) as exc_info:
            call_api("unavailable", True)
        assert exc_info.value.retryable is True

        # Check non-retryable error
        with pytest.raises(APIError) as exc_info:
            call_api("invalid", False)
        assert exc_info.value.retryable is False

    def test_circuit_breaker_pipeline(self):
        """Test exception flow with circuit breaker."""
        failure_count = 0

        def operation_with_circuit_breaker():
            nonlocal failure_count
            failure_count += 1
            if failure_count >= 5:
                raise CircuitBreakerError(
                    "Circuit breaker is open",
                    context={"failures": failure_count},
                    retry_after=60.0
                )
            return f"Success {failure_count}"

        # First few calls succeed
        for i in range(4):
            result = operation_with_circuit_breaker()
            assert f"Success {i+1}" in result

        # Circuit opens on 5th call
        with pytest.raises(CircuitBreakerError) as exc_info:
            operation_with_circuit_breaker()
        assert exc_info.value.retry_after == 60.0
        assert exc_info.value.context["failures"] == 5
