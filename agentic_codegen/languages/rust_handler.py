"""
Rust language handler for code generation and compilation.

Handles:
- Rust system prompts for safe, efficient code
- Syntax validation using rustc
- Compilation with Cargo
- Execution and benchmarking
"""

import logging
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .base_handler import TargetLanguageHandler

logger = logging.getLogger(__name__)


class RustHandler(TargetLanguageHandler):
    """Handler for Rust code generation and execution."""

    def __init__(self, edition: str = "2021"):
        """
        Initialize Rust handler.

        Args:
            edition: Rust edition to use (2015, 2018, 2021)
        """
        super().__init__()
        self.language_name = "Rust"
        self.file_extension = ".rs"
        self.compiler_command = "rustc"
        self.edition = edition
        self.temp_dir = Path(tempfile.gettempdir()) / "agentic_codegen_rust"
        self.temp_dir.mkdir(exist_ok=True)
        logger.info(f"Initialized RustHandler (edition {edition})")

    def get_language_name(self) -> str:
        """Get the name of the target language."""
        return self.language_name

    def get_file_extension(self) -> str:
        """Get the file extension for Rust files."""
        return self.file_extension

    def get_system_prompt(self) -> str:
        """
        Get the system prompt for Rust code generation.

        Returns:
            str: System prompt optimized for Rust translation
        """
        return f"""You are an expert Rust code generator. Your task is to convert Python code to idiomatic,
high-performance Rust code.

**Guidelines:**
1. **Memory Safety**: Leverage Rust's ownership system
   - Use move semantics appropriately
   - Use references (&T) for non-owning access
   - Use mutable references (&mut T) only when necessary
2. **Performance**:
   - Use stack allocation whenever possible
   - Avoid unnecessary allocations
   - Use iterators instead of loops when applicable
   - Use efficient data structures (Vec, HashMap, etc.)
3. **Code Style**:
   - Follow Rust naming conventions (snake_case for functions/variables)
   - Use type annotations where clarity helps
   - Let type inference work when obvious
   - Use meaningful variable names
4. **Error Handling**: Use Result<T, E> and ? operator appropriately
5. **Standard Library**: Use Rust std library features and idioms
6. **Pattern Matching**: Use pattern matching for clarity and safety
7. **Unsafe Code**: Avoid unsafe blocks unless absolutely necessary

**Output Format:**
- Generate complete, compilable Rust code
- Include necessary imports (use std::...)
- Add a main() function that produces the same output as the Python version
- Use println!() for output
- Handle panic conditions gracefully

**Important**:
- The code must compile with `rustc --edition {self.edition}`
- The output format must exactly match the Python version
- Follow Rust idioms and best practices
- Ensure all code is safe (no unsafe blocks unless critical)
"""

    def validate_syntax(self, code: str) -> Tuple[bool, List[str]]:
        """
        Validate Rust code syntax using rustc.

        Args:
            code: Rust source code to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, list_of_errors)
        """
        logger.info("Validating Rust syntax")

        source_file = self.temp_dir / "syntax_check.rs"
        try:
            source_file.write_text(code)

            # Run rustc in check mode
            result = subprocess.run(
                [
                    "rustc",
                    "--edition",
                    self.edition,
                    "--crate-type",
                    "bin",
                    str(source_file),
                    "--emit=metadata",
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )

            if result.returncode == 0:
                logger.info("Rust syntax validation passed")
                return True, []
            else:
                errors = self._parse_compiler_errors(result.stderr)
                logger.warning(f"Rust syntax validation failed: {len(errors)} errors")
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
        self, code: str, timeout: int = 30, test_input: Optional[str] = None
    ) -> Dict:
        """
        Compile and execute Rust code.

        Args:
            code: Rust source code
            timeout: Maximum execution time in seconds
            test_input: Optional input for the program

        Returns:
            Dict with compilation and execution results
        """
        logger.info(f"Compiling and executing Rust code (timeout: {timeout}s)")

        source_file = self.temp_dir / "main.rs"
        binary_file = self.temp_dir / "main"

        try:
            # Write source file
            source_file.write_text(code)

            # Compile
            compile_start = time.time()
            compile_result = subprocess.run(
                [
                    "rustc",
                    "--edition",
                    self.edition,
                    "-O",  # Optimize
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
            source_file.unlink(missing_ok=True)
            binary_file.unlink(missing_ok=True)

    def get_optimization_flags(self, level: int = 2) -> List[str]:
        """
        Get Rust compiler optimization flags.

        Args:
            level: Optimization level (0-3)

        Returns:
            List of compiler flags
        """
        optimization_map = {
            0: [],  # No optimization
            1: ["-C", "opt-level=1"],
            2: ["-C", "opt-level=2"],
            3: ["-C", "opt-level=3", "-C", "lto=true"],
        }

        level = min(max(level, 0), 3)
        flags = optimization_map.get(level, [])
        logger.info(f"Using optimization flags: {flags}")
        return flags

    def get_error_pattern(self) -> str:
        """
        Get regex pattern for parsing Rust compiler errors.

        Returns:
            str: Regex pattern
        """
        return r"error\[.*?\]:\s+(.+)"

    def _parse_compiler_errors(self, compiler_output: str) -> List[str]:
        """
        Parse Rust compiler errors.

        Args:
            compiler_output: Raw compiler output

        Returns:
            List of formatted error messages
        """
        lines = compiler_output.strip().split("\n")
        errors = [line for line in lines if "error" in line.lower()]

        return errors if errors else [compiler_output.strip()]

    def generate_sample_code(self) -> str:
        """Generate a sample Rust program."""
        return """fn fibonacci(n: u32) -> u32 {
    match n {
        0 => 0,
        1 => 1,
        _ => fibonacci(n - 1) + fibonacci(n - 2),
    }
}

fn main() {
    let result = fibonacci(10);
    println!("{}", result);
}
"""

    def __str__(self) -> str:
        """String representation."""
        return f"RustHandler(edition {self.edition})"
