# ASHZ Language Specification — Prototype 0.2

This document defines the currently implemented grammar and runtime behavior. ASHZ is experimental; syntax may change before 1.0.

## Lexical rules
- Identifiers begin with an ASCII letter or underscore and may contain letters, digits and underscores.
- Strings use double quotes. Escape sequences are not yet implemented.
- Numbers are integers or decimal literals.
- Whitespace is ignored; line numbers are tracked.
- `//` starts a line comment.

## Statements
```ebnf
program       = declaration* ;
declaration   = functionDecl | variableDecl | statement ;
variableDecl  = "let" IDENTIFIER "=" expression ";" ;
functionDecl  = "fun" IDENTIFIER "(" parameters? ")" block ;
parameters    = IDENTIFIER ("," IDENTIFIER)* ;
statement     = "show" expression ";"
              | "return" expression? ";"
              | "if" "(" expression ")" statement ("else" statement)?
              | "while" "(" expression ")" statement
              | block
              | expression ";" ;
block         = "{" declaration* "}" ;
```

Semicolons are currently optional at statement endings for prototype convenience.

## Expressions and precedence
From lowest to highest:
1. Assignment: `=` (right associative; variables only)
2. Logical OR: `or`
3. Logical AND: `and`
4. Equality: `==`, `!=`
5. Comparison: `>`, `>=`, `<`, `<=`
6. Additive: `+`, `-`
7. Multiplicative: `*`, `/`, `%`
8. Unary: `!`, unary `-`
9. Calls: `function(arguments)`
10. Primary literals, identifiers and parenthesized expressions

## Values
Numbers, strings, booleans (`true`, `false`) and `nil`. The runtime is dynamically typed. `+` adds numbers or concatenates if either operand is a string. Other arithmetic operators require numbers.

## Scope and functions
Blocks create lexical scopes. Functions capture their declaration environment (closures). Parameters are local variables. `return` exits the current function. Functions are first-class only as callable values in this prototype; there are no anonymous functions yet.

## Runtime safety
Undefined names, invalid operand types, division by zero, modulo by zero and invalid calls produce language runtime errors. Execution is currently interpreted by a tree-walking runtime. There is no static type checker or bytecode VM in this release.
