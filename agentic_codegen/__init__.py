"""
Agentic Code Generator

A multi-agent system for autonomous Python to C++ code conversion
with iterative refinement, verification, and optimization.
"""

__version__ = "1.0.0"
__author__ = "Surabhi"

from .core.main import CodeGenerator, main
from .agents.orchestrator import OrchestratorAgent
from .agents.analyzer import AnalyzerAgent
from .agents.translator import TranslatorAgent
from .agents.optimizer import OptimizerAgent
from .agents.verifier import VerifierAgent
from .agents.refiner import RefinerAgent

__all__ = [
    "CodeGenerator",
    "main",
    "OrchestratorAgent",
    "AnalyzerAgent",
    "TranslatorAgent",
    "OptimizerAgent",
    "VerifierAgent",
    "RefinerAgent",
]
