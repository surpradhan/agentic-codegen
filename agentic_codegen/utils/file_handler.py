"""
File handling utilities for the Enhanced Agentic Code Generator.
"""

import os
import shutil
from glob import glob
from pathlib import Path
from typing import List, Callable, Dict, Any
from datetime import datetime
from .logger import get_logger

logger = get_logger(__name__)


def read_file(file_path: str) -> str:
    """
    Read content from a file.

    Args:
        file_path: Path to the file

    Returns:
        File content as string

    Raises:
        FileNotFoundError: If file doesn't exist
        IOError: If file cannot be read
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            content = f.read()
        logger.debug(f"Read {len(content)} characters from {file_path}")
        return content
    except FileNotFoundError:
        raise FileNotFoundError(f"File not found: {file_path}")
    except Exception as e:
        raise IOError(f"Error reading file {file_path}: {e}")


def write_file(file_path: str, content: str) -> None:
    """
    Write content to a file.

    Args:
        file_path: Path to the file
        content: Content to write

    Raises:
        IOError: If file cannot be written
    """
    try:
        # Create directory if it doesn't exist
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)

        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        logger.debug(f"Wrote {len(content)} characters to {file_path}")
    except Exception as e:
        raise IOError(f"Error writing file {file_path}: {e}")


def batch_process_files(
    input_dir: str,
    output_dir: str,
    pattern: str = "*.py",
    recursive: bool = True,
    converter: Callable = None,
    **kwargs
) -> List[Dict[str, Any]]:
    """
    Process multiple files in batch.

    Args:
        input_dir: Input directory path
        output_dir: Output directory path
        pattern: File pattern to match (e.g., "*.py")
        recursive: Whether to process subdirectories
        converter: Function to convert each file
        **kwargs: Additional arguments for converter

    Returns:
        List of processing results
    """
    input_path = Path(input_dir)
    output_path = Path(output_dir)

    if not input_path.exists():
        raise FileNotFoundError(f"Input directory not found: {input_dir}")

    # Create output directory
    output_path.mkdir(parents=True, exist_ok=True)

    results = []

    # Find files matching pattern
    if recursive:
        file_pattern = str(input_path / "**" / pattern)
    else:
        file_pattern = str(input_path / pattern)

    file_paths = glob(file_pattern, recursive=recursive)

    logger.info(f"Found {len(file_paths)} files matching {pattern}")

    for file_path in file_paths:
        try:
            file_path = Path(file_path)
            relative_path = file_path.relative_to(input_path)

            # Generate output path
            output_file = output_path / relative_path
            output_file.parent.mkdir(parents=True, exist_ok=True)

            # Read input file
            content = read_file(str(file_path))

            # Convert using provided function
            if converter:
                result = converter(
                    input_path=str(file_path),
                    output_path=str(output_file),
                    **kwargs
                )
            else:
                # Default: just copy file
                write_file(str(output_file), content)
                result = {"output_path": str(output_file), "success": True}

            result["input_path"] = str(file_path)
            results.append(result)

        except Exception as e:
            logger.error(f"Failed to process {file_path}: {e}")
            results.append({
                "input_path": str(file_path),
                "error": str(e),
                "success": False
            })

    return results


def get_project_structure(root_dir: str, max_depth: int = 3) -> Dict[str, Any]:
    """
    Get project structure information.

    Args:
        root_dir: Root directory path
        max_depth: Maximum directory depth to traverse

    Returns:
        Dictionary containing project structure
    """
    def _walk_dir(path: Path, current_depth: int) -> Dict[str, Any]:
        if current_depth > max_depth:
            return {"type": "directory", "truncated": True}

        items = {}
        try:
            for item in sorted(path.iterdir()):
                if item.is_file():
                    items[item.name] = {"type": "file", "size": item.stat().st_size}
                elif item.is_dir() and not item.name.startswith('.'):
                    items[item.name] = _walk_dir(item, current_depth + 1)
        except PermissionError:
            items["error"] = "Permission denied"

        return {"type": "directory", "contents": items}

    root_path = Path(root_dir)
    if not root_path.exists():
        raise FileNotFoundError(f"Directory not found: {root_dir}")

    return _walk_dir(root_path, 0)


def find_files_by_extension(directory: str, extensions: List[str]) -> List[str]:
    """
    Find all files with specified extensions.

    Args:
        directory: Directory to search
        extensions: List of file extensions (without dots)

    Returns:
        List of file paths
    """
    extensions = [f".{ext}" if not ext.startswith('.') else ext for ext in extensions]
    matches = []

    for root, dirs, files in os.walk(directory):
        for file in files:
            if any(file.endswith(ext) for ext in extensions):
                matches.append(os.path.join(root, file))

    return matches


def create_backup(file_path: str) -> str:
    """
    Create a backup of a file with timestamp.

    Args:
        file_path: Path to the file to backup

    Returns:
        Path to the backup file
    """
    path = Path(file_path)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = path.with_stem(f"{path.stem}.backup.{timestamp}")

    shutil.copy2(file_path, backup_path)

    logger.info(f"Created backup: {backup_path}")
    return str(backup_path)
