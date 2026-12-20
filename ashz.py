import argparse
import sys
from pathlib import Path

from ashzlang.lexer import Lexer
from ashzlang.parser import Parser
from ashzlang.interpreter import Interpreter
from ashzlang.errors import ASHZError
from ashzlang.bytecode import BytecodeCompiler, BytecodeVM, disassemble


def main() -> int:
    cli = argparse.ArgumentParser(prog="ashz", description="ASHZ language toolchain")
    sub = cli.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="Run an ASHZ source file")
    run_cmd.add_argument("file", type=Path)
    run_cmd.add_argument("--engine", choices=("interpreter", "vm"), default="interpreter")
    dis_cmd = sub.add_parser("disassemble", help="Compile and display bytecode")
    dis_cmd.add_argument("file", type=Path)
    args = cli.parse_args()

    try:
        source = args.file.read_text(encoding="utf-8")
        program = Parser(Lexer(source).scan_tokens()).parse()
        if args.command == "disassemble":
            print(disassemble(BytecodeCompiler().compile(program, module_dir=args.file.resolve().parent)))
        elif args.engine == "vm":
            BytecodeVM().run(BytecodeCompiler().compile(program, module_dir=args.file.resolve().parent))
        else:
            Interpreter(module_dir=args.file.resolve().parent).interpret(program)
        return 0
    except (OSError, ASHZError) as exc:
        print(f"ASHZ error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
