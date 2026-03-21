"""
Analyzer Agent - Analyzes Python code structure and complexity.

This agent parses Python code using AST to understand:
- Number of functions, classes, loops
- Code complexity metrics
- Import dependencies
- Potential conversion challenges
"""

import ast
from typing import Any, Dict, List, Optional

from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class AnalyzerAgent:
    """
    Analyzes Python code structure and complexity for informed code generation.

    Uses AST parsing to extract structural information that guides the
    translation and optimization agents.
    """

    def analyze(self, python_code: str) -> Dict[str, Any]:
        """
        Analyze Python code and return structural information.

        Args:
            python_code: Python source code to analyze

        Returns:
            Dictionary containing analysis results or error information
        """
        try:
            logger.debug("Starting AST parsing...")
            tree = ast.parse(python_code)

            # Single-pass analysis to avoid redundant tree walking
            metrics = self._analyze_tree_single_pass(tree)

            analysis = {
                "functions": metrics["functions"],
                "classes": metrics["classes"],
                "loops": metrics["loops"],
                "imports": metrics["imports"],
                "complexity": metrics["complexity"],
                "has_recursion": metrics["has_recursion"],
                "data_structures": metrics["data_structures"],
                "library_usage": metrics["library_usage"],
                "code_metrics": self._calculate_code_metrics(python_code, tree),
                "conversion_difficulty": self._get_conversion_difficulty(metrics),
            }

            logger.info(f"Analysis complete: {len(analysis)} metrics calculated")
            return analysis

        except SyntaxError as e:
            error_msg = f"Invalid Python syntax: {e}"
            logger.error(error_msg)
            return {"error": error_msg}

        except Exception as e:
            error_msg = f"Analysis failed: {e}"
            logger.error(error_msg)
            return {"error": error_msg}

    def _analyze_tree_single_pass(self, tree: ast.AST) -> Dict[str, Any]:
        """
        Single-pass AST analysis collecting all metrics at once.
        This replaces multiple ast.walk() calls with one efficient pass.
        """
        counts = {
            "functions": 0,
            "classes": 0,
            "loops": 0,
            "imports": 0,
            "lists": 0,
            "dicts": 0,
            "sets": 0,
            "tuples": 0,
            "strings": 0,
            "numbers": 0,
        }
        function_names = set()
        function_calls = set()
        recursive_functions = set()

        # First pass: collect names and calls at function level
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                function_names.add(node.name)
                # Check for self-recursive calls
                for child in ast.walk(node):
                    if isinstance(child, ast.Call) and isinstance(child.func, ast.Name):
                        if child.func.id == node.name:
                            recursive_functions.add(node.name)

        # Second pass: count everything
        max_depth = 0
        current_depth = 0
        control_flow_count = 0

        for node in ast.walk(tree):
            # Counts
            if isinstance(node, ast.FunctionDef):
                counts["functions"] += 1
            elif isinstance(node, ast.ClassDef):
                counts["classes"] += 1
            elif isinstance(node, (ast.For, ast.While)):
                counts["loops"] += 1
                control_flow_count += 1
            elif isinstance(node, (ast.If, ast.With, ast.Try)):
                control_flow_count += 1
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                counts["imports"] += 1
            elif isinstance(node, ast.List):
                counts["lists"] += 1
            elif isinstance(node, ast.Dict):
                counts["dicts"] += 1
            elif isinstance(node, ast.Set):
                counts["sets"] += 1
            elif isinstance(node, ast.Tuple):
                counts["tuples"] += 1
            elif isinstance(node, ast.Constant):
                if isinstance(node.value, str):
                    counts["strings"] += 1
                elif isinstance(node.value, (int, float)):
                    counts["numbers"] += 1

        # Calculate complexity
        complexity_score = min(
            10, max(1, self._estimate_nesting_depth(tree) + (control_flow_count // 5))
        )

        # Get library usage
        library_usage = self._analyze_library_usage(tree)

        return {
            "functions": counts["functions"],
            "classes": counts["classes"],
            "loops": counts["loops"],
            "imports": counts["imports"],
            "data_structures": {
                k: counts[k] for k in ["lists", "dicts", "sets", "tuples", "strings", "numbers"]
            },
            "complexity": complexity_score,
            "has_recursion": bool(recursive_functions),
            "library_usage": library_usage,
        }

    def _estimate_nesting_depth(self, tree: ast.AST) -> int:
        """Estimate max nesting depth using proper scope tracking."""

        class DepthVisitor(ast.NodeVisitor):
            def __init__(self):
                self.max_depth = 0
                self.current_depth = 0

            def visit(self, node):
                if isinstance(node, (ast.If, ast.For, ast.While, ast.With, ast.Try)):
                    self.current_depth += 1
                    self.max_depth = max(self.max_depth, self.current_depth)
                    self.generic_visit(node)
                    self.current_depth -= 1
                else:
                    self.generic_visit(node)

        visitor = DepthVisitor()
        visitor.visit(tree)
        return visitor.max_depth

    def _analyze_library_usage(self, tree: ast.AST) -> List[str]:
        """Analyze which libraries/modules are being used."""
        imports = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.add(alias.name)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                for alias in node.names:
                    full_name = f"{module}.{alias.name}" if module else alias.name
                    imports.add(full_name)

        return sorted(imports)

    def _calculate_code_metrics(self, code: str, tree: ast.AST) -> Dict[str, Any]:
        """Calculate various code metrics."""
        lines = code.split("\n")
        non_empty_lines = [line for line in lines if line.strip()]

        return {
            "total_lines": len(lines),
            "code_lines": len(non_empty_lines),
            "avg_line_length": sum(len(line) for line in non_empty_lines) / len(non_empty_lines)
            if non_empty_lines
            else 0,
            "ast_nodes": len(list(ast.walk(tree))),
        }

    def _get_conversion_difficulty(self, metrics: Dict[str, Any]) -> str:
        """
        Assess how difficult the code will be to convert based on metrics.

        Returns difficulty level: 'easy', 'medium', 'hard', 'expert'
        """
        complexity = metrics.get("complexity", 1)
        has_recursion = metrics.get("has_recursion", False)
        class_count = metrics.get("classes", 0)

        # Factors that increase difficulty
        difficulty_score = complexity

        if has_recursion:
            difficulty_score += 2
        if class_count > 0:
            difficulty_score += class_count
        if complexity > 5:
            difficulty_score += 1

        if difficulty_score <= 3:
            return "easy"
        elif difficulty_score <= 6:
            return "medium"
        elif difficulty_score <= 9:
            return "hard"
        else:
            return "expert"

    def get_conversion_hints(self, analysis: Dict[str, Any]) -> List[str]:
        """
        Generate hints for the conversion process based on analysis.

        Args:
            analysis: Analysis results from analyze() method

        Returns:
            List of conversion hints and recommendations
        """
        hints = []

        if analysis.get("complexity", 1) > 5:
            hints.append("High complexity detected - consider breaking into smaller functions")

        if analysis.get("has_recursion"):
            hints.append("Recursive functions detected - ensure proper base cases in C++")

        if analysis.get("classes", 0) > 0:
            hints.append("Classes detected - will be converted to structs or classes in C++")

        if analysis.get("library_usage"):
            std_libs = ["os", "sys", "math", "random", "time", "datetime"]
            external_libs = [lib for lib in analysis["library_usage"] if lib not in std_libs]
            if external_libs:
                hints.append(
                    f"External libraries detected: {external_libs} - may need manual porting"
                )

        difficulty = analysis.get("conversion_difficulty", "easy")
        if difficulty in ["hard", "expert"]:
            hints.append(f"High conversion difficulty ({difficulty}) - consider manual review")

        return hints
