# ASHZ Language Specification — Prototype 0.10

This is the current experimental specification. The implementation and tests are authoritative where this document is unclear.

## Bytecode VM (experimental)

The optional VM is selected using `ashz run file.ashz --engine vm`. The bytecode VM supports `let` declarations, variable reads and assignments, `show`, expression statements, lexical block scopes, `if`/`else`, `while`, `for-in`, arrays, maps, indexing, indexed assignment, short-circuit `and`/`or`, literals, unary `-` and `!`, arithmetic, equality and numeric comparisons. It uses a value stack and nested lexical scope tables. It supports typed variable declarations and assignments, typed function parameters and return values, named functions, recursion, closures and standard built-ins except HTTP `serve`. It currently rejects module imports. The default tree-walking interpreter remains the complete execution engine for the language.

## Values
- Numbers (integer and floating-point)
- Strings in double quotes
- Booleans: `true`, `false`
- Null-like value: `nil`
- Arrays: `[value, value, ...]`
- Maps: `{key: value, ...}`

## Type annotations

Variables may declare a type after the name: `let score: number = 10;`. Function parameters may be annotated individually, and a return type may follow the closing parenthesis: `fun greet(name: string): string { return "Hello " + name; }`.

Supported types are `number`, `string`, `boolean`, `nil`, `array`, `map`, `function`, and `any`. An annotation is optional. Typed variables are checked at declaration and reassignment; typed parameters are checked when a function is called; annotated return values are checked when a function returns. Type checking currently occurs at runtime, not as a separate static analysis pass.

## Modules

`import "relative/path.ashz";` loads a local `.ashz` file relative to the importing file. A module is evaluated once per interpreter run. Modules currently share the global environment and have no isolated namespace or exports. Absolute paths and paths escaping the project directory are rejected. Cyclic imports raise a runtime error.

## Statements
```ebnf
importDecl = "import" STRING ";" ;
variableDecl = "let" IDENTIFIER "=" expression ";" ;
functionDecl = "fun" IDENTIFIER "(" parameters? ")" block ;
forStatement = "for" "(" "let"? IDENTIFIER "in" expression ")" statement ;
whileStatement = "while" "(" expression ")" statement ;
```

Semicolons may currently be omitted at statement endings. Blocks use braces.

## Collections
Arrays are ordered, mutable, zero-based sequences. Read and write elements using `items[index]`. The `+` operator concatenates two arrays.

Maps store key/value pairs and support lookup and assignment using `data[key]`. Map keys must be hashable by the host runtime; current errors for unusual key types may be less polished than normal runtime errors.

The `for (item in collection)` loop iterates array values, map keys or string characters. The loop variable is scoped to the loop.

## Built-in functions
- `len(value)`: length of a string, array or map.
- `type(value)`: returns `number`, `string`, `boolean`, `nil`, `array`, `map` or `function`.
- `str(value)`: convert a value to its display string.
- `number(value)`: convert a numeric string or number to a number.
- `clock()`: current Unix time in seconds.
- `keys(map)`: return an array containing a map’s keys.
- `values(map)`: return an array containing a map’s values.
- `has(map, key)`: return whether a map contains a key.
- `push(array, value)`: append a value and return the new array length.
- `pop(array)`: remove and return the last array value; an empty array is an error.
- `contains(collection, value)`: test membership in an array or string, or test key presence in a map.
- `upper(string)`, `lower(string)`, `trim(string)`: return a case-converted or whitespace-trimmed string.
- `split(string, separator)`: split a string into an array; the separator cannot be empty.
- `join(separator, array)`: join an array of strings.
- `replace(string, old, new)`: replace all matching substrings.
- `starts_with(string, prefix)`, `ends_with(string, suffix)`: return a boolean.
- `abs(number)`, `round(number)`, `min(number, number)`, `max(number, number)`, `sqrt(number)`: basic numeric utilities; square root rejects negative input.

Built-ins require the exact number of arguments shown by their call behavior.

## Functions and control flow
Functions support named parameters, return values and recursion. `if`, `else`, `while`, and `for` are supported. Logical operators `and` and `or` short-circuit and return operand values.

## Current limitations
No classes, isolated module namespaces/exports, exceptions, async tasks, static analysis/type inference, iterators as objects or native compilation. The bytecode VM remains experimental and does not yet support module imports, typed declarations or the HTTP server builtin. The current interpreter is a Python bootstrap implementation.
