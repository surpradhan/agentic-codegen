"""Type definitions for agent I/O and configuration."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TypedDict


# ============================================================================
# TypedDicts for Configuration and Context
# ============================================================================


class CodeAnalysisDict(TypedDict, total=False):
    """Code analysis results structure."""

    complexity: int
    has_recursion: bool
    functions: int
    classes: int
    imports: List[str]
    language: str
    line_count: int
    estimated_tokens: int


class CompilationResultDict(TypedDict, total=False):
    """C++ compilation results."""

    success: bool
    output: str
    error_message: Optional[str]
    execution_time_ms: float
    warnings: List[str]


class LLMRouterConfigDict(TypedDict, total=False):
    """LLM Router configuration."""

    GROQ_API_KEY: str
    OPENAI_API_KEY: str
    ANTHROPIC_API_KEY: str
    PRIMARY_MODEL: str
    FALLBACK_MODELS: List[str]
    TIMEOUT_SECONDS: int
    MAX_RETRIES: int
    BACKOFF_FACTOR: float


class AgentConfigDict(TypedDict, total=False):
    """Agent configuration."""

    model: str
    temperature: float
    max_tokens: int
    timeout_seconds: int


class SystemConfigDict(TypedDict, total=False):
    """System configuration."""

    MAX_ITERATIONS: int
    CACHE_ENABLED: bool
    CACHE_SIZE: int
    LOG_LEVEL: str
    DATABASE_URL: Optional[str]


# ============================================================================
# Dataclasses for Agent Results
# ============================================================================


@dataclass
class ErrorContext:
    """Error context and metadata."""

    error_type: str
    message: str
    traceback: Optional[str] = None
    timestamp: Optional[str] = None
    agent_name: Optional[str] = None
    step_number: Optional[int] = None
    retry_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "error_type": self.error_type,
            "message": self.message,
            "traceback": self.traceback,
            "timestamp": self.timestamp,
            "agent_name": self.agent_name,
            "step_number": self.step_number,
            "retry_count": self.retry_count,
        }


@dataclass
class ValidationResult:
    """Code validation results."""

    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    syntax_valid: bool = True
    semantics_valid: bool = True
    security_valid: bool = True
    dangerous_patterns: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "is_valid": self.is_valid,
            "errors": self.errors,
            "warnings": self.warnings,
            "syntax_valid": self.syntax_valid,
            "semantics_valid": self.semantics_valid,
            "security_valid": self.security_valid,
            "dangerous_patterns": self.dangerous_patterns,
        }


@dataclass
class CompilationResult:
    """Code compilation results."""

    success: bool
    output: str
    error_message: Optional[str] = None
    execution_time_ms: float = 0.0
    warnings: List[str] = field(default_factory=list)
    exit_code: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "output": self.output,
            "error_message": self.error_message,
            "execution_time_ms": self.execution_time_ms,
            "warnings": self.warnings,
            "exit_code": self.exit_code,
        }


@dataclass
class CodeAnalysis:
    """Code analysis results."""

    complexity: int
    has_recursion: bool
    functions: int
    classes: int
    imports: List[str] = field(default_factory=list)
    language: str = "python"
    line_count: int = 0
    estimated_tokens: int = 0
    dependencies: Dict[str, str] = field(default_factory=dict)
    estimated_effort: str = "medium"

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "complexity": self.complexity,
            "has_recursion": self.has_recursion,
            "functions": self.functions,
            "classes": self.classes,
            "imports": self.imports,
            "language": self.language,
            "line_count": self.line_count,
            "estimated_tokens": self.estimated_tokens,
            "dependencies": self.dependencies,
            "estimated_effort": self.estimated_effort,
        }


@dataclass
class AgentResult:
    """Result from agent execution."""

    success: bool
    code: str
    agent_name: str
    step_number: int
    metadata: Dict[str, Any] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    execution_time_ms: float = 0.0
    tokens_used: Optional[int] = None
    error_context: Optional[ErrorContext] = None

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "success": self.success,
            "code": self.code,
            "agent_name": self.agent_name,
            "step_number": self.step_number,
            "metadata": self.metadata,
            "errors": self.errors,
            "warnings": self.warnings,
            "execution_time_ms": self.execution_time_ms,
            "tokens_used": self.tokens_used,
            "error_context": self.error_context.to_dict()
            if self.error_context
            else None,
        }


# ============================================================================
# Type Aliases for Common Patterns
# ============================================================================

AgentMessage = Dict[str, str]  # {"role": "user/assistant", "content": "..."}
AgentMessages = List[AgentMessage]
CodeDict = Dict[str, str]  # Language -> Code mapping
MetricsDict = Dict[str, float]  # Metric name -> value
