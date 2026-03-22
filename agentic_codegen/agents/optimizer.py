"""
Optimizer Agent - Optimizes C++ code for better performance.

Applies algorithmic improvements, memory optimizations, and compiler-friendly transformations.
"""

import re
from typing import Any

from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class OptimizerAgent:
    """Agent responsible for optimizing C++ code performance."""

    # Models known to support extended reasoning
    REASONING_MODELS = {"gpt-4-turbo", "gpt-4", "o1", "o3"}

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model
        # Determine reasoning support once during init
        self.supports_reasoning = any(m in model for m in self.REASONING_MODELS)

    def optimize(self, cpp_code: str) -> str:
        """
        Optimize C++ code for maximum performance.

        Args:
            cpp_code: Input C++ code to optimize

        Returns:
            Optimized C++ code or original if optimization fails
        """
        system_prompt = """You are a C++ performance optimization expert.

Your task is to improve the given C++ code for maximum performance while maintaining correctness.

Focus on:
1. Algorithmic optimizations
2. Memory access patterns
3. Loop optimizations
4. Compiler-friendly code structure
5. Cache efficiency
6. Vectorization opportunities

Return only the optimized C++ code wrapped in ```cpp code blocks, with no additional explanation."""

        user_prompt = (
            f"Optimize this C++ code for maximum performance:\n\n"
            f"```cpp\n{cpp_code}\n```\n\n"
            "Apply all possible performance improvements while preserving exact output. "
            "Return ONLY the optimized code."
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        try:
            logger.debug("Sending optimization request to LLM")

            # Use reasoning_effort if supported
            kwargs = {"model": self.model, "messages": messages, "temperature": 0.1}
            if self.supports_reasoning:
                kwargs["reasoning_effort"] = "high"

            response = self.client.chat.completions.create(**kwargs)

            optimized_code = response.choices[0].message.content or ""

            # Robustly extract code from markdown blocks
            code_match = re.search(r"```(?:cpp)?\n(.*?)\n```", optimized_code, re.DOTALL)
            if code_match:
                optimized_code = code_match.group(1)
            else:
                # Fallback: strip common markdown markers
                optimized_code = optimized_code.replace("```cpp", "").replace("```", "").strip()

            logger.info(f"Optimized C++ code ({len(optimized_code)} characters)")
            return optimized_code

        except Exception as e:
            logger.error(f"Optimization failed: {e}, returning original code")
            return cpp_code
