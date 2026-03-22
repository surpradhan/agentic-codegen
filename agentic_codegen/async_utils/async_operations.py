"""Async file and code execution operations."""

import asyncio
import tempfile
from pathlib import Path
from typing import Any, Coroutine, List, Optional, Tuple

import aiofiles  # type: ignore[import-untyped]


async def async_read_file(file_path: str) -> str:
    """Read file asynchronously.

    Args:
        file_path: Path to file

    Returns:
        File contents
    """
    async with aiofiles.open(file_path, mode="r", encoding="utf-8") as f:
        contents = await f.read()
    return str(contents)


async def async_write_file(file_path: str, contents: str) -> None:
    """Write file asynchronously.

    Args:
        file_path: Path to file
        contents: File contents to write
    """
    # Ensure parent directory exists
    Path(file_path).parent.mkdir(parents=True, exist_ok=True)

    async with aiofiles.open(file_path, mode="w", encoding="utf-8") as f:
        await f.write(contents)


async def async_execute_code(
    code: str,
    language: str = "python",
    timeout_seconds: int = 10,
    cwd: Optional[str] = None,
) -> Tuple[int, str, str]:
    """Execute code asynchronously.

    Args:
        code: Code to execute
        language: Language (python, cpp, rust, go)
        timeout_seconds: Execution timeout
        cwd: Working directory

    Returns:
        Tuple of (exit_code, stdout, stderr)
    """
    # Create temporary file for code
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=f".{language}", delete=False, encoding="utf-8"
    ) as f:
        f.write(code)
        temp_file = f.name

    try:
        # Determine command based on language
        if language == "python":
            cmd = ["python", temp_file]
        elif language == "cpp":
            cmd = ["g++", "-o", temp_file + ".out", temp_file, "&&", temp_file + ".out"]
        elif language == "rust":
            cmd = ["rustc", "-o", temp_file + ".out", temp_file, "&&", temp_file + ".out"]
        elif language == "go":
            cmd = ["go", "run", temp_file]
        else:
            return 1, "", f"Unknown language: {language}"

        # Execute command asynchronously
        process = await asyncio.create_subprocess_shell(
            " ".join(cmd),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
        )

        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_seconds)
            exit_code = process.returncode
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return 124, "", f"Execution timeout after {timeout_seconds}s"

        return exit_code or 0, stdout.decode("utf-8"), stderr.decode("utf-8")

    finally:
        # Cleanup temp file
        Path(temp_file).unlink(missing_ok=True)
        Path(temp_file + ".out").unlink(missing_ok=True)


async def async_compile_cpp(
    code: str,
    timeout_seconds: int = 30,
    optimization: str = "-O2",
) -> Tuple[bool, str, str]:
    """Compile C++ code asynchronously.

    Args:
        code: C++ source code
        timeout_seconds: Compilation timeout
        optimization: Optimization level

    Returns:
        Tuple of (success, stdout, stderr)
    """
    with tempfile.NamedTemporaryFile(mode="w", suffix=".cpp", delete=False, encoding="utf-8") as f:
        f.write(code)
        temp_file = f.name
        output_file = temp_file + ".out"

    try:
        cmd = f"clang++ {optimization} -std=c++20 -o {output_file} {temp_file}"

        process = await asyncio.create_subprocess_shell(
            cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )

        try:
            stdout, stderr = await asyncio.wait_for(process.communicate(), timeout=timeout_seconds)
            success = process.returncode == 0
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
            return False, "", f"Compilation timeout after {timeout_seconds}s"

        return success, stdout.decode("utf-8"), stderr.decode("utf-8")

    finally:
        Path(temp_file).unlink(missing_ok=True)
        Path(output_file).unlink(missing_ok=True)


async def async_gather_operations(*coros: Coroutine[Any, Any, Any]) -> List[Any]:
    """Execute multiple async operations concurrently.

    Args:
        *coros: Coroutines to execute

    Returns:
        Results from each coroutine
    """
    return await asyncio.gather(*coros, return_exceptions=True)
