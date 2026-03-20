"""
Code execution utilities for running Python and C++ code.
"""

import io
import sys
import subprocess
import tempfile
import re
from pathlib import Path
from typing import Tuple, List
from .logger import get_logger

logger = get_logger(__name__)

# Precompile timing regex patterns once
_TIMING_PATTERNS: List[re.Pattern] = [
    re.compile(r'Execution Time:\s*([0-9.]+)\s*seconds', re.IGNORECASE),
    re.compile(r'Time:\s*([0-9.]+)\s*s', re.IGNORECASE),
    re.compile(r'([0-9.]+)\s*seconds', re.IGNORECASE),
]


def run_python_code(code: str) -> str:
    """
    Execute Python code and capture output.

    Args:
        code: Python code to execute

    Returns:
        Captured stdout output or error message
    """
    logger.debug("Executing Python code")

    # Create a clean execution environment
    globals_dict = {"__builtins__": __builtins__}
    buffer = io.StringIO()
    old_stdout = sys.stdout

    try:
        sys.stdout = buffer
        exec(code, globals_dict)
        output = buffer.getvalue()
        logger.debug(f"Python execution successful, output length: {len(output)}")
        return output
    except Exception as e:
        error_msg = f"Error: {e}"
        logger.error(f"Python execution failed: {error_msg}")
        return error_msg
    finally:
        sys.stdout = old_stdout


def compile_and_run_cpp(cpp_code: str, compiler: str = "clang++",
                       flags: str = "-std=c++17 -Ofast -mcpu=native -flto=thin -fvisibility=hidden -DNDEBUG") -> Tuple[bool, str]:
    """
    Compile and run C++ code.

    Args:
        cpp_code: C++ source code
        compiler: Compiler to use
        flags: Compilation flags

    Returns:
        Tuple of (success, output_or_error)
    """
    logger.debug("Compiling and running C++ code")

    try:
        # Create temporary files
        with tempfile.NamedTemporaryFile(mode='w', suffix='.cpp', delete=False) as cpp_file:
            cpp_file.write(cpp_code)
            cpp_file_path = cpp_file.name

        exe_path = cpp_file_path.replace('.cpp', '')

        try:
            # Compile
            compile_cmd = [compiler] + flags.split() + [cpp_file_path, '-o', exe_path]
            logger.debug(f"Compile command: {' '.join(compile_cmd)}")

            compile_result = subprocess.run(
                compile_cmd,
                check=True,
                text=True,
                capture_output=True,
                timeout=30
            )

            # Run
            run_cmd = [exe_path]
            logger.debug(f"Run command: {' '.join(run_cmd)}")

            run_result = subprocess.run(
                run_cmd,
                check=True,
                text=True,
                capture_output=True,
                timeout=30
            )

            output = run_result.stdout
            logger.debug(f"C++ execution successful, output length: {len(output)}")
            return True, output

        except subprocess.CalledProcessError as e:
            error_msg = f"Compilation/Execution failed: {e.stderr}"
            logger.error(error_msg)
            return False, error_msg

        finally:
            # Cleanup
            try:
                Path(cpp_file_path).unlink(missing_ok=True)
                Path(exe_path).unlink(missing_ok=True)
            except Exception:
                pass

    except Exception as e:
        error_msg = f"Unexpected error: {e}"
        logger.error(error_msg)
        return False, error_msg


def benchmark_code(python_code: str, cpp_code: str, iterations: int = 5) -> dict:
    """
    Benchmark Python vs C++ code performance.

    Args:
        python_code: Python source code
        cpp_code: C++ source code
        iterations: Number of benchmark iterations

    Returns:
        Benchmark results dictionary
    """
    import time

    logger.info(f"Running benchmark with {iterations} iterations")

    python_times = []
    cpp_times = []

    # Compile C++ once, reuse for all iterations
    success, exe_path = compile_cpp_once(cpp_code)
    if not success:
        logger.error("C++ compilation failed, aborting benchmark")
        return {'error': 'C++ compilation failed', 'iterations': iterations}

    for i in range(iterations):
        # Benchmark Python
        start = time.time()
        python_output = run_python_code(python_code)
        python_time = time.time() - start
        python_times.append(python_time)

        # Benchmark C++ (run only, already compiled)
        try:
            start = time.time()
            result = subprocess.run(
                [exe_path],
                check=True,
                text=True,
                capture_output=True,
                timeout=30
            )
            cpp_time = time.time() - start

            # Try to extract timing from output if available
            extracted_time = extract_timing_from_output(result.stdout)
            if extracted_time is not None:
                cpp_time = extracted_time
            cpp_times.append(cpp_time)
        except Exception as e:
            logger.error(f"Benchmark iteration {i} failed for C++: {e}")
            cpp_times.append(float('inf'))

    # Cleanup
    try:
        Path(exe_path).unlink(missing_ok=True)
    except Exception:
        pass

    # Calculate statistics
    valid_cpp_times = [t for t in cpp_times if t != float('inf')]
    avg_python = sum(python_times) / len(python_times) if python_times else 0
    avg_cpp = sum(valid_cpp_times) / len(valid_cpp_times) if valid_cpp_times else float('inf')
    speedup = avg_python / avg_cpp if avg_cpp > 0 else float('inf')

    return {
        'iterations': iterations,
        'python_time': avg_python,
        'cpp_time': avg_cpp,
        'speedup': speedup,
        'python_times': python_times,
        'cpp_times': cpp_times
    }


def compile_cpp_once(cpp_code: str, compiler: str = "clang++",
                     flags: str = "-std=c++17 -Ofast -mcpu=native -flto=thin -fvisibility=hidden -DNDEBUG") -> Tuple[bool, str]:
    """
    Compile C++ code once and return executable path.

    Args:
        cpp_code: C++ source code
        compiler: Compiler to use
        flags: Compilation flags

    Returns:
        Tuple of (success, exe_path)
    """
    try:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.cpp', delete=False) as cpp_file:
            cpp_file.write(cpp_code)
            cpp_file_path = cpp_file.name

        exe_path = cpp_file_path.replace('.cpp', '')

        compile_cmd = [compiler] + flags.split() + [cpp_file_path, '-o', exe_path]
        logger.debug(f"Compile command: {' '.join(compile_cmd)}")

        compile_result = subprocess.run(
            compile_cmd,
            check=True,
            text=True,
            capture_output=True,
            timeout=30
        )

        logger.debug(f"C++ compilation successful: {exe_path}")

        # Cleanup source file
        try:
            Path(cpp_file_path).unlink(missing_ok=True)
        except Exception:
            pass

        return True, exe_path

    except subprocess.CalledProcessError as e:
        logger.error(f"Compilation failed: {e.stderr}")
        return False, ""
    except Exception as e:
        logger.error(f"Unexpected error during compilation: {e}")
        return False, ""


def extract_timing_from_output(output: str) -> float:
    """Extract timing information from program output using precompiled patterns."""
    for pattern in _TIMING_PATTERNS:
        match = pattern.search(output)
        if match:
            try:
                return float(match.group(1))
            except ValueError:
                continue

    return None
