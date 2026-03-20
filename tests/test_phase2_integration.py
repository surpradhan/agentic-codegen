"""Phase 2 Integration Tests - Database, Async, Types.

Tests for the new Phase 2 components: database persistence,
async operations, and type safety.
"""

import asyncio
import os
import time
from typing import Any, Dict

import pytest

from agentic_codegen.async_utils import AsyncLLMRouter, async_read_file, async_write_file
from agentic_codegen.cache import CodeAnalysisCache, LRUCache
from agentic_codegen.db import Database, get_db, init_db
from agentic_codegen.metrics import get_metrics_collector
from agentic_codegen.security import validate_code
from agentic_codegen.types.agent_types import AgentResult, CodeAnalysis, ValidationResult

# ============================================================================
# Database Tests (Task 2.3)
# ============================================================================


class TestDatabaseSetup:
    """Tests for database initialization and operations."""

    @pytest.fixture
    def test_db(self) -> Database:
        """Create test database instance."""
        db_url = os.getenv(
            "TEST_DATABASE_URL",
            "sqlite:///:memory:",  # Use in-memory SQLite for tests
        )
        db = init_db(db_url)
        yield db
        db.close()

    def test_database_init(self, test_db: Database) -> None:
        """Test database initialization."""
        assert test_db is not None
        assert test_db.engine is not None

    def test_create_run(self, test_db: Database) -> None:
        """Test creating a run record."""
        run_id = test_db.create_run(
            input_code="def hello(): pass",
            target_language="cpp",
            metadata={"test": True},
        )
        assert run_id is not None
        assert isinstance(run_id, str)

    def test_get_run(self, test_db: Database) -> None:
        """Test retrieving a run record."""
        run_id = test_db.create_run(
            input_code="def test(): pass",
            target_language="rust",
        )
        run = test_db.get_run(run_id)
        assert run is not None
        assert run.id == run_id
        assert run.target_language == "rust"

    def test_update_run_status(self, test_db: Database) -> None:
        """Test updating run status."""
        run_id = test_db.create_run(
            input_code="code",
            target_language="go",
        )
        test_db.update_run_status(
            run_id,
            "completed",
            success=True,
            output_code="generated code",
        )
        run = test_db.get_run(run_id)
        assert run.status == "completed"
        assert run.success is True
        assert run.output_code == "generated code"

    def test_create_agent_step(self, test_db: Database) -> None:
        """Test creating an agent step record."""
        run_id = test_db.create_run("code", "cpp")
        step_id = test_db.create_agent_step(
            run_id=run_id,
            agent_name="analyzer",
            step_type="analyze",
            step_number=1,
        )
        assert step_id is not None
        assert isinstance(step_id, int)

    def test_record_metric(self, test_db: Database) -> None:
        """Test recording performance metrics."""
        run_id = test_db.create_run("code", "cpp")
        test_db.record_metric(
            run_id=run_id,
            metric_name="translation_time",
            metric_value=123.45,
            unit="ms",
        )
        metrics = test_db.get_metrics(run_id)
        assert len(metrics) > 0
        assert metrics[0].metric_name == "translation_time"


# ============================================================================
# Async Tests (Task 2.2)
# ============================================================================


class TestAsyncOperations:
    """Tests for async operations."""

    @pytest.mark.asyncio
    async def test_async_write_read_file(self, tmp_path):
        """Test async file write and read."""
        test_file = tmp_path / "test.txt"
        content = "Hello, async world!"

        await async_write_file(str(test_file), content)
        result = await async_read_file(str(test_file))

        assert result == content

    @pytest.mark.asyncio
    async def test_async_gather(self) -> None:
        """Test concurrent async operations."""

        async def slow_operation(n: int) -> int:
            await asyncio.sleep(0.01)
            return n * 2

        results = await asyncio.gather(
            slow_operation(1),
            slow_operation(2),
            slow_operation(3),
        )

        assert results == [2, 4, 6]

    @pytest.mark.asyncio
    async def test_async_llm_router_structure(self) -> None:
        """Test AsyncLLMRouter structure (without API calls)."""
        config = {
            "GROQ_API_KEY": "test-key",
            "OPENAI_API_KEY": "test-key",
            "ANTHROPIC_API_KEY": "test-key",
        }

        try:
            router = AsyncLLMRouter(config)
            assert "groq" in router.providers
            assert "openai" in router.providers
            assert "anthropic" in router.providers
        except ImportError:
            # Expected if libraries not installed
            pytest.skip("LLM libraries not installed")


# ============================================================================
# Type Safety Tests (Task 2.1)
# ============================================================================


