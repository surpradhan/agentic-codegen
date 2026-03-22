"""
LLM Provider Router - Abstraction for multi-provider LLM support.

Provides unified interface for different LLM APIs with intelligent
provider selection, fallback, and performance tracking.
"""

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple, cast

from .exceptions import APIError, ModelError
from .exceptions import TimeoutError as AgentTimeoutError
from .retry import retry

logger = logging.getLogger(__name__)


@dataclass
class ProviderStats:
    """Statistics for a single provider."""

    provider_name: str
    successful_calls: int = 0
    failed_calls: int = 0
    total_latency: float = 0.0
    min_latency: float = float("inf")
    max_latency: float = 0.0
    errors: List[str] = field(default_factory=list)

    @property
    def average_latency(self) -> float:
        """Calculate average latency."""
        if self.successful_calls == 0:
            return 0.0
        return self.total_latency / self.successful_calls

    @property
    def success_rate(self) -> float:
        """Calculate success rate as percentage."""
        total = self.successful_calls + self.failed_calls
        if total == 0:
            return 100.0
        return (self.successful_calls / total) * 100.0

    @property
    def is_healthy(self) -> bool:
        """Check if provider is healthy (>80% success rate)."""
        return self.success_rate >= 80.0

    def record_success(self, latency: float) -> None:
        """Record successful API call."""
        self.successful_calls += 1
        self.total_latency += latency
        self.min_latency = min(self.min_latency, latency)
        self.max_latency = max(self.max_latency, latency)

    def record_failure(self, error_msg: str) -> None:
        """Record failed API call."""
        self.failed_calls += 1
        self.errors.append(error_msg)
        # Keep only last 10 errors
        if len(self.errors) > 10:
            self.errors = self.errors[-10:]

    def reset(self) -> None:
        """Reset all statistics."""
        self.successful_calls = 0
        self.failed_calls = 0
        self.total_latency = 0.0
        self.min_latency = float("inf")
        self.max_latency = 0.0
        self.errors = []


class LLMProvider(ABC):
    """
    Abstract base class for LLM providers.

    Defines the interface that all LLM providers must implement.
    """

    def __init__(self, provider_name: str, api_key: Optional[str] = None):
        """
        Initialize provider.

        Args:
            provider_name: Name of the provider (e.g., 'groq', 'openai')
            api_key: API key for authentication
        """
        self.provider_name = provider_name
        self.api_key = api_key
        self.stats = ProviderStats(provider_name=provider_name)

    @abstractmethod
    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str,
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        timeout: int = 30,
    ) -> str:
        """
        Make a chat completion API call.

        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Model name/version to use
            temperature: Sampling temperature (0.0-2.0)
            max_tokens: Maximum tokens in response
            timeout: Request timeout in seconds

        Returns:
            Response text from the model

        Raises:
            APIError: If API call fails
            AgentTimeoutError: If request times out
        """
        pass

    @abstractmethod
    def get_available_models(self) -> List[str]:
        """
        Get list of available models for this provider.

        Returns:
            List of model names
        """
        pass

    def get_stats(self) -> Dict[str, Any]:
        """Get provider statistics."""
        return {
            "provider": self.provider_name,
            "successful_calls": self.stats.successful_calls,
            "failed_calls": self.stats.failed_calls,
            "success_rate": self.stats.success_rate,
            "avg_latency": self.stats.average_latency,
            "min_latency": self.stats.min_latency,
            "max_latency": self.stats.max_latency,
            "is_healthy": self.stats.is_healthy,
        }

    def reset_stats(self) -> None:
        """Reset provider statistics."""
        self.stats.reset()


class GroqProvider(LLMProvider):
    """Groq LLM provider implementation."""

    AVAILABLE_MODELS = [
        "mixtral-8x7b-32768",
        "mixtral-8x7b",
        "llama2-70b-4096",
    ]

    def __init__(self, api_key: str):
        """
        Initialize Groq provider.

        Args:
            api_key: Groq API key
        """
        super().__init__("groq", api_key)
        try:
            from groq import Groq

            self.client = Groq(api_key=api_key)
        except ImportError:
            raise ModelError("groq package not installed. Install with: pip install groq")

    @retry(
        max_attempts=3,
        initial_delay=1.0,
        exceptions=(APIError, AgentTimeoutError),
    )
    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str = "mixtral-8x7b-32768",
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        timeout: int = 30,
    ) -> str:
        """Make Groq API call."""
        start_time = time.time()

        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=cast(Any, messages),
                temperature=temperature,
                max_tokens=max_tokens or 4096,
                timeout=timeout,
            )
            latency = time.time() - start_time
            self.stats.record_success(latency)
            return response.choices[0].message.content or ""

        except Exception as e:
            error_msg = str(e)
            self.stats.record_failure(error_msg)

            if "timeout" in error_msg.lower() or "timed out" in error_msg.lower():
                raise AgentTimeoutError(f"Groq request timed out: {error_msg}")
            raise APIError(
                f"Groq API error: {error_msg}",
                context={"provider": "groq", "model": model},
                retryable=self._is_retryable_error(error_msg),
            )

    def get_available_models(self) -> List[str]:
        """Get available Groq models."""
        return self.AVAILABLE_MODELS

    @staticmethod
    def _is_retryable_error(error_msg: str) -> bool:
        """Check if error is retryable."""
        non_retryable = ["invalid", "unauthorized", "authentication", "api key"]
        error_lower = error_msg.lower()
        return not any(term in error_lower for term in non_retryable)


