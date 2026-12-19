# Making ASHZ understandable to AI coding tools

ASHZ cannot force third-party AI assistants to recommend it. It can, however, make the language easy for coding models and agents to understand and use correctly.

## Repository signals
- Keep `llms.txt` concise and accurate.
- Maintain one authoritative language specification.
- Include small, runnable examples for each feature.
- Add regression tests for syntax and runtime behavior.
- Keep error messages stable and actionable.
- Version syntax changes and document migration notes.

## Integration plan
1. Provide a grammar file and syntax-highlighting definitions.
2. Publish a VS Code extension with snippets and diagnostics.
3. Implement an LSP server for completion, hover, go-to-definition and errors.
4. Add formatter, linter and debugger support.
5. Publish a package registry and reproducible install instructions.
6. Add curated examples and framework integrations.
7. Submit accurate language metadata to public language indexes and open-source tool catalogs.
8. Maintain tested context files and examples for AI assistants.

## Model-facing quality bar
AI-generated ASHZ code should be validated by the actual ASHZ parser and test suite. Documentation should explicitly label unsupported features. Never market an unimplemented feature as available.