class TestTypeDefinitions:
    """Tests for type safety and dataclasses."""

    def test_code_analysis_dataclass(self) -> None:
        """Test CodeAnalysis dataclass."""
        analysis = CodeAnalysis(
            complexity=5,
            has_recursion=False,
            functions=3,
            classes=1,
            imports=["os", "sys"],
        )

        assert analysis.complexity == 5
        assert analysis.has_recursion is False
        assert len(analysis.imports) == 2
        assert analysis.language == "python"

    def test_agent_result_dataclass(self) -> None:
        """Test AgentResult dataclass."""
        result = AgentResult(
            success=True,
            code="generated code",
            agent_name="translator",
            step_number=2,
            execution_time_ms=1234.5,
        )

        assert result.success is True
        assert result.agent_name == "translator"
        assert result.execution_time_ms == 1234.5

    def test_validation_result_dataclass(self) -> None:
        """Test ValidationResult dataclass."""
        result = ValidationResult(
            is_valid=True,
            errors=[],
            warnings=["warning1"],
        )

        assert result.is_valid is True
        assert len(result.warnings) == 1
        assert result.security_valid is True

    def test_dataclass_to_dict(self) -> None:
        """Test converting dataclasses to dictionaries."""
        analysis = CodeAnalysis(
            complexity=3,
            has_recursion=True,
            functions=2,
            classes=0,
        )

        analysis_dict = analysis.to_dict()
        assert isinstance(analysis_dict, dict)
        assert analysis_dict["complexity"] == 3
        assert analysis_dict["has_recursion"] is True


# ============================================================================
# Performance Tests (Task 2.4)
# ============================================================================


class TestCaching:
    """Tests for caching system."""

    def test_lru_cache_basic(self) -> None:
        """Test LRU cache basic operations."""
        cache = LRUCache(maxsize=3)

        cache.put("key1", "value1")
        cache.put("key2", "value2")

        assert cache.get("key1") == "value1"
        assert cache.get("key2") == "value2"

    def test_lru_cache_eviction(self) -> None:
        """Test LRU cache eviction."""
        cache = LRUCache(maxsize=2)

        cache.put("key1", "value1")
        cache.put("key2", "value2")
        cache.put("key3", "value3")  # Should evict key1

        assert cache.get("key1") is None
        assert cache.get("key2") == "value2"
        assert cache.get("key3") == "value3"

    def test_code_analysis_cache(self) -> None:
        """Test CodeAnalysisCache."""
        cache = CodeAnalysisCache(maxsize=10)

        code = "def hello(): pass"
        analysis = CodeAnalysis(
            complexity=1,
            has_recursion=False,
            functions=1,
            classes=0,
        )

        cache.put(code, analysis)
        retrieved = cache.get(code)

        assert retrieved is not None
        assert retrieved.complexity == 1

    def test_cache_statistics(self) -> None:
        """Test cache statistics."""
        cache = LRUCache(maxsize=5)

        cache.put("key1", "value1")
        cache.get("key1")
        cache.get("key1")
        cache.get("nonexistent")

        stats = cache.get_stats()
        assert stats["hits"] == 2
        assert stats["misses"] == 1


# ============================================================================
# Security Tests (Task 2.5)
# ============================================================================


class TestSecurityValidation:
    """Tests for security validation."""

    def test_validate_safe_code(self) -> None:
        """Test validation of safe code."""
        code = """
def add(a, b):
    return a + b
"""
        result = validate_code(code, "python")
        assert result.is_valid is True
        assert len(result.errors) == 0

    def test_detect_dangerous_patterns(self) -> None:
        """Test detection of dangerous patterns."""
        dangerous_code = 'exec("malicious code")'
        result = validate_code(dangerous_code, "python")
        assert result.is_valid is False
        assert len(result.dangerous_patterns) > 0

    def test_validate_cpp_code(self) -> None:
        """Test C++ code validation."""
        safe_cpp = """
int add(int a, int b) {
    return a + b;
}
"""
        result = validate_code(safe_cpp, "cpp")
        assert result.is_valid is True

    def test_security_score(self) -> None:
        """Test security scoring."""
        safe_code = "def safe(): return 1"
        score = get_metrics_collector()

        result = validate_code(safe_code, "python")
        assert result.security_valid is True


# ============================================================================
# Metrics Tests
# ============================================================================


class TestMetricsCollection:
    """Tests for metrics collection."""

    def test_metrics_collector(self) -> None:
        """Test metrics collector."""
        collector = get_metrics_collector()

        collector.record_metric("test_metric", 100.0)
        collector.record_metric("test_metric", 200.0)

        stats = collector.get_metric_stats("test_metric")
        assert stats is not None
        assert stats["min"] == 100.0
        assert stats["max"] == 200.0
        assert stats["avg"] == 150.0

    def test_metrics_timer(self) -> None:
        """Test metrics timer context manager."""
        collector = get_metrics_collector()

        with collector.timer("test_timer"):
            # Simulate some work
            time.sleep(0.001)

        stats = collector.get_metric_stats("test_timer")
        assert stats is not None
        assert stats["count"] == 1
        assert stats["sum"] > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
