# ASHZ Language Specification — Experimental 0.31

**Status:** Alpha / developer preview. This document describes the current implementation, not a frozen compatibility contract. The automated tests are the executable conformance reference. Unsupported behavior is not implied by examples.

## 1. Source files and execution

ASHZ source files use the `.ashz` extension and UTF-8 encoding. The current implementation is bootstrapped in Python 3.10 or later; Python is the implementation host, not the language users write.

The default engine is the tree-walking interpreter. The optional stack-based bytecode VM is selected with:

```powershell
ashz run path/to/program.ashz --engine vm
```

Both CLI engines resolve relative module imports from the directory containing the entry source file. Imported modules resolve their own relative imports from their own directory.

## 2. Lexical elements

### 2.1 Identifiers and keywords

Identifiers begin with an ASCII letter or underscore and continue with letters, digits or underscores. Keywords are:

`let`, `show`, `if`, `else`, `while`, `for`, `in`, `fun`, `return`, `true`, `false`, `nil`, `and`, `or`, and `import`.

### 2.2 Literals

- Numbers: integers and decimal floating-point literals.
- Strings: double-quoted text.
- Booleans: `true` and `false`.
- Null-like value: `nil`.
- Arrays: `[value, value, ...]`.
- Maps: `{key: value, ...}`.

Strings support the escapes `\\\"`, `\\\\`, `\\n`, `\\r`, `\\t`, and `\\0`. Unknown escapes and unterminated strings are errors.

A `//` comment continues to the end of its line. There are no block comments.

Whitespace and newlines separate tokens. Semicolons are optional statement terminators in the current parser; using them consistently is recommended.

## 3. Types and values

The language has these annotation names:

| Type | Values |
|---|---|
| `number` | Integer and floating-point numbers |
| `string` | Strings |
| `boolean` | `true` and `false` |
| `nil` | The `nil` value |
| `array` | Mutable ordered arrays |
| `map` | Mutable key/value maps |
| `function` | User and built-in functions |
| `any` | An unconstrained/dynamic value |

Annotations are optional. The language does not currently provide generic types, union types, user-defined types or static type inference.

## 4. Statements and declarations

### 4.1 Variables

```ashz
let score = 10;
let label: string = "ASHZ";
score = score + 5;
```

Variables can be reassigned. A declared annotation is enforced by the interpreter and VM at runtime. The static checker also checks supported, statically knowable initializers and assignments.

### 4.2 Functions

```ashz
fun greet(name: string): string {
    return "Hello " + name;
}
show greet("developer");
```

Functions support parameters, return values, recursion and closures. Parameter and return annotations are optional. Runtime type checks apply to annotated parameters and return values.

### 4.3 Control flow

```ashz
if (score > 10) {
    show "high";
} else {
    show "low";
}

while (score > 0) {
    score = score - 1;
}

for (item in [1, 2, 3]) {
    show item;
}
```

The supported statements are `show`, expression statements, `return`, `if/else`, `while`, `for-in`, blocks, variable declarations, function declarations and imports. `for (item in collection)` iterates array values, map keys or string characters. The loop variable is scoped to the loop.

### 4.4 Expressions and operators

From higher to lower precedence:

1. Function calls and indexing: `f(x)`, `items[index]`
2. Unary: `!`, unary `-`
3. Multiplicative: `*`, `/`, `%`
4. Additive: `+`, `-`
5. Comparisons: `<`, `<=`, `>`, `>=`
6. Equality: `==`, `!=`
7. Logical AND: `and`
8. Logical OR: `or`
9. Assignment: `=`

Logical operators short-circuit and return operand values at runtime. The static checker currently treats logical operands as boolean-oriented and can reject non-boolean statically known operands. Equality returns a boolean. Numeric comparisons and arithmetic are supported; `+` also concatenates strings and arrays in the runtime.

## 5. Collections

Arrays are ordered, mutable and zero-based. They support indexing, indexed assignment and concatenation with `+`.

Maps support key lookup and assignment through `map[key]`. Keys must be hashable by the host runtime. Some invalid key cases may still produce less polished diagnostics.

Examples:

```ashz
let values = [10, 20];
values[0] = 15;
push(values, 30);

let user = {"name": "Ash", "active": true};
show user["name"];
show has(user, "active");
```

## 6. Built-in functions

The current runtime provides:

| Built-in | Purpose |
|---|---|
| `len(value)` | Length of a string, array or map |
| `type(value)` | Runtime type name |
| `str(value)` | Convert a value to display text |
| `number(value)` | Convert a numeric string or number |
| `clock()` | Unix time in seconds |
| `keys(map)`, `values(map)` | Return map keys or values as arrays |
| `has(map, key)` | Test whether a map contains a key |
| `push(array, value)`, `pop(array)` | Append or remove the final array element |
| `contains(collection, value)` | Membership test for arrays/strings or key presence in maps |
| `upper(string)`, `lower(string)`, `trim(string)` | String case and whitespace helpers |
| `split(string, separator)`, `join(separator, array)` | Split or join strings |
| `replace(string, old, new)` | Replace matching substrings |
| `starts_with(string, prefix)`, `ends_with(string, suffix)` | String prefix/suffix tests |
| `abs(number)`, `round(number)`, `min(a, b)`, `max(a, b)`, `sqrt(number)` | Numeric helpers |
| `json_parse(string)`, `json_stringify(value)` | JSON conversion |
| `serve(port, handler)` | Experimental interpreter HTTP server |

