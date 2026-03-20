"""
Unit tests for language handlers.

Tests language-specific code generation, compilation, and execution
without depending on external compilers (uses mocks).
"""

import pytest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path

from agentic_codegen.languages import (
    TargetLanguageHandler,
    CppHandler,
    RustHandler,
    GoHandler,
)


class TestCppHandler:
    """Tests for C++ code generation handler."""

    @pytest.fixture
    def cpp_handler(self):
        """Create a CppHandler instance."""
        return CppHandler(compiler="clang++", standard="c++17")

    def test_initialization(self, cpp_handler):
        """Test CppHandler initialization."""
        assert cpp_handler.get_language_name() == "C++"
        assert cpp_handler.get_file_extension() == ".cpp"
        assert cpp_handler.cpp_standard == "c++17"

    def test_get_system_prompt(self, cpp_handler):
        """Test that system prompt is generated."""
        prompt = cpp_handler.get_system_prompt()
        assert isinstance(prompt, str)
        assert "C++" in prompt
        assert "RAII" in prompt
        assert "move semantics" in prompt

    def test_get_optimization_flags(self, cpp_handler):
        """Test optimization flag generation."""
        # Level 0: No optimization
        flags_0 = cpp_handler.get_optimization_flags(0)
        assert "-O0" in flags_0

        # Level 1: Basic
        flags_1 = cpp_handler.get_optimization_flags(1)
        assert "-O1" in flags_1

        # Level 2: Standard
        flags_2 = cpp_handler.get_optimization_flags(2)
        assert "-O2" in flags_2

        # Level 3: Aggressive
        flags_3 = cpp_handler.get_optimization_flags(3)
        assert "-O3" in flags_3
        assert "-march=native" in flags_3
        assert "-flto" in flags_3

        # Test clamping
        flags_invalid = cpp_handler.get_optimization_flags(99)
        assert "-O3" in flags_invalid

    def test_get_error_pattern(self, cpp_handler):
        """Test error pattern regex."""
        pattern = cpp_handler.get_error_pattern()
        assert isinstance(pattern, str)
        assert "error" in pattern or "warning" in pattern

    @patch('subprocess.run')
    def test_validate_syntax_valid(self, mock_run, cpp_handler):
        """Test syntax validation with valid code."""
        mock_run.return_value = MagicMock(returncode=0, stderr="")

        code = "int main() { return 0; }"
        is_valid, errors = cpp_handler.validate_syntax(code)

        assert is_valid is True
        assert errors == []

    @patch('subprocess.run')
    def test_validate_syntax_invalid(self, mock_run, cpp_handler):
        """Test syntax validation with invalid code."""
        error_msg = "main.cpp:1:10: error: expected '}'\n"
        mock_run.return_value = MagicMock(returncode=1, stderr=error_msg)

        code = "int main() { "
        is_valid, errors = cpp_handler.validate_syntax(code)

        assert is_valid is False
        assert len(errors) > 0

    @patch('subprocess.run')
    def test_compile_and_execute_success(self, mock_run, cpp_handler):
        """Test successful compilation and execution."""
        # First call: compilation
        # Second call: execution
        compile_result = MagicMock(returncode=0, stderr="", stdout="")
        exec_result = MagicMock(returncode=0, stderr="", stdout="42\n")

        mock_run.side_effect = [compile_result, exec_result]

        code = "int main() { std::cout << 42; return 0; }"
        result = cpp_handler.compile_and_execute(code)

        assert result['success'] is True
        assert result['output'] == "42\n"
        assert result['error'] == ""
        assert result['compilation_time'] > 0
        assert result['execution_time'] > 0

    @patch('subprocess.run')
    def test_compile_and_execute_compilation_failure(self, mock_run, cpp_handler):
        """Test compilation failure."""
        error_msg = "main.cpp:1:0: error: 'invalid syntax'\n"
        compile_result = MagicMock(returncode=1, stderr=error_msg, stdout="")

        mock_run.return_value = compile_result

        code = "invalid code here"
        result = cpp_handler.compile_and_execute(code)

        assert result['success'] is False
        assert "error" in result['error'].lower()
        assert result['execution_time'] == 0

    @patch('subprocess.run')
    def test_compile_and_execute_execution_timeout(self, mock_run, cpp_handler):
        """Test execution timeout."""
        import subprocess
        mock_run.side_effect = subprocess.TimeoutExpired("cmd", 30)

        code = "int main() { while(1); }"
        result = cpp_handler.compile_and_execute(code, timeout=30)

        assert result['success'] is False
        assert "timeout" in result['error'].lower()

    def test_generate_sample_code(self, cpp_handler):
        """Test sample code generation."""
        code = cpp_handler.generate_sample_code()
        assert isinstance(code, str)
        assert "#include" in code
        assert "main()" in code
        assert "fibonacci" in code.lower()

    def test_str_representation(self, cpp_handler):
        """Test string representation."""
        str_repr = str(cpp_handler)
        assert "CppHandler" in str_repr
        assert "clang++" in str_repr


