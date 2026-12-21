# ASHZ Language Support for Visual Studio Code

This extension adds syntax highlighting, snippets, bracket/indent handling and ASHZ Language Server Protocol (LSP) features to VS Code.

## Features

- Syntax highlighting for ASHZ keywords, strings, numbers, operators, built-ins and types.
- `.ashz` file recognition and editor bracket/indent support.
- Function, variable, conditional and loop snippets.
- Live diagnostics from the ASHZ lexer, parser and static type checker.
- Completion, hover documentation, go-to-definition, document symbols and formatting.
- Signature help, prepare rename, rename and Find All References. Scope-aware rename and reference support is evolving; cross-file binding is not yet complete.

## Requirements

- Python 3.10 or newer.
- The ASHZ repository checked out locally, including `ashz.py` and the `ashzlang` package.
- Node.js and npm only when building this extension from source.

## Configure

Open the ASHZ repository folder in VS Code. The default server command is `python`, and the default script path is `${workspaceFolder}/ashz.py`. On Windows, if Python is not available as `python`, set `ashz.server.command` to `py` in VS Code settings.

The extension starts the server with `python .\ashz.py lsp`. Override `ashz.server.scriptPath` when the language implementation is stored elsewhere. Set `ashz.server.trace` to `messages` or `verbose` to inspect LSP traffic in the Output panel.

## Build from source

From this directory run `npm install` and `npm run compile`. Press F5 in VS Code with this folder open to launch an Extension Development Host. Open an `.ashz` file inside a workspace containing the ASHZ runtime to test the extension.

## Validation in CI

The repository CI compiles the extension with the lockfile using `npm ci` and `npm run compile`. This checks TypeScript compilation; it does not replace a manual Extension Development Host test in supported VS Code versions and operating systems.

## Current limitations

The language server uses the ASHZ repository Python implementation. Formatting conservatively leaves documents unchanged when comment placement cannot be safely preserved. Cross-file symbol binding and workspace-wide reference discovery are incomplete. The extension has not yet been published to the VS Code Marketplace.
