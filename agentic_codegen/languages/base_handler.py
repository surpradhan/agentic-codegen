"""
Abstract base class for target language handlers.

Each language handler encapsulates:
1. Language-specific system prompts for code generation
2. Syntax validation rules
3. Compilation and execution logic
4. Performance optimization strategies
5. Error detection and recovery
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class TargetLanguageHandler(ABC):
    """
    Abstract base class for language-specific code generation handlers.

    Each language implementation should override these methods to provide
    language-specific behavior for code generation, validation, compilation,
    and execution.
    """

    def __init__(self) -> None:
        """Initialize the language handler."""
        self.language_name: str = ""
        self.file_extension: str = ""
        self.compiler_command: str = ""
        self.execution_command: str = ""
        logger.info(f"Initialized {self.__class__.__name__}")

    @abstractmethod
    def get_language_name(self) -> str:
        """
        Get the name of the target language.

        Returns:
            str: Language name (e.g., 'C++', 'Rust', 'Go')
        """
        pass

    @abstractmethod
    def get_file_extension(self) -> str:
        """
        Get the file extension for generated code.

        Returns:
            str: File extension including dot (e.g., '.cpp', '.rs', '.go')
        """
        pass

    @abstractmethod
    def get_system_prompt(self) -> str:
        """
        Get the system prompt for code generation agents.

        This prompt should guide the LLM to generate idiomatic,
        optimized code in the target language.

        Returns:
            str: System prompt for code generation
        """
        pass

    @abstractmethod
    def validate_syntax(self, code: str) -> Tuple[bool, List[str]]:
        """
        Validate the syntax of generated code.

        Performs language-specific syntax validation without compilation.
        Useful for quick feedback before compilation.

        Args:
            code: Generated code to validate

        Returns:
            Tuple[bool, List[str]]: (is_valid, list_of_errors)
        """
        pass

    @abstractmethod
    def compile_and_execute(
        self, code: str, timeout: int = 30, test_input: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Compile and execute the generated code.

        Args:
            code: Source code to compile and execute
            timeout: Maximum execution time in seconds
            test_input: Optional input for the program

        Returns:
            Dict containing:
                - 'success' (bool): Whether compilation and execution succeeded
                - 'output' (str): Standard output from execution
                - 'error' (str): Error message if compilation/execution failed
                - 'stderr' (str): Standard error output
                - 'compilation_time' (float): Time taken to compile in seconds
                - 'execution_time' (float): Time taken to execute in seconds
                - 'return_code' (int): Process return code
        """
        pass

    @abstractmethod
    def get_optimization_flags(self, level: int = 2) -> List[str]:
        """
        Get compiler optimization flags for the target language.

        Args:
            level: Optimization level (0=none, 1=basic, 2=aggressive, 3=maximum)

        Returns:
            List[str]: List of compiler flags for optimization
        """
        pass

    @abstractmethod
    def get_error_pattern(self) -> str:
        """
        Get regex pattern for parsing compilation/runtime errors.

        Used to extract meaningful error messages from compiler output.

        Returns:
            str: Regex pattern for error extraction
        """
        pass

    def benchmark(self, code: str, iterations: int = 5, timeout: int = 30) -> Dict[str, Any]:
        """
        Benchmark the execution performance of generated code.

        Args:
            code: Code to benchmark
            iterations: Number of times to run for timing statistics
            timeout: Maximum execution time per iteration

        Returns:
            Dict containing:
                - 'success' (bool): Whether benchmarking succeeded
                - 'iterations' (int): Number of successful iterations
                - 'times' (List[float]): Execution times for each iteration
                - 'min_time' (float): Minimum execution time
                - 'max_time' (float): Maximum execution time
                - 'avg_time' (float): Average execution time
                - 'std_dev' (float): Standard deviation
                - 'error' (str): Error message if benchmarking failed
        """
        import statistics

        logger.info(f"Benchmarking {self.language_name} code ({iterations} iterations)")

        execution_times = []
        errors = []

        for i in range(iterations):
            try:
                result = self.compile_and_execute(code, timeout=timeout)
                if result["success"]:
                    execution_times.append(result.get("execution_time", 0))
                    logger.debug(
                        f"Iteration {i+1}/{iterations}: {result.get('execution_time', 0):.4f}s"
                    )
                else:
                    errors.append(f"Iteration {i+1}: {result.get('error', 'Unknown error')}")
            except Exception as e:
                errors.append(f"Iteration {i+1}: {str(e)}")

        if not execution_times:
            return {
                "success": False,
                "iterations": 0,
                "times": [],
                "error": f"No successful iterations. Errors: {errors}",
            }

        return {
            "success": True,
            "iterations": len(execution_times),
            "times": execution_times,
            "min_time": min(execution_times),
            "max_time": max(execution_times),
            "avg_time": statistics.mean(execution_times),
            "std_dev": statistics.stdev(execution_times) if len(execution_times) > 1 else 0,
            "error": None,
        }

    def generate_sample_code(self) -> str:
        """
        Generate a sample 'Hello World' style program in the target language.

        Useful for testing the code generation pipeline.

        Returns:
            str: Sample code in the target language
        """
        raise NotImplementedError(
            f"{self.__class__.__name__} must implement generate_sample_code()"
        )

    def __str__(self) -> str:
        """String representation of the language handler."""
        return f"{self.__class__.__name__}({self.get_language_name()})"

    def __repr__(self) -> str:
        """Developer-friendly representation."""
        return (
            f"{self.__class__.__name__}("
            f"language='{self.get_language_name()}', ext='{self.get_file_extension()}')"
        )
