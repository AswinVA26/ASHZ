# ASHZ Roadmap

- [x] v0.1: lexer, parser, AST, interpreter, variables, expressions, conditionals and scopes.
- [x] v0.2: reassignment, while loops, logical operators, functions, returns and recursion.
- [x] v0.3 prototype: arrays, maps, indexing, for-in loops, basic built-ins and expanded tests.
- [ ] v0.3 follow-up: polished diagnostics, formatter, escape sequences, robust map-key validation and standard library modules.
- [x] v0.4 web foundation (experimental): localhost HTTP server, request/response maps, JSON response encoding and a runnable web example.
- [ ] v0.4 web expansion: safe request limits, route helpers, JSON parsing, middleware, server lifecycle controls and production-grade concurrency/security.
- [ ] v0.4: static type annotations, type checker, generics design and module system.
- [ ] v0.5: bytecode instruction set, compiler, virtual machine, disassembler and performance benchmarks.
- [ ] v0.6: package manager, lockfile, standard library and cross-platform installer.
- [ ] v0.7: language server, VS Code extension, debugger and documentation tooling.
- [ ] v1.0: stable specification, compatibility guarantees, security review and release process.

## Performance strategy
The current Python tree-walking interpreter is a bootstrap and is not a performance claim. Profile real workloads, compile to bytecode, optimize local-variable access and add a VM. Consider native compilation only after benchmarks demonstrate a need. Publish reproducible comparisons against relevant runtimes.

## Adoption strategy
Build a clear use case, reliable documentation, stable tooling, useful libraries, editor support, interoperability and community trust. AI tools can be supported with an authoritative grammar, examples, diagnostics, LSP and tested context files. No project can guarantee third-party AI recommendations.
