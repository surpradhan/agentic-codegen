"""
Orchestrator Agent - Coordinates all agents in the code generation process.

This is the main agent that manages the workflow:
1. Analysis → Translation → Optimization → Verification → Refinement
2. Handles iterative improvement until outputs match
3. Manages error recovery and fallback strategies
4. Implements comprehensive error handling and resilience
"""

import time
from typing import Any, Dict, Optional, Tuple

from ..languages import CppHandler, GoHandler, RustHandler, TargetLanguageHandler
from ..utils.circuit_breaker import call_with_breaker, get_agent_registry, register_agent_breaker
from ..utils.exceptions import (
    AgentException,
    AnalysisError,
    CompilationError,
    ExecutionError,
    TranslationError,
    ValidationError,
    VerificationError,
)
from ..utils.executor import compile_and_run_cpp, run_python_code
from ..utils.logger import setup_logger
from ..utils.memory_manager import check_memory_threshold, get_memory_manager
from ..utils.model_fallback import ModelFallbackStrategy
from ..utils.run_history import AgentStep, get_run_history_manager
from ..utils.validation import CodeValidator
from .analyzer import AnalyzerAgent
from .optimizer import OptimizerAgent
from .refiner import RefinerAgent
from .translator import TranslatorAgent
from .verifier import VerifierAgent

logger = setup_logger(__name__)


