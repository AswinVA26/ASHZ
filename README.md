# ASHZ — Programming Language

**ASHZ** is an experimental general-purpose programming language with its own syntax, lexer, recursive-descent parser, abstract syntax tree (AST), and interpreter. The implementation is written in Python for the first milestone; Python is the implementation language, not the language users write.

> Status: prototype v0.1. This is a working language foundation, not yet a production compiler or native executable generator.

## Requirements
- Python 3.10 or newer
- No third-party packages required

## Run ASHZ
```powershell
python ashz.py run examples/hello.ashz
python ashz.py run examples/basics.ashz
```

## First ASHZ program
```ashz
let developer = "ASHZ";
let answer = 40 + 2;
show "Hello from " + developer;
show answer;
if (answer == 42) {
    show "The answer is correct.";
} else {
    show "Try again.";
}
```

## Syntax in v0.1
- `let name = expression;` — declare a variable
- `show expression;` — print a value
- `if (condition) { ... } else { ... }` — conditional execution
- `{ ... }` — create a block scope
- Values: numbers, strings, `true`, `false`, `nil`
- Operators: `+`, `-`, `*`, `/`, `!`, `==`, `!=`, `>`, `>=`, `<`, `<=`
- `//` starts a single-line comment

## Architecture
Source text → Lexer → Tokens → Parser → AST → Interpreter/Runtime.

## Roadmap
1. **v0.1 — Core language:** lexer, parser, AST, interpreter, variables, expressions, conditionals, scopes.
2. **v0.2 — Control flow:** reassignment, `while`/`for`, logical operators, `break` and `continue`.
3. **v0.3 — Functions:** parameters, return values, recursion, built-in functions.
4. **v0.4 — Type system:** explicit types, type checking, collections and modules.
5. **v0.5 — Compiler:** intermediate representation, bytecode format and ASHZ virtual machine.
6. **v1.0 — Ecosystem:** standard library, package manager, formatter, language server and editor support.
7. **Future:** networking, database, web and opt-in AI APIs in the standard library.

## Tests
```powershell
python -m unittest discover -s tests -v
```

ASHZ will evolve from a tree-walking interpreter to a compiler that emits ASHZ bytecode for a dedicated virtual machine.
