"""Security validators for code safety."""

import re
from typing import List, Optional

from agentic_codegen.types.agent_types import ValidationResult


class SecurityValidator:
    """Validates code for security risks."""

    # Dangerous patterns for different languages
    PYTHON_DANGEROUS_PATTERNS = [
        r"exec\s*\(",
        r"eval\s*\(",
        r"__import__\s*\(",
        r"compile\s*\(",
        r"globals\s*\(",
        r"locals\s*\(",
        r"vars\s*\(",
        r"dir\s*\(",
        r"getattr\s*\(",
        r"setattr\s*\(",
        r"delattr\s*\(",
        r"hasattr\s*\(",
        r"type\s*\(",
        r"repr\s*\(",
        r"os\.system\s*\(",
        r"os\.popen\s*\(",
        r"subprocess\.",
        r"open\s*\(",
        r"input\s*\(",
        r"raw_input\s*\(",
        r"__loader__",
        r"__builtins__",
        r"__name__\s*==",
        r"socket\.",
        r"urllib\.",
        r"requests\.",
    ]

    CPP_DANGEROUS_PATTERNS = [
        r"system\s*\(",
        r"popen\s*\(",
        r"fork\s*\(",
        r"exec\w*\s*\(",
        r"std::system\s*\(",
        r"getenv\s*\(",
        r"setenv\s*\(",
        r"unsetenv\s*\(",
        r"putenv\s*\(",
        r"#include\s*<unistd\.h>",
        r"#include\s*<stdlib\.h>",
    ]

    RUST_DANGEROUS_PATTERNS = [
        r"unsafe\s*\{",
        r"std::process::Command",
        r"std::os::unix",
        r"libc::",
    ]

    GO_DANGEROUS_PATTERNS = [
        r"os/exec",
        r"syscall",
        r"os\.Getenv",
        r"os\.Open",
    ]

    def __init__(self) -> None:
        """Initialize security validator."""
        self.python_patterns = [
            re.compile(p, re.IGNORECASE) for p in self.PYTHON_DANGEROUS_PATTERNS
        ]
        self.cpp_patterns = [re.compile(p, re.IGNORECASE) for p in self.CPP_DANGEROUS_PATTERNS]
        self.rust_patterns = [re.compile(p, re.IGNORECASE) for p in self.RUST_DANGEROUS_PATTERNS]
        self.go_patterns = [re.compile(p, re.IGNORECASE) for p in self.GO_DANGEROUS_PATTERNS]

    def validate_code(
        self,
        code: str,
        language: str = "python",
    ) -> ValidationResult:
        """Validate code for security issues.

        Args:
            code: Code to validate
            language: Programming language

        Returns:
            Validation result
        """
        result = ValidationResult(is_valid=True)

        # Check for dangerous patterns
        if language.lower() == "python":
            patterns = self.python_patterns
        elif language.lower() in ("cpp", "c++", "cxx"):
            patterns = self.cpp_patterns
        elif language.lower() == "rust":
            patterns = self.rust_patterns
        elif language.lower() == "go":
            patterns = self.go_patterns
        else:
            patterns = []

        found_patterns: List[str] = []
        for pattern in patterns:
            matches = pattern.finditer(code)
            for match in matches:
                found_patterns.append(match.group(0))

        if found_patterns:
            result.is_valid = False
            result.security_valid = False
            result.dangerous_patterns = list(set(found_patterns))
            result.errors.append(
                f"Found {len(result.dangerous_patterns)} dangerous patterns in code"
            )

        # Additional security checks
        self._check_resource_consumption(code, result)
        self._check_input_validation(code, result)
        self._check_error_handling(code, result)

        return result

    def _check_resource_consumption(self, code: str, result: ValidationResult) -> None:
        """Check for resource consumption issues.

        Args:
            code: Code to check
            result: Validation result to update
        """
        # Check for infinite loops
        if re.search(r"while\s*\(?\s*[Tt]rue\s*\)?", code):
            result.warnings.append("Found 'while True' loop - ensure it has break condition")

        # Check for unbounded recursion (function that calls itself by name)
        for match in re.finditer(r"def\s+(\w+)\s*\(", code):
            func_name = match.group(1)
            # Look for recursive call to this function in the code
            remaining = code[match.end() :]  # noqa: E203
            if re.search(r"\b" + re.escape(func_name) + r"\s*\(", remaining):
                result.warnings.append(f"Found potential unbounded recursion in '{func_name}'")

    def _check_input_validation(self, code: str, result: ValidationResult) -> None:
        """Check for input validation issues.

        Args:
            code: Code to check
            result: Validation result to update
        """
        # Check for unvalidated input usage
        if "input(" in code or "raw_input(" in code:
            if not re.search(r"(isinstance|int|float|str)\s*\(", code):
                result.warnings.append("Found input() without type validation")

    def _check_error_handling(self, code: str, result: ValidationResult) -> None:
        """Check for error handling.

        Args:
            code: Code to check
            result: Validation result to update
        """
        # Check for try/except usage
        if "try:" in code:
            if not re.search(r"except\s+(\w+\s+)?as\s+\w+:", code):
                result.warnings.append("Found try block without proper except handling")

    def estimate_security_score(self, code: str, language: str = "python") -> float:
        """Estimate security score (0.0 - 1.0).

        Args:
            code: Code to evaluate
            language: Programming language

        Returns:
            Security score
        """
        result = self.validate_code(code, language)

        if not result.is_valid:
            return 0.0

        # Start at 1.0 and deduct for warnings
        score = 1.0
        score -= len(result.warnings) * 0.05
        score -= len(result.dangerous_patterns) * 0.1

        return max(0.0, min(1.0, score))


# Global validator instance
_validator: Optional[SecurityValidator] = None


def get_validator() -> SecurityValidator:
    """Get global security validator.

    Returns:
        Security validator instance
    """
    global _validator
    if _validator is None:
        _validator = SecurityValidator()
    return _validator


def validate_code(
    code: str,
    language: str = "python",
) -> ValidationResult:
    """Validate code using global validator.

    Args:
        code: Code to validate
        language: Programming language

    Returns:
        Validation result
    """
    return get_validator().validate_code(code, language)


def estimate_security_score(
    code: str,
    language: str = "python",
) -> float:
    """Estimate security score using global validator.

    Args:
        code: Code to evaluate
        language: Programming language

    Returns:
        Security score (0.0 - 1.0)
    """
    return get_validator().estimate_security_score(code, language)
