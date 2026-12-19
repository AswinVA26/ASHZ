import argparse
import sys
from pathlib import Path

from .errors import ASHZError
from .interpreter import Interpreter
from .lexer import Lexer
from .parser import Parser


def main() -> int:
    parser = argparse.ArgumentParser(prog="ashz", description="ASHZ language toolchain")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="Run an ASHZ source file")
    run.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        source = args.file.read_text(encoding="utf-8")
        program = Parser(Lexer(source).scan_tokens()).parse()
        Interpreter(module_dir=args.file.resolve().parent).interpret(program)
        return 0
    except (OSError, ASHZError) as exc:
        print(f"ASHZ error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
