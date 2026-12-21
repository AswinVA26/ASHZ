# Contributing to ASHZ

Thanks for helping improve ASHZ. The project is in alpha, so APIs and syntax may change.

## Before opening a change

- Search existing issues and documentation.
- Keep changes focused and preserve the current architecture unless a redesign is justified.
- Do not claim the VM is faster than the interpreter without reproducible benchmarks.
- Do not describe the development HTTP server as production-ready.
- Update the language specification when syntax or observable semantics change.
- Update examples and the roadmap when capabilities or limitations change.

## Development setup

Requirements: Python 3.10 or newer. The runtime has no third-party dependencies.

```powershell
python -m pip install -e .
python -m unittest discover -s tests -v
```

For VS Code extension changes:

```powershell
cd vscode-extension
npm ci
npm run compile
```

## Tests

Add regression tests for bug fixes. Test both interpreter and VM when a feature is supported by both engines. For parser, type-checker, formatter, package manager, and LSP changes, add focused tests for success cases and invalid input. Avoid relying on network access or machine-specific state.

Before submitting, run:

```powershell
python -m unittest discover -s tests -v
python ashz.py check examples/basics.ashz
python ashz.py run examples/basics.ashz
python ashz.py run examples/basics.ashz --engine vm
```

## Pull requests

Explain the user-visible behavior, implementation boundaries, tests run, and known limitations. Include a spec update for language behavior changes. Never include secrets, local absolute paths, generated build artifacts, or unrelated formatting churn.
