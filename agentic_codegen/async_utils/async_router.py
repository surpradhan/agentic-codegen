"""Async LLM Router for multi-provider support."""

import asyncio
from typing import Any, Dict, cast

from agentic_codegen.types.agent_types import AgentMessages


class AsyncLLMProvider:
    """Base class for async LLM providers."""

    async def chat_complete(
        self,
        messages: AgentMessages,
        model: str = "",
        temperature: float = 0.1,
        max_tokens: int = 4096,
        timeout: int = 60,
    ) -> str:
        """Get async chat completion.

        Args:
            messages: List of messages
            model: Model name
            temperature: Sampling temperature
            max_tokens: Max tokens in response
            timeout: Request timeout in seconds

        Returns:
            Response text
        """
        raise NotImplementedError


class AsyncGroqProvider(AsyncLLMProvider):
    """Async Groq provider."""

    def __init__(self, api_key: str):
        """Initialize Groq provider.

        Args:
            api_key: Groq API key
        """
        try:
            from groq import AsyncGroq

            self.client = AsyncGroq(api_key=api_key)
        except ImportError:
            raise ImportError("groq library required for AsyncGroqProvider")

    async def chat_complete(
        self,
        messages: AgentMessages,
        model: str = "mixtral-8x7b-32768",
        temperature: float = 0.1,
        max_tokens: int = 4096,
        timeout: int = 60,
    ) -> str:
        """Get async Groq completion."""
        try:
            response = await asyncio.wait_for(
                self.client.chat.completions.create(
                    model=model,
                    messages=cast(Any, messages),
                    temperature=temperature,
                    max_tokens=max_tokens,
                ),
                timeout=timeout,
            )
            return response.choices[0].message.content or ""
        except asyncio.TimeoutError:
            raise TimeoutError(f"Groq request timeout after {timeout}s")
        except Exception as e:
            raise RuntimeError(f"Groq API error: {str(e)}")


class AsyncOpenAIProvider(AsyncLLMProvider):
    """Async OpenAI provider."""

    def __init__(self, api_key: str):
        """Initialize OpenAI provider.

        Args:
            api_key: OpenAI API key
        """
        try:
            from openai import AsyncOpenAI

            self.client = AsyncOpenAI(api_key=api_key)
        except ImportError:
            raise ImportError("openai library required for AsyncOpenAIProvider")

    async def chat_complete(
        self,
        messages: AgentMessages,
        model: str = "gpt-4-turbo-preview",
        temperature: float = 0.1,
        max_tokens: int = 4096,
        timeout: int = 60,
    ) -> str:
        """Get async OpenAI completion."""
        try:
            response = await asyncio.wait_for(
                self.client.chat.completions.create(
                    model=model,
                    messages=cast(Any, messages),
                    temperature=temperature,
                    max_tokens=max_tokens,
                ),
                timeout=timeout,
            )
            return response.choices[0].message.content or ""
        except asyncio.TimeoutError:
            raise TimeoutError(f"OpenAI request timeout after {timeout}s")
        except Exception as e:
            raise RuntimeError(f"OpenAI API error: {str(e)}")


class AsyncAnthropicProvider(AsyncLLMProvider):
    """Async Anthropic provider."""

    def __init__(self, api_key: str):
        """Initialize Anthropic provider.

        Args:
            api_key: Anthropic API key
        """
        try:
            from anthropic import AsyncAnthropic

            self.client = AsyncAnthropic(api_key=api_key)
        except ImportError:
            raise ImportError("anthropic library required for AsyncAnthropicProvider")

    async def chat_complete(
        self,
        messages: AgentMessages,
        model: str = "claude-3-opus-20240229",
        temperature: float = 0.1,
        max_tokens: int = 4096,
        timeout: int = 60,
    ) -> str:
        """Get async Anthropic completion."""
        try:
            response = await asyncio.wait_for(
                self.client.messages.create(
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    messages=cast(Any, messages),
                ),
                timeout=timeout,
            )
            if response.content:
                content = response.content[0]
                return content.text if hasattr(content, "text") else ""
            return ""
        except asyncio.TimeoutError:
            raise TimeoutError(f"Anthropic request timeout after {timeout}s")
        except Exception as e:
            raise RuntimeError(f"Anthropic API error: {str(e)}")


class AsyncLLMRouter:
    """Async LLM Router for multi-provider support."""

    def __init__(self, config: Dict[str, Any]):
        """Initialize async router.

        Args:
            config: Configuration dict with API keys and settings
        """
        self.config = config
        self.providers: Dict[str, AsyncLLMProvider] = {}
        self.stats: Dict[str, Dict[str, Any]] = {}

        # Initialize available providers
        if "GROQ_API_KEY" in config:
            self.providers["groq"] = AsyncGroqProvider(config["GROQ_API_KEY"])
            self.stats["groq"] = {
                "calls": 0,
                "errors": 0,
                "total_time": 0.0,
            }

        if "OPENAI_API_KEY" in config:
            self.providers["openai"] = AsyncOpenAIProvider(config["OPENAI_API_KEY"])
            self.stats["openai"] = {
                "calls": 0,
                "errors": 0,
                "total_time": 0.0,
            }

        if "ANTHROPIC_API_KEY" in config:
            self.providers["anthropic"] = AsyncAnthropicProvider(config["ANTHROPIC_API_KEY"])
            self.stats["anthropic"] = {
                "calls": 0,
                "errors": 0,
                "total_time": 0.0,
            }

    async def route_and_call(
        self,
        model_name: str,
        messages: AgentMessages,
        temperature: float = 0.1,
        max_tokens: int = 4096,
        timeout: int = 60,
    ) -> str:
        """Route to appropriate provider and make async call.

        Args:
            model_name: Model identifier (provider/model)
            messages: Message list
            temperature: Sampling temperature
            max_tokens: Max tokens
            timeout: Request timeout

        Returns:
            Response text
        """
        # Extract provider from model name
        if "/" in model_name:
            provider_name, model = model_name.split("/", 1)
        else:
            provider_name = model_name
            model = ""

        provider = self.providers.get(provider_name)
        if not provider:
            raise ValueError(f"Unknown provider: {provider_name}")

        # Track statistics
        start_time = asyncio.get_event_loop().time()

        try:
            response = await provider.chat_complete(
                messages=messages,
                model=model,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=timeout,
            )
            duration = asyncio.get_event_loop().time() - start_time
            self._record_success(provider_name, duration)
            return response

        except Exception:
            self._record_error(provider_name)
            raise

    def _record_success(self, provider_name: str, duration: float) -> None:
        """Record successful call."""
        if provider_name in self.stats:
            self.stats[provider_name]["calls"] += 1
            self.stats[provider_name]["total_time"] += duration

    def _record_error(self, provider_name: str) -> None:
        """Record failed call."""
        if provider_name in self.stats:
            self.stats[provider_name]["errors"] += 1

    def get_stats(self) -> Dict[str, Dict[str, Any]]:
        """Get provider statistics."""
        return self.stats

    def get_provider_health(self) -> Dict[str, str]:
        """Get health status for each provider.

        Returns:
            Dict of provider -> status (healthy/degraded/unavailable)
        """
        health = {}
        for provider_name, stats in self.stats.items():
            if stats["calls"] == 0:
                health[provider_name] = "unknown"
            elif stats["errors"] == 0:
                health[provider_name] = "healthy"
            elif stats["errors"] / stats["calls"] < 0.1:
                health[provider_name] = "degraded"
            else:
                health[provider_name] = "unhealthy"
        return health
