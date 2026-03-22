#!/usr/bin/env python3
"""
Comprehensive validation tests for the Agentic Code Generator.

Tests all major features including:
- Code conversion and validation
- Multi-agent architecture
- Batch processing
- Performance benchmarking
- Run history tracking
- Collaborative workspaces
- Error handling and recovery
"""

import os
import sys
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

# Add project to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from agentic_codegen.core.main import CodeGenerator  # noqa: E402
from agentic_codegen.utils.collaborative_workspace import get_workspace_manager  # noqa: E402
from agentic_codegen.utils.logger import get_logger  # noqa: E402
from agentic_codegen.utils.run_history import get_run_history_manager  # noqa: E402

logger = get_logger(__name__)

# Skip marker for tests that require a live LLM API key
requires_llm = pytest.mark.skipif(
    not any(os.environ.get(k) for k in ("GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY")),
    reason="requires a live LLM API key (GROQ_API_KEY, OPENAI_API_KEY, or ANTHROPIC_API_KEY)",
)


class TestAgenticCodeGenerator:
    """Comprehensive test suite for the Agentic Code Generator."""

    @pytest.fixture
    def generator(self):
        """Create a code generator instance for testing."""
        has_api_key = any(
            os.environ.get(k) for k in ("GROQ_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY")
        )
        if has_api_key:
            return CodeGenerator()
        with patch(
            "agentic_codegen.utils.config.get_llm_client", return_value=MagicMock()
        ):
            return CodeGenerator()

    @pytest.fixture
    def test_code_simple(self):
        """Simple test Python code."""
        return """
def add_numbers(a, b):
    \"\"\"Add two numbers.\"\"\"
    return a + b

result = add_numbers(5, 3)
print(f"Result: {result}")
"""

    @pytest.fixture
    def test_code_complex(self):
        """Complex test Python code with multiple constructs."""
        return """
import time

class FibonacciCalculator:
    def __init__(self, max_iterations=1000):
        self.max_iterations = max_iterations
        self.cache = {}

    def fibonacci_iterative(self, n):
        if n <= 1:
            return n
        a, b = 0, 1
        for _ in range(2, n + 1):
            a, b = b, a + b
        return b

    def fibonacci_recursive(self, n):
        if n <= 1:
            return n
        if n in self.cache:
            return self.cache[n]
        result = self.fibonacci_recursive(n-1) + self.fibonacci_recursive(n-2)
        self.cache[n] = result
        return result

def benchmark_fibonacci():
    calc = FibonacciCalculator()

    # Test iterative
    start = time.time()
    result_iter = calc.fibonacci_iterative(30)
    time_iter = time.time() - start

    # Test recursive
    start = time.time()
    result_rec = calc.fibonacci_recursive(30)
    time_rec = time.time() - start

    return {
        'iterative': {'result': result_iter, 'time': time_iter},
        'recursive': {'result': result_rec, 'time': time_rec}
    }

if __name__ == "__main__":
    results = benchmark_fibonacci()
    print(f"Iterative: {results['iterative']['result']} in {results['iterative']['time']:.4f}s")
    print(f"Recursive: {results['recursive']['result']} in {results['recursive']['time']:.4f}s")
"""

    @requires_llm
    def test_basic_conversion(self, generator, test_code_simple):
        """Test basic Python to C++ conversion."""
        logger.info("🧪 Testing basic code conversion...")

        # Convert code
        cpp_code, metadata = generator.convert(test_code_simple)

        # Assertions
        assert cpp_code is not None
        assert len(cpp_code) > 0
        assert metadata["success"] is True
        assert "verification_result" in metadata
        assert "Outputs match" in metadata["verification_result"]

        logger.info("✅ Basic conversion test passed")

    @requires_llm
    def test_complex_conversion(self, generator, test_code_complex):
        """Test complex code conversion with classes and recursion."""
        logger.info("🧪 Testing complex code conversion...")

        # Convert code
        cpp_code, metadata = generator.convert(test_code_complex)

        # Assertions
        assert cpp_code is not None
        assert len(cpp_code) > 50  # Complex code should generate substantial output
        assert metadata["success"] is True
        assert "class" in cpp_code.lower() or "struct" in cpp_code.lower()  # Should handle classes

        logger.info("✅ Complex conversion test passed")

    @requires_llm
    def test_agent_orchestration(self, generator, test_code_simple):
        """Test that agents work together properly."""
        logger.info("🧪 Testing agent orchestration...")

        # Check that orchestrator has all required agents
        orchestrator = generator.orchestrator
        assert hasattr(orchestrator, "analyzer")
        assert hasattr(orchestrator, "translator")
        assert hasattr(orchestrator, "optimizer")
        assert hasattr(orchestrator, "verifier")
        assert hasattr(orchestrator, "refiner")

        # Test conversion with agent tracking
        cpp_code, metadata = generator.convert(test_code_simple, input_file="test_agent_flow.py")

        # Check run history was created
        history_manager = get_run_history_manager()
        runs = history_manager.get_run_history(limit=10)

        # Should have at least one run
        assert len(runs) >= 1

        # Check latest run has agent steps
        latest_run = runs[0]
        assert len(latest_run.agent_steps) >= 3  # At least analysis, translation, verification

        logger.info("✅ Agent orchestration test passed")

    @requires_llm
    def test_batch_processing(self, generator, tmp_path):
        """Test batch processing of multiple files."""
        logger.info("🧪 Testing batch processing...")

        # Create test files
        test_dir = tmp_path / "batch_test"
        test_dir.mkdir()

        # Create multiple Python files
        for i in range(3):
            file_path = test_dir / f"test_{i}.py"
            with open(file_path, "w") as f:
                f.write(
                    f"""
def function_{i}(x):
    return x * {i + 1}

result = function_{i}({i + 5})
print(f"Result: {{result}}")
"""
                )

        output_dir = tmp_path / "batch_output"
        output_dir.mkdir()

        # Process batch
        results = generator.convert_directory(
            input_dir=str(test_dir), output_dir=str(output_dir), target_language="cpp"
        )

        # Assertions
        assert len(results) == 3  # Should process all 3 files

        # Check output files were created
        cpp_files = list(output_dir.glob("*.cpp"))
        assert len(cpp_files) == 3

        # Check all conversions were successful
        successful_conversions = sum(1 for r in results if r.get("success", False))
        assert successful_conversions >= 2  # At least 2 should succeed

        logger.info("✅ Batch processing test passed")

    @requires_llm
    def test_parallel_processing(self, generator, tmp_path):
        """Test parallel processing capabilities."""
        logger.info("🧪 Testing parallel processing...")

        # Create multiple test files
        test_dir = tmp_path / "parallel_test"
        test_dir.mkdir()

        for i in range(5):
            file_path = test_dir / f"parallel_{i}.py"
            with open(file_path, "w") as f:
                f.write(
                    f"""
def compute_{i}(n):
    result = 0
    for j in range(n):
        result += j * {i + 1}
    return result

print(f"Result: {{compute_{i}({10 + i})}}")
"""
                )

        output_dir = tmp_path / "parallel_output"
        output_dir.mkdir()

        # Time the parallel processing
        start_time = time.time()
        results = generator.convert_directory(
            input_dir=str(test_dir),
            output_dir=str(output_dir),
            max_workers=2,  # Test with 2 workers
        )
        processing_time = time.time() - start_time

        # Assertions
        assert len(results) == 5
        assert processing_time < 60  # Should complete within reasonable time

        logger.info(f"✅ Parallel processing test passed ({processing_time:.2f}s)")

    @requires_llm
    def test_performance_benchmarking(self, generator):
        """Test performance benchmarking capabilities."""
        logger.info("🧪 Testing performance benchmarking...")

        benchmark_code = """
import time

def benchmark_function(n):
    total = 0
    for i in range(n):
        total += i * i
    return total

start = time.time()
result = benchmark_function(100000)
end = time.time()

print(f"Result: {result}")
print(f"Time: {end - start:.4f}s")
"""

        # Run benchmark
        results = generator.benchmark(benchmark_code, iterations=2)

        # Assertions
        assert "error" not in results
        assert results["iterations"] == 2
        assert "python_time" in results or "python_time_avg" in results

        # Should have timing data
        python_time = results.get("python_time", results.get("python_time_avg", 0))
        assert python_time > 0

        logger.info("✅ Performance benchmarking test passed")

    @requires_llm
    def test_run_history_tracking(self, generator, test_code_simple):
        """Test run history and analytics tracking."""
        logger.info("🧪 Testing run history tracking...")

        # Clear any existing history for clean test
        history_manager = get_run_history_manager()

        # Perform several conversions
        for i in range(3):
            generator.convert(test_code_simple, input_file=f"history_test_{i}.py")

        # Check history
        runs = history_manager.get_run_history(limit=10)
        assert len(runs) >= 3

        # Check statistics
        stats = history_manager.get_run_statistics(days=1)
        assert "total_runs" in stats
        assert stats["total_runs"] >= 3

        # Check run details
        run_detail = history_manager.get_run_by_id(runs[0].run_id)
        assert run_detail is not None
        assert run_detail.success is True

        logger.info("✅ Run history tracking test passed")

    def test_collaborative_workspaces(self):
        """Test collaborative workspace features."""
        logger.info("🧪 Testing collaborative workspaces...")

        workspace_manager = get_workspace_manager()

        # Test workspace creation
        workspace_id = workspace_manager.create_workspace(
            name="Test Workspace", description="Workspace for testing", created_by="test_user"
        )

        assert workspace_id is not None

        # Test joining workspace
        success = workspace_manager.join_workspace(
            workspace_id=workspace_id,
            user_id="test_member",
            username="Test Member",
            role="developer",
        )
        assert success

        # Test code sharing
        code_id = workspace_manager.share_code(
            workspace_id=workspace_id,
            user_id="test_user",
            title="Test Function",
            description="A simple test function",
            python_code="def test(): return 42",
            target_languages=["cpp"],
            tags=["test", "simple"],
        )
        assert code_id is not None

        # Test workspace stats
        stats = workspace_manager.get_workspace_stats(workspace_id)
        assert stats is not None
        assert stats["total_members"] == 2  # Creator + joined member
        assert stats["total_codes"] == 1

        # Test user workspaces
        user_workspaces = workspace_manager.get_user_workspaces("test_user")
        assert len(user_workspaces) >= 1

        logger.info("✅ Collaborative workspaces test passed")

    def test_error_handling(self, generator):
        """Test error handling and recovery."""
        logger.info("🧪 Testing error handling...")

        # Test with invalid Python code
        invalid_code = """
def broken_function(
    return "incomplete syntax
"""

        cpp_code, metadata = generator.convert(invalid_code)

        # Should handle error gracefully
        assert metadata["success"] is False
        assert "error" in metadata

        # Test with empty code
        empty_code = ""
        cpp_code, metadata = generator.convert(empty_code)

        assert metadata["success"] is False

        logger.info("✅ Error handling test passed")

    def test_validation_system(self):
        """Test code validation and security features."""
        logger.info("🧪 Testing validation system...")

        from agentic_codegen.utils.validation import CodeValidator

        validator = CodeValidator()

        # Test valid code
        valid_code = """
def safe_function(x):
    return x * 2

print(safe_function(5))
"""

        result = validator.validate_code(valid_code)
        assert result["valid"] is True

        # Test code with dangerous constructs
        dangerous_code = """
import os
import subprocess

def dangerous_function():
    # Dangerous: arbitrary command execution
    subprocess.call(["rm", "-rf", "/"])

os.system("echo 'dangerous'")
"""

        result = validator.validate_code(dangerous_code)
        assert result["valid"] is False
        assert len(result["issues"]) > 0

        logger.info("✅ Validation system test passed")

    @requires_llm
    def test_multi_language_support(self, generator):
        """Test multi-language translation foundation."""
        logger.info("🧪 Testing multi-language support foundation...")

        # Test that the system can handle different target languages
        test_code = """
def greet(name):
    return f"Hello, {name}!"

print(greet("World"))
"""

        # Test C++ (should work)
        cpp_code, metadata = generator.convert(test_code, target_language="cpp")
        assert metadata["target_language"] == "cpp"

        # Test unsupported language (should fail gracefully)
        try:
            rust_code, rust_metadata = generator.convert(test_code, target_language="rust")
            # Should either succeed (if implemented) or fail gracefully
            assert rust_metadata["target_language"] == "rust"
        except NotImplementedError:
            # Expected for unimplemented languages
            pass

        logger.info("✅ Multi-language support test passed")

    def test_configuration_management(self, generator):
        """Test configuration and settings management."""
        logger.info("🧪 Testing configuration management...")

        # Test that generator was initialized with config
        assert generator.config is not None
        assert generator.client is not None
        assert generator.orchestrator is not None

        # Test orchestrator configuration
        orchestrator = generator.orchestrator
        assert orchestrator.max_iterations > 0
        assert orchestrator.model is not None

        logger.info("✅ Configuration management test passed")

    @requires_llm
    def test_integration_end_to_end(self, generator, tmp_path):
        """End-to-end integration test."""
        logger.info("🧪 Testing end-to-end integration...")

        # Create a complete Python project
        project_dir = tmp_path / "integration_test"
        project_dir.mkdir()

        # Create main module
        main_file = project_dir / "main.py"
        with open(main_file, "w") as f:
            f.write(
                """
from utils import helper_function

def main():
    result = helper_function(10)
    print(f"Final result: {result}")
    return result

if __name__ == "__main__":
    main()
"""
            )

        # Create utility module
        utils_file = project_dir / "utils.py"
        with open(utils_file, "w") as f:
            f.write(
                """
def helper_function(n):
    \"\"\"A helper function that computes something.\"\"\"
    total = 0
    for i in range(n):
        total += i * i
    return total
"""
            )

        # Convert the entire project
        output_dir = tmp_path / "integration_output"
        output_dir.mkdir()

        results = generator.convert_directory(
            input_dir=str(project_dir), output_dir=str(output_dir), recursive=False
        )

        # Should convert both files
        assert len(results) == 2

        # Check that output files exist
        cpp_files = list(output_dir.glob("*.cpp"))
        assert len(cpp_files) == 2

        # At least one should succeed
        successful = any(r.get("success", False) for r in results)
        assert successful

        logger.info("✅ End-to-end integration test passed")


