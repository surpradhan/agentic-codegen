"""
Input validation and sanitization utilities.
"""

import ast
import re
from typing import Any, Dict, List, Optional

from .logger import get_logger

logger = get_logger(__name__)


class CodeValidator:
    """Validates and sanitizes Python code before processing."""

    def __init__(
        self,
        max_code_length: int = 50000,
        max_lines: int = 2000,
        max_functions: int = 50,
        max_classes: int = 20,
    ):
        self.max_code_length = max_code_length
        self.max_lines = max_lines
        self.max_functions = max_functions
        self.max_classes = max_classes

        # Dangerous patterns to check for (compiled once)
        self.dangerous_patterns_raw = [
            r"import\s+subprocess",
            r"eval\s*\(",
            r"exec\s*\(",
            r"__import__\s*\(",
            r"open\s*\(",
            r"file\s*\(",
            r"input\s*\(",
            r"os\.system\s*\(",
            r"os\.popen\s*\(",
        ]
        self.dangerous_patterns_compiled = [
            re.compile(pattern, re.IGNORECASE) for pattern in self.dangerous_patterns_raw
        ]

        # Supported Python features
        self.supported_features = {
            "functions": True,
            "classes": True,
            "loops": True,
            "conditionals": True,
            "lists": True,
            "dicts": True,
            "strings": True,
            "numbers": True,
            "async": False,  # Not yet supported
            "generators": False,
            "decorators": False,
            "metaclasses": False,
        }

    def validate_code(self, code: str) -> Dict[str, Any]:
        """
        Comprehensive code validation.

        Args:
            code: Python source code to validate

        Returns:
            Validation results dictionary
        """
        issues = []
        warnings = []

        try:
            # Parse the code
            tree = ast.parse(code)

            # Basic size checks
            if len(code) > self.max_code_length:
                issues.append(f"Code too large ({len(code)} chars > {self.max_code_length})")

            lines = code.split("\n")
            if len(lines) > self.max_lines:
                issues.append(f"Too many lines ({len(lines)} > {self.max_lines})")

            # Check for dangerous patterns
            dangerous_matches = self._check_dangerous_patterns(code)
            if dangerous_matches:
                issues.extend(
                    [f"Dangerous pattern detected: {match}" for match in dangerous_matches]
                )

            # Analyze AST for supported features
            feature_analysis = self._analyze_features(tree)
            issues.extend(feature_analysis["issues"])
            warnings.extend(feature_analysis["warnings"])

            # Complexity analysis
            complexity = self._analyze_complexity(tree)
            if complexity["score"] > 8:
                warnings.append(f"Very high complexity (score: {complexity['score']})")
            elif complexity["score"] > 5:
                warnings.append(f"High complexity (score: {complexity['score']})")

            # Library usage analysis
            library_analysis = self._analyze_libraries(tree)
            if library_analysis["external_libs"]:
                warnings.append(f"External libraries detected: {library_analysis['external_libs']}")

        except SyntaxError as e:
            issues.append(f"Syntax error: {e}")
        except Exception as e:
            issues.append(f"Validation error: {e}")

        return {
            "valid": len(issues) == 0,
            "issues": issues,
            "warnings": warnings,
            "can_proceed": len(issues) == 0,  # Warnings are OK, issues block processing
        }

    def _check_dangerous_patterns(self, code: str) -> List[str]:
        """Check for dangerous code patterns using precompiled regex."""
        matches = []
        for pattern in self.dangerous_patterns_compiled:
            if pattern.search(code):
                matches.append(pattern.pattern)
        return matches

    def _analyze_features(self, tree: ast.AST) -> Dict[str, List[str]]:
        """Analyze which Python features are used."""
        issues = []
        warnings = []

        # Count different node types
        counts = self._count_ast_nodes(tree)

        # Check unsupported features
        if counts.get("async_function", 0) > 0 and not self.supported_features["async"]:
            issues.append("Async functions not yet supported")

        if counts.get("generator", 0) > 0 and not self.supported_features["generators"]:
            issues.append("Generators not yet supported")

        if counts.get("decorator", 0) > 0 and not self.supported_features["decorators"]:
            issues.append("Decorators not yet supported")

        if counts.get("metaclass", 0) > 0 and not self.supported_features["metaclasses"]:
            issues.append("Metaclasses not yet supported")

        # Check limits
        if counts.get("function", 0) > self.max_functions:
            warnings.append(f"Many functions ({counts['function']}) - may impact performance")

        if counts.get("class", 0) > self.max_classes:
            warnings.append(f"Many classes ({counts['class']}) - may impact performance")

        return {"issues": issues, "warnings": warnings}

    def _count_ast_nodes(self, tree: ast.AST) -> Dict[str, int]:
        """Count different types of AST nodes."""
        counts = {}

        for node in ast.walk(tree):
            node_type = type(node).__name__.lower()

            if isinstance(node, ast.FunctionDef):
                counts["function"] = counts.get("function", 0) + 1
                if any(
                    isinstance(decorator, ast.Name) and decorator.id == "staticmethod"
                    for decorator in node.decorator_list
                ):
                    counts["staticmethod"] = counts.get("staticmethod", 0) + 1

            elif isinstance(node, ast.AsyncFunctionDef):
                counts["async_function"] = counts.get("async_function", 0) + 1

            elif isinstance(node, ast.ClassDef):
                counts["class"] = counts.get("class", 0) + 1
                if any(kw.arg == "metaclass" for kw in node.keywords):
                    counts["metaclass"] = counts.get("metaclass", 0) + 1

            elif isinstance(node, (ast.For, ast.While)):
                counts["loop"] = counts.get("loop", 0) + 1

            elif isinstance(node, ast.If):
                counts["conditional"] = counts.get("conditional", 0) + 1

            elif isinstance(node, ast.ListComp):
                counts["list_comprehension"] = counts.get("list_comprehension", 0) + 1

            elif isinstance(node, ast.DictComp):
                counts["dict_comprehension"] = counts.get("dict_comprehension", 0) + 1

            elif isinstance(node, ast.GeneratorExp):
                counts["generator"] = counts.get("generator", 0) + 1

            # Check for decorators only on nodes that can have them
            if hasattr(node, "decorator_list") and node.decorator_list:
                counts["decorator"] = counts.get("decorator", 0) + 1

        return counts

    def _analyze_complexity(self, tree: ast.AST) -> Dict[str, Any]:
        """Analyze code complexity."""
        depth = 0
        max_depth = 0
        control_flow_count = 0

        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.For, ast.While, ast.With, ast.Try)):
                depth += 1
                max_depth = max(max_depth, depth)
                control_flow_count += 1
            elif isinstance(node, (ast.FunctionDef, ast.ClassDef)):
                depth = 0  # Reset for new scopes

        # Calculate complexity score (1-10 scale)
        complexity_score = min(10, max(1, max_depth + (control_flow_count // 5)))

        return {
            "score": complexity_score,
            "max_depth": max_depth,
            "control_flow_count": control_flow_count,
            "level": "low"
            if complexity_score <= 3
            else "medium"
            if complexity_score <= 6
            else "high",
        }

    def _analyze_libraries(self, tree: ast.AST) -> Dict[str, Any]:
        """Analyze library imports."""
        imports = set()
        std_libs = {
            "os",
            "sys",
            "math",
            "random",
            "time",
            "datetime",
            "collections",
            "itertools",
            "functools",
            "json",
            "re",
            "string",
            "copy",
            "pprint",
        }

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name.split(".")[0])
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.add(node.module.split(".")[0])

        external_libs = imports - std_libs

        return {
            "all_imports": list(imports),
            "std_libs": list(imports & std_libs),
            "external_libs": list(external_libs),
            "has_external": len(external_libs) > 0,
        }

    def sanitize_code(self, code: str) -> str:
        """Sanitize code by removing potentially harmful imports using AST."""
        try:
            tree = ast.parse(code)
            dangerous_modules = {"subprocess", "os", "sys", "socket", "urllib"}

            # Find and mark dangerous import lines
            lines = code.split("\n")
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        if alias.name.split(".")[0] in dangerous_modules:
                            # Comment out the entire line
                            line_no = node.lineno - 1
                            if 0 <= line_no < len(lines):
                                lines[line_no] = f"# DANGEROUS IMPORT REMOVED: {lines[line_no]}"
                                logger.warning(f"Removed dangerous import: {alias.name}")
                elif isinstance(node, ast.ImportFrom):
                    if node.module and node.module.split(".")[0] in dangerous_modules:
                        line_no = node.lineno - 1
                        if 0 <= line_no < len(lines):
                            lines[line_no] = f"# DANGEROUS IMPORT REMOVED: {lines[line_no]}"
                            logger.warning(f"Removed dangerous import from: {node.module}")

            return "\n".join(lines)
        except Exception as e:
            logger.warning(f"Sanitization failed, returning original code: {e}")
            return code

    def get_recommendations(self, validation_result: Dict[str, Any]) -> List[str]:
        """Get recommendations based on validation results."""
        recommendations = []

        if validation_result.get("warnings"):
            for warning in validation_result["warnings"]:
                if "complexity" in warning.lower():
                    recommendations.append("Consider breaking complex functions into smaller ones")
                elif "external" in warning.lower():
                    recommendations.append("External libraries may need manual porting to C++")

        if not validation_result.get("valid"):
            recommendations.append("Fix validation issues before proceeding")

        # General recommendations
        recommendations.extend(
            [
                "Use simple Python features for best C++ conversion results",
                "Avoid complex nested data structures",
                "Prefer imperative programming over functional style",
            ]
        )

        return list(set(recommendations))  # Remove duplicates