class OpenAIProvider(LLMProvider):
    """OpenAI LLM provider implementation."""

    AVAILABLE_MODELS = [
        "gpt-4-turbo-preview",
        "gpt-4",
        "gpt-3.5-turbo",
    ]

    def __init__(self, api_key: str):
        """
        Initialize OpenAI provider.

        Args:
            api_key: OpenAI API key
        """
        super().__init__("openai", api_key)
        try:
            from openai import OpenAI

            self.client = OpenAI(api_key=api_key)
        except ImportError:
            raise ModelError("openai package not installed. Install with: pip install openai")

    @retry(
        max_attempts=3,
        initial_delay=1.0,
        exceptions=(APIError, AgentTimeoutError),
    )
    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str = "gpt-4-turbo-preview",
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        timeout: int = 30,
    ) -> str:
        """Make OpenAI API call."""
        start_time = time.time()

        try:
            response = self.client.chat.completions.create(
                model=model,
                messages=cast(Any, messages),
                temperature=temperature,
                max_tokens=max_tokens or 4096,
                timeout=timeout,
            )
            latency = time.time() - start_time
            self.stats.record_success(latency)
            return response.choices[0].message.content or ""

        except Exception as e:
            error_msg = str(e)
            self.stats.record_failure(error_msg)

            if "timeout" in error_msg.lower():
                raise AgentTimeoutError(f"OpenAI request timed out: {error_msg}")
            raise APIError(
                f"OpenAI API error: {error_msg}",
                context={"provider": "openai", "model": model},
                retryable=self._is_retryable_error(error_msg),
            )

    def get_available_models(self) -> List[str]:
        """Get available OpenAI models."""
        return self.AVAILABLE_MODELS

    @staticmethod
    def _is_retryable_error(error_msg: str) -> bool:
        """Check if error is retryable."""
        non_retryable = ["invalid", "unauthorized", "authentication", "api key"]
        error_lower = error_msg.lower()
        return not any(term in error_lower for term in non_retryable)


class AnthropicProvider(LLMProvider):
    """Anthropic LLM provider implementation."""

    AVAILABLE_MODELS = [
        "claude-3-opus-20240229",
        "claude-3-sonnet-20240229",
        "claude-3-haiku-20240307",
    ]

    def __init__(self, api_key: str):
        """
        Initialize Anthropic provider.

        Args:
            api_key: Anthropic API key
        """
        super().__init__("anthropic", api_key)
        try:
            import anthropic

            self.client = anthropic.Anthropic(api_key=api_key)
        except ImportError:
            raise ModelError("anthropic package not installed. Install with: pip install anthropic")

    @retry(
        max_attempts=3,
        initial_delay=1.0,
        exceptions=(APIError, AgentTimeoutError),
    )
    def chat_complete(
        self,
        messages: List[Dict[str, str]],
        model: str = "claude-3-opus-20240229",
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        timeout: int = 30,
    ) -> str:
        """Make Anthropic API call."""
        start_time = time.time()

        try:
            response = self.client.messages.create(
                model=model,
                max_tokens=max_tokens or 4096,
                temperature=temperature,
                messages=cast(Any, messages),
                timeout=timeout,
            )
            latency = time.time() - start_time
            self.stats.record_success(latency)
            content = response.content[0]
            return content.text if hasattr(content, "text") else ""

        except Exception as e:
            error_msg = str(e)
            self.stats.record_failure(error_msg)

            if "timeout" in error_msg.lower():
                raise AgentTimeoutError(f"Anthropic request timed out: {error_msg}")
            raise APIError(
                f"Anthropic API error: {error_msg}",
                context={"provider": "anthropic", "model": model},
                retryable=self._is_retryable_error(error_msg),
            )

    def get_available_models(self) -> List[str]:
        """Get available Anthropic models."""
        return self.AVAILABLE_MODELS

    @staticmethod
    def _is_retryable_error(error_msg: str) -> bool:
        """Check if error is retryable."""
        non_retryable = ["invalid", "unauthorized", "authentication", "api key"]
        error_lower = error_msg.lower()
        return not any(term in error_lower for term in non_retryable)