def run_comprehensive_tests():
    """Run all comprehensive validation tests."""
    print("🚀 Running Comprehensive Agentic Code Generator Tests")
    print("=" * 60)

    # Create test instance
    generator = CodeGenerator()

    # Run tests
    test_instance = TestAgenticCodeGenerator()

    test_methods = [
        test_instance.test_basic_conversion,
        test_instance.test_complex_conversion,
        test_instance.test_agent_orchestration,
        test_instance.test_error_handling,
        test_instance.test_validation_system,
        test_instance.test_configuration_management,
        test_instance.test_multi_language_support,
    ]

    passed = 0
    failed = 0

    for test_method in test_methods:
        try:
            print(f"\n📋 Running {test_method.__name__}...")
            test_method(generator, getattr(test_instance, "test_code_simple", None))
            print(f"✅ {test_method.__name__} PASSED")
            passed += 1
        except Exception as e:
            print(f"❌ {test_method.__name__} FAILED: {e}")
            failed += 1

    print(f"\n📊 Test Results: {passed} passed, {failed} failed")

    if failed == 0:
        print("🎉 All core functionality tests PASSED!")
        return True
    else:
        print("⚠️  Some tests failed. Check implementation.")
        return False


if __name__ == "__main__":
    success = run_comprehensive_tests()
    sys.exit(0 if success else 1)
