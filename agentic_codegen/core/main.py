#!/usr/bin/env python3
"""
Main entry point for the Agentic Code Generator.

This module provides the primary interface for code conversion operations,
including command-line interface and programmatic API.
"""

import argparse
import concurrent.futures
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from ..agents.orchestrator import OrchestratorAgent
from ..utils.config import get_llm_client, load_config
from ..utils.file_handler import read_file, write_file
from ..utils.logger import setup_logger
from ..utils.validation import CodeValidator

logger = setup_logger(__name__)


class CodeGenerator:
    """
    Main interface for code generation operations.

    Provides high-level methods for converting Python code to various target languages
    using the multi-agent system.
    """

    def __init__(self, config_path: Optional[str] = None):
        """
        Initialize the code generator.

        Args:
            config_path: Path to configuration file (optional)
        """
        self.config = load_config(config_path)
        self.client = get_llm_client(self.config)
        self.orchestrator = OrchestratorAgent(
            client=self.client,
            model=self.config.get("PRIMARY_MODEL", "openai/gpt-oss-120b"),
            max_iterations=self.config.get("MAX_ITERATIONS", 3),
        )

    def convert(
        self,
        python_code: str,
        target_language: str = "cpp",
        optimization_level: int = 1,
        input_file: Optional[str] = None,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Convert Python code to the target language.

        Args:
            python_code: Python source code to convert
            target_language: Target language ("cpp", "rust", "go", etc.)
            optimization_level: Optimization level (1-3)
            input_file: Input file path (optional, for tracking)

        Returns:
            Tuple of (generated_code, metadata_dict)
        """
        logger.info(f"Converting Python code to {target_language}")

        # Reject empty input
        if not python_code or not python_code.strip():
            return "", {
                "target_language": target_language,
                "optimization_level": optimization_level,
                "validation_issues": ["Empty code provided"],
                "validation_warnings": [],
                "success": False,
                "error": "Code validation failed: Empty code provided",
            }

        # Step 1: Validate input code
        validator = CodeValidator()
        validation_result = validator.validate_code(python_code)

        if not validation_result["valid"]:
            error_msg = f"Code validation failed: {', '.join(validation_result['issues'])}"
            logger.error(error_msg)
            return "", {
                "target_language": target_language,
                "optimization_level": optimization_level,
                "validation_issues": validation_result["issues"],
                "validation_warnings": validation_result["warnings"],
                "success": False,
                "error": error_msg,
            }

        if validation_result["warnings"]:
            logger.warning(f"Validation warnings: {', '.join(validation_result['warnings'])}")

        # For now, only C++ is fully implemented
        if target_language.lower() != "cpp":
            raise NotImplementedError(f"Target language '{target_language}' not yet implemented")

        # Step 2: Generate code using the orchestrator
        cpp_code, verification_result, python_output = self.orchestrator.generate_code(
            python_code, input_file
        )

        # Create metadata
        metadata = {
            "target_language": target_language,
            "optimization_level": optimization_level,
            "verification_result": verification_result,
            "python_output": python_output,
            "validation_warnings": validation_result["warnings"],
            "success": verification_result.startswith("Outputs match"),
        }

        return cpp_code, metadata

    def convert_file(
        self,
        input_path: str,
        output_path: Optional[str] = None,
        target_language: str = "cpp",
        optimization_level: int = 1,
    ) -> Dict[str, Any]:
        """
        Convert a Python file to the target language.

        Args:
            input_path: Path to input Python file
            output_path: Path to output file (auto-generated if None)
            target_language: Target language
            optimization_level: Optimization level

        Returns:
            Metadata dictionary
        """
        logger.info(f"Converting file: {input_path}")

        # Read input file
        python_code = read_file(input_path)

        # Generate output path if not provided
        if output_path is None:
            input_stem = Path(input_path).stem
            extension_map = {"cpp": ".cpp", "rust": ".rs", "go": ".go", "julia": ".jl"}
            extension = extension_map.get(target_language, ".out")
            output_path = f"{input_stem}{extension}"

        # Convert code
        generated_code, metadata = self.convert(python_code, target_language, optimization_level)

        # Write output file
        write_file(output_path, generated_code)
        metadata["output_path"] = output_path

        logger.info(f"Conversion complete. Output written to: {output_path}")
        return metadata

    def convert_directory(  # noqa: C901
        self,
        input_dir: str,
        output_dir: str,
        target_language: str = "cpp",
        pattern: str = "*.py",
        recursive: bool = True,
        max_workers: Optional[int] = None,
    ) -> List[Dict[str, Any]]:
        """
        Convert all Python files in a directory with parallel processing.

        Args:
            input_dir: Input directory path
            output_dir: Output directory path
            target_language: Target language
            pattern: File pattern to match
            recursive: Whether to process subdirectories
            max_workers: Maximum number of parallel workers (None = auto)

        Returns:
            List of metadata dictionaries for each converted file
        """
        logger.info(
            f"Batch converting directory: {input_dir} -> {output_dir} (parallel processing)"
        )

        # Find all Python files to process
        input_path = Path(input_dir)
        if not input_path.exists():
            raise FileNotFoundError(f"Input directory does not exist: {input_dir}")

        # Collect all files to process
        files_to_process: List[str] = []
        if recursive:
            for root, dirs, files in os.walk(input_dir):
                for file in files:
                    if Path(file).match(pattern):
                        files_to_process.append(os.path.join(root, file))
        else:
            for file_path in input_path.glob(pattern):
                if file_path.is_file():
                    files_to_process.append(str(file_path))

        if not files_to_process:
            logger.warning(f"No files matching pattern '{pattern}' found in {input_dir}")
            return []

        logger.info(f"Found {len(files_to_process)} files to process")

        # Create output directory
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        # Prepare conversion tasks
        conversion_tasks: List[Tuple[str, str]] = []
        for input_file in files_to_process:
            # Calculate relative path for output
            rel_path = os.path.relpath(input_file, input_dir)
            output_file = output_path / rel_path
            output_file = output_file.with_suffix(".cpp")  # Convert to .cpp

            # Ensure output subdirectory exists
            output_file.parent.mkdir(parents=True, exist_ok=True)

            conversion_tasks.append((input_file, str(output_file)))

        # Process files in parallel
        results: List[Dict[str, Any]] = []
        total_files = len(conversion_tasks)

        # Determine number of workers
        if max_workers is None:
            # Use CPU count but limit to reasonable number for API calls
            import multiprocessing

            max_workers = min(
                multiprocessing.cpu_count(), total_files, 4
            )  # Max 4 parallel API calls

        logger.info(f"Processing {total_files} files with {max_workers} parallel workers")

        # Create a thread pool for parallel processing
        with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all tasks
            future_to_file = {
                executor.submit(
                    self._convert_single_file, input_file, output_file, target_language
                ): (input_file, output_file)
                for input_file, output_file in conversion_tasks
            }

            # Collect results as they complete
            completed_count = 0
            for future in concurrent.futures.as_completed(future_to_file):
                cur_in, cur_out = future_to_file[future]
                completed_count += 1

                try:
                    result = future.result()
                    results.append(result)
                    status = "✓" if result.get("success", False) else "✗"
                    logger.info(
                        f"[{completed_count}/{total_files}] {status} {os.path.basename(cur_in)}"
                    )

                except Exception as e:
                    logger.error(f"Failed to process {cur_in}: {e}")
                    results.append(
                        {
                            "input_path": cur_in,
                            "output_path": cur_out,
                            "success": False,
                            "error": str(e),
                        }
                    )

        # Sort results by input path for consistent output
        results.sort(key=lambda x: x.get("input_path", ""))

        success_count = sum(1 for r in results if r.get("success", False))
        logger.info(
            f"Batch conversion complete. {success_count}/{total_files} files converted successfully"
        )

        return results

    def _convert_single_file(
        self, input_file: str, output_file: str, target_language: str
    ) -> Dict[str, Any]:
        """
        Convert a single file (used for parallel processing).

        Args:
            input_file: Input file path
            output_file: Output file path
            target_language: Target language

        Returns:
            Conversion result metadata
        """
        try:
            # Read input file
            python_code = read_file(input_file)

            # Convert code
            generated_code, metadata = self.convert(python_code, target_language)

            # Always write the output file (empty on failure so the file exists)
            write_file(output_file, generated_code)
            metadata["input_path"] = input_file
            metadata["output_path"] = output_file

            return metadata

        except Exception as e:
            logger.error(f"Error converting {input_file}: {e}")
            # Write an empty output file so the output path always exists
            try:
                write_file(output_file, "")
            except Exception:
                pass
            return {
                "input_path": input_file,
                "output_path": output_file,
                "success": False,
                "error": str(e),
            }

    def benchmark(self, python_code: str, iterations: int = 5) -> Dict[str, Any]:
        """
        Run performance benchmarks on the conversion.

        Args:
            python_code: Python code to benchmark
            iterations: Number of benchmark iterations

        Returns:
            Benchmark results
        """
        logger.info(f"Running performance benchmark with {iterations} iterations")

        from ..agents.benchmarking import BenchmarkingAgent

        benchmark_agent = BenchmarkingAgent(self.client, self.orchestrator.model)

        try:
            results = benchmark_agent.run_benchmark(python_code, iterations)

            # Format results for backward compatibility
            if "error" in results:
                return {
                    "iterations": iterations,
                    "python_time": "N/A",
                    "cpp_time": "N/A",
                    "speedup": "N/A",
                    "error": results["error"],
                }

            return {
                "iterations": iterations,
                "python_time": results.get("python_time_avg", "N/A"),
                "cpp_time": results.get("cpp_time_avg", "N/A"),
                "speedup": results.get("speedup", "N/A"),
                "python_times": results.get("python_times", []),
                "cpp_times": results.get("cpp_times", []),
                "analysis": results.get("analysis", {}),
            }

        except Exception as e:
            logger.error(f"Benchmark failed: {e}")
            return {
                "iterations": iterations,
                "python_time": "N/A",
                "cpp_time": "N/A",
                "speedup": "N/A",
                "error": str(e),
            }


def create_argument_parser() -> argparse.ArgumentParser:
    """Create command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="Agentic Code Generator - Convert Python to high-performance C++",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic conversion
  agentic-codegen --input script.py --output script.cpp

  # Convert with optimization
  agentic-codegen --input script.py --output script.cpp --optimize

  # Batch convert directory
  agentic-codegen --input-dir ./python_project --output-dir ./cpp_project

  # Start web interface
  agentic-codegen --web

  # Run benchmark
  agentic-codegen --benchmark script.py
        """,
    )

    # Input options
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument("--input", "-i", type=str, help="Input Python file to convert")
    input_group.add_argument("--input-dir", type=str, help="Input directory to batch convert")
    input_group.add_argument("--web", action="store_true", help="Start web interface")
    input_group.add_argument(
        "--benchmark", "-b", type=str, help="Run performance benchmark on Python file"
    )

    # Output options
    parser.add_argument(
        "--output", "-o", type=str, help="Output file path (auto-generated if not specified)"
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="./output",
        help="Output directory for batch conversion (default: ./output)",
    )

    # Conversion options
    parser.add_argument(
        "--target",
        "-t",
        type=str,
        default="cpp",
        choices=["cpp", "rust", "go", "julia"],
        help="Target language (default: cpp)",
    )
    parser.add_argument(
        "--optimize",
        "-O",
        type=int,
        default=1,
        choices=[0, 1, 2, 3],
        help="Optimization level (0=none, 1=basic, 2=advanced, 3=maximum)",
    )

    # Processing options
    parser.add_argument(
        "--pattern",
        type=str,
        default="*.py",
        help="File pattern for batch processing (default: *.py)",
    )
    parser.add_argument(
        "--recursive", "-r", action="store_true", help="Process directories recursively"
    )
    parser.add_argument(
        "--max-workers",
        "-w",
        type=int,
        help="Maximum number of parallel workers for batch processing (default: auto)",
    )
    parser.add_argument("--config", type=str, help="Path to configuration file")

    # Output options
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    parser.add_argument("--verbose", "-v", action="store_true", help="Enable verbose logging")
    parser.add_argument("--port", "-p", type=int, help="Port for web interface (default: 7860)")

    return parser


def main() -> None:  # noqa: C901
    """Main entry point for command-line interface."""
    parser = create_argument_parser()
    args = parser.parse_args()

    # Setup logging
    if args.verbose:
        import logging

        logging.getLogger().setLevel(logging.DEBUG)

    try:
        # Initialize code generator
        generator = CodeGenerator(args.config)

        if args.web:
            # Start web interface
            from ..ui.web_interface import launch_web_interface

            launch_web_interface(generator, port=args.port)
            return

        elif args.benchmark:
            # Run benchmark
            python_code = read_file(args.benchmark)
            bench_results: Dict[str, Any] = generator.benchmark(python_code)

            if args.json:
                print(json.dumps(bench_results, indent=2))
            else:
                print("Benchmark Results:")
                print(f"Python Time: {bench_results.get('python_time', 'N/A')}")
                print(f"C++ Time: {bench_results.get('cpp_time', 'N/A')}")
                print(f"Speedup: {bench_results.get('speedup', 'N/A')}")

        elif args.input_dir:
            # Batch convert directory
            dir_results: List[Dict[str, Any]] = generator.convert_directory(
                input_dir=args.input_dir,
                output_dir=args.output_dir,
                target_language=args.target,
                pattern=args.pattern,
                recursive=args.recursive,
                max_workers=args.max_workers,
            )

            if args.json:
                print(json.dumps(dir_results, indent=2))
            else:
                print(f"Successfully converted {len(dir_results)} files")
                for dir_result in dir_results:
                    status = "✓" if dir_result.get("success") else "✗"
                    print(f"{status} {dir_result.get('output_path', 'unknown')}")

        else:
            # Convert single file
            file_result: Dict[str, Any] = generator.convert_file(
                input_path=args.input,
                output_path=args.output,
                target_language=args.target,
                optimization_level=args.optimize,
            )

            if args.json:
                print(json.dumps(file_result, indent=2))
            else:
                status = "✓ Success" if file_result.get("success") else "✗ Failed"
                print(f"Conversion {status}")
                print(f"Output: {file_result.get('output_path', 'unknown')}")
                print(f"Verification: {file_result.get('verification_result', 'unknown')}")

    except Exception as e:
        logger.error(f"Error: {e}")
        if args.verbose:
            import traceback

            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
