"""
System information utilities for the Enhanced Agentic Code Generator.
"""

import platform
import psutil
import os
from typing import Dict, Any


def get_system_info() -> str:
    """
    Get comprehensive system information for code optimization.

    Returns:
        Formatted system information string
    """
    try:
        info = []

        # Basic system info
        info.append(f"OS: {platform.system()} {platform.release()}")
        info.append(f"Architecture: {platform.machine()}")
        info.append(f"Python: {platform.python_version()}")

        # CPU info
        try:
            cpu_info = f"CPU: {psutil.cpu_count()} cores"
            cpu_freq = psutil.cpu_freq()
            if cpu_freq:
                cpu_info += f" @ {cpu_freq.max:.0f}MHz"
            info.append(cpu_info)
        except Exception:
            info.append("CPU: Unknown")

        # Memory info
        try:
            mem = psutil.virtual_memory()
            info.append(f"RAM: {mem.total // (1024**3)}GB")
        except Exception:
            info.append("RAM: Unknown")

        # Compiler check
        compilers = []
        if _check_command("clang++"):
            compilers.append("clang++")
        if _check_command("g++"):
            compilers.append("g++")
        info.append(f"Available compilers: {', '.join(compilers) if compilers else 'None'}")

        return " | ".join(info)

    except Exception as e:
        return f"System info unavailable: {e}"


def _check_command(cmd: str) -> bool:
    """Check if a command is available on the system."""
    import subprocess
    try:
        subprocess.run([cmd, "--version"], check=True, capture_output=True, timeout=5)
        return True
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        return False


def get_optimization_hints() -> Dict[str, Any]:
    """
    Get system-specific optimization hints.

    Returns:
        Dictionary of optimization recommendations
    """
    hints = {
        'cpu_extensions': [],
        'memory_optimization': False,
        'compiler_flags': []
    }

    try:
        # Check for CPU extensions
        cpu_info = psutil.cpu_freq()
        if cpu_info and cpu_info.max > 3000:  # High frequency CPU
            hints['cpu_extensions'].append('avx2')

        # Memory optimization
        mem = psutil.virtual_memory()
        if mem.total > 16 * (1024**3):  # More than 16GB RAM
            hints['memory_optimization'] = True

        # Compiler-specific flags
        if _check_command("clang++"):
            hints['compiler_flags'].extend([
                '-march=native',
                '-flto=thin',
                '-fvisibility=hidden'
            ])

    except Exception:
        pass

    return hints
