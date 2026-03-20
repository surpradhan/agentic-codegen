"""Typed Analyzer Agent - with Phase 2 type annotations.

This is the analyzer agent with full type safety using dataclasses and TypedDicts.
Replaces analyzer.py once type migration is complete.
"""

import ast
from typing import Dict, List, Optional

from agentic_codegen.types.agent_types import CodeAnalysis
from agentic_codegen.utils.logger import setup_logger

logger = setup_logger(__name__)


class AnalyzerAgent:
    """Analyzes Python code structure and complexity with full type safety."""

    def __init__(self) -> None:
        """Initialize the analyzer agent."""
        self.logger = logger

    def analyze(self, python_code: str) -> CodeAnalysis:
        """Analyze Python code and return structured analysis.

        Args:
            python_code: Python source code to analyze

        Returns:
            CodeAnalysis dataclass with analysis results

        Raises:
            SyntaxError: If Python code has syntax errors
        """
        try:
            self.logger.debug("Starting AST parsing...")
            tree = ast.parse(python_code)

            # Extract metrics
            functions = self._count_functions(tree)
            classes = self._count_classes(tree)
            imports = self._extract_imports(tree)
            has_recursion = self._detect_recursion(tree)
            complexity = self._estimate_complexity(tree)
            line_count = len(python_code.split("\n"))
            estimated_tokens = self._estimate_tokens(python_code)

            # Create analysis result
            analysis = CodeAnalysis(
                complexity=complexity,
                has_recursion=has_recursion,
                functions=functions,
                classes=classes,
                imports=imports,
                language="python",
                line_count=line_count,
                estimated_tokens=estimated_tokens,
                dependencies=self._analyze_dependencies(tree),
                estimated_effort=self._assess_difficulty(complexity, functions, classes),
            )

            self.logger.info(f"Analysis complete: complexity={complexity}, functions={functions}")
            return analysis

        except SyntaxError as e:
            self.logger.error(f"Invalid Python syntax: {e}")
            raise
        except Exception as e:
            self.logger.error(f"Analysis failed: {e}")
            raise

    def _count_functions(self, tree: ast.AST) -> int:
        """Count function definitions in the code."""
        count = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                count += 1
        return count

    def _count_classes(self, tree: ast.AST) -> int:
        """Count class definitions in the code."""
        count = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                count += 1
        return count

    def _extract_imports(self, tree: ast.AST) -> List[str]:
        """Extract imported modules from the code.

        Returns:
            List of imported module names
        """
        imports: List[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)
        return list(set(imports))

    def _detect_recursion(self, tree: ast.AST) -> bool:
        """Detect if code uses recursion.

        Returns:
            True if recursion is detected
        """
        functions: Dict[str, List[str]] = {}

        # Collect all function calls
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                calls: List[str] = []
                for child in ast.walk(node):
                    if isinstance(child, ast.Call):
                        if isinstance(child.func, ast.Name):
                            calls.append(child.func.id)
                functions[node.name] = calls

        # Check for recursion (function calls itself)
        for func_name, calls in functions.items():
            if func_name in calls:
                return True

        return False

    def _estimate_complexity(self, tree: ast.AST) -> int:
        """Estimate cyclomatic complexity of code.

        Returns:
            Complexity score (1-10)
        """
        complexity = 1
        for node in ast.walk(tree):
            if isinstance(node, (ast.If, ast.For, ast.While, ast.ExceptHandler)):
                complexity += 1

        # Normalize to 1-10 scale
        return min(10, max(1, complexity // 5))

    def _estimate_tokens(self, code: str) -> int:
        """Estimate number of tokens in code (rough approximation).

        Args:
            code: Source code

        Returns:
            Estimated token count
        """
        # Rough approximation: ~4 characters per token
        return len(code) // 4

    def _analyze_dependencies(self, tree: ast.AST) -> Dict[str, str]:
        """Analyze external dependencies.

        Returns:
            Dict of dependency names to versions (if available)
        """
        dependencies: Dict[str, str] = {}
        imports = self._extract_imports(tree)

        # Map of common packages to typical versions
        known_packages = {
            "numpy": ">=1.20.0",
            "pandas": ">=1.2.0",
            "scipy": ">=1.6.0",
            "sklearn": ">=0.24.0",
            "tensorflow": ">=2.5.0",
            "torch": ">=1.9.0",
            "requests": ">=2.25.0",
            "flask": ">=1.1.0",
            "django": ">=3.0.0",
        }

        for imp in imports:
            base_package = imp.split(".")[0]
            if base_package in known_packages:
                dependencies[base_package] = known_packages[base_package]

        return dependencies

    def _assess_difficulty(self, complexity: int, functions: int, classes: int) -> str:
        """Assess conversion difficulty level.

        Args:
            complexity: Complexity score
            functions: Number of functions
            classes: Number of classes

        Returns:
            Difficulty level (easy, medium, hard)
        """
        score = complexity * 2 + functions + (classes * 2)

        if score <= 5:
            return "easy"
        elif score <= 15:
            return "medium"
        else:
            return "hard"
