"""
Model fallback strategy for handling LLM provider failures.

Provides intelligent model selection and fallback when primary
LLM providers fail.
"""

import logging
from typing import Dict, List, Optional, Any
from enum import Enum

from .exceptions import APIError, ModelError

logger = logging.getLogger(__name__)


class ModelProvider(str, Enum):
    """Enum of available LLM providers."""

    GROQ = "groq"
    OPENAI = "openai"
    ANTHROPIC = "anthropic"


class ModelFallbackStrategy:
    """
    Manages fallback strategy when LLM calls fail.

    Tries providers in priority order and tracks success/failure rates.
    """

    # Default fallback order (fastest -> most reliable -> highest quality)
    DEFAULT_FALLBACK_ORDER = [
        "groq/mixtral-8x7b",  # Fastest, cheapest
        "openai/gpt-4-turbo",  # Most reliable
        "anthropic/claude-3-opus",  # Highest quality
    ]

    def __init__(
        self,
        primary_model: str = "groq/mixtral-8x7b",
        fallback_order: Optional[List[str]] = None,
    ):
        """
        Initialize fallback strategy.

        Args:
            primary_model: Primary model to use
            fallback_order: List of models to try in order (including primary)
        """
        self.primary_model = primary_model
        self.fallback_order = fallback_order or self.DEFAULT_FALLBACK_ORDER
        self.failure_counts: Dict[str, int] = {model: 0 for model in self.fallback_order}
        self.success_counts: Dict[str, int] = {model: 0 for model in self.fallback_order}
        self.current_model_index = 0

    def get_next_model(self, skip_failed: bool = True) -> str:
        """
        Get the next model to try.

        Args:
            skip_failed: Whether to skip models that have failed recently

        Returns:
            Model name to use
        """
        if skip_failed:
            # Try to find a model that hasn't failed recently
            for i, model in enumerate(self.fallback_order):
                if self.failure_counts.get(model, 0) < 3:
                    self.current_model_index = i
                    return model

        # Fall back to iterating through all models
        model = self.fallback_order[self.current_model_index]
        self.current_model_index = (self.current_model_index + 1) % len(
            self.fallback_order
        )
        return model

    def record_success(self, model: str) -> None:
        """
        Record successful API call for a model.

        Args:
            model: Model name that succeeded
        """
        if model in self.success_counts:
            self.success_counts[model] += 1
            logger.debug(f"Model {model} success count: {self.success_counts[model]}")

        # Reset failure count on success
        if model in self.failure_counts:
            self.failure_counts[model] = 0

    def record_failure(self, model: str, exception: Exception) -> None:
        """
        Record failed API call for a model.

        Args:
            model: Model name that failed
            exception: Exception that was raised
        """
        if model in self.failure_counts:
            self.failure_counts[model] += 1
            logger.warning(
                f"Model {model} failure #{self.failure_counts[model]}: {exception}"
            )

    def get_success_rate(self, model: str) -> float:
        """
        Get success rate for a model.

        Args:
            model: Model name

        Returns:
            Success rate as percentage (0-100)
        """
        success = self.success_counts.get(model, 0)
        total = (
            success + self.failure_counts.get(model, 0)
        )

        if total == 0:
            return 100.0  # No data yet

        return (success / total) * 100.0

    def get_health_status(self) -> Dict[str, Any]:
        """
        Get health status of all models.

        Returns:
            Dictionary with health metrics for each model
        """
        return {
            model: {
                "successes": self.success_counts.get(model, 0),
                "failures": self.failure_counts.get(model, 0),
                "success_rate": self.get_success_rate(model),
            }
            for model in self.fallback_order
        }

    def reset_stats(self, model: Optional[str] = None) -> None:
        """
        Reset failure/success statistics.

        Args:
            model: Optional specific model to reset (resets all if None)
        """
        if model:
            self.failure_counts[model] = 0
            self.success_counts[model] = 0
        else:
            for model in self.fallback_order:
                self.failure_counts[model] = 0
                self.success_counts[model] = 0


