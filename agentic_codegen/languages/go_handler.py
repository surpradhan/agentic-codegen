"""
Go language handler for code generation and compilation.

Handles:
- Go system prompts for concurrent, simple code
- Syntax validation using go vet
- Compilation with go build
- Execution and benchmarking
"""

import subprocess
import re
import tempfile
import os
import logging
import time
from typing import Dict, List, Tuple, Optional
from pathlib import Path

from .base_handler import TargetLanguageHandler

logger = logging.getLogger(__name__)


class GoHandler(TargetLanguageHandler):
    """Handler for Go code generation and execution."""

    def __init__(self, go_version: str = "1.21"):
        """
        Initialize Go handler.

        Args:
            go_version: Minimum Go version required
        """
        super().__init__()
        self.language_name = "Go"
        self.file_extension = ".go"
        self.compiler_command = "go"
        self.go_version = go_version
        self.temp_dir = Path(tempfile.gettempdir()) / "agentic_codegen_go"
        self.temp_dir.mkdir(exist_ok=True)
        logger.info(f"Initialized GoHandler (Go {go_version})")

    def get_language_name(self) -> str:
        """Get the name of the target language."""
        return self.language_name

    def get_file_extension(self) -> str:
        """Get the file extension for Go files."""
        return self.file_extension

    def get_system_prompt(self) -> str:
        """
        Get the system prompt for Go code generation.

        Returns:
            str: System prompt optimized for Go translation
        """
        return f"""You are an expert Go developer. Your task is to convert Python code to idiomatic,
efficient Go code.

**Guidelines:**
1. **Simplicity**: Go emphasizes simplicity and clarity
   - Use simple, direct logic
   - Avoid complex abstractions
   - Make code easy to read
2. **Performance**:
   - Use goroutines for concurrent operations
   - Use channels for communication between goroutines
   - Avoid unnecessary allocations
   - Use efficient data structures (slices, maps)
3. **Code Style**:
   - Follow Go naming conventions (camelCase for exports, snake_case internally)
   - Keep functions small and focused
   - Use meaningful variable names
   - Format code with gofmt (automatic)
4. **Error Handling**:
   - Return errors as last value in function signature
   - Check errors immediately with if err != nil
   - Create custom error types when needed
5. **Standard Library**: Use Go's excellent standard library
6. **Concurrency**: Use goroutines and channels for concurrent tasks
7. **Testing**: Structure code to be easily testable

**Output Format:**
- Generate complete, compilable Go code
- Include package main and main() function
- Add all necessary imports (fmt, math, etc.)
- Use fmt.Println for output
- Handle errors appropriately

**Important**:
- The code must compile with `go build`
- The output format must exactly match the Python version
- Follow Go idioms and best practices
- Code should be simple, readable, and efficient
"""

    def validate_syntax(self, code: str) -> Tuple[bool, List[str]]:
        """
        Validate Go code syntax using go vet.

        Args:
            code: Go source code to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, list_of_errors)
        """
        logger.info("Validating Go syntax")

        source_file = self.temp_dir / "main.go"
        try:
            source_file.write_text(code)

            # Check syntax with go vet
            result = subprocess.run(
                ["go", "vet", str(source_file)],
                capture_output=True,
                text=True,
                timeout=10
            )

            if result.returncode == 0:
                logger.info("Go syntax validation passed")
                return True, []
            else:
                errors = self._parse_compiler_errors(result.stderr)
                logger.warning(f"Go syntax validation failed: {len(errors)} errors")
                return False, errors

        except subprocess.TimeoutExpired:
            logger.error("Syntax validation timeout")
            return False, ["Syntax validation timeout (>10s)"]
        except Exception as e:
            logger.error(f"Syntax validation error: {e}")
            return False, [f"Syntax validation error: {str(e)}"]
        finally:
            source_file.unlink(missing_ok=True)

    def compile_and_execute(
        self,
        code: str,
        timeout: int = 30,
        test_input: Optional[str] = None
    ) -> Dict:
        """
        Compile and execute Go code.

        Args:
            code: Go source code
            timeout: Maximum execution time in seconds
            test_input: Optional input for the program

        Returns:
            Dict with compilation and execution results
        """
        logger.info(f"Compiling and executing Go code (timeout: {timeout}s)")

        source_file = self.temp_dir / "main.go"
        binary_file = self.temp_dir / "main"

        try:
            # Write source file
            source_file.write_text(code)

            # Compile
            compile_start = time.time()
            compile_result = subprocess.run(
                ["go", "build", "-o", str(binary_file), str(source_file)],
                capture_output=True,
                text=True,
                timeout=timeout
            )
            compilation_time = time.time() - compile_start

            if compile_result.returncode != 0:
                errors = self._parse_compiler_errors(compile_result.stderr)
                error_message = "\n".join(errors) if errors else compile_result.stderr
                logger.error(f"Compilation failed: {error_message}")
                return {
                    'success': False,
                    'output': '',
                    'error': error_message,
                    'stderr': compile_result.stderr,
                    'compilation_time': compilation_time,
                    'execution_time': 0,
                    'return_code': compile_result.returncode
                }

            logger.info(f"Compilation successful ({compilation_time:.2f}s)")

            # Execute
            exec_start = time.time()
            exec_result = subprocess.run(
                [str(binary_file)],
                input=test_input,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            execution_time = time.time() - exec_start

            logger.info(f"Execution successful ({execution_time:.2f}s)")

            return {
                'success': True,
                'output': exec_result.stdout,
                'error': '',
                'stderr': exec_result.stderr,
                'compilation_time': compilation_time,
                'execution_time': execution_time,
                'return_code': exec_result.returncode
            }

        except subprocess.TimeoutExpired:
            logger.error(f"Execution timeout (>{timeout}s)")
            return {
                'success': False,
                'output': '',
                'error': f'Execution timeout (>{timeout}s)',
                'stderr': '',
                'compilation_time': 0,
                'execution_time': timeout,
                'return_code': -1
            }
        except Exception as e:
            logger.error(f"Execution error: {e}")
            return {
                'success': False,
                'output': '',
                'error': str(e),
                'stderr': '',
                'compilation_time': 0,
                'execution_time': 0,
                'return_code': -1
            }
        finally:
            source_file.unlink(missing_ok=True)
            binary_file.unlink(missing_ok=True)

    def get_optimization_flags(self, level: int = 2) -> List[str]:
        """
        Get Go compiler optimization flags.

        Go doesn't have traditional optimization levels, but uses build flags.

        Args:
            level: Optimization level (0-3, unused for Go)

        Returns:
            List of compiler flags
        """
        # Go optimizes by default; these are additional flags
        return ["-ldflags", "-s -w"]  # Strip debug symbols for size

    def get_error_pattern(self) -> str:
        """
        Get regex pattern for parsing Go compiler errors.

        Returns:
            str: Regex pattern
        """
        return r"(\S+):(\d+):(\d+):\s+(.+)"

    def _parse_compiler_errors(self, compiler_output: str) -> List[str]:
        """
        Parse Go compiler errors.

        Args:
            compiler_output: Raw compiler output

        Returns:
            List of formatted error messages
        """
        lines = compiler_output.strip().split('\n')
        errors = [line for line in lines if line.strip()]
        return errors if errors else [compiler_output.strip()]

    def generate_sample_code(self) -> str:
        """Generate a sample Go program."""
        return """package main

import "fmt"

func fibonacci(n int) int {
    if n <= 1 {
        return n
    }
    return fibonacci(n-1) + fibonacci(n-2)
}

func main() {
    result := fibonacci(10)
    fmt.Println(result)
}
"""

    def __str__(self) -> str:
        """String representation."""
        return f"GoHandler(Go {self.go_version})"