Built-ins validate argument counts and applicable argument types at runtime. `serve` is interpreter-only and is not available in the bytecode VM. It is a local development server, not a production server.

## 7. Modules

A module is imported using a quoted relative path:

```ashz
import "lib/math.ashz";
show double(21);
```

Imports are evaluated once per program execution. Modules currently share the program's global environment; there are no isolated module namespaces or explicit exports. Absolute paths, paths escaping the project root, non-`.ashz` files and cyclic imports are rejected.

Both interpreter and bytecode VM support relative imports. The CLI anchors the root directory to the entry file; nested imports are resolved relative to the importing module. The static checker does not load imported files or resolve imported declarations, so imported names are outside its reliable static analysis.

## 8. Static checking

Run:

```powershell
ashz check examples/typed.ashz
```

The command parses the source and runs the lightweight `TypeChecker` without executing the program. It checks declared variable initializers and assignments, annotated function arguments and returns, known function arity, inferred return types for unannotated functions declared before their call sites, and selected operator/collection constraints.

This is an intentionally limited analysis, not a sound type system. Dynamic or unresolved values are treated as `any`; mixed return types remain `any`; function return inference iterates across known top-level functions to resolve forward and chained calls, then rechecks top-level expressions; imported declarations are not loaded; branch-sensitive flow and all runtime behavior are not proven. Array literals infer a common element type when their elements agree; mixed or empty arrays use `any` for the element type. Index reads and `for-in` variables carry that inferred element type, and indexed writes are checked against it. Array concatenation preserves a common element type when both operands agree. Map literals infer homogeneous key and value types; map indexing, indexed assignment, `for-in`, `keys`, `values`, `has`, and applicable `contains` calls use those inferred types. Array and string indexing requires a numeric index when statically known, and string indexed assignment is rejected. `push` and `pop` also use inferred array element types. Mixed/empty maps and arrays remain dynamic (`any`) in the relevant positions; collection helpers are only partially checked. For functions with an explicit non-`nil` return annotation, the checker verifies that a return is present on every statically recognized path through blocks and `if/else` branches; loops are not assumed to execute. This is a basic structural check, not full control-flow or reachability analysis. A successful check does not guarantee that execution will succeed. Runtime type checks remain active in both engines.

## 9. Bytecode VM

The experimental VM compiles and executes declarations, assignments, functions, recursion, closures, blocks, conditionals, loops, arrays, maps, indexing, logical short-circuiting, arithmetic/comparison expressions, built-ins and relative imports. It uses a stack and lexical scope tables.

```powershell
ashz run examples/basics.ashz --engine vm
ashz disassemble examples/basics.ashz
```

The VM is experimental and is not claimed to be faster than the interpreter. HTTP `serve` remains interpreter-only. The VM and interpreter are intended to converge, but engine-specific differences and limitations may remain.

## 10. Tooling

The CLI currently provides `run`, `check`, `format`, `disassemble`, `lsp`, `init` and `pkg`. The stdio LSP provides diagnostics, completion, hover, go-to-definition, document symbols, formatting, signature help, rename and Find All References. Go-to-definition and imported-name reference lookup traverse the transitive relative-import graph, read unsaved open buffers before disk files, handle import cycles, and remain confined to the workspace root. For local declarations and references that the lexical resolver can bind, go-to-definition follows function, block and loop scopes to avoid selecting a shadowed same-name declaration; forward references may use a declaration-token fallback. When a reference request selects an imported declaration, the server resolves references against that one declaration rather than combining unrelated same-named declarations from other imported files. This remains limited to the import graph reachable from the requesting document; workspace-wide reverse-reference discovery remains incomplete. Rename follows transitive imports, uses unsaved imported editor buffers, and updates the selected imported declaration and its lexical occurrences plus unresolved matching call sites in the requesting document; it does not rename across every workspace importer. The VS Code extension is an initial scaffold and remains under validation.

The package manager supports project initialization and local vendored package add/list/remove operations. Manifest dependency entries are validated as named local path packages whose paths match `packages/<name>`; malformed names, unsupported dependency types and paths outside that layout are rejected. Existing lockfiles must use lockfile version 1 and exactly match the manifest dependencies before package-management operations proceed; a missing lockfile is accepted for legacy projects. JSON manifest and lockfile writes use same-directory temporary files and atomic replacement. Package removal validates names and confines resolved deletion paths to the project's `packages/` directory. There is no remote package registry.

## 11. Known limitations

ASHZ does not currently provide classes, exceptions, async tasks, generic or union types, isolated module exports, object-oriented inheritance, a remote package registry, native compilation or production-grade HTTP hosting. The interpreter is a Python bootstrap implementation. The VM, static checker, package tooling and editor integration are experimental.

## 12. Conformance and compatibility

The test suite is the executable reference for currently implemented behavior:

```powershell
python -m unittest discover -s tests -v
```

Until a stable 1.0 specification is published, syntax and behavior may change without compatibility guarantees. Features described as experimental or incomplete must not be treated as stable APIs.
