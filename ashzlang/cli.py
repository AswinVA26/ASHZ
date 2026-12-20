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
from .packages import PackageError, init_project, add_local_package, list_packages, remove_package
from .lsp import main as lsp_main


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
    commands.add_parser("lsp", help="Start the ASHZ Language Server Protocol server over stdio")
    init = commands.add_parser("init", help="Create an ASHZ project manifest and starter file")
    init.add_argument("directory", nargs="?", type=Path, default=Path("."))
    package = commands.add_parser("pkg", help="Manage vendored local ASHZ packages")
    package_commands = package.add_subparsers(dest="package_command", required=True)
    package_add = package_commands.add_parser("add", help="Copy a local package into packages/")
    package_add.add_argument("name")
    package_add.add_argument("--path", required=True, type=Path, help="Source package directory")
    package_list = package_commands.add_parser("list", help="List project dependencies")
    package_remove = package_commands.add_parser("remove", help="Remove a local package")
    package_remove.add_argument("name")
    args = parser.parse_args()
    source = None
    try:
        if args.command == "lsp":
            return lsp_main()
        if args.command == "init":
            manifest = init_project(args.directory)
            print(f"ASHZ project initialized: {manifest.parent}")
            return 0
        if args.command == "pkg":
            root = Path.cwd()
            if args.package_command == "add":
                installed = add_local_package(root, args.name, args.path)
                print(f"Installed local package '{args.name}' at {installed}")
            elif args.package_command == "remove":
                remove_package(root, args.name)
                print(f"Removed package '{args.name}'")
            else:
                dependencies = list_packages(root)
                if not dependencies:
                    print("No packages installed.")
                for name, details in sorted(dependencies.items()):
                    print(f"{name}  ({details.get('type', 'unknown')}: {details.get('path', '')})")
            return 0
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
            print(disassemble(BytecodeCompiler().compile(program, module_dir=args.file.resolve().parent)))
        elif args.engine == "vm":
            BytecodeVM().run(BytecodeCompiler().compile(program, module_dir=args.file.resolve().parent))
        else:
            Interpreter(module_dir=args.file.resolve().parent).interpret(program)
        return 0
    except (OSError, ASHZError, PackageError) as exc:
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
