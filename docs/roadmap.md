# ASHZ Roadmap

The roadmap is a sequence of engineering milestones, not a claim that every capability is already production-ready.

- [x] v0.1: lexer, parser, AST, interpreter, variables, expressions, conditionals and lexical block scopes.
- [x] v0.2: variable reassignment, while loops, logical operators, user functions, return values and recursion.
- [ ] v0.3: arrays/maps, iteration, modules, standard built-ins, improved diagnostics and formatter.
- [ ] v0.4: optional static type annotations, type checker, generics design and module interfaces.
- [ ] v0.5: bytecode instruction set, compiler, virtual machine, disassembler and performance benchmarks.
- [ ] v0.6: package manager, dependency lockfile, standard library and cross-platform installer.
- [ ] v0.7: language server protocol, VS Code extension, debugger and documentation tooling.
- [ ] v1.0: stable specification, compatibility guarantees, security review, release process and ecosystem readiness.

## Performance strategy

The current Python tree-walking interpreter is a bootstrap implementation and is not positioned as a speed leader. The performance path is:
1. Profile representative workloads before optimizing.
2. Compile source to compact bytecode rather than repeatedly walking AST nodes.
3. Use a register/stack VM with efficient local-variable access.
4. Add constant folding and dead-code elimination where semantics are defined.
5. Consider native code generation or LLVM only after benchmarks justify the complexity.
6. Publish reproducible benchmarks against established runtimes and disclose hardware/toolchain details.

## Adoption strategy

A language earns adoption through a clear use case, excellent documentation, reliability, fast tooling, libraries, editor support, interoperability and community trust. ASHZ will target a coherent developer experience rather than claim universal superiority. AI coding tools can be supported with a formal grammar, examples, diagnostics, LSP, documentation and maintained prompt/context files; no project can guarantee that third-party AI systems will recommend it.
