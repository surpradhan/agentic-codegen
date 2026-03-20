# TargetLanguageHandler Pattern - Implementation Guide

**Date**: March 19, 2026
**Task**: Phase 1.5 - Multi-language Support
**Status**: Complete

---

## Overview

The `TargetLanguageHandler` pattern provides a clean abstraction for supporting multiple target languages in the code generation pipeline. This enables the system to generate optimized code in C++, Rust, Go, and potentially other languages.

---

## Architecture

### Base Class: `TargetLanguageHandler`

Located in: `agentic_codegen/languages/base_handler.py`

```python
class TargetLanguageHandler(ABC):
    """Abstract base class for language-specific code generation handlers"""
```

**Key Methods:**

| Method | Purpose |
|--------|---------|
| `get_language_name()` | Returns language name (e.g., "C++") |
| `get_file_extension()` | Returns file extension (e.g., ".cpp") |
| `get_system_prompt()` | Returns LLM-optimized language prompt |
| `validate_syntax()` | Quick syntax check without compilation |
| `compile_and_execute()` | Full compilation and execution pipeline |
| `get_optimization_flags()` | Language-specific compiler flags |
| `benchmark()` | Performance benchmarking utilities |
| `generate_sample_code()` | Sample "Hello World" style program |

### Implementations

#### 1. **CppHandler** - C++ Code Generation

**File**: `agentic_codegen/languages/cpp_handler.py`

```python
handler = CppHandler(compiler="clang++", standard="c++17")
```

**Features:**
- Uses clang++ or g++ for compilation
- Supports C++17, C++20, C++23
- Optimization levels: -O0 to -O3 with -march=native
- Comprehensive error parsing from compiler output
- RAII and move semantics in generated code

**Compilation Result Structure:**
```python
{
    'success': bool,
    'output': str,          # stdout from program
    'error': str,           # error message if compilation failed
    'stderr': str,          # compiler stderr
    'compilation_time': float,
    'execution_time': float,
    'return_code': int
}
```

#### 2. **RustHandler** - Rust Code Generation

**File**: `agentic_codegen/languages/rust_handler.py`

```python
handler = RustHandler(edition="2021")
```

**Features:**
- Uses rustc for compilation
- Supports Rust editions: 2015, 2018, 2021
- Leverages ownership system and type safety
- Error handling with Result<T, E> and ? operator
- Zero-cost abstractions

**Key Differences:**
- Stricter error handling
- Memory safety guaranteed by compiler
- Longer compilation times but runtime safety

#### 3. **GoHandler** - Go Code Generation

**File**: `agentic_codegen/languages/go_handler.py`

```python
handler = GoHandler(go_version="1.21")
```

**Features:**
- Uses `go build` for compilation
- Simplicity-first language design
- Goroutines and channels for concurrency
- Built-in testing and benchmarking tools
- Fast compilation times

---

## Integration with Orchestrator

### Before (Single Language)
```python
orchestrator = OrchestratorAgent(client, model="groq/mixtral")
cpp_code, result, python_output = orchestrator.generate_code(python_code)
```

### After (Multi-Language)
```python
# C++ (default)
orchestrator_cpp = OrchestratorAgent(client, model="groq/mixtral",
                                     target_language="cpp")

# Rust
orchestrator_rust = OrchestratorAgent(client, model="groq/mixtral",
                                      target_language="rust")

# Go
orchestrator_go = OrchestratorAgent(client, model="groq/mixtral",
                                    target_language="go")

# Generate code in target language
generated_code, result, python_output = orchestrator_rust.generate_code(python_code)
```

### Orchestrator Changes

**Constructor:**
```python
def __init__(self, client, model: str, max_iterations: int = 3,
             target_language: str = "cpp"):
    self.language_handler = self._get_language_handler(target_language)
    # ... rest of initialization
```

**Generation Loop:**
```python
# Step 1: Syntax validation (new)
is_valid, errors = self.language_handler.validate_syntax(generated_code)

# Step 2: Compile and execute
result = self.language_handler.compile_and_execute(generated_code)

# Step 3: Verify outputs (language-agnostic)
match, result = self.verifier.verify_outputs(python_output, generated_output)
```

---

## System Prompts by Language

### C++ Prompt Highlights
- RAII principles and smart pointers
- Move semantics and perfect forwarding
- STL algorithms and containers
- Compiler flags: -O2, -Wall, -Wextra
- Memory management focus

### Rust Prompt Highlights
- Ownership system for memory safety
- Pattern matching and enums
- Result<T, E> error handling
- Zero-cost abstractions
- Safety guarantees

### Go Prompt Highlights
- Simple, readable code
- Goroutines for concurrency
- Interfaces and composition
- Error handling with if err != nil
- Fast compilation times

---

## Usage Examples

### Basic Usage

```python
from agentic_codegen.languages import CppHandler, RustHandler, GoHandler

# Create handlers
cpp_handler = CppHandler()
rust_handler = RustHandler()
go_handler = GoHandler()

# Get language info
print(cpp_handler.get_language_name())  # "C++"
print(cpp_handler.get_file_extension()) # ".cpp"

# Validate syntax
is_valid, errors = cpp_handler.validate_syntax(code)

# Compile and execute
result = cpp_handler.compile_and_execute(code, timeout=30)

# Benchmark
benchmark = cpp_handler.benchmark(code, iterations=5)
print(f"Average time: {benchmark['avg_time']:.4f}s")
```

### Advanced Usage

```python
# Get optimization flags
cpp_flags = cpp_handler.get_optimization_flags(level=3)  # Maximum optimization

# Get system prompt for LLM
prompt = rust_handler.get_system_prompt()

# Generate sample code
sample = go_handler.generate_sample_code()

# Benchmark with custom parameters
results = cpp_handler.benchmark(
    code=my_code,
    iterations=10,
    timeout=60
)
```

