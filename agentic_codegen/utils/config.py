"""
Configuration management for the Enhanced Agentic Code Generator.
"""

import os
from pathlib import Path
from typing import Any, Dict, Optional

from dotenv import load_dotenv

# Load environment variables from project root
_project_root = Path(__file__).parent.parent.parent
load_dotenv(_project_root / ".env")


def load_config(config_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Load configuration from file or environment variables.

    Args:
        config_path: Path to configuration file (optional)

    Returns:
        Configuration dictionary
    """
    config = {
        # API Keys
        "OPENAI_API_KEY": os.getenv("OPENAI_API_KEY"),
        "ANTHROPIC_API_KEY": os.getenv("ANTHROPIC_API_KEY"),
        "GOOGLE_API_KEY": os.getenv("GOOGLE_API_KEY"),
        "GROK_API_KEY": os.getenv("GROK_API_KEY"),
        "GROQ_API_KEY": os.getenv("GROQ_API_KEY"),
        # System Configuration
        "MAX_ITERATIONS": int(os.getenv("MAX_ITERATIONS", "3")),
        "COMPILATION_TIMEOUT": int(os.getenv("COMPILATION_TIMEOUT", "30")),
        "OPTIMIZATION_LEVEL": int(os.getenv("OPTIMIZATION_LEVEL", "1")),
        # Model Preferences
        "PRIMARY_MODEL": os.getenv("PRIMARY_MODEL", "openai/gpt-oss-120b"),
        "FALLBACK_MODEL": os.getenv("FALLBACK_MODEL", "claude-3-sonnet"),
        # Compilation settings
        "COMPILER": os.getenv("COMPILER", "clang++"),
        "COMPILER_FLAGS": os.getenv(
            "COMPILER_FLAGS",
            "-std=c++17 -Ofast -mcpu=native -flto=thin -fvisibility=hidden -DNDEBUG",
        ),
    }

    # Load from file if provided
    if config_path and Path(config_path).exists():
        try:
            import json

            with open(config_path, "r") as f:
                file_config = json.load(f)
            config.update(file_config)
        except Exception as e:
            print(f"Warning: Could not load config file {config_path}: {e}")

    return config


def get_llm_client(config: Dict[str, Any]) -> Any:
    """
    Get LLM client based on configuration.

    Args:
        config: Configuration dictionary

    Returns:
        LLM client instance
    """
    # Try Groq first (most commonly used in the project)
    if config.get("GROQ_API_KEY"):
        try:
            from groq import Groq

            return Groq(api_key=config["GROQ_API_KEY"])
        except ImportError:
            pass

    # Try OpenAI
    if config.get("OPENAI_API_KEY"):
        try:
            from openai import OpenAI

            return OpenAI(api_key=config["OPENAI_API_KEY"])
        except ImportError:
            pass

    # Try Anthropic
    if config.get("ANTHROPIC_API_KEY"):
        try:
            import anthropic

            return anthropic.Anthropic(api_key=config["ANTHROPIC_API_KEY"])
        except ImportError:
            pass

    raise RuntimeError(
        "No LLM API key configured. Please set GROQ_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY"
    )


def save_config(config: Dict[str, Any], config_path: str) -> None:
    """
    Save configuration to file.

    Args:
        config: Configuration dictionary
        config_path: Path to save configuration
    """
    import json

    with open(config_path, "w") as f:
        json.dump(config, f, indent=2)


def validate_config(config: Dict[str, Any]) -> bool:
    """
    Validate configuration.

    Args:
        config: Configuration dictionary

    Returns:
        True if valid, False otherwise
    """
    required_keys = ["MAX_ITERATIONS", "COMPILATION_TIMEOUT", "PRIMARY_MODEL"]

    for key in required_keys:
        if key not in config:
            print(f"Missing required configuration key: {key}")
            return False

    # Check if at least one API key is available
    api_keys = ["OPENAI_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_API_KEY", "GROQ_API_KEY"]
    has_api_key = any(config.get(key) for key in api_keys)

    if not has_api_key:
        print("No API key configured. Please set at least one of: " + ", ".join(api_keys))
        return False

    return True
