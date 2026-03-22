"""
Multi-Language Translator Agent - Converts Python to multiple target languages.

Supports C++, Rust, Go, Julia, and Swift with language-specific optimizations.
"""

from typing import Any, Dict, List, Optional

from ..utils.logger import setup_logger
from ..utils.system_info import get_system_info

logger = setup_logger(__name__)


class MultiLangTranslatorAgent:
    """
    Multi-language translation agent supporting C++, Rust, Go, Julia, and Swift.
    """

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model
        self.system_info = get_system_info()

        # Language configurations
        self.language_configs = {
            "cpp": {
                "name": "C++",
                "version": "C++17",
                "compiler": "clang++",
                "flags": "-std=c++17 -Ofast -mcpu=native -flto=thin -fvisibility=hidden -DNDEBUG",
                "extensions": [".cpp", ".hpp"],
                "paradigm": "object-oriented",
                "memory_management": "manual",
                "concurrency": "threads",
            },
            "rust": {
                "name": "Rust",
                "version": "2021 Edition",
                "compiler": "rustc",
                "flags": "--release",
                "extensions": [".rs"],
                "paradigm": "functional",
                "memory_management": "ownership",
                "concurrency": "async/await",
            },
            "go": {
                "name": "Go",
                "version": "1.21+",
                "compiler": "go",
                "flags": 'build -ldflags="-s -w"',
                "extensions": [".go"],
                "paradigm": "concurrent",
                "memory_management": "garbage collected",
                "concurrency": "goroutines",
            },
            "julia": {
                "name": "Julia",
                "version": "1.9+",
                "compiler": "julia",
                "flags": "--optimize=3",
                "extensions": [".jl"],
                "paradigm": "multiple dispatch",
                "memory_management": "garbage collected",
                "concurrency": "tasks",
            },
            "swift": {
                "name": "Swift",
                "version": "5.9+",
                "compiler": "swiftc",
                "flags": "-O -whole-module-optimization",
                "extensions": [".swift"],
                "paradigm": "protocol-oriented",
                "memory_management": "ARC",
                "concurrency": "async/await",
            },
        }

    def translate(
        self, python_code: str, analysis: Dict[str, Any], target_lang: str = "cpp"
    ) -> str:
        """
        Translate Python code to the specified target language.

        Args:
            python_code: Python source code
            analysis: Analysis results from AnalyzerAgent
            target_lang: Target language ('cpp', 'rust', 'go', 'julia', 'swift')

        Returns:
            Generated code in target language
        """
        if target_lang not in self.language_configs:
            raise ValueError(f"Unsupported target language: {target_lang}")

        try:
            # Create translation prompt
            system_prompt = self._build_system_prompt(analysis, target_lang)
            user_prompt = self._build_user_prompt(python_code, analysis, target_lang)

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]

            logger.debug(f"Sending {target_lang} translation request to LLM")

            # Use reasoning effort for supported models
            reasoning_effort = "high" if "gpt" in self.model else None

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                reasoning_effort=reasoning_effort,
                temperature=0.1,  # Low temperature for consistent output
                max_tokens=6000,  # Larger limit for complex translations
            )

            generated_code = response.choices[0].message.content
            generated_code = self._clean_generated_code(generated_code, target_lang)

            logger.info(f"Generated {target_lang} code ({len(generated_code)} characters)")
            return generated_code

        except Exception as e:
            logger.error(f"{target_lang} translation failed: {e}")
            return self._generate_fallback_code(python_code, target_lang)

    def _build_system_prompt(self, analysis: Dict[str, Any], target_lang: str) -> str:
        """Build system prompt with language-specific context."""
        config = self.language_configs[target_lang]
        complexity = analysis.get("complexity", 1)

        prompt = (
            f"You are an expert {config['name']} developer specializing in converting "
            f"Python code to high-performance {config['name']}.\n"
        )
        prompt += f"""
LANGUAGE: {config['name']} {config['version']}
PARADIGM: {config['paradigm']}
MEMORY: {config['memory_management']}
CONCURRENCY: {config['concurrency']}

CODE ANALYSIS:
- Complexity level: {complexity}/10
- Functions: {analysis.get('functions', 0)}
- Classes: {analysis.get('classes', 0)}
- Has recursion: {analysis.get('has_recursion', False)}
- Data structures: {analysis.get('data_structures', {})}

REQUIREMENTS:
1. Respond ONLY with {config['name']} code - no explanations or markdown
2. Use language-specific idioms and best practices
3. Optimize for performance using {config['name']}'s strengths
4. Handle memory management correctly ({config['memory_management']})
5. Include necessary imports/modules
6. Create executable code with main entry point
7. Preserve exact Python output format and precision
8. Use modern language features ({config['version']})
"""
        # Language-specific optimizations
        if target_lang == "cpp":
            prompt += """
C++ SPECIFIC:
- Use std::vector for dynamic arrays
- Use std::unordered_map for hash maps
- Prefer stack allocation when possible
- Use smart pointers for heap allocation
- Implement RAII pattern
"""
        elif target_lang == "rust":
            prompt += """
RUST SPECIFIC:
- Use ownership and borrowing correctly
- Prefer immutable bindings
- Use pattern matching extensively
- Implement proper error handling with Result<T, E>
- Use iterators and functional programming
"""
        elif target_lang == "go":
            prompt += """
GO SPECIFIC:
- Use goroutines for concurrency if applicable
- Follow Go naming conventions
- Use interfaces for polymorphism
- Handle errors explicitly
- Use channels for communication
"""
        elif target_lang == "julia":
            prompt += """
JULIA SPECIFIC:
- Use multiple dispatch effectively
- Leverage Julia's mathematical capabilities
- Use broadcasting (@.) for vectorized operations
- Implement type stability
- Use macros if beneficial
"""
        elif target_lang == "swift":
            prompt += """
SWIFT SPECIFIC:
- Use protocol-oriented programming
- Leverage optionals for null safety
- Use structs for value types, classes for reference types
- Implement proper error handling with throws
- Use modern Swift concurrency (async/await)
"""

        prompt += f"\nSYSTEM INFO: {self.system_info}"
        return prompt

    def _build_user_prompt(
        self, python_code: str, analysis: Dict[str, Any], target_lang: str
    ) -> str:
        """Build user prompt with Python code and conversion guidance."""
        config = self.language_configs[target_lang]

        # Generate conversion hints based on analysis
        hints = self._generate_conversion_hints(analysis, target_lang)
        hints_text = (
            "\n".join(f"- {hint}" for hint in hints)
            if hints
            else "Use standard conversion practices."
        )

        lang_name = config["name"]
        prompt = (
            f"Convert this Python code to high-performance {lang_name}:\n\n"
            f"```python\n{python_code}\n```\n\n"
            f"CONVERSION GUIDANCE:\n{hints_text}\n\n"
            f"Ensure the {lang_name} code produces identical output with optimal performance "
            f"using {lang_name} best practices."
        )

        return prompt

    def _generate_conversion_hints(  # noqa: C901
        self, analysis: Dict[str, Any], target_lang: str
    ) -> List[str]:
        """Generate language-specific conversion hints."""
        hints: List[str] = []

        # General hints
        if analysis.get("has_recursion"):
            hints.append("Handle recursive functions carefully - ensure proper base cases")

        if analysis.get("classes", 0) > 0:
            if target_lang in ["cpp", "swift"]:
                hints.append("Convert Python classes to appropriate language constructs")
            elif target_lang == "rust":
                hints.append("Use structs and impl blocks for class-like behavior")
            elif target_lang == "go":
                hints.append("Use structs and methods for object-oriented patterns")

        # Language-specific data structure hints
        data_structures = analysis.get("data_structures", {})

        if data_structures.get("lists", 0) > 0:
            if target_lang == "cpp":
                hints.append("Convert Python lists to std::vector")
            elif target_lang == "rust":
                hints.append("Convert Python lists to Vec<T>")
            elif target_lang == "go":
                hints.append("Convert Python lists to slices []T")
            elif target_lang == "swift":
                hints.append("Convert Python lists to Array<T>")
            elif target_lang == "julia":
                hints.append("Convert Python lists to arrays")

        if data_structures.get("dicts", 0) > 0:
            if target_lang == "cpp":
                hints.append("Convert Python dicts to std::unordered_map")
            elif target_lang == "rust":
                hints.append("Convert Python dicts to HashMap<K, V>")
            elif target_lang == "go":
                hints.append("Convert Python dicts to map[K]V")
            elif target_lang == "swift":
                hints.append("Convert Python dicts to Dictionary<K, V>")
            elif target_lang == "julia":
                hints.append("Convert Python dicts to Dict{K, V}")

        return hints

    def _clean_generated_code(self, code: str, target_lang: str) -> str:
        """Clean and format generated code."""
        # Remove markdown code blocks
        code = code.replace(f"```{target_lang}", "").replace("```", "")

        # Language-specific cleaning
        if target_lang == "cpp":
            code = code.replace("```c++", "").replace("```cpp", "")
        elif target_lang == "rust":
            code = code.replace("```rust", "")
        elif target_lang == "go":
            code = code.replace("```go", "")
        elif target_lang == "swift":
            code = code.replace("```swift", "")
        elif target_lang == "julia":
            code = code.replace("```julia", "")

        # Remove common prefixes and clean up
        lines = code.strip().split("\n")
        cleaned_lines: List[str] = []

        for line in lines:
            line = line.rstrip()
            # Skip empty lines at start but keep structure
            if not cleaned_lines and not line.strip():
                continue
            cleaned_lines.append(line)

        return "\n".join(cleaned_lines).strip()

    def _generate_fallback_code(self, python_code: str, target_lang: str) -> str:
        """Generate fallback code when translation fails."""
        fallback_templates = {
            "cpp": """#include <iostream>
#include <string>

int main() {
    std::cout << "Translation failed - please check input code" << std::endl;
    return 1;
}""",
            "rust": """fn main() {
    println!("Translation failed - please check input code");
}""",
            "go": """package main

import "fmt"

func main() {
    fmt.Println("Translation failed - please check input code")
}""",
            "swift": """import Foundation

print("Translation failed - please check input code")""",
            "julia": """println("Translation failed - please check input code")""",
        }

        logger.warning(f"Using fallback code for {target_lang}")
        return fallback_templates.get(target_lang, "# Translation failed")

    def get_supported_languages(self) -> List[str]:
        """Get list of supported target languages."""
        return list(self.language_configs.keys())

    def get_language_info(self, lang: str) -> Optional[Dict[str, Any]]:
        """Get configuration info for a specific language."""
        return self.language_configs.get(lang)