class LLMRouter:
    """
    Intelligent router for LLM provider selection.

    Selects providers based on:
    - Model name (provider/model format)
    - Provider health (success rate)
    - Performance metrics (latency)
    - User preferences (fallback order)
    """

    def __init__(self, config: Dict[str, Any], fallback_order: Optional[List[str]] = None):
        """
        Initialize LLM router.

        Args:
            config: Configuration dict with API keys
            fallback_order: Preferred order of provider/model names
        """
        self.config = config
        self.providers: Dict[str, LLMProvider] = {}
        self.fallback_order = fallback_order or [
            "groq/mixtral-8x7b-32768",
            "openai/gpt-4-turbo-preview",
            "anthropic/claude-3-opus-20240229",
        ]

        self._initialize_providers()

    def _initialize_providers(self) -> None:  # noqa: C901
        """Initialize all available LLM providers."""
        # Initialize Groq
        if self.config.get("GROQ_API_KEY"):
            try:
                self.providers["groq"] = GroqProvider(self.config["GROQ_API_KEY"])
                logger.info("✓ Groq provider initialized")
            except Exception as e:
                logger.warning(f"✗ Failed to initialize Groq: {e}")

        # Initialize OpenAI
        if self.config.get("OPENAI_API_KEY"):
            try:
                self.providers["openai"] = OpenAIProvider(self.config["OPENAI_API_KEY"])
                logger.info("✓ OpenAI provider initialized")
            except Exception as e:
                logger.warning(f"✗ Failed to initialize OpenAI: {e}")

        # Initialize Anthropic
        if self.config.get("ANTHROPIC_API_KEY"):
            try:
                self.providers["anthropic"] = AnthropicProvider(self.config["ANTHROPIC_API_KEY"])
                logger.info("✓ Anthropic provider initialized")
            except Exception as e:
                logger.warning(f"✗ Failed to initialize Anthropic: {e}")

        if not self.providers:
            raise ModelError(
                "No LLM providers initialized. Please set at least one API key "
                "(GROQ_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY)"
            )

    def route_and_call(
        self,
        model_name: str,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: Optional[int] = None,
        timeout: int = 30,
    ) -> str:
        """
        Route to appropriate provider and make API call.

        Args:
            model_name: Model name (e.g., "groq/mixtral-8x7b")
            messages: List of message dicts
            temperature: Sampling temperature
            max_tokens: Maximum tokens
            timeout: Request timeout

        Returns:
            Model response text

        Raises:
            ModelError: If provider not available
            APIError: If API call fails
        """
        provider_name, model = self._parse_model_name(model_name)
        provider = self.providers.get(provider_name)

        if not provider:
            raise ModelError(f"Provider {provider_name} not available")

        logger.debug(f"Routing to {provider_name}/{model}")

        return provider.chat_complete(
            messages=messages,
            model=model,
            temperature=temperature,
            max_tokens=max_tokens,
            timeout=timeout,
        )

    @staticmethod
    def _parse_model_name(model_name: str) -> Tuple[str, str]:
        """
        Parse model name into provider and model.

        Args:
            model_name: Model name (e.g., "groq/mixtral-8x7b")

        Returns:
            Tuple of (provider, model)

        Raises:
            ModelError: If format invalid
        """
        if "/" not in model_name:
            raise ModelError(f"Invalid model name format: {model_name}. Use 'provider/model'")

        parts = model_name.split("/", 1)
        return parts[0].lower(), parts[1]

    def get_provider_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get statistics for all providers."""
        return {name: provider.get_stats() for name, provider in self.providers.items()}

    def get_available_providers(self) -> List[str]:
        """Get list of available providers."""
        return list(self.providers.keys())

    def get_healthy_providers(self) -> List[str]:
        """Get list of healthy providers (>80% success rate)."""
        return [name for name, provider in self.providers.items() if provider.stats.is_healthy]

    def reset_stats(self, provider_name: Optional[str] = None) -> None:
        """Reset provider statistics."""
        if provider_name:
            if provider_name in self.providers:
                self.providers[provider_name].reset_stats()
        else:
            for provider in self.providers.values():
                provider.reset_stats()
