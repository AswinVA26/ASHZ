# ASHZ Roadmap

- [x] v0.1: lexer, parser, AST, interpreter, variables, expressions, conditionals and scopes.
- [x] v0.2: reassignment, while loops, logical operators, functions, returns and recursion.
- [x] v0.3 prototype: arrays, maps, indexing, for-in loops, basic built-ins and expanded tests.
- [ ] v0.3 follow-up: polished diagnostics, formatter, escape sequences, robust map-key validation and standard library modules.
- [x] v0.4 web foundation (experimental): localhost HTTP server, request/response maps, JSON response encoding and a runnable web example.
- [x] v0.12: HTTP server hardening with request-size limits, malformed-length handling, request timeouts, safer response validation and regression tests (verified on Python 3.10–3.13).
- [x] v0.14: initial static type checker for annotated variables, assignments, function parameters and returns, integrated into `ashz check`; dynamic values remain `any`.
- [x] v0.7: initial bytecode instruction set, compiler and experimental stack VM.
- [x] v0.8: VM control flow, lexical scopes, arrays, maps, indexing and for-in iteration.
- [x] v0.9: VM functions, call frames, recursion, closures and standard built-in calls.
- [x] v0.10: VM runtime type annotations, typed function signatures, disassembler and reproducible benchmark harness.
- [x] v0.11: VM module loading with nested relative imports, one-time caching, cycle detection and project-root path protections.
- [x] v0.15: initial local package manager with project initialization, JSON manifest, lockfile, and local package add/list/remove commands. Remote registries and a broader standard library remain future work.
- [x] v0.16: editor integration through a dependency-free stdio LSP server, with document diagnostics, keyword/built-in completion, hover documentation, local go-to-definition, document symbols and LSP document formatting.
- [x] v0.18: initial VS Code extension scaffold with `.ashz` language registration, TextMate syntax highlighting, snippets, editor configuration and LSP client integration. Packaging and live editor validation remain to be completed.
- [x] v0.19 (partial): LSP prepare-rename and token-safe same-document rename, with tests that avoid changing identifiers inside strings and comments. Rename is currently lexical/name-based within one document; scope-aware and cross-file rename remain future work.
- [x] v0.20: direct imported-module go-to-definition with workspace-root path confinement and regression tests. Cross-file references and scope-aware rename remain future work.
- [x] v0.21: LSP formatting preserves standalone line comments and their block indentation; inline comments are conservatively left unchanged.
- [x] v0.22: Add token-based Find All References in the current document and directly imported modules, with optional declaration inclusion.
- [x] v0.23 (partial): Resolve local bindings through function, block and for-loop scopes for same-document rename and Find All References. Cross-file symbol binding, recursive import indexing and workspace-wide reverse-reference discovery remain future work.
- [x] v0.24: Align the language specification with the implemented interpreter, static checker, bytecode VM, module loading and tooling; test CLI VM imports relative to the entry source file, including disassembly. Static analysis limitations and experimental features are documented explicitly.
- [x] v0.25: Extend static checking to detect missing return paths in functions with explicit non-`nil` return types; recognize direct returns, blocks and complete `if/else` branches, with regression coverage.
- [x] v0.26: Infer homogeneous array element types from literals; propagate element types through indexing, `for-in` and compatible array concatenation, and validate indexed writes. Mixed/empty arrays remain dynamic (`any`).
- [ ] v1.0: stable specification, compatibility guarantees, security review and release process.

## Performance strategy
The current Python tree-walking interpreter is a bootstrap and is not a performance claim. Profile real workloads, compile to bytecode, optimize local-variable access and add a VM. Consider native compilation only after benchmarks demonstrate a need. Publish reproducible comparisons against relevant runtimes.

## Adoption strategy
Build a clear use case, reliable documentation, stable tooling, useful libraries, editor support, interoperability and community trust. AI tools can be supported with an authoritative grammar, examples, diagnostics, LSP and tested context files. No project can guarantee third-party AI recommendations.

- [x] v0.27: Infer homogeneous map key/value types and propagate them through map indexing, indexed assignment, iteration and collection helpers; strengthen static checks for `push`, `pop`, `keys`, `values`, `has` and `contains`.

- [x] v0.28: Infer return types for unannotated functions from consistent return expressions and propagate the result to subsequent call sites; preserve `any` for mixed or unresolved returns.

- [x] v0.29: Resolve unannotated function return types across forward and chained top-level function calls with bounded fixed-point passes; recheck top-level expressions so earlier call sites receive inferred types. Mixed or unresolved returns remain dynamic.

- [x] v0.30: Validate statically known array and string index types, and reject indexed assignment to immutable strings; add regression tests and update the language specification.

- [x] v0.31: Harden local package removal against path traversal and symlink escapes; add a regression test proving files outside the package directory cannot be deleted.

- [x] v0.32: Validate package manifest dependency names, local package types and canonical `packages/<name>` paths; add malformed-manifest regression coverage.

- [x] v0.33: Validate existing package lockfile version and manifest consistency, preserve compatibility with projects missing a legacy lockfile, and atomically replace JSON metadata files; add regression tests.\n- [x] v0.34: Extend LSP go-to-definition and imported-name references through transitive relative imports, prefer unsaved editor buffers, and prevent repeated traversal in cyclic import graphs; keep workspace-root path confinement.
- [x] v0.35: Make local LSP go-to-definition prefer the scope resolver so nested blocks and function parameters resolve to their actual lexical declarations; retain fallback behavior for forward references.
- [x] v0.36: Resolve imported LSP reference requests against the selected imported declaration instead of merging unrelated same-named declarations from every imported file; add regression coverage and document the remaining import-graph limitation.

- [x] v0.37: Extend LSP rename to a selected imported declaration and its lexical occurrences, plus matching unresolved call sites in the requesting document; avoid unrelated same-named imported declarations.

- [x] v0.38: Verify imported-symbol rename through transitive relative imports, honoring unsaved imported editor buffers; add regression coverage and document workspace-wide rename limitations.

- [x] v0.39: Consolidate release engineering and contributor guidance: define security reporting, contribution/test expectations, a v1.0 release checklist, and CI validation for the VS Code extension alongside the Python matrix.
- [ ] v1.0 gate: close all release-checklist items, publish compatibility policy, complete platform/editor validation, and verify a clean build/install from the tagged source.
