import argparse
import sys
from pathlib import Path

from .errors import ASHZError
from .interpreter import Interpreter
from .bytecode import BytecodeCompiler, BytecodeVM, disassemble
from .lexer import Lexer
from .parser import Parser
from .formatter import Formatter
from .type_checker import TypeChecker


def main() -> int:
    parser = argparse.ArgumentParser(prog="ashz", description="ASHZ language toolchain")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Run an ASHZ source file")
    run.add_argument("file", type=Path)
    run.add_argument("--engine", choices=("interpreter", "vm"), default="interpreter", help="Execution engine")
    check = commands.add_parser("check", help="Check an ASHZ file for syntax and static type errors without running it")
    check.add_argument("file", type=Path)
    formatting = commands.add_parser("format", help="Format an ASHZ source file")
    formatting.add_argument("file", type=Path)
    formatting.add_argument("--check", action="store_true", help="Exit with status 1 if formatting changes are needed")
    listing = commands.add_parser("disassemble", help="Compile and display bytecode for an ASHZ file")
    listing.add_argument("file", type=Path)
    args = parser.parse_args()
    source = None
    try:
        source = args.file.read_text(encoding="utf-8")
        program = Parser(Lexer(source).scan_tokens()).parse()
        if args.command == "check":
            TypeChecker().check(program)
            print(f"ASHZ check passed: {args.file}")
        elif args.command == "format":
            formatted = Formatter().format_source(source)
            if args.check:
                if formatted != source:
                    print(f"ASHZ format needed: {args.file}")
                    return 1
                print(f"ASHZ format check passed: {args.file}")
            else:
                args.file.write_text(formatted, encoding="utf-8")
                print(f"ASHZ formatted: {args.file}")
        elif args.command == "disassemble":
            print(disassemble(BytecodeCompiler().compile(program)))
        elif args.engine == "vm":
            BytecodeVM().run(BytecodeCompiler().compile(program))
        else:
            Interpreter(module_dir=args.file.resolve().parent).interpret(program)
        return 0
    except (OSError, ASHZError) as exc:
        print(f"ASHZ error: {exc}", file=sys.stderr)
        line = getattr(exc, "line", None)
        column = getattr(exc, "column", None)
        if source is not None and line is not None and column is not None:
            lines = source.splitlines()
            if 1 <= line <= len(lines):
                print(f"  --> {args.file}:{line}:{column}", file=sys.stderr)
                print("   |", file=sys.stderr)
                print(f"{line:>3} | {lines[line - 1]}", file=sys.stderr)
                print(f"   | {' ' * (column - 1)}^", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
