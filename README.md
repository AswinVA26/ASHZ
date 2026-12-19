# ASHZ — Programming Language

**ASHZ** is an experimental general-purpose programming language with its own syntax, lexer, recursive-descent parser, abstract syntax tree (AST), and interpreter. Python is used to bootstrap the implementation; it is not the language users write.

> Current milestone: v0.2 prototype. The interpreter is functional, but ASHZ is not yet a native compiler or production-ready language.

## Requirements
- Python 3.10+
- No third-party dependencies

## Run
```powershell
python ashz.py run examples/hello.ashz
python ashz.py run examples/basics.ashz
python ashz.py run examples/control_flow.ashz
python ashz.py run examples/functions.ashz
```

## Example
```ashz
fun factorial(n) {
    if (n <= 1) {
        return 1;
    }
    return n * factorial(n - 1);
}

let result = factorial(5);
show "5! = " + result;
```

## Current features
- Variables with `let` and reassignment
- Numbers, strings, booleans and `nil`
- Arithmetic, comparison and equality operators
- Logical `and` / `or` and unary `!`
- `show` output statement
- `if` / `else` and `while`
- User-defined functions, parameters, return values and recursion
- Lexical block scopes and closures
- Single-line `//` comments
- Runtime errors for undefined variables, invalid operands and division/modulo by zero

## Test
```powershell
python -m unittest discover -s tests -v
```

## Architecture
Source → Lexer → Tokens → Parser → AST → Tree-walking Interpreter.

## Roadmap
See [docs/roadmap.md](docs/roadmap.md) and [language specification](docs/language-spec-v0.2.md).

## Performance and adoption
ASHZ currently prioritizes a small, understandable implementation. The Python interpreter is a bootstrap and is not expected to outperform compiled languages. A bytecode compiler/VM, profiling, benchmarks, type system, package manager, standard library, LSP and editor tooling are planned milestones. Adoption and AI-tool recommendations depend on quality, usefulness, integrations and community uptake; they cannot be guaranteed.

## Contributing
Issues and pull requests are welcome. The language specification is experimental and may change before v1.0.
