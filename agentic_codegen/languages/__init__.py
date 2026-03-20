"""
Language handlers for code generation across multiple target languages.

This module provides abstraction for language-specific handling of:
- System prompts for code generation
- Syntax validation
- Compilation and execution
- Performance optimization flags
"""

from .base_handler import TargetLanguageHandler
from .cpp_handler import CppHandler
from .rust_handler import RustHandler
from .go_handler import GoHandler

__all__ = [
    "TargetLanguageHandler",
    "CppHandler",
    "RustHandler",
    "GoHandler",
]
