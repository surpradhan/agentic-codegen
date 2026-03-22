"""
Circuit breaker pattern for robust agent error handling.
"""

import time
from enum import Enum
from typing import Any, Callable, Dict, Optional, Type

from .logger import get_logger

logger = get_logger(__name__)


class CircuitState(Enum):
    """Circuit breaker states."""

    CLOSED = "closed"  # Normal operation
    OPEN = "open"  # Failing, requests rejected
    HALF_OPEN = "half_open"  # Testing if service recovered


class CircuitBreakerError(Exception):
    """Exception raised when circuit breaker is open."""

    pass


class AgentUnavailableError(CircuitBreakerError):
    """Exception raised when an agent is temporarily unavailable."""

    pass


class CircuitBreaker:
    """
    Circuit breaker implementation for agent error handling.

    Prevents cascading failures by temporarily stopping calls to failing agents.
    """

    def __init__(
        self,
        failure_threshold: int = 3,
        recovery_timeout: float = 60.0,
        expected_exception: Type[Exception] = Exception,
        name: str = "CircuitBreaker",
    ) -> None:
        """
        Initialize circuit breaker.

        Args:
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Time in seconds before attempting recovery
            expected_exception: Exception type to catch
            name: Name for logging purposes
        """
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.expected_exception = expected_exception
        self.name = name

        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.last_failure_time: Optional[float] = None

        logger.info(
            f"Circuit breaker '{name}' initialized: threshold={failure_threshold}, "
            f"timeout={recovery_timeout}s"
        )

    def call(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """
        Execute function with circuit breaker protection.

        Args:
            func: Function to execute
            *args: Positional arguments for function
            **kwargs: Keyword arguments for function

        Returns:
            Function result

        Raises:
            AgentUnavailableError: If circuit is open
            Exception: Original function exceptions
        """
        if self.state == CircuitState.OPEN:
            if not self._should_attempt_reset():
                logger.warning(f"Circuit breaker '{self.name}' is OPEN - rejecting call")
                raise AgentUnavailableError(f"Agent '{self.name}' is temporarily unavailable")

            # Try one request in half-open state
            self.state = CircuitState.HALF_OPEN
            logger.info(f"Circuit breaker '{self.name}' moving to HALF_OPEN state")

        try:
            result = func(*args, **kwargs)
            self._on_success()
            return result

        except self.expected_exception as e:
            self._on_failure()
            raise e

    def _should_attempt_reset(self) -> bool:
        """Check if enough time has passed to attempt recovery."""
        if self.last_failure_time is None:
            return True

        elapsed = time.time() - self.last_failure_time
        return elapsed >= self.recovery_timeout

    def _on_success(self) -> None:
        """Handle successful function call."""
        if self.state == CircuitState.HALF_OPEN:
            logger.info(f"Circuit breaker '{self.name}' recovered - moving to CLOSED")
            self.state = CircuitState.CLOSED
            self.failure_count = 0
        elif self.state == CircuitState.CLOSED:
            # Reset failure count on success
            self.failure_count = max(0, self.failure_count - 1)

    def _on_failure(self) -> None:
        """Handle failed function call."""
        self.failure_count += 1
        self.last_failure_time = time.time()

        if self.state == CircuitState.HALF_OPEN:
            # Failed during recovery test - go back to open
            logger.warning(f"Circuit breaker '{self.name}' recovery failed - back to OPEN")
            self.state = CircuitState.OPEN
        elif self.state == CircuitState.CLOSED and self.failure_count >= self.failure_threshold:
            # Too many failures - open the circuit
            logger.error(
                f"Circuit breaker '{self.name}' opening after {self.failure_count} failures"
            )
            self.state = CircuitState.OPEN

    def get_status(self) -> Dict[str, Any]:
        """Get current circuit breaker status."""
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "last_failure_time": self.last_failure_time,
            "next_attempt_time": self.last_failure_time + self.recovery_timeout
            if self.last_failure_time
            else None,
        }