class TestRustHandler:
    """Tests for Rust code generation handler."""

    @pytest.fixture
    def rust_handler(self):
        """Create a RustHandler instance."""
        return RustHandler(edition="2021")

    def test_initialization(self, rust_handler):
        """Test RustHandler initialization."""
        assert rust_handler.get_language_name() == "Rust"
        assert rust_handler.get_file_extension() == ".rs"
        assert rust_handler.edition == "2021"

    def test_get_system_prompt(self, rust_handler):
        """Test that Rust-specific system prompt is generated."""
        prompt = rust_handler.get_system_prompt()
        assert isinstance(prompt, str)
        assert "Rust" in prompt
        assert "ownership" in prompt.lower()
        assert "Result" in prompt

    def test_get_optimization_flags(self, rust_handler):
        """Test Rust optimization flags."""
        flags_0 = rust_handler.get_optimization_flags(0)
        assert flags_0 == []

        flags_1 = rust_handler.get_optimization_flags(1)
        assert "-C" in flags_1
        assert "opt-level=1" in flags_1

        flags_3 = rust_handler.get_optimization_flags(3)
        assert "lto=true" in flags_3

    def test_generate_sample_code(self, rust_handler):
        """Test Rust sample code generation."""
        code = rust_handler.generate_sample_code()
        assert isinstance(code, str)
        assert "fn main()" in code
        assert "println!" in code
        assert "fibonacci" in code.lower()

    def test_str_representation(self, rust_handler):
        """Test string representation."""
        str_repr = str(rust_handler)
        assert "RustHandler" in str_repr
        assert "2021" in str_repr


class TestGoHandler:
    """Tests for Go code generation handler."""

    @pytest.fixture
    def go_handler(self):
        """Create a GoHandler instance."""
        return GoHandler(go_version="1.21")

    def test_initialization(self, go_handler):
        """Test GoHandler initialization."""
        assert go_handler.get_language_name() == "Go"
        assert go_handler.get_file_extension() == ".go"
        assert go_handler.go_version == "1.21"

    def test_get_system_prompt(self, go_handler):
        """Test that Go-specific system prompt is generated."""
        prompt = go_handler.get_system_prompt()
        assert isinstance(prompt, str)
        assert "Go" in prompt
        assert "simplicity" in prompt.lower() or "simple" in prompt.lower()
        assert "goroutine" in prompt.lower()

    def test_get_optimization_flags(self, go_handler):
        """Test Go optimization flags."""
        flags = go_handler.get_optimization_flags(2)
        assert isinstance(flags, list)
        # Go doesn't have traditional optimization levels

    def test_generate_sample_code(self, go_handler):
        """Test Go sample code generation."""
        code = go_handler.generate_sample_code()
        assert isinstance(code, str)
        assert "package main" in code
        assert "func main()" in code
        assert "fmt.Println" in code
        assert "fibonacci" in code.lower()

    def test_str_representation(self, go_handler):
        """Test string representation."""
        str_repr = str(go_handler)
        assert "GoHandler" in str_repr
        assert "1.21" in str_repr


class TestLanguageHandlerBenchmarking:
    """Tests for benchmarking functionality."""

    @pytest.fixture
    def mock_handler(self):
        """Create a mock handler for benchmarking tests."""
        handler = CppHandler()

        # Mock compile_and_execute to return controlled results
        def mock_execute(code, timeout=30, test_input=None):
            return {
                'success': True,
                'output': '55',
                'error': '',
                'stderr': '',
                'compilation_time': 0.1,
                'execution_time': 0.01,
                'return_code': 0
            }

        handler.compile_and_execute = mock_execute
        return handler

    def test_benchmark_structure(self, mock_handler):
        """Test benchmark result structure."""
        code = "int main() { return 0; }"
        result = mock_handler.benchmark(code, iterations=3)

        assert 'success' in result
        assert 'iterations' in result
        assert 'times' in result
        assert 'min_time' in result
        assert 'max_time' in result
        assert 'avg_time' in result
        assert 'std_dev' in result

    def test_benchmark_iterations(self, mock_handler):
        """Test benchmark with specific iteration count."""
        code = "int main() { return 0; }"
        result = mock_handler.benchmark(code, iterations=5)

        assert result['iterations'] == 5
        assert len(result['times']) == 5


