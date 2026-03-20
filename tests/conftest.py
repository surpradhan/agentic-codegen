"""
Pytest configuration and shared fixtures for the test suite.

This module provides:
- Pytest configuration
- Mock providers for LLM testing
- Reusable fixtures for common test scenarios
- Helper utilities for mocking external dependencies
"""

import logging
import time
from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, Mock, patch

import pytest

from agentic_codegen.utils.llm_router import ProviderStats

# Configure logging for tests
logging.basicConfig(level=logging.DEBUG)


# ============================================================================
# Mock LLM Providers for Testing
# ============================================================================


class MockGroqProvider:
    """Mock Groq provider for testing."""

    def __init__(self, api_key: Optional[str] = None, fail_on_call: int = 0):
        """Initialize mock with optional failure simulation."""
        self.provider_name = "groq"
        self.api_key = api_key or "mock-groq-key"
        self.call_count = 0
        self.fail_on_call = fail_on_call
        self.stats = ProviderStats(provider_name="groq")

    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str = "mixtral-8x7b-32768",
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Mock chat completion."""
        self.call_count += 1

        if self.fail_on_call > 0 and self.call_count == self.fail_on_call:
            raise Exception("Mock Groq API error")

        return {
            "choices": [
                {"message": {"content": f"Mock response from Groq (call #{self.call_count})"}}
            ]
        }

    def get_available_models(self) -> List[str]:
        """Return available Groq models."""
        return ["mixtral-8x7b-32768", "llama2-70b-4096"]

    def get_stats(self) -> Dict[str, Any]:
        """Return provider statistics."""
        return {
            "provider": "groq",
            "successful_calls": self.stats.successful_calls,
            "failed_calls": self.stats.failed_calls,
            "success_rate": self.stats.success_rate,
            "avg_latency": self.stats.average_latency,
            "is_healthy": self.stats.is_healthy,
        }

    def reset_stats(self) -> None:
        """Reset provider statistics."""
        self.stats.reset()


class MockOpenAIProvider:
    """Mock OpenAI provider for testing."""

    def __init__(self, api_key: Optional[str] = None, fail_on_call: int = 0):
        """Initialize mock with optional failure simulation."""
        self.provider_name = "openai"
        self.api_key = api_key or "mock-openai-key"
        self.call_count = 0
        self.fail_on_call = fail_on_call
        self.stats = ProviderStats(provider_name="openai")

    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str = "gpt-4-turbo-preview",
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Mock chat completion."""
        self.call_count += 1

        if self.fail_on_call > 0 and self.call_count == self.fail_on_call:
            raise Exception("Mock OpenAI API error")

        return {
            "choices": [
                {"message": {"content": f"Mock response from OpenAI (call #{self.call_count})"}}
            ]
        }

    def get_available_models(self) -> List[str]:
        """Return available OpenAI models."""
        return ["gpt-4-turbo-preview", "gpt-3.5-turbo"]

    def get_stats(self) -> Dict[str, Any]:
        """Return provider statistics."""
        return {
            "provider": "openai",
            "successful_calls": self.stats.successful_calls,
            "failed_calls": self.stats.failed_calls,
            "success_rate": self.stats.success_rate,
            "avg_latency": self.stats.average_latency,
            "is_healthy": self.stats.is_healthy,
        }

    def reset_stats(self) -> None:
        """Reset provider statistics."""
        self.stats.reset()


class MockAnthropicProvider:
    """Mock Anthropic provider for testing."""

    def __init__(self, api_key: Optional[str] = None, fail_on_call: int = 0):
        """Initialize mock with optional failure simulation."""
        self.provider_name = "anthropic"
        self.api_key = api_key or "mock-anthropic-key"
        self.call_count = 0
        self.fail_on_call = fail_on_call
        self.stats = MagicMock()

    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str = "claude-3-opus-20240229",
        temperature: float = 0.7,
        max_tokens: int = 2000,
    ) -> Dict[str, Any]:
        """Mock chat completion."""
        self.call_count += 1

        if self.fail_on_call > 0 and self.call_count == self.fail_on_call:
            raise Exception("Mock Anthropic API error")

        return {
            "choices": [
                {"message": {"content": f"Mock response from Anthropic (call #{self.call_count})"}}
            ]
        }

    def get_available_models(self) -> List[str]:
        """Return available Anthropic models."""
        return ["claude-3-opus-20240229", "claude-3-sonnet-20240229"]

    def get_stats(self) -> Dict[str, Any]:
        """Return provider statistics."""
        return {
            "provider": "anthropic",
            "success_rate": 98.0,
            "avg_latency": 1.5,
        }