def get_model_provider(model_name: str) -> str:
    """
    Extract provider from model name.

    Args:
        model_name: Model name (e.g., "groq/mixtral-8x7b")

    Returns:
        Provider name

    Raises:
        ModelError: If model name format is invalid
    """
    if "/" not in model_name:
        raise ModelError(f"Invalid model name format: {model_name}")

    provider = model_name.split("/")[0]

    if provider not in [p.value for p in ModelProvider]:
        raise ModelError(f"Unknown provider: {provider}")

    return provider


class FallbackModelManager:
    """
    Manages multiple LLM clients with fallback support.

    Handles provider initialization and fallback logic.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize model manager.

        Args:
            config: Configuration dictionary with API keys
        """
        self.config = config
        self.clients: Dict[str, Any] = {}
        self._initialize_clients()

    def _initialize_clients(self) -> None:
        """Initialize LLM clients for available providers."""
        # Try to initialize Groq
        if self.config.get("GROQ_API_KEY"):
            try:
                from groq import Groq

                self.clients["groq"] = Groq(api_key=self.config["GROQ_API_KEY"])
                logger.info("✓ Groq client initialized")
            except ImportError:
                logger.warning("✗ Groq not available (groq not installed)")
            except Exception as e:
                logger.warning(f"✗ Failed to initialize Groq: {e}")

        # Try to initialize OpenAI
        if self.config.get("OPENAI_API_KEY"):
            try:
                from openai import OpenAI

                self.clients["openai"] = OpenAI(api_key=self.config["OPENAI_API_KEY"])
                logger.info("✓ OpenAI client initialized")
            except ImportError:
                logger.warning("✗ OpenAI not available (openai not installed)")
            except Exception as e:
                logger.warning(f"✗ Failed to initialize OpenAI: {e}")

        # Try to initialize Anthropic
        if self.config.get("ANTHROPIC_API_KEY"):
            try:
                import anthropic

                self.clients["anthropic"] = anthropic.Anthropic(
                    api_key=self.config["ANTHROPIC_API_KEY"]
                )
                logger.info("✓ Anthropic client initialized")
            except ImportError:
                logger.warning("✗ Anthropic not available (anthropic not installed)")
            except Exception as e:
                logger.warning(f"✗ Failed to initialize Anthropic: {e}")

        if not self.clients:
            raise ModelError(
                "No LLM clients could be initialized. "
                "Please set at least one API key (GROQ_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY)"
            )

    def get_client(self, model_name: str) -> Any:
        """
        Get LLM client for a model.

        Args:
            model_name: Model name (e.g., "groq/mixtral-8x7b")

        Returns:
            LLM client instance

        Raises:
            ModelError: If provider not available
        """
        provider = get_model_provider(model_name)

        if provider not in self.clients:
            raise ModelError(
                f"Provider {provider} not available. "
                f"Available providers: {list(self.clients.keys())}"
            )

        return self.clients[provider]

    def get_available_providers(self) -> List[str]:
        """
        Get list of available providers.

        Returns:
            List of provider names
        """
        return list(self.clients.keys())


# Global instance (can be initialized by application)
_model_manager: Optional[FallbackModelManager] = None


def initialize_model_manager(config: Dict[str, Any]) -> None:
    """
    Initialize global model manager.

    Args:
        config: Configuration dictionary with API keys
    """
    global _model_manager
    _model_manager = FallbackModelManager(config)
    logger.info(f"Model manager initialized with providers: {_model_manager.get_available_providers()}")


def get_model_manager() -> FallbackModelManager:
    """
    Get global model manager.

    Returns:
        FallbackModelManager instance

    Raises:
        RuntimeError: If not initialized
    """
    global _model_manager
    if _model_manager is None:
        raise RuntimeError(
            "Model manager not initialized. Call initialize_model_manager() first."
        )
    return _model_manager