class TestMultipleLanguageHandlers:
    """Tests for using multiple language handlers together."""

    def test_all_handlers_have_required_methods(self):
        """Test that all handlers implement required methods."""
        handlers = [
            CppHandler(),
            RustHandler(),
            GoHandler(),
        ]

        required_methods = [
            'get_language_name',
            'get_file_extension',
            'get_system_prompt',
            'validate_syntax',
            'compile_and_execute',
            'get_optimization_flags',
            'get_error_pattern',
            'generate_sample_code',
        ]

        for handler in handlers:
            for method in required_methods:
                assert hasattr(handler, method), \
                    f"{handler.__class__.__name__} missing {method}"
                assert callable(getattr(handler, method)), \
                    f"{handler.__class__.__name__}.{method} is not callable"

    def test_all_handlers_return_correct_types(self):
        """Test that handlers return correct types."""
        handlers = [
            CppHandler(),
            RustHandler(),
            GoHandler(),
        ]

        for handler in handlers:
            # String methods
            assert isinstance(handler.get_language_name(), str)
            assert isinstance(handler.get_file_extension(), str)
            assert isinstance(handler.get_system_prompt(), str)
            assert isinstance(handler.get_error_pattern(), str)
            assert isinstance(handler.generate_sample_code(), str)

            # List methods
            assert isinstance(handler.get_optimization_flags(), list)

    def test_language_names_unique(self):
        """Test that each handler has a unique language name."""
        handlers = [
            CppHandler(),
            RustHandler(),
            GoHandler(),
        ]

        names = [h.get_language_name() for h in handlers]
        assert len(names) == len(set(names)), "Duplicate language names found"

    def test_file_extensions_unique(self):
        """Test that each handler has a unique file extension."""
        handlers = [
            CppHandler(),
            RustHandler(),
            GoHandler(),
        ]

        extensions = [h.get_file_extension() for h in handlers]
        assert len(extensions) == len(set(extensions)), "Duplicate extensions found"


class TestBaseHandlerAbstraction:
    """Tests for TargetLanguageHandler abstract base class."""

    def test_cannot_instantiate_abstract_base_class(self):
        """Test that abstract base class cannot be instantiated."""
        with pytest.raises(TypeError):
            handler = TargetLanguageHandler()

    def test_benchmark_uses_compile_and_execute(self):
        """Test that benchmark method uses compile_and_execute."""
        handler = CppHandler()

        # Verify benchmark calls compile_and_execute
        call_count = 0

        original_execute = handler.compile_and_execute

        def mock_execute(*args, **kwargs):
            nonlocal call_count
            call_count += 1
            return original_execute(*args, **kwargs)

        handler.compile_and_execute = mock_execute

        # This will fail without actual compiler, but we're testing the pattern
        try:
            handler.benchmark("int main() {}", iterations=2)
        except:
            pass  # Expected to fail without compiler

        # Should have been called at least once
        assert call_count > 0


class TestHandlerErrorHandling:
    """Tests for error handling in handlers."""

    def test_cpp_handler_timeout_exception(self):
        """Test timeout exception handling in C++ handler."""
        handler = CppHandler()

        # Mock subprocess to raise timeout
        with patch('subprocess.run') as mock_run:
            import subprocess
            mock_run.side_effect = subprocess.TimeoutExpired("cmd", 30)

            result = handler.compile_and_execute("code", timeout=30)

            assert result['success'] is False
            assert "timeout" in result['error'].lower()

    def test_cpp_handler_generic_exception(self):
        """Test generic exception handling in C++ handler."""
        handler = CppHandler()

        with patch('subprocess.run') as mock_run:
            mock_run.side_effect = RuntimeError("Unexpected error")

            result = handler.compile_and_execute("code")

            assert result['success'] is False
            assert "error" in result.lower() or "success" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
