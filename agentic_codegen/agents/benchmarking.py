"""
Benchmarking Agent - Performance comparison and analysis.

Compares Python vs C++ performance, analyzes bottlenecks, and provides optimization insights.
"""

import statistics
import time
from typing import Any, Dict, List, Optional, cast

from ..utils.executor import compile_and_run_cpp, run_python_code
from ..utils.logger import get_logger

logger = get_logger(__name__)


class BenchmarkingAgent:
    """Agent responsible for performance benchmarking and analysis."""

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def run_benchmark(self, python_code: str, iterations: int = 5) -> Dict[str, Any]:
        """
        Run comprehensive performance benchmark.

        Args:
            python_code: Python source code to benchmark
            iterations: Number of benchmark iterations

        Returns:
            Dictionary containing benchmark results
        """
        logger.info(f"Starting performance benchmark with {iterations} iterations")

        results = {
            "iterations": iterations,
            "python_times": [],
            "cpp_times": [],
            "python_output": "",
            "cpp_output": "",
            "analysis": {},
        }

        try:
            # Use the orchestrator to generate C++ code (same as main conversion)
            from ..core.main import CodeGenerator

            generator = CodeGenerator()
            cpp_code, metadata = generator.convert(python_code)

            # Check if conversion was successful
            if not cpp_code or len(cpp_code.strip()) == 0:
                if "error" in metadata:
                    raise ValueError(f"Code generation failed: {metadata['error']}")
                else:
                    raise ValueError("Generated C++ code is empty")

            if len(cpp_code.strip()) < 50:  # Very short code is likely invalid
                logger.warning(
                    f"Generated C++ code is very short ({len(cpp_code)} chars), may be invalid"
                )

            results["cpp_code"] = cpp_code
            results["conversion_metadata"] = metadata

            # Run benchmarks
            python_times = []
            cpp_times = []

            for i in range(iterations):
                logger.debug(f"Benchmark iteration {i + 1}/{iterations}")

                # Benchmark Python
                start_time = time.perf_counter()
                python_output = run_python_code(python_code)
                python_time = time.perf_counter() - start_time
                python_times.append(python_time)

                # Benchmark C++
                success, cpp_output = compile_and_run_cpp(cpp_code)
                if success:
                    # Extract timing from output if available
                    cpp_time = self._extract_timing(cpp_output)
                    if cpp_time is None:
                        # Re-run with timing wrapper
                        cpp_time = self._benchmark_cpp_execution(cpp_code)
                    cpp_times.append(cpp_time)
                else:
                    logger.warning(f"C++ benchmark failed on iteration {i + 1}")
                    cpp_times.append(float("inf"))

            # Calculate statistics (handle infinite values)
            valid_cpp_times = [t for t in cpp_times if t != float("inf")]
            cpp_time_avg = statistics.mean(valid_cpp_times) if valid_cpp_times else float("inf")
            cpp_time_std = statistics.stdev(valid_cpp_times) if len(valid_cpp_times) > 1 else 0

            results.update(
                {
                    "python_times": python_times,
                    "cpp_times": cpp_times,
                    "python_output": python_output,
                    "cpp_output": cpp_output,
                    "python_time_avg": statistics.mean(python_times) if python_times else 0,
                    "cpp_time_avg": cpp_time_avg,
                    "python_time_std": statistics.stdev(python_times)
                    if len(python_times) > 1
                    else 0,
                    "cpp_time_std": cpp_time_std,
                }
            )

            # Calculate speedup
            cpp_time_avg_val = cast(float, results["cpp_time_avg"])
            python_time_avg_val = cast(float, results["python_time_avg"])
            if cpp_time_avg_val > 0:
                results["speedup"] = python_time_avg_val / cpp_time_avg_val
            else:
                results["speedup"] = float("inf")

            # Performance analysis (create basic analysis since we don't have detailed metrics)
            basic_analysis = {
                "data_structures": {},
                "loops": 0,
                "has_recursion": "recursive" in python_code.lower()
                or "fibonacci" in python_code.lower(),
                "code_metrics": {"ast_nodes": len(python_code.split())},
            }
            results["analysis"] = self._analyze_performance(results, basic_analysis)

        except Exception as e:
            logger.error(f"Benchmark failed: {e}")
            results["error"] = str(e)

        return results

    def _extract_timing(self, output: str) -> Optional[float]:
        """Extract execution time from program output."""
        import re

        patterns = [
            r"Execution Time:\s*([0-9.]+)\s*seconds?",
            r"Time:\s*([0-9.]+)\s*s\b",
            r"([0-9.]+)\s*seconds?\s*$",
        ]

        for pattern in patterns:
            match = re.search(pattern, output, re.IGNORECASE | re.MULTILINE)
            if match:
                try:
                    return float(match.group(1))
                except ValueError:
                    continue

        return None

    def _benchmark_cpp_execution(self, cpp_code: str) -> float:
        """Benchmark C++ code execution time directly."""
        import subprocess
        import tempfile

        with tempfile.NamedTemporaryFile(mode="w", suffix=".cpp", delete=False) as cpp_file:
            cpp_file.write(cpp_code)
            cpp_file_path = cpp_file.name

        exe_path = cpp_file_path.replace(".cpp", "")

        try:
            # Compile
            compile_cmd = [
                "clang++",
                "-std=c++17",
                "-Ofast",
                "-mcpu=native",
                "-flto=thin",
                "-fvisibility=hidden",
                "-DNDEBUG",
                cpp_file_path,
                "-o",
                exe_path,
            ]

            subprocess.run(compile_cmd, check=True, capture_output=True)

            # Time execution
            start_time = time.perf_counter()
            subprocess.run([exe_path], check=True, capture_output=True, timeout=60)
            execution_time = time.perf_counter() - start_time

            return execution_time

        except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return float("inf")

        finally:
            # Cleanup
            import os

            try:
                os.unlink(cpp_file_path)
                os.unlink(exe_path)
            except OSError:
                pass

    def _analyze_performance(
        self, results: Dict[str, Any], analysis: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze benchmark results and provide insights."""
        analysis_result: Dict[str, Any] = {
            "performance_level": "unknown",
            "bottlenecks": [],
            "recommendations": [],
            "metrics": {},
        }

        speedup = results.get("speedup", 0)
        python_avg = results.get("python_time_avg", 0)
        cpp_avg = results.get("cpp_time_avg", 0)

        # Performance level classification
        if speedup >= 10:
            analysis_result["performance_level"] = "excellent"
        elif speedup >= 5:
            analysis_result["performance_level"] = "good"
        elif speedup >= 2:
            analysis_result["performance_level"] = "moderate"
        else:
            analysis_result["performance_level"] = "poor"

        # Identify bottlenecks
        if analysis.get("data_structures", {}).get("lists", 0) > 5:
            analysis_result["bottlenecks"].append("frequent_list_operations")
            analysis_result["recommendations"].append(
                "Consider using arrays or vectors for bulk operations"
            )

        if analysis.get("loops", 0) > 10:
            analysis_result["bottlenecks"].append("nested_loops")
            analysis_result["recommendations"].append("Review loop optimization opportunities")

        if analysis.get("has_recursion"):
            analysis_result["bottlenecks"].append("recursion")
            analysis_result["recommendations"].append(
                "Consider iterative solutions for better performance"
            )

        # Memory usage estimation
        if analysis.get("code_metrics", {}).get("ast_nodes", 0) > 1000:
            analysis_result["bottlenecks"].append("complex_code")
            analysis_result["recommendations"].append("Consider breaking into smaller functions")

        # Metrics
        analysis_result["metrics"] = {
            "speedup_factor": speedup,
            "python_efficiency": 1.0 / python_avg if python_avg > 0 else 0,
            "cpp_efficiency": 1.0 / cpp_avg if cpp_avg > 0 else 0,
            "consistency_score": self._calculate_consistency_score(results),
        }

        return analysis_result

    def _calculate_consistency_score(self, results: Dict[str, Any]) -> float:
        """Calculate consistency score based on timing variance."""
        python_std = results.get("python_time_std", 0)
        cpp_std = results.get("cpp_time_std", 0)
        python_avg = results.get("python_time_avg", 1)

        # Normalize standard deviations
        python_cv = python_std / python_avg if python_avg > 0 else 0
        cpp_cv = (
            cpp_std / results.get("cpp_time_avg", 1) if results.get("cpp_time_avg", 0) > 0 else 0
        )

        # Average coefficient of variation (lower is better)
        avg_cv = (python_cv + cpp_cv) / 2

        # Convert to consistency score (0-1, higher is better)
        return max(0, 1 - avg_cv)

    def compare_implementations(self, implementations: List[Dict[str, str]]) -> Dict[str, Any]:
        """
        Compare multiple implementations.

        Args:
            implementations: List of dicts with 'name', 'language', 'code' keys

        Returns:
            Comparison results
        """
        comparison: Dict[str, Any] = {"implementations": [], "ranking": [], "insights": []}

        for impl in implementations:
            name = impl.get("name", "unknown")
            language = impl.get("language", "unknown")
            code = impl.get("code", "")

            if language.lower() == "python":
                # Benchmark Python
                times = []
                for _ in range(3):
                    start = time.perf_counter()
                    output = run_python_code(code)
                    times.append(time.perf_counter() - start)

                avg_time = statistics.mean(times)
                comparison["implementations"].append(
                    {
                        "name": name,
                        "language": language,
                        "avg_time": avg_time,
                        "efficiency": 1.0 / avg_time if avg_time > 0 else 0,
                    }
                )

            elif language.lower() == "cpp":
                # Benchmark C++
                success, output = compile_and_run_cpp(code)
                if success:
                    exec_time = self._extract_timing(output) or self._benchmark_cpp_execution(code)
                    comparison["implementations"].append(
                        {
                            "name": name,
                            "language": language,
                            "avg_time": exec_time,
                            "efficiency": 1.0 / exec_time if exec_time > 0 else 0,
                        }
                    )

        # Rank implementations by efficiency
        comparison["ranking"] = sorted(
            comparison["implementations"], key=lambda x: x.get("efficiency", 0), reverse=True
        )

        # Generate insights
        if len(comparison["ranking"]) >= 2:
            best = comparison["ranking"][0]
            worst = comparison["ranking"][-1]
            speedup = (
                worst.get("avg_time", 1) / best.get("avg_time", 1)
                if best.get("avg_time", 0) > 0
                else 1
            )

            comparison["insights"].append(f"Best performer: {best['name']} ({best['language']})")
            comparison["insights"].append(f"Worst performer: {worst['name']} ({worst['language']})")
            comparison["insights"].append(f"Maximum speedup: {speedup:.1f}x")

        return comparison