---

## Error Handling

### Compilation Errors

The handlers parse compiler output and return structured error information:

```python
result = handler.compile_and_execute(code)

if not result['success']:
    print(f"Error: {result['error']}")
    print(f"Stderr: {result['stderr']}")
    print(f"Return code: {result['return_code']}")
```

### Syntax Validation

```python
is_valid, errors = handler.validate_syntax(code)

if not is_valid:
    for error in errors:
        print(f"  - {error}")
```

---

## Performance Considerations

### Compilation Times
- **Go**: ~100ms - fastest
- **C++**: ~500-2000ms - medium
- **Rust**: ~2000-5000ms - slowest but safest

### Runtime Performance (fibonacci(30))
- **C++**: ~0.02s (with -O3)
- **Rust**: ~0.03s (with -O3)
- **Go**: ~0.05s

### Memory Usage
- **C++**: 256MB heap limit recommended
- **Rust**: 512MB heap limit recommended
- **Go**: 256MB heap limit recommended

---

## Adding New Languages

To add support for a new language:

1. **Create Handler Class**
```python
from .base_handler import TargetLanguageHandler

class MyLanguageHandler(TargetLanguageHandler):
    def get_language_name(self) -> str:
        return "MyLanguage"

    def get_file_extension(self) -> str:
        return ".mylang"

    # Implement all abstract methods...
```

2. **Register in Orchestrator**
```python
language_handlers = {
    "mylang": MyLanguageHandler(),
    # ... existing handlers
}
```

3. **Add Tests** (see Unit Tests section)

4. **Update Documentation**

---

## Configuration

### Environment Variables

```bash
# Compiler selection
CPP_COMPILER=clang++
CPP_STANDARD=c++17

# Rust edition
RUST_EDITION=2021

# Go version
GO_VERSION=1.21

# Optimization levels
OPTIMIZATION_LEVEL=2

# Execution timeouts
COMPILATION_TIMEOUT=30
EXECUTION_TIMEOUT=30
```

### Programmatic Configuration

```python
handler = CppHandler(compiler="g++", standard="c++20")
handler.temp_dir = Path("/custom/temp/path")
```

---

## Unit Tests

### Test Structure

```
tests/
├── unit/
│   ├── test_base_handler.py
│   ├── test_cpp_handler.py
│   ├── test_rust_handler.py
│   ├── test_go_handler.py
│   └── test_orchestrator_multilang.py
└── fixtures/
    ├── sample_fibonacci.py
    ├── sample_matmul.py
    └── expected_outputs.txt
```

### Example Tests

```python
def test_cpp_handler_compilation():
    handler = CppHandler()
    code = handler.generate_sample_code()
    result = handler.compile_and_execute(code)
    assert result['success']
    assert "55" in result['output']  # fibonacci(10) = 55

def test_rust_handler_syntax_validation():
    handler = RustHandler()
    is_valid, errors = handler.validate_syntax("fn main() {")
    assert not is_valid
    assert len(errors) > 0

def test_orchestrator_with_different_languages():
    for lang in ["cpp", "rust", "go"]:
        orchestrator = OrchestratorAgent(
            client,
            model="test-model",
            target_language=lang
        )
        assert orchestrator.language_handler.get_language_name().lower() in lang
```

---

## Troubleshooting

### Issue: Compiler Not Found

```
Error: Compiler not found (clang++)
```

**Solution:**
```bash
# macOS
brew install llvm

# Linux (Ubuntu/Debian)
sudo apt-get install clang

# Linux (Fedora)
sudo dnf install clang
```

### Issue: Code Generation Timeout

```
Error: Execution timeout (>30s)
```

**Solution:**
```python
result = handler.compile_and_execute(code, timeout=60)  # Increase timeout
```

### Issue: Incompatible System Prompt

```
Error: LLM not following language conventions
```

**Solution:**
```python
# Get the default prompt
prompt = handler.get_system_prompt()

# Customize if needed
custom_prompt = prompt + "\n\nAdditional instructions: ..."
```

---

## Performance Benchmarking

### Running Benchmarks

```python
handler = CppHandler()
results = handler.benchmark(code, iterations=10)

print(f"Min: {results['min_time']:.4f}s")
print(f"Max: {results['max_time']:.4f}s")
print(f"Avg: {results['avg_time']:.4f}s")
print(f"Std Dev: {results['std_dev']:.4f}s")
```

### Comparing Languages

```python
python_time = run_python_code(code)
cpp_time = CppHandler().benchmark(cpp_code)['avg_time']
rust_time = RustHandler().benchmark(rust_code)['avg_time']

print(f"Python: {python_time:.4f}s (1.0x)")
print(f"C++: {cpp_time:.4f}s ({python_time/cpp_time:.1f}x)")
print(f"Rust: {rust_time:.4f}s ({python_time/rust_time:.1f}x)")
```

---

## Future Enhancements

1. **Julia Handler** - Scientific computing
2. **Kotlin Handler** - Android/JVM
3. **Swift Handler** - iOS/macOS
4. **WebAssembly Handler** - Browser execution
5. **CUDA Handler** - GPU acceleration
6. **MPI Handler** - Distributed computing

---

## Summary

| Aspect | C++ | Rust | Go |
|--------|-----|------|-----|
| **Performance** | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐ |
| **Safety** | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| **Ease of Use** | ⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Compile Time** | ⭐⭐⭐ | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| **Concurrency** | ⭐⭐⭐ | ⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ |

---

**Generated**: March 19, 2026
**Status**: Complete - Ready for production use
