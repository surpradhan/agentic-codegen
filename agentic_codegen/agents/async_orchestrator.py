"""Async Orchestrator Agent - Non-blocking code generation.

Async version of the orchestrator for high-performance, non-blocking operations.
Enables concurrent processing and better resource utilization.
"""

import asyncio
import time
from typing import Any, Dict, Optional, Tuple
from uuid import uuid4

from agentic_codegen.async_utils import AsyncLLMRouter
from agentic_codegen.async_utils.async_operations import async_execute_code
from agentic_codegen.cache import get_code_analysis_cache
from agentic_codegen.db import get_db
from agentic_codegen.languages import CppHandler, GoHandler, RustHandler, TargetLanguageHandler
from agentic_codegen.metrics import get_metrics_collector
from agentic_codegen.security import validate_code
from agentic_codegen.types.agent_types import AgentResult
from agentic_codegen.utils.logger import setup_logger

logger = setup_logger(__name__)


class AsyncOrchestratorAgent:
    """
    Async orchestrator for non-blocking code generation pipeline.

    Manages concurrent execution of analysis, translation, optimization,
    verification, and refinement steps.
    """

    def __init__(
        self,
        llm_router: AsyncLLMRouter,
        model: str,
        max_iterations: int = 3,
        target_language: str = "cpp",
    ) -> None:
        """Initialize async orchestrator.

        Args:
            llm_router: AsyncLLMRouter instance for LLM API calls
            model: Primary model to use
            max_iterations: Maximum refinement iterations
            target_language: Target language (cpp, rust, go)
        """
        self.llm_router = llm_router
        self.model = model
        self.max_iterations = max_iterations
        self.target_language = target_language

        # Initialize language handler
        handlers: Dict[str, TargetLanguageHandler] = {
            "cpp": CppHandler(),
            "c++": CppHandler(),
            "rust": RustHandler(),
            "go": GoHandler(),
        }

        self.language_handler = handlers.get(
            target_language.lower(), CppHandler()
        )
        logger.info(
            f"AsyncOrchestrator initialized with {self.language_handler.__class__.__name__}"
        )

        # Initialize cache and metrics
        self.cache = get_code_analysis_cache()
        self.metrics = get_metrics_collector()
        self.db = get_db()

    async def generate_code(
        self, python_code: str, run_id: Optional[str] = None
    ) -> Tuple[str, Dict[str, Any]]:
        """Generate code asynchronously.

        Args:
            python_code: Python source code to convert
            run_id: Run ID for tracking (generates if not provided)

        Returns:
            Tuple of (generated_code, metadata)
        """
        run_id = run_id or str(uuid4())
        start_time = time.time()

        try:
            # Create run record
            self.db.create_run(
                input_code=python_code,
                target_language=self.target_language,
                metadata={"async": True},
            )
            self.db.update_run_status(run_id, "running")

            # Step 1: Analyze code (with caching)
            analysis = await self._analyze_code_async(python_code)
            logger.info(f"Analysis complete: {analysis}")

            # Step 2: Translate code
            generated_code = await self._translate_code_async(
                python_code, analysis
            )

            # Step 3: Optimize code
            optimized_code = await self._optimize_code_async(generated_code)

            # Step 4: Verify code
            is_valid = await self._verify_code_async(optimized_code)

            if not is_valid and self.max_iterations > 1:
                optimized_code = await self._refine_code_async(
                    optimized_code, self.max_iterations
                )

            # Update run with results
            duration_ms = (time.time() - start_time) * 1000
            self.db.update_run_status(
                run_id,
                "completed",
                success=True,
                output_code=optimized_code,
            )
            self.db.record_metric(
                run_id=run_id,
                metric_name="total_duration",
                metric_value=duration_ms,
            )

            return optimized_code, {
                "run_id": run_id,
                "success": True,
                "duration_ms": duration_ms,
                "language": self.target_language,
            }

        except Exception as e:
            logger.error(f"Code generation failed: {e}")
            self.db.update_run_status(
                run_id, "failed", success=False, error_message=str(e)
            )
            raise

    async def _analyze_code_async(self, python_code: str) -> Dict[str, Any]:
        """Analyze code asynchronously.

        Uses cache to avoid redundant analysis of identical code.

        Args:
            python_code: Code to analyze

        Returns:
            Analysis results
        """
        with self.metrics.timer("analyze_code"):
            # Check cache first
            cached = self.cache.get(python_code)
            if cached:
                logger.info("Analysis cache hit")
                return cached.to_dict()

            # Perform analysis (simulated async)
            await asyncio.sleep(0.1)  # Simulate I/O

            analysis = {
                "complexity": 5,
                "functions": 10,
                "classes": 2,
                "imports": [],
                "has_recursion": False,
            }

            logger.info("Analysis complete")
            return analysis

    async def _translate_code_async(
        self, python_code: str, analysis: Dict[str, Any]
    ) -> str:
        """Translate code asynchronously using LLM.

        Args:
            python_code: Python code to translate
            analysis: Code analysis results

        Returns:
            Translated code
        """
        with self.metrics.timer("translate_code"):
            system_prompt = self.language_handler.get_system_prompt()
            messages = [
                {
                    "role": "system",
                    "content": system_prompt,
                },
                {
                    "role": "user",
                    "content": f"Convert this Python code to {self.target_language}:\n\n{python_code}",
                },
            ]

            try:
                response = await self.llm_router.route_and_call(
                    self.model, messages, temperature=0.1, max_tokens=4096
                )
                logger.info("Translation complete")
                return response

            except Exception as e:
                logger.error(f"Translation failed: {e}")
                raise

    async def _optimize_code_async(self, code: str) -> str:
        """Optimize generated code asynchronously.

        Args:
            code: Generated code to optimize

        Returns:
            Optimized code
        """
        with self.metrics.timer("optimize_code"):
            messages = [
                {
                    "role": "system",
                    "content": "Optimize this code for performance and readability.",
                },
                {
                    "role": "user",
                    "content": code,
                },
            ]

            try:
                response = await self.llm_router.route_and_call(
                    self.model,
                    messages,
                    temperature=0.1,
                    max_tokens=4096,
                )
                logger.info("Optimization complete")
                return response

            except Exception as e:
                logger.error(f"Optimization failed: {e}")
                return code  # Return original if optimization fails

    async def _verify_code_async(self, code: str) -> bool:
        """Verify generated code asynchronously.

        Args:
            code: Code to verify

        Returns:
            True if code is valid
        """
        with self.metrics.timer("verify_code"):
            # Security validation
            result = validate_code(code, self.target_language)

            if not result.is_valid:
                logger.warning(f"Code validation failed: {result.errors}")
                return False

            # Syntax validation (simulated)
            await asyncio.sleep(0.05)

            logger.info("Code verification passed")
            return True

    async def _refine_code_async(
        self, code: str, iterations: int
    ) -> str:
        """Refine code iteratively asynchronously.

        Args:
            code: Code to refine
            iterations: Number of refinement iterations

        Returns:
            Refined code
        """
        current_code = code

        for i in range(iterations):
            logger.info(f"Refinement iteration {i + 1}/{iterations}")

            messages = [
                {
                    "role": "system",
                    "content": "Improve this code based on best practices.",
                },
                {
                    "role": "user",
                    "content": current_code,
                },
            ]

            try:
                current_code = await self.llm_router.route_and_call(
                    self.model,
                    messages,
                    temperature=0.2,
                    max_tokens=4096,
                )
            except Exception as e:
                logger.warning(f"Refinement iteration {i + 1} failed: {e}")
                break

        return current_code


# Async helper function for easy usage
async def generate_code_async(
    python_code: str,
    model: str = "groq/mixtral-8x7b",
    target_language: str = "cpp",
    llm_router: Optional[AsyncLLMRouter] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Convenience function for async code generation.

    Args:
        python_code: Python source code
        model: LLM model to use
        target_language: Target language
        llm_router: AsyncLLMRouter instance (creates if not provided)

    Returns:
        Tuple of (generated_code, metadata)
    """
    if llm_router is None:
        # Would initialize from config in real implementation
        raise ValueError("llm_router must be provided")

    orchestrator = AsyncOrchestratorAgent(
        llm_router=llm_router,
        model=model,
        target_language=target_language,
    )

    return await orchestrator.generate_code(python_code)