class AgentCircuitBreaker(CircuitBreaker):
    """Specialized circuit breaker for AI agents."""

    def __init__(self, agent_name: str, **kwargs: Any) -> None:
        super().__init__(
            failure_threshold=kwargs.get("failure_threshold", 3),
            recovery_timeout=kwargs.get("recovery_timeout", 120.0),  # 2 minutes for agents
            expected_exception=kwargs.get("expected_exception", Exception),
            name=agent_name,
        )

        # Agent-specific settings
        self.max_consecutive_failures = kwargs.get("max_consecutive_failures", 5)
        self.backoff_multiplier = kwargs.get("backoff_multiplier", 1.5)

    def _on_failure(self) -> None:
        """Enhanced failure handling for agents."""
        super()._on_failure()

        # Implement exponential backoff for recovery timeout
        if self.failure_count > 1:
            self.recovery_timeout *= self.backoff_multiplier
            logger.info(
                f"Circuit breaker '{self.name}' backoff increased to {self.recovery_timeout}s"
            )

        # Permanent failure after too many consecutive failures
        if self.failure_count >= self.max_consecutive_failures:
            logger.critical(
                f"Circuit breaker '{self.name}' permanently disabled "
                f"after {self.failure_count} failures"
            )
            # In a real system, you might want to alert administrators here


class AgentRegistry:
    """Registry for managing multiple agent circuit breakers."""

    def __init__(self) -> None:
        self.breakers: Dict[str, AgentCircuitBreaker] = {}
        self.global_stats: Dict[str, int] = {
            "total_calls": 0,
            "total_failures": 0,
            "active_breakers": 0,
        }

    def register_agent(self, agent_name: str, **kwargs: Any) -> AgentCircuitBreaker:
        """Register a new agent with circuit breaker."""
        if agent_name in self.breakers:
            logger.warning(f"Agent '{agent_name}' already registered, returning existing breaker")
            return self.breakers[agent_name]

        breaker = AgentCircuitBreaker(agent_name, **kwargs)
        self.breakers[agent_name] = breaker
        self.global_stats["active_breakers"] += 1

        logger.info(f"Registered agent '{agent_name}' with circuit breaker")
        return breaker

    def get_breaker(self, agent_name: str) -> Optional[AgentCircuitBreaker]:
        """Get circuit breaker for an agent."""
        return self.breakers.get(agent_name)

    def call_agent(
        self, agent_name: str, func: Callable[..., Any], *args: Any, **kwargs: Any
    ) -> Any:
        """Call an agent function with circuit breaker protection."""
        breaker = self.get_breaker(agent_name)
        if not breaker:
            logger.warning(
                f"No circuit breaker registered for agent '{agent_name}', calling directly"
            )
            return func(*args, **kwargs)

        self.global_stats["total_calls"] += 1

        try:
            result = breaker.call(func, *args, **kwargs)
            return result
        except AgentUnavailableError:
            self.global_stats["total_failures"] += 1
            raise
        except Exception as e:
            self.global_stats["total_failures"] += 1
            raise e

    def get_global_stats(self) -> Dict[str, int]:
        """Get global statistics."""
        return self.global_stats.copy()

    def get_all_status(self) -> Dict[str, Any]:
        """Get status of all circuit breakers."""
        return {name: breaker.get_status() for name, breaker in self.breakers.items()}

    def reset_breaker(self, agent_name: str) -> None:
        """Reset a specific circuit breaker."""
        breaker = self.get_breaker(agent_name)
        if breaker:
            breaker.state = CircuitState.CLOSED
            breaker.failure_count = 0
            breaker.last_failure_time = None
            logger.info(f"Reset circuit breaker for agent '{agent_name}'")

    def reset_all(self) -> None:
        """Reset all circuit breakers."""
        for name in list(self.breakers.keys()):
            self.reset_breaker(name)
        logger.info("Reset all circuit breakers")


# Global registry instance
agent_registry = AgentRegistry()


def get_agent_registry() -> AgentRegistry:
    """Get the global agent registry."""
    return agent_registry


def register_agent_breaker(agent_name: str, **kwargs: Any) -> AgentCircuitBreaker:
    """Convenience function to register an agent breaker."""
    return agent_registry.register_agent(agent_name, **kwargs)


def call_with_breaker(
    agent_name: str, func: Callable[..., Any], *args: Any, **kwargs: Any
) -> Any:
    """Convenience function to call agent with breaker protection."""
    return agent_registry.call_agent(agent_name, func, *args, **kwargs)
