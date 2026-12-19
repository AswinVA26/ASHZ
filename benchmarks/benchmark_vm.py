"""Small, reproducible interpreter-versus-VM benchmark.

Run from the repository root:
    python benchmarks/benchmark_vm.py
"""
import statistics
import time
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ashzlang.bytecode import BytecodeCompiler, BytecodeVM
from ashzlang.interpreter import Interpreter
from ashzlang.lexer import Lexer
from ashzlang.parser import Parser

SOURCE = """
let index = 0;
let total = 0;
while (index < 3000) {
    total = total + index;
    index = index + 1;
}
"""

def measure(callback, repeats=5):
    samples = []
    for _ in range(repeats):
        started = time.perf_counter()
        callback()
        samples.append(time.perf_counter() - started)
    return statistics.median(samples)

def main():
    program = Parser(Lexer(SOURCE).scan_tokens()).parse()
    bytecode = BytecodeCompiler().compile(program)
    interpreter_time = measure(lambda: Interpreter().interpret(program))
    vm_time = measure(lambda: BytecodeVM().run(bytecode))
    print(f"Workload: 3,000-iteration integer loop; median of 5 runs")
    print(f"Interpreter: {interpreter_time:.6f}s")
    print(f"Bytecode VM: {vm_time:.6f}s")
    if vm_time > 0:
        print(f"VM / interpreter ratio: {vm_time / interpreter_time:.2f}x")

if __name__ == "__main__":
    main()
