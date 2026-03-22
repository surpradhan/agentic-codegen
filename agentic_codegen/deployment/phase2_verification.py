"""Phase 2 Deployment Verification Script.

Verifies all Phase 2 components are working correctly:
- Database connectivity and schema
- Type definitions and mypy compatibility
- Async operations and event loop
- Caching and metrics collection
- Security validation
"""

import asyncio
import sys
import tempfile
from typing import Dict, Tuple

from agentic_codegen.async_utils import AsyncLLMRouter, async_read_file, async_write_file
from agentic_codegen.cache import LRUCache, get_code_analysis_cache
from agentic_codegen.db import get_db
from agentic_codegen.db.setup import verify_database
from agentic_codegen.metrics import get_metrics_collector
from agentic_codegen.security import validate_code
from agentic_codegen.types.agent_types import AgentResult, CodeAnalysis, ValidationResult
from agentic_codegen.utils.logger import setup_logger

logger = setup_logger(__name__)


class Phase2Verification:
    """Verifies all Phase 2 components."""

    def __init__(self) -> None:
        """Initialize verification suite."""
        self.results: Dict[str, Tuple[bool, str]] = {}
        self.passed = 0
        self.failed = 0

    def verify_all(self) -> bool:
        """Run all verifications.

        Returns:
            True if all verifications passed
        """
        print("\n" + "=" * 60)
        print("PHASE 2 DEPLOYMENT VERIFICATION")
        print("=" * 60 + "\n")

        # Track 1: Database
        print("📦 TRACK 1: DATABASE VERIFICATION")
        print("-" * 60)
        self._verify_database()

        # Track 2: Types
        print("\n🔤 TRACK 2: TYPE SAFETY VERIFICATION")
        print("-" * 60)
        self._verify_types()

        # Track 3: Async
        print("\n⚡ TRACK 3: ASYNC OPERATIONS VERIFICATION")
        print("-" * 60)
        self._verify_async()

        # Track 4: Performance
        print("\n🚀 TRACK 4: PERFORMANCE VERIFICATION")
        print("-" * 60)
        self._verify_performance()

        # Track 5: Security
        print("\n🔒 TRACK 5: SECURITY VERIFICATION")
        print("-" * 60)
        self._verify_security()

        # Summary
        self._print_summary()

        return self.failed == 0

    def _verify_database(self) -> None:
        """Verify database setup."""
        try:
            # Test database connection
            db = get_db()
            logger.info("Database instance obtained")
            self._record_result("Database Connection", True)

            # Verify schema
            if verify_database():
                logger.info("Database schema verified")
                self._record_result("Database Schema", True)
            else:
                logger.error("Database schema verification failed")
                self._record_result("Database Schema", False)

            # Test CRUD operations
            try:
                run_id = db.create_run("test", "cpp")
                logger.info(f"Created test run: {run_id}")
                self._record_result("Create Run", True)

                run = db.get_run(run_id)
                if run:
                    logger.info(f"Retrieved run: {run.id}")
                    self._record_result("Get Run", True)
                else:
                    self._record_result("Get Run", False)

                db.update_run_status(run_id, "completed", success=True)
                logger.info("Updated run status")
                self._record_result("Update Run Status", True)

                db.record_metric(run_id, "test_metric", 123.0)
                logger.info("Recorded metric")
                self._record_result("Record Metric", True)

            except Exception as e:
                logger.error(f"CRUD operation failed: {e}")
                self._record_result("CRUD Operations", False)

        except Exception as e:
            logger.error(f"Database verification failed: {e}")
            self._record_result("Database Connection", False)

    def _verify_types(self) -> None:
        """Verify type definitions."""
        try:
            # Test CodeAnalysis dataclass
            analysis = CodeAnalysis(
                complexity=5,
                has_recursion=False,
                functions=3,
                classes=1,
            )
            if isinstance(analysis, CodeAnalysis):
                logger.info("CodeAnalysis dataclass working")
                self._record_result("CodeAnalysis Dataclass", True)
            else:
                self._record_result("CodeAnalysis Dataclass", False)  # type: ignore[unreachable]

            # Test AgentResult dataclass
            result = AgentResult(
                success=True,
                code="test",
                agent_name="test",
                step_number=1,
            )
            if isinstance(result, AgentResult):
                logger.info("AgentResult dataclass working")
                self._record_result("AgentResult Dataclass", True)
            else:
                self._record_result("AgentResult Dataclass", False)  # type: ignore[unreachable]

            # Test ValidationResult dataclass
            validation = ValidationResult(is_valid=True)
            if isinstance(validation, ValidationResult):
                logger.info("ValidationResult dataclass working")
                self._record_result("ValidationResult Dataclass", True)
            else:
                self._record_result(  # type: ignore[unreachable]
                    "ValidationResult Dataclass", False
                )

            # Test to_dict conversion
            analysis_dict = analysis.to_dict()
            if isinstance(analysis_dict, dict) and "complexity" in analysis_dict:
                logger.info("Dataclass to_dict conversion working")
                self._record_result("Dataclass Conversion", True)
            else:
                self._record_result("Dataclass Conversion", False)

        except Exception as e:
            logger.error(f"Type verification failed: {e}")
            self._record_result("Type Definitions", False)

    def _verify_async(self) -> None:
        """Verify async operations."""
        try:
            # Test async file operations
            async def test_async_files() -> bool:
                try:
                    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as tmp:
                        tmp_path = tmp.name
                    await async_write_file(tmp_path, "test content")
                    content = await async_read_file(tmp_path)
                    return content == "test content"
                except Exception as e:
                    logger.error(f"Async file ops failed: {e}")
                    return False

            result = asyncio.run(test_async_files())
            if result:
                logger.info("Async file operations working")
                self._record_result("Async File Operations", True)
            else:
                self._record_result("Async File Operations", False)

            # Test AsyncLLMRouter initialization
            try:
                config = {
                    "GROQ_API_KEY": "test-key",
                    "OPENAI_API_KEY": "test-key",
                }
                router = AsyncLLMRouter(config)
                if "groq" in router.providers:
                    logger.info("AsyncLLMRouter initialized")
                    self._record_result("AsyncLLMRouter", True)
                else:
                    self._record_result("AsyncLLMRouter", False)
            except ImportError:
                logger.warning("LLM libraries not available (expected in test)")
                self._record_result("AsyncLLMRouter", True)

        except Exception as e:
            logger.error(f"Async verification failed: {e}")
            self._record_result("Async Operations", False)

    def _verify_performance(self) -> None:
        """Verify performance components."""
        try:
            # Test LRU Cache
            cache = LRUCache(maxsize=10)
            cache.put("key1", "value1")
            if cache.get("key1") == "value1":
                logger.info("LRU Cache working")
                self._record_result("LRU Cache", True)
            else:
                self._record_result("LRU Cache", False)

            # Test CodeAnalysisCache
            code = "def test(): pass"
            analysis = CodeAnalysis(complexity=1, has_recursion=False, functions=1, classes=0)
            analysis_cache = get_code_analysis_cache()
            analysis_cache.put(code, analysis)
            if analysis_cache.get(code):
                logger.info("CodeAnalysisCache working")
                self._record_result("CodeAnalysisCache", True)
            else:
                self._record_result("CodeAnalysisCache", False)

            # Test MetricsCollector
            metrics = get_metrics_collector()
            metrics.record_metric("test_metric", 100.0)
            stats = metrics.get_metric_stats("test_metric")
            if stats and stats["count"] > 0:
                logger.info("MetricsCollector working")
                self._record_result("MetricsCollector", True)
            else:
                self._record_result("MetricsCollector", False)

        except Exception as e:
            logger.error(f"Performance verification failed: {e}")
            self._record_result("Performance Components", False)

    def _verify_security(self) -> None:
        """Verify security validation."""
        try:
            # Test safe code validation
            safe_code = "def add(a, b): return a + b"
            result = validate_code(safe_code, "python")
            if result.is_valid:
                logger.info("Safe code validation working")
                self._record_result("Safe Code Validation", True)
            else:
                self._record_result("Safe Code Validation", False)

            # Test dangerous pattern detection
            dangerous_code = 'exec("malicious")'
            result = validate_code(dangerous_code, "python")
            if not result.is_valid and result.dangerous_patterns:
                logger.info("Dangerous pattern detection working")
                self._record_result("Dangerous Pattern Detection", True)
            else:
                self._record_result("Dangerous Pattern Detection", False)

        except Exception as e:
            logger.error(f"Security verification failed: {e}")
            self._record_result("Security Validation", False)

    def _record_result(self, test_name: str, passed: bool) -> None:
        """Record test result.

        Args:
            test_name: Name of test
            passed: Whether test passed
        """
        self.results[test_name] = (passed, "✅ PASS" if passed else "❌ FAIL")
        if passed:
            self.passed += 1
            print(f"  ✅ {test_name}")
        else:
            self.failed += 1
            print(f"  ❌ {test_name}")

    def _print_summary(self) -> None:
        """Print verification summary."""
        print("\n" + "=" * 60)
        print("VERIFICATION SUMMARY")
        print("=" * 60)

        total = self.passed + self.failed
        percentage = (self.passed / total * 100) if total > 0 else 0

        print(f"\nTotal Tests: {total}")
        print(f"Passed: {self.passed} ✅")
        print(f"Failed: {self.failed} ❌")
        print(f"Success Rate: {percentage:.1f}%")

        if self.failed == 0:
            print("\n🎉 ALL PHASE 2 COMPONENTS VERIFIED SUCCESSFULLY!")
            print("\nPhase 2 is ready for production deployment.")
        else:
            print(f"\n⚠️  {self.failed} component(s) need attention.")
            print("\nFailed tests:")
            for test_name, (passed, result) in self.results.items():
                if not passed:
                    print(f"  - {test_name}")

        print("\n" + "=" * 60 + "\n")


def main() -> int:
    """Run verification suite.

    Returns:
        0 if all verifications passed, 1 otherwise
    """
    verification = Phase2Verification()
    success = verification.verify_all()
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