# ============================================================================
# Fixtures
# ============================================================================


@pytest.fixture
def mock_groq_provider():
    """Provide a mock Groq provider."""
    return MockGroqProvider()


@pytest.fixture
def mock_openai_provider():
    """Provide a mock OpenAI provider."""
    return MockOpenAIProvider()


@pytest.fixture
def mock_anthropic_provider():
    """Provide a mock Anthropic provider."""
    return MockAnthropicProvider()


@pytest.fixture
def mock_providers():
    """Provide all mock providers."""
    return {
        "groq": MockGroqProvider(),
        "openai": MockOpenAIProvider(),
        "anthropic": MockAnthropicProvider(),
    }


@pytest.fixture
def mock_system_calls():
    """Mock system calls for isolated testing."""
    with patch("os.system") as mock_os_system, patch("subprocess.run") as mock_subprocess, patch(
        "subprocess.check_output"
    ) as mock_check_output:
        mock_os_system.return_value = 0
        mock_subprocess.return_value = MagicMock(returncode=0, stdout="", stderr="")
        mock_check_output.return_value = b"success"

        yield {
            "os_system": mock_os_system,
            "subprocess_run": mock_subprocess,
            "check_output": mock_check_output,
        }


@pytest.fixture
def sample_code_snippets():
    """Provide sample Python code snippets for testing."""
    return {
        "simple": """
def add(a, b):
    return a + b
""",
        "fibonacci": """
def fibonacci(n):
    if n <= 1:
        return n
    return fibonacci(n-1) + fibonacci(n-2)
""",
        "matrix_multiply": """
def matrix_multiply(a, b):
    result = [[0 for _ in range(len(b[0]))] for _ in range(len(a))]
    for i in range(len(a)):
        for j in range(len(b[0])):
            for k in range(len(b)):
                result[i][j] += a[i][k] * b[k][j]
    return result
""",
        "invalid_syntax": "def broken function(",
        "dangerous_code": """
import os
os.system('rm -rf /')
""",
    }


@pytest.fixture
def temp_files(tmp_path):
    """Provide temporary files for testing."""
    # Create test files
    test_py = tmp_path / "test.py"
    test_py.write_text("def hello():\n    print('Hello')\n")

    test_cpp = tmp_path / "test.cpp"
    test_cpp.write_text("#include <iostream>\nint main() { return 0; }\n")

    return {
        "py_file": test_py,
        "cpp_file": test_cpp,
        "tmp_dir": tmp_path,
    }


@pytest.fixture
def mock_api_keys():
    """Provide mock API keys for testing."""
    return {
        "groq": "mock-groq-api-key-12345",
        "openai": "mock-openai-api-key-12345",
        "anthropic": "mock-anthropic-api-key-12345",
    }


# ============================================================================
# Pytest Configuration
# ============================================================================


def pytest_configure(config):
    """Configure pytest with custom markers."""
    config.addinivalue_line("markers", "unit: mark test as a unit test")
    config.addinivalue_line("markers", "integration: mark test as an integration test")
    config.addinivalue_line("markers", "slow: mark test as slow running")
    config.addinivalue_line("markers", "mock_api: mark test as requiring mocked API calls")


# ============================================================================
# Helper Functions
# ============================================================================


def create_mock_message(role: str = "assistant", content: str = "Mock response") -> Dict[str, str]:
    """Create a mock LLM message."""
    return {
        "role": role,
        "content": content,
    }


def create_mock_api_response(
    content: str = "Mock response", finish_reason: str = "stop", model: str = "gpt-4"
) -> Dict[str, Any]:
    """Create a mock LLM API response."""
    return {
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": content,
                },
                "finish_reason": finish_reason,
            }
        ],
        "model": model,
        "usage": {
            "prompt_tokens": 10,
            "completion_tokens": 20,
            "total_tokens": 30,
        },
    }