class OrchestratorAgent:
    """
    Main orchestrator that coordinates all agents in the code generation pipeline.

    Manages the complete workflow from analysis to final verification,
    with iterative refinement and error handling.
    """

    def __init__(self, client, model: str, max_iterations: int = 3, target_language: str = "cpp"):
        """
        Initialize the orchestrator with all agent instances.

        Args:
            client: LLM API client
            model: Model name to use
            max_iterations: Maximum refinement iterations
            target_language: Target language for code generation (cpp, rust, go)
        """
        self.client = client
        self.model = model
        self.max_iterations = max_iterations
        self.target_language = target_language

        # Initialize language handler
        language_handlers = {
            "cpp": CppHandler(),
            "c++": CppHandler(),
            "rust": RustHandler(),
            "go": GoHandler(),
        }

        if target_language.lower() not in language_handlers:
            logger.warning(f"Unknown language {target_language}, defaulting to C++")
            self.language_handler = CppHandler()
        else:
            self.language_handler = language_handlers[target_language.lower()]

        logger.info(f"Using language handler: {self.language_handler}")

        # Initialize fallback strategy for model resilience
        self.fallback_strategy = ModelFallbackStrategy(primary_model=model)

        # Initialize all agents
        self.analyzer = AnalyzerAgent()
        self.translator = TranslatorAgent(client, model)
        self.optimizer = OptimizerAgent(client, model)
        self.verifier = VerifierAgent()
        self.refiner = RefinerAgent(client, model)

        logger.info(f"Orchestrator initialized with model {model}, max_iterations={max_iterations}")
        logger.info(f"Target language: {self.language_handler.get_language_name()}")
        logger.info(f"Fallback strategy: {self.fallback_strategy.fallback_order}")

    def generate_code(self, python_code: str, input_file: str = None) -> Tuple[str, str, str]:
        """
        Main orchestration method for code generation.

        Args:
            python_code: Python source code to convert
            input_file: Input file path (optional, for tracking)

        Returns:
            Tuple of (generated_code, verification_result, python_output)
        """
        start_time = time.time()
        logger.info("🚀 Starting agentic code generation...")
        logger.info(f"Target language: {self.language_handler.get_language_name()}")

        # Initialize run tracking
        history_manager = get_run_history_manager()
        run_id = history_manager.start_run(
            input_file or "inline_code", self.language_handler.get_language_name()
        )

        try:
            # Step 1: Analyze Python code
            logger.info("📊 Analyzing Python code...")
            analysis_step = history_manager.start_agent_step("AnalyzerAgent", "analysis")
            analysis = self.analyzer.analyze(python_code)
            history_manager.complete_agent_step(success="error" not in analysis, details=analysis)

            if "error" in analysis:
                history_manager.complete_run("", False, f"Analysis failed: {analysis['error']}")
                return f"Analysis failed: {analysis['error']}", "", ""

            logger.info(f"Analysis complete: complexity={analysis.get('complexity', 'unknown')}")

            # Get conversion hints
            hints = self.analyzer.get_conversion_hints(analysis)
            if hints:
                logger.info(f"Conversion hints: {hints}")

            # Step 2: Get Python output for verification
            logger.info("🐍 Running Python code to establish baseline...")
            exec_step = history_manager.start_agent_step("Executor", "execution")
            python_output = run_python_code(python_code)
            history_manager.complete_agent_step(
                success=not python_output.startswith("Error:"),
                details={"output_length": len(python_output)},
            )

            if python_output.startswith("Error:"):
                history_manager.complete_run("", False, f"Python execution failed: {python_output}")
                return f"Python execution failed: {python_output}", "", python_output

            logger.info(f"Python output captured ({len(python_output)} chars)")

            # Step 3: Iterative generation and verification
            generated_code = None
            generated_output = ""
            verification_result = ""
            language_name = self.language_handler.get_language_name()

            for iteration in range(self.max_iterations):
                logger.info(f"🔄 Iteration {iteration + 1}/{self.max_iterations}")

                try:
                    # Generate/Refine target language code
                    if iteration == 0:
                        logger.info(f"📝 Translating to {language_name}...")
                        translate_step = history_manager.start_agent_step(
                            "TranslatorAgent", "translation", model_used=self.model
                        )
                        generated_code = self.translator.translate(python_code, analysis)
                        history_manager.complete_agent_step(
                            success=generated_code is not None,
                            details={"code_length": len(generated_code) if generated_code else 0},
                        )
                    else:
                        logger.info(f"🔧 Refining {language_name} code based on verification...")
                        refine_step = history_manager.start_agent_step(
                            "RefinerAgent", "refinement", model_used=self.model
                        )
                        generated_code = self.refiner.refine(
                            generated_code,
                            python_code,
                            verification_result,
                            python_output,
                            generated_output,
                        )
                        history_manager.complete_agent_step(
                            success=generated_code is not None, details={"iteration": iteration}
                        )

                    # Apply optimization for complex code
                    if iteration == 0 and analysis.get("complexity", 1) > 3:
                        logger.info(f"⚡ Optimizing {language_name} code for complex input...")
                        optimize_step = history_manager.start_agent_step(
                            "OptimizerAgent", "optimization", model_used=self.model
                        )
                        generated_code = self.optimizer.optimize(generated_code)
                        history_manager.complete_agent_step(success=generated_code is not None)

                    # Validate syntax before compilation
                    logger.info(f"🔍 Validating {language_name} syntax...")
                    is_valid, errors = self.language_handler.validate_syntax(generated_code)
                    if not is_valid:
                        logger.warning(f"Syntax validation failed: {errors}")
                        if iteration == self.max_iterations - 1:
                            error_msg = "\n".join(errors) if errors else "Unknown syntax error"
                            history_manager.complete_run(
                                "", False, f"Syntax validation failed: {error_msg}"
                            )
                            return (
                                generated_code,
                                f"Syntax validation failed: {error_msg}",
                                python_output,
                            )
                        continue

                    # Compile and execute using language handler
                    logger.info(f"🔨 Compiling {language_name} code...")
                    compile_step = history_manager.start_agent_step("Compiler", "compilation")
                    result = self.language_handler.compile_and_execute(generated_code)
                    history_manager.complete_agent_step(
                        success=result["success"],
                        details={
                            "compile_success": result["success"],
                            "compilation_time": result.get("compilation_time", 0),
                        },
                    )

                    if not result["success"]:
                        logger.warning(f"❌ Compilation failed: {result['error']}")
                        if iteration == self.max_iterations - 1:
                            history_manager.complete_run(
                                "",
                                False,
                                f"Compilation failed after {self.max_iterations} attempts",
                            )
                            return (
                                generated_code,
                                f"Compilation failed after {self.max_iterations} attempts: {result['error']}",
                                python_output,
                            )
                        continue

                    generated_output = result["output"]
                    logger.info(f"{language_name} output captured ({len(generated_output)} chars)")

                    # Verify outputs
                    logger.info("🔍 Verifying outputs...")
                    verify_step = history_manager.start_agent_step("VerifierAgent", "verification")
                    match, verification_result = self.verifier.verify_outputs(
                        python_output, generated_output
                    )
                    history_manager.complete_agent_step(
                        success=match, details={"match": match, "similarity": verification_result}
                    )

                    logger.info(f"Verification result: {verification_result}")

                    if match:
                        elapsed_time = time.time() - start_time
                        logger.info(f"✅ Code generation successful in {elapsed_time:.2f}s")
                        history_manager.complete_run(
                            "",
                            True,
                            total_duration=elapsed_time,
                            agent_steps=len(history_manager.current_run.agent_steps),
                        )
                        return generated_code, verification_result, python_output

                except Exception as e:
                    logger.error(f"Error in iteration {iteration + 1}: {e}")
                    history_manager.start_agent_step(f"Error_Iteration_{iteration+1}", "error")
                    history_manager.complete_agent_step(success=False, error=str(e))

                    if iteration == self.max_iterations - 1:
                        history_manager.complete_run("", False, f"Generation failed: {e}")
                        return generated_code or "", f"Generation failed: {e}", python_output
                    continue

            # Failed to generate matching code
            elapsed_time = time.time() - start_time
            logger.warning(
                f"⚠️  Failed to generate matching {language_name} code after {elapsed_time:.2f}s"
            )
            history_manager.complete_run(
                "", False, "Failed to generate matching code", total_duration=elapsed_time
            )
            return (
                generated_code or "",
                verification_result or "Failed to generate matching code",
                python_output,
            )

        except Exception as e:
            logger.error(f"Critical error in orchestration: {e}")
            history_manager.complete_run("", False, f"Orchestration failed: {e}")
            return "", f"Orchestration failed: {e}", ""

    def batch_generate(self, python_files: list) -> list:
        """
        Generate code for multiple Python files.

        Args:
            python_files: List of file paths or code strings

        Returns:
            List of results for each file
        """
        results = []
        for i, python_file in enumerate(python_files):
            logger.info(f"Processing file {i+1}/{len(python_files)}: {python_file}")

            try:
                # Read file if it's a path
                if isinstance(python_file, str) and "\n" not in python_file:
                    with open(python_file, "r") as f:
                        code = f.read()
                    file_name = python_file
                else:
                    code = python_file
                    file_name = f"code_{i+1}"

                cpp_code, verification, python_output = self.generate_code(code)

                results.append(
                    {
                        "file": file_name,
                        "cpp_code": cpp_code,
                        "verification": verification,
                        "python_output": python_output,
                        "success": verification.startswith("Outputs match"),
                    }
                )

            except Exception as e:
                logger.error(f"Failed to process {python_file}: {e}")
                results.append(
                    {
                        "file": python_file if isinstance(python_file, str) else f"code_{i+1}",
                        "error": str(e),
                        "success": False,
                    }
                )

        return results

    def get_agent_status(self) -> dict:
        """Get status information about all agents."""
        return {
            "analyzer": "ready",
            "translator": "ready",
            "optimizer": "ready",
            "verifier": "ready",
            "refiner": "ready",
            "model": self.model,
            "max_iterations": self.max_iterations,
        }
