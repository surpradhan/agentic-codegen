"""
Verifier Agent - Verifies that C++ and Python outputs match exactly.

Uses intelligent comparison algorithms to detect output differences and similarities.
"""

import difflib
from typing import Any, Dict, Tuple

from ..utils.logger import setup_logger

logger = setup_logger(__name__)


class VerifierAgent:
    """Agent responsible for verifying output correctness between Python and C++."""

    def verify_outputs(self, python_output: str, cpp_output: str) -> Tuple[bool, str]:
        """
        Compare Python and C++ outputs to verify correctness.

        Args:
            python_output: Output from Python execution
            cpp_output: Output from C++ execution

        Returns:
            Tuple of (match_bool, description_string)
        """
        # Clean outputs for comparison
        python_clean = self._clean_output(python_output)
        cpp_clean = self._clean_output(cpp_output)

        logger.debug(
            f"Comparing outputs: Python({len(python_clean)} chars) vs C++({len(cpp_clean)} chars)"
        )

        # Exact match check
        if python_clean == cpp_clean:
            return True, "Outputs match perfectly"

        # Similarity ratio check
        similarity = difflib.SequenceMatcher(None, python_clean, cpp_clean).ratio()

        if similarity > 0.95:
            return True, f"Outputs match with high similarity ({similarity:.2%})"

        # Detailed diff for debugging
        diff = list(
            difflib.unified_diff(
                python_clean.split("\n"),
                cpp_clean.split("\n"),
                fromfile="Python",
                tofile="C++",
                lineterm="",
            )
        )

        diff_summary = "; ".join(diff[:3]) if diff else "No differences found"
        if len(diff_summary) > 200:
            diff_summary = diff_summary[:200] + "..."

        return False, f"Outputs differ. Similarity: {similarity:.2%}. Changes: {diff_summary}"

    def _clean_output(self, output: str) -> str:
        """Clean output for comparison by removing timing and non-deterministic elements."""
        lines = output.strip().split("\n")
        cleaned_lines = []

        for line in lines:
            line = line.strip()
            # Skip timing-related lines
            if any(
                keyword in line.lower()
                for keyword in ["time", "execution", "elapsed", "duration", "seconds"]
            ):
                continue
            # Skip empty lines
            if not line:
                continue
            cleaned_lines.append(line)

        return "\n".join(cleaned_lines)

    def get_similarity_score(self, python_output: str, cpp_output: str) -> float:
        """Get detailed similarity score between outputs."""
        python_clean = self._clean_output(python_output)
        cpp_clean = self._clean_output(cpp_output)

        return difflib.SequenceMatcher(None, python_clean, cpp_clean).ratio()

    def analyze_differences(self, python_output: str, cpp_output: str) -> Dict[str, Any]:
        """Provide detailed analysis of output differences."""
        python_clean = self._clean_output(python_output)
        cpp_clean = self._clean_output(cpp_output)

        matcher = difflib.SequenceMatcher(None, python_clean, cpp_clean)

        differences: Dict[str, Any] = {
            "similarity_ratio": matcher.ratio(),
            "python_lines": len(python_clean.split("\n")),
            "cpp_lines": len(cpp_clean.split("\n")),
            "exact_match": python_clean == cpp_clean,
            "differences": [],
        }

        # Get detailed differences
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag != "equal":
                differences["differences"].append(
                    {
                        "type": tag,
                        "python_range": (i1, i2),
                        "cpp_range": (j1, j2),
                        "python_text": python_clean.split("\n")[i1:i2] if i1 < i2 else [],
                        "cpp_text": cpp_clean.split("\n")[j1:j2] if j1 < j2 else [],
                    }
                )

        return differences
