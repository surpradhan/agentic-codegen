"""
C++ language handler for code generation and compilation.

Handles:
- C++ system prompts optimized for code translation
- Syntax validation using clang
- Compilation with configurable optimization levels
- Execution and performance benchmarking
"""

import json
import logging
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from ..utils.exceptions import CompilationError, ExecutionError
from ..utils.exceptions import TimeoutError as AgentTimeoutError
from .base_handler import TargetLanguageHandler

logger = logging.getLogger(__name__)


class CppHandler(TargetLanguageHandler):
    """Handler for C++ code generation and execution."""

    def __init__(self, compiler: str = "clang++", standard: str = "c++17"):
        """
        Initialize C++ handler.

        Args:
            compiler: C++ compiler command (clang++ or g++)
            standard: C++ standard to use (c++17, c++20, etc.)
        """
        super().__init__()
        self.language_name = "C++"
        self.file_extension = ".cpp"
        self.compiler_command = compiler
        self.cpp_standard = standard
        self.temp_dir = Path(tempfile.gettempdir()) / "agentic_codegen_cpp"
        self.temp_dir.mkdir(exist_ok=True)
        logger.info(f"Initialized CppHandler with {compiler} ({standard})")

    def get_language_name(self) -> str:
        """Get the name of the target language."""
        return self.language_name

    def get_file_extension(self) -> str:
        """Get the file extension for C++ files."""
        return self.file_extension

    def get_system_prompt(self) -> str:
        """
        Get the system prompt for C++ code generation.

        Returns:
            str: System prompt optimized for C++ translation
        """
        return f"""You are an expert C++ code generator. Your task is to convert Python code to idiomatic,
high-performance C++ code.

**Guidelines:**
1. **Use standard C++ libraries** (iostream, vector, map, algorithm, etc.)
2. **Memory Management**: Use RAII principles and smart pointers (unique_ptr, shared_ptr)
3. **Performance**:
   - Use move semantics where appropriate
   - Avoid unnecessary copies
   - Use const references for parameters
   - Prefer stack allocation over heap allocation
4. **Code Style**:
   - Follow Google C++ Style Guide conventions
   - Use snake_case for functions and variables
   - Use UPPER_CASE for constants
   - Add comments explaining non-obvious logic
5. **Error Handling**: Use exceptions for error handling, not error codes
6. **Standard Library**: Use STL containers and algorithms instead of manual loops
7. **Type Safety**: Use explicit type declarations, avoid auto where type is unclear
8. **Optimization Level**: Compile with -O{self.cpp_standard} for maximum performance

**Output Format:**
- Generate complete, compilable C++ code
- Include all necessary headers
- Add a main() function that produces the same output as the Python version
- Use std::cout for output with proper formatting
- Handle edge cases and error conditions

**Important**:
- The code must compile with `{self.compiler_command} -std={self.cpp_standard} -Wall -Wextra`
- The output format must exactly match the Python version for verification
- Test with typical inputs before returning
"""

    def validate_syntax(self, code: str) -> Tuple[bool, List[str]]:
        """
        Validate C++ code syntax using the compiler in syntax-check mode.

        Args:
            code: C++ source code to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, list_of_errors)
        """
        logger.info("Validating C++ syntax")

        # Check for main() function first
        if "int main" not in code and "int main(" not in code:
            error_msg = "Missing main() function. C++ executable must have: int main() { ... }"
            logger.error(error_msg)
            return False, [error_msg]

        # Create a temporary file
        source_file = self.temp_dir / "syntax_check.cpp"
        try:
            source_file.write_text(code)

            # Run compiler in syntax-check mode
            result = subprocess.run(
                [
                    self.compiler_command,
                    "-std=" + self.cpp_standard,
                    "-fsyntax-only",
                    str(source_file),
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode == 0:
                logger.info("C++ syntax validation passed")
                return True, []
            else:
                # Parse compiler errors
                errors = self._parse_compiler_errors(result.stderr)
                logger.warning(f"C++ syntax validation failed: {len(errors)} errors")
                return False, errors

        except subprocess.TimeoutExpired:
            logger.error("Syntax validation timeout")
            return False, ["Syntax validation timeout (>10s)"]
        except Exception as e:
            logger.error(f"Syntax validation error: {e}")
            return False, [f"Syntax validation error: {str(e)}"]
        finally:
            # Cleanup
            source_file.unlink(missing_ok=True)

    def compile_and_execute(
        self, code: str, timeout: int = 30, test_input: Optional[str] = None
    ) -> Dict:
        """
        Compile and execute C++ code.

        Args:
            code: C++ source code
            timeout: Maximum execution time in seconds
            test_input: Optional input for the program

        Returns:
            Dict with compilation and execution results
        """
        logger.info(f"Compiling and executing C++ code (timeout: {timeout}s)")

        source_file = self.temp_dir / "main.cpp"
        binary_file = self.temp_dir / "main"

        try:
            # Write source file
            source_file.write_text(code)

            # Compile
            compile_start = time.time()
            compile_result = subprocess.run(
                [
                    self.compiler_command,
                    f"-std={self.cpp_standard}",
                    "-Wall",
                    "-Wextra",
                    "-O2",
                    str(source_file),
                    "-o",
                    str(binary_file),
                ],
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            compilation_time = time.time() - compile_start

            if compile_result.returncode != 0:
                errors = self._parse_compiler_errors(compile_result.stderr)
                error_message = "\n".join(errors) if errors else compile_result.stderr
                logger.error(f"Compilation failed: {error_message}")
                return {
                    "success": False,
                    "output": "",
                    "error": error_message,
                    "stderr": compile_result.stderr,
                    "compilation_time": compilation_time,
                    "execution_time": 0,
                    "return_code": compile_result.returncode,
                }

            logger.info(f"Compilation successful ({compilation_time:.2f}s)")

            # Execute
            exec_start = time.time()
            exec_result = subprocess.run(
                [str(binary_file)],
                input=test_input,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            execution_time = time.time() - exec_start

            logger.info(f"Execution successful ({execution_time:.2f}s)")

            return {
                "success": True,
                "output": exec_result.stdout,
                "error": "",
                "stderr": exec_result.stderr,
                "compilation_time": compilation_time,
                "execution_time": execution_time,
                "return_code": exec_result.returncode,
            }

        except subprocess.TimeoutExpired:
            logger.error(f"Execution timeout (>{timeout}s)")
            return {
                "success": False,
                "output": "",
                "error": f"Execution timeout (>{timeout}s)",
                "stderr": "",
                "compilation_time": 0,
                "execution_time": timeout,
                "return_code": -1,
            }
        except Exception as e:
            logger.error(f"Execution error: {e}")
            return {
                "success": False,
                "output": "",
                "error": str(e),
                "stderr": "",
                "compilation_time": 0,
                "execution_time": 0,
                "return_code": -1,
            }
        finally:
            # Cleanup
            source_file.unlink(missing_ok=True)
            binary_file.unlink(missing_ok=True)

    def get_optimization_flags(self, level: int = 2) -> List[str]:
        """
        Get C++ compiler optimization flags.

        Args:
            level: Optimization level (0-3)

        Returns:
            List of compiler flags
        """
        optimization_flags = {
            0: ["-O0"],  # No optimization
            1: ["-O1"],  # Basic optimization
            2: ["-O2"],  # Standard optimization
            3: ["-O3", "-march=native", "-flto"],  # Aggressive optimization
        }

        level = min(max(level, 0), 3)  # Clamp to 0-3
        flags = optimization_flags.get(level, ["-O2"])
        logger.info(f"Using optimization flags: {flags}")
        return flags

    def get_error_pattern(self) -> str:
        """
        Get regex pattern for parsing C++ compiler errors.

        Returns:
            str: Regex pattern
        """
        return r"(\S+):(\d+):(\d+):\s+(error|warning):\s+(.+)"

    def _parse_compiler_errors(self, compiler_output: str) -> List[str]:
        """
        Parse compiler error messages from clang/g++ output.

        Args:
            compiler_output: Raw compiler stderr output

        Returns:
            List of formatted error messages
        """
        error_pattern = self.get_error_pattern()
        matches = re.findall(error_pattern, compiler_output)

        errors = []
        for file, line, col, level, message in matches:
            error_str = f"{level.upper()} at line {line}, col {col}: {message}"
            errors.append(error_str)

        # If regex didn't match, return raw output
        if not errors and compiler_output.strip():
            errors = compiler_output.strip().split("\n")

        return errors

    def generate_sample_code(self) -> str:
        """Generate a sample C++ program."""
        return """#include <iostream>
#include <vector>

int fibonacci(int n) {
    if (n <= 1) return n;
    return fibonacci(n - 1) + fibonacci(n - 2);
}

int main() {
    int result = fibonacci(10);
    std::cout << result << std::endl;
    return 0;
}
"""

    def __str__(self) -> str:
        """String representation."""
        return f"CppHandler({self.compiler_command}, {self.cpp_standard})"
