"""
Unit tests for LLM router and provider abstraction.

Tests the provider interface, statistics tracking, router selection logic,
and multi-provider failover.
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from agentic_codegen.utils.llm_router import (
    ProviderStats,
    LLMProvider,
    LLMRouter,
)
from agentic_codegen.utils.exceptions import ModelError, APIError


class TestProviderStats:
    """Test provider statistics tracking."""

    def test_default_initialization(self):
        """Test default initialization of ProviderStats."""
        stats = ProviderStats(provider_name="test_provider")

        assert stats.provider_name == "test_provider"
        assert stats.successful_calls == 0
        assert stats.failed_calls == 0
        assert stats.total_latency == 0.0
        assert stats.min_latency == float("inf")
        assert stats.max_latency == 0.0
        assert stats.errors == []

    def test_success_rate_calculation_all_success(self):
        """Test success rate with all successful calls."""
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 10
        stats.failed_calls = 0

        assert stats.success_rate == 100.0

    def test_success_rate_calculation_all_failures(self):
        """Test success rate with all failed calls."""
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 0
        stats.failed_calls = 10

        assert stats.success_rate == 0.0

    def test_success_rate_calculation_mixed(self):
        """Test success rate with mixed results."""
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 8
        stats.failed_calls = 2

        assert stats.success_rate == 80.0

    def test_success_rate_no_calls(self):
        """Test success rate with no calls."""
        stats = ProviderStats(provider_name="test")
        assert stats.success_rate == 100.0  # Healthy by default

    def test_average_latency_calculation(self):
        """Test average latency calculation."""
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 3
        stats.total_latency = 9.0

        assert stats.average_latency == 3.0

    def test_average_latency_no_calls(self):
        """Test average latency with no calls."""
        stats = ProviderStats(provider_name="test")
        assert stats.average_latency == 0.0

    def test_record_success(self):
        """Test recording successful calls."""
        stats = ProviderStats(provider_name="test")

        stats.record_success(1.5)
        assert stats.successful_calls == 1
        assert stats.total_latency == 1.5
        assert stats.min_latency == 1.5
        assert stats.max_latency == 1.5

        stats.record_success(0.5)
        assert stats.successful_calls == 2
        assert stats.total_latency == 2.0
        assert stats.min_latency == 0.5
        assert stats.max_latency == 1.5

    def test_record_failure(self):
        """Test recording failed calls."""
        stats = ProviderStats(provider_name="test")

        stats.record_failure("Connection error")
        assert stats.failed_calls == 1
        assert "Connection error" in stats.errors

        stats.record_failure("Timeout")
        assert stats.failed_calls == 2
        assert "Timeout" in stats.errors

    def test_error_history_limit(self):
        """Test that error history is limited to last 10."""
        stats = ProviderStats(provider_name="test")

        # Add 15 errors
        for i in range(15):
            stats.record_failure(f"Error {i}")

        # Should only keep last 10
        assert len(stats.errors) == 10
        assert "Error 5" in stats.errors  # First 5 removed
        assert "Error 14" in stats.errors  # Last one included

    def test_is_healthy_threshold(self):
        """Test health check with 80% threshold."""
        stats = ProviderStats(provider_name="test")

        # 79% success rate = unhealthy
        stats.successful_calls = 79
        stats.failed_calls = 21
        assert stats.is_healthy is False

        # 80% success rate = healthy
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 80
        stats.failed_calls = 20
        assert stats.is_healthy is True

        # 100% success rate = healthy
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 100
        stats.failed_calls = 0
        assert stats.is_healthy is True

    def test_reset_statistics(self):
        """Test resetting statistics."""
        stats = ProviderStats(provider_name="test")
        stats.successful_calls = 10
        stats.failed_calls = 5
        stats.total_latency = 50.0
        stats.min_latency = 0.5
        stats.max_latency = 10.0
        stats.errors = ["Error 1", "Error 2"]

        stats.reset()

        assert stats.successful_calls == 0
        assert stats.failed_calls == 0
        assert stats.total_latency == 0.0
        assert stats.min_latency == float("inf")
        assert stats.max_latency == 0.0
        assert stats.errors == []


class TestLLMRouter:
    """Test LLM router functionality."""

    def test_router_initialization_with_mock_providers(self, mock_providers):
        """Test LLMRouter initialization with mock providers."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
            "ANTHROPIC_API_KEY": "test-anthropic-key",
        }

        # Mock the provider classes
        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider') as mock_anthropic_class:

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.return_value = mock_providers["openai"]
            mock_anthropic_class.return_value = mock_providers["anthropic"]

            router = LLMRouter(config)

            assert "groq" in router.providers
            assert "openai" in router.providers
            assert "anthropic" in router.providers

    def test_router_no_providers_raises_error(self):
        """Test that router raises error if no providers available."""
        config = {}  # No API keys

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider') as mock_anthropic_class:

            # All providers fail to initialize
            mock_groq_class.side_effect = Exception("No API key")
            mock_openai_class.side_effect = Exception("No API key")
            mock_anthropic_class.side_effect = Exception("No API key")

            with pytest.raises(ModelError) as exc_info:
                LLMRouter(config)
            assert "No LLM providers initialized" in str(exc_info.value)

    def test_parse_model_name_valid_format(self):
        """Test parsing model name with valid format."""
        provider, model = LLMRouter._parse_model_name("groq/mixtral-8x7b-32768")
        assert provider == "groq"
        assert model == "mixtral-8x7b-32768"

    def test_parse_model_name_case_insensitive(self):
        """Test that provider name is case insensitive."""
        provider, model = LLMRouter._parse_model_name("GROQ/mixtral-8x7b")
        assert provider == "groq"

    def test_parse_model_name_with_special_characters(self):
        """Test parsing model name with special characters."""
        provider, model = LLMRouter._parse_model_name("openai/gpt-4-turbo-preview")
        assert provider == "openai"
        assert model == "gpt-4-turbo-preview"

    def test_parse_model_name_invalid_format(self):
        """Test parsing model name with invalid format."""
        with pytest.raises(ModelError) as exc_info:
            LLMRouter._parse_model_name("invalid_model")
        assert "Invalid model name format" in str(exc_info.value)

    def test_get_available_providers(self, mock_providers):
        """Test getting list of available providers."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider') as mock_anthropic_class:

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.return_value = mock_providers["openai"]
            mock_anthropic_class.side_effect = Exception("No key")

            router = LLMRouter(config)
            providers = router.get_available_providers()

            assert "groq" in providers
            assert "openai" in providers
            assert "anthropic" not in providers

    def test_get_healthy_providers(self, mock_providers):
        """Test getting list of healthy providers."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.return_value = mock_providers["openai"]

            router = LLMRouter(config)

            # Mark Groq as unhealthy
            router.providers["groq"].stats.successful_calls = 10
            router.providers["groq"].stats.failed_calls = 100

            healthy = router.get_healthy_providers()
            assert "openai" in healthy
            assert "groq" not in healthy

    def test_get_provider_stats(self, mock_providers):
        """Test getting provider statistics."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.return_value = mock_providers["openai"]

            router = LLMRouter(config)
            stats = router.get_provider_stats()

            assert "groq" in stats
            assert "openai" in stats
            assert "provider" in stats["groq"]
            assert "success_rate" in stats["groq"]

    def test_reset_stats_specific_provider(self, mock_providers):
        """Test resetting statistics for a specific provider."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.return_value = mock_providers["openai"]

            router = LLMRouter(config)

            # Add some stats
            router.providers["groq"].stats.successful_calls = 10
            router.providers["openai"].stats.successful_calls = 20

            # Reset only Groq
            router.reset_stats("groq")

            assert router.providers["groq"].stats.successful_calls == 0
            assert router.providers["openai"].stats.successful_calls == 20

    def test_reset_all_stats(self, mock_providers):
        """Test resetting statistics for all providers."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.return_value = mock_providers["openai"]

            router = LLMRouter(config)

            # Add some stats
            router.providers["groq"].stats.successful_calls = 10
            router.providers["openai"].stats.successful_calls = 20

            # Reset all
            router.reset_stats()

            assert router.providers["groq"].stats.successful_calls == 0
            assert router.providers["openai"].stats.successful_calls == 0


class TestLLMRouterIntegration:
    """Integration tests for LLM router with real usage patterns."""

    def test_route_and_call_with_available_provider(self, mock_providers):
        """Test routing and calling with available provider."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider'), \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            mock_groq_class.return_value = mock_providers["groq"]

            router = LLMRouter(config)

            # Mock the chat_complete method
            router.providers["groq"].chat_complete = Mock(
                return_value="Mock response from Groq"
            )

            messages = [{"role": "user", "content": "Hello"}]
            result = router.route_and_call(
                "groq/mixtral-8x7b-32768",
                messages,
                temperature=0.7
            )

            assert result == "Mock response from Groq"
            router.providers["groq"].chat_complete.assert_called_once()

    def test_route_and_call_provider_not_available(self, mock_providers):
        """Test routing when provider not available."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            mock_groq_class.return_value = mock_providers["groq"]
            mock_openai_class.side_effect = Exception("No key")

            router = LLMRouter(config)

            with pytest.raises(ModelError) as exc_info:
                router.route_and_call(
                    "openai/gpt-4",
                    [{"role": "user", "content": "Hello"}]
                )
            assert "Provider openai not available" in str(exc_info.value)

    def test_multiple_provider_stats_tracking(self, mock_providers):
        """Test that stats are tracked per provider."""
        config = {
            "GROQ_API_KEY": "test-groq-key",
            "OPENAI_API_KEY": "test-openai-key",
        }

        with patch('agentic_codegen.utils.llm_router.GroqProvider') as mock_groq_class, \
             patch('agentic_codegen.utils.llm_router.OpenAIProvider') as mock_openai_class, \
             patch('agentic_codegen.utils.llm_router.AnthropicProvider'):

            groq_provider = mock_providers["groq"]
            openai_provider = mock_providers["openai"]

            mock_groq_class.return_value = groq_provider
            mock_openai_class.return_value = openai_provider

            router = LLMRouter(config)

            # Track a success on Groq
            groq_provider.stats.record_success(0.5)
            # Track a failure on OpenAI
            openai_provider.stats.record_failure("Network error")

            stats = router.get_provider_stats()

            assert stats["groq"]["successful_calls"] == 1
            assert stats["openai"]["failed_calls"] == 1
