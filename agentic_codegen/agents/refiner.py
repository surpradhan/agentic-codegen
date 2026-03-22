"""
Refiner Agent - Refines C++ code when verification fails.

Uses verification feedback to improve code generation and fix output mismatches.
"""

from typing import Any

from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class RefinerAgent:
    """Agent responsible for refining C++ code based on verification feedback."""

    def __init__(self, client: Any, model: str) -> None:
        self.client = client
        self.model = model

    def refine(
        self,
        cpp_code: str,
        python_code: str,
        verification_result: str,
        python_output: str,
        cpp_output: str,
    ) -> str:
        """
        Refine C++ code based on verification failures.

        Args:
            cpp_code: Current C++ code that failed verification
            python_code: Original Python code
            verification_result: Description of verification failure
            python_output: Expected output from Python
            cpp_output: Actual output from C++

        Returns:
            Refined C++ code
        """
        system_prompt = """You are a C++ code refinement expert.

The C++ code you generated doesn't produce the same output as the Python code.
Your task is to fix the C++ code to match the Python output exactly.

Analyze the differences and correct:
1. Type conversions and precision issues
2. Output formatting problems
3. Logic errors in translation
4. Memory management issues
5. Library usage differences

Respond ONLY with corrected C++ code - no explanations."""

        user_prompt = f"""The C++ code doesn't match Python output. Please fix it.

ORIGINAL PYTHON CODE:
```python
{python_code}
```

CURRENT C++ CODE (produces wrong output):
```cpp
{cpp_code}
```

VERIFICATION RESULT: {verification_result}

EXPECTED PYTHON OUTPUT:
{python_output}

ACTUAL C++ OUTPUT:
{cpp_output}

Fix the C++ code to produce identical output."""

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        logger.debug("Sending refinement request to LLM")
        reasoning_effort = "high" if "gpt" in self.model else None

        response = self.client.chat.completions.create(
            model=self.model, messages=messages, reasoning_effort=reasoning_effort, temperature=0.1
        )

        refined_code = response.choices[0].message.content or ""
        refined_code = refined_code.replace("```cpp", "").replace("```", "").strip()

        logger.info(f"Refined C++ code ({len(refined_code)} characters)")
        return refined_code
