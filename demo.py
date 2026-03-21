#!/usr/bin/env python3
"""
Demonstration of the Enhanced Agentic Code Generator capabilities.
"""

import sys
import os

# Add the project to Python path
sys.path.insert(0, os.path.dirname(__file__))

from agentic_codegen.core.main import CodeGenerator
from agentic_codegen.agents.analyzer import AnalyzerAgent
from agentic_codegen.agents.benchmarking import BenchmarkingAgent


def demo_basic_conversion():
    """Demonstrate basic Python to C++ conversion."""
    print("🚀 Agentic Code Generator Demo")
    print("=" * 50)

    # Sample Python code
    python_code = """
import time

def fibonacci_iterative(n):
    if n <= 1:
        return n
    a, b = 0, 1
    for _ in range(2, n + 1):
        a, b = b, a + b
    return b

def fibonacci_recursive(n):
    if n <= 1:
        return n
    return fibonacci_recursive(n-1) + fibonacci_recursive(n-2)

# Performance comparison
n = 35
start = time.time()
result_iter = fibonacci_iterative(n)
time_iter = time.time() - start

start = time.time()
result_rec = fibonacci_recursive(n)
time_rec = time.time() - start

print(f"Fibonacci({n}):")
print(f"  Iterative: {result_iter} in {time_iter:.4f}s")
print(f"  Recursive: {result_rec} in {time_rec:.4f}s")
"""

    print("📝 Input Python Code:")
    print(python_code)
    print("\n" + "=" * 50)

    try:
        # Initialize generator
        generator = CodeGenerator()

        # Convert code
        print("🔄 Converting with Agentic System...")
        cpp_code, metadata = generator.convert(python_code)

        print("✅ Conversion Successful!")
        print(f"🎯 Verification: {metadata.get('verification_result', 'Unknown')}")
        print(f"⚡ Success: {metadata.get('success', False)}")
        print("\n" + "=" * 50)
        print("📄 Generated C++ Code:")
        print(cpp_code)
        print("\n" + "=" * 50)

    except Exception as e:
        print(f"❌ Conversion failed: {e}")
        return False

    return True


def demo_analysis():
    """Demonstrate code analysis capabilities."""
    print("\n🔍 Code Analysis Demo")
    print("=" * 30)

    analyzer = AnalyzerAgent()

    code = """
def complex_function(data):
    result = []
    for i in range(len(data)):
        if data[i] > 0:
            temp = data[i] * 2
            for j in range(3):
                temp += j
            result.append(temp)
        else:
            result.append(0)
    return result

class DataProcessor:
    def __init__(self, items):
        self.items = items

    def process(self):
        return [self._transform(x) for x in self.items]

    def _transform(self, x):
        return x ** 2 if x > 0 else 0
"""

    analysis = analyzer.analyze(code)
    hints = analyzer.get_conversion_hints(analysis)

    print("📊 Analysis Results:")
    for key, value in analysis.items():
        if key != "data_structures" and key != "code_metrics":
            print(f"  {key}: {value}")

    print("\n💡 Conversion Hints:")
    for hint in hints:
        print(f"  • {hint}")

    print("\n📈 Data Structures Used:")
    for struct, count in analysis.get("data_structures", {}).items():
        if count > 0:
            print(f"  {struct}: {count}")


def demo_benchmarking():
    """Demonstrate performance benchmarking."""
    print("\n⚡ Performance Benchmarking Demo")
    print("=" * 35)

    # Simple benchmark code
    benchmark_code = """
import time
import math

def calculate_primes(limit):
    primes = []
    for num in range(2, limit + 1):
        is_prime = True
        for i in range(2, int(math.sqrt(num)) + 1):
            if num % i == 0:
                is_prime = False
                break
        if is_prime:
            primes.append(num)
    return len(primes)

start_time = time.time()
count = calculate_primes(10000)
end_time = time.time()

print(f"Found {count} primes up to 10000")
print(f"Execution time: {end_time - start_time:.4f} seconds")
"""

    try:
        # This would normally require API keys and take time
        print("📋 Benchmark code prepared (requires API keys for full demo)")
        print(
            'Run with: python -c "from agentic_codegen.agents.benchmarking import BenchmarkingAgent; # ..."'
        )
        print(f"Sample code length: {len(benchmark_code)} characters")

    except Exception as e:
        print(f"❌ Benchmark demo failed: {e}")


def show_capabilities():
    """Show all implemented capabilities."""
    print("\n🎯 Agentic Code Generator Capabilities")
    print("=" * 55)

    capabilities = [
        "✅ Multi-Agent Architecture",
        "  • Analyzer Agent - Code structure analysis",
        "  • Translator Agent - Python to C++ conversion",
        "  • Optimizer Agent - Performance optimization",
        "  • Verifier Agent - Output correctness validation",
        "  • Refiner Agent - Iterative improvement",
        "  • Orchestrator Agent - Workflow coordination",
        "  • Benchmarking Agent - Performance analysis",
        "✅ Advanced Features",
        "  • Autonomous iterative refinement",
        "  • Intelligent code analysis",
        "  • Performance benchmarking",
        "  • Batch processing support",
        "  • Web interface (Gradio)",
        "  • Command-line interface",
        "  • Comprehensive logging",
        "✅ Code Quality Assurance",
        "  • AST-based static analysis",
        "  • Complexity assessment",
        "  • Conversion difficulty evaluation",
        "  • Library dependency analysis",
        "✅ User Experience",
        "  • Modern web UI with tabs",
        "  • Real-time progress tracking",
        "  • Batch file processing",
        "  • Performance comparison charts",
        "  • Export and sharing options",
        "✅ Technical Features",
        "  • System information detection",
        "  • Compiler optimization flags",
        "  • Memory management analysis",
        "  • Error recovery mechanisms",
        "  • Configurable settings",
        "🔄 Ready for Extension",
        "  • Multi-language support (Rust, Go, Julia)",
        "  • GPU acceleration detection",
        "  • Machine learning model conversion",
        "  • Plugin system for custom agents",
        "  • Cloud deployment options",
    ]

    for capability in capabilities:
        print(capability)


def main():
    """Run the complete demonstration."""
    try:
        # Basic conversion demo
        success = demo_basic_conversion()
        if not success:
            print("❌ Basic demo failed, skipping advanced demos")
            return

        # Analysis demo
        demo_analysis()

        # Benchmarking demo
        demo_benchmarking()

        # Capabilities overview
        show_capabilities()

        print("\n🎉 Demo completed successfully!")
        print("\n📚 Next Steps:")
        print("  1. Set up API keys in .env file")
        print("  2. Run: pip install -r requirements.txt")
        print("  3. Try: python main.py --web")
        print("  4. Or: python main.py --input your_script.py")

    except KeyboardInterrupt:
        print("\n⏹️  Demo interrupted by user")
    except Exception as e:
        print(f"\n❌ Demo failed with error: {e}")
        import traceback

        traceback.print_exc()


if __name__ == "__main__":
    main()
