"""
Translator Agent - Converts Python code to C++.

Uses LLM to generate initial C++ translation with context from analysis.
"""

from typing import Any, Dict, List

from ..utils.logger import setup_logger
from ..utils.system_info import get_system_info

logger = setup_logger(__name__)


class TranslatorAgent:
    """Agent responsible for translating Python code to C++."""

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model
        self.system_info = get_system_info()

    def translate(self, python_code: str, analysis: Dict[str, Any]) -> str:
        """
        Translate Python code to C++ using LLM.

        Args:
            python_code: Python source code
            analysis: Analysis results from AnalyzerAgent

        Returns:
            Generated C++ code
        """
        system_prompt = self._build_system_prompt(analysis)
        user_prompt = self._build_user_prompt(python_code, analysis)

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        logger.debug("Sending translation request to LLM")
        reasoning_effort = "high" if "gpt" in self.model else None

        response = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            reasoning_effort=reasoning_effort,
            temperature=0.1,  # Low temperature for consistent output
        )

        cpp_code = response.choices[0].message.content
        cpp_code = self._clean_cpp_code(cpp_code)

        logger.info(f"Generated C++ code ({len(cpp_code)} characters)")
        return cpp_code

    def _build_system_prompt(self, analysis: Dict[str, Any]) -> str:
        """Build system prompt with context from analysis."""
        complexity = analysis.get("complexity", 1)
        has_recursion = analysis.get("has_recursion", False)
        class_count = analysis.get("classes", 0)
        function_count = analysis.get("functions", 0)

        prompt = (
            "You are an expert C++ code translator specializing in converting "
            "Python code to high-performance C++.\n\n"
            "Your task is to convert Python code into high performance C++ code "
            "that produces identical output.\n"
        )
        prompt += f"""
CODE ANALYSIS:
- Complexity level: {complexity}/10
- Functions: {function_count}
- Classes: {class_count}
- Has recursion: {has_recursion}

CRITICAL REQUIREMENTS:
1. Respond ONLY with complete, compilable C++ code - no explanations or markdown
2. **MUST include a main() function that executes any module-level Python code**
3. All module-level Python statements must be executed within main()
4. Use modern C++17 features for performance
5. Handle data types correctly (Python int -> C++ int64_t, float -> double)
6. Implement proper memory management with smart pointers
7. Use efficient algorithms and data structures (std::vector, std::map, etc.)
8. Include all necessary headers (#include <iostream>, etc.)
9. Use std::cout for output to match Python print() behavior
10. Make code production-ready and compilable without errors
11. Preserve exact output format and precision

SYSTEM INFO: {self.system_info}

COMPILATION: clang++ -std=c++17 -Ofast -mcpu=native -flto=thin -fvisibility=hidden -DNDEBUG
"""

        return prompt

    def _build_user_prompt(self, python_code: str, analysis: Dict[str, Any]) -> str:
        """Build user prompt with Python code and conversion hints."""

        # Add conversion hints based on analysis
        hints = []

        # Check for module-level executable code
        has_module_code = self._has_module_level_code(python_code)
        if has_module_code:
            hints.append("**CRITICAL: Wrap ALL module-level code execution in main() function**")

        if analysis.get("has_recursion"):
            hints.append("Handle recursive functions carefully - ensure proper base cases")
        if analysis.get("classes", 0) > 0:
            hints.append("Convert Python classes to C++ structs or classes")
        if analysis.get("data_structures", {}).get("lists", 0) > 0:
            hints.append("Convert Python lists to std::vector")
        if analysis.get("data_structures", {}).get("dicts", 0) > 0:
            hints.append("Convert Python dicts to std::unordered_map")

        hints_text = (
            "\n".join(f"- {hint}" for hint in hints)
            if hints
            else "- No special considerations needed."
        )

        prompt = f"""Convert this Python code to high-performance C++:

```python
{python_code}
```

CONVERSION HINTS:
{hints_text}

**IMPORTANT:** The generated C++ code MUST:
- Have a main() function as the entry point
- Execute all statements in correct order
- Produce IDENTICAL output to the Python version
- Be compilable with: clang++ -std=c++17 -Wall -Wextra"""

        return prompt

    def _has_module_level_code(self, python_code: str) -> bool:
        """
        Detect if Python code has module-level executable statements.

        Module-level code includes any statements that execute outside of functions/classes.
        """
        import ast

        try:
            tree = ast.parse(python_code)
            for node in ast.walk(tree):
                # Check for statements that execute at module level
                # (excluding function/class definitions)
                if isinstance(
                    node,
                    (
                        ast.Expr,
                        ast.Assign,
                        ast.Call,
                        ast.For,
                        ast.While,
                        ast.If,
                        ast.With,
                        ast.Import,
                        ast.ImportFrom,
                    ),
                ):
                    # Check if this node is directly in the module body (not nested)
                    for stmt in tree.body:
                        if stmt is node or any(n is node for n in ast.walk(stmt)):
                            if isinstance(stmt, node.__class__) and stmt is node:
                                # This is a top-level statement
                                if not isinstance(stmt, (ast.FunctionDef, ast.ClassDef)):
                                    return True
            return False
        except Exception:
            # If parsing fails, assume there might be module-level code
            return True

    def _clean_cpp_code(self, cpp_code: str) -> str:
        """Clean and format the generated C++ code."""
        # Remove markdown code blocks
        cpp_code = cpp_code.replace("```cpp", "").replace("```", "")

        # Remove common prefixes/suffixes
        lines = cpp_code.strip().split("\n")
        cleaned_lines: List[str] = []

        for line in lines:
            line = line.rstrip()
            # Skip empty lines at start/end but keep structure
            if line or cleaned_lines:
                cleaned_lines.append(line)

        return "\n".join(cleaned_lines).strip()
