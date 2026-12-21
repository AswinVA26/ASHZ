# ASHZ v1.0 Release Checklist

This checklist is a gate, not a claim that the project is already release-ready. Keep the alpha label until every required item is completed and verified.

## Language and compatibility

- [ ] Freeze and review the grammar and language specification.
- [ ] Document evaluation order, scope rules, numeric behavior, map-key rules, error behavior, and module semantics.
- [ ] Decide and document the compatibility policy for syntax, standard library, CLI, package metadata, and LSP behavior.
- [ ] Add a versioned conformance suite for interpreter and VM behavior where both engines are supported.
- [ ] Document all intentional interpreter/VM differences and unsupported constructs.

## Runtime and security

- [ ] Review file imports, path resolution, symlinks, package copying/removal, and malformed metadata.
- [ ] Review resource exhaustion risks and recursion/loop limits; document any limits that remain.
- [ ] Keep the HTTP server clearly marked development-only unless it receives a separate production-grade design and review.
- [ ] State explicitly that executing ASHZ code is not sandboxed.
- [ ] Add regression tests for every security issue fixed.

## Tooling and distribution

- [ ] Validate CLI behavior on supported Windows, macOS, and Linux versions.
- [ ] Validate wheel and source distribution in clean Python environments.
- [ ] Validate VS Code extension activation, server startup, diagnostics, completion, navigation, rename, formatting, and shutdown.
- [ ] Decide whether the extension is published or distributed as a signed VSIX; document installation.
- [ ] Verify license, package metadata, version numbers, and release notes agree.
- [ ] Tag the release and publish checksums and installation instructions.

## Documentation and support

- [ ] Review quick-start instructions from a clean checkout.
- [ ] Ensure examples run on all supported engines or clearly identify engine requirements.
- [ ] Publish migration notes and known limitations.
- [ ] Confirm security-reporting instructions and maintainer response process.
- [ ] Ensure CI is green on the full supported Python matrix and extension compilation.

## Release decision

A release owner must record the exact commit, test matrix, platform/editor validation, known issues, and explicit go/no-go decision. Do not mark v1.0 complete solely because unit tests pass.
