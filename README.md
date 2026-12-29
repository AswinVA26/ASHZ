# ASHZ — Programming Language

**ASHZ** is an experimental general-purpose programming language with its own syntax, lexer, recursive-descent parser, AST, interpreter, experimental bytecode VM and editor tooling through the Language Server Protocol (LSP). Python bootstraps the current implementation; Python is not the language users write.

> **Project status:** Alpha / developer preview. The runtime, bytecode VM, package manager and editor tooling are evolving. ASHZ is not yet a stable 1.0 release and compatibility is not guaranteed.

## Requirements
- Python 3.10+
- No third-party runtime dependencies

## Install from source

```powershell
git clone https://github.com/AswinVA26/ASHZ.git
cd ASHZ
python -m pip install .
ashz --help
```

For development, run commands from the repository root with `python ashz.py`.

## Run
```powershell
python ashz.py run examples/hello.ashz
python ashz.py check examples/hello.ashz
python ashz.py format examples/hello.ashz
python ashz.py format --check examples/hello.ashz
python ashz.py run examples/basics.ashz
python ashz.py run examples/control_flow.ashz
python ashz.py run examples/functions.ashz
python ashz.py run examples/collections.ashz
python ashz.py run examples/web_server.ashz
```

## Example
```ashz
fun total(values) {
    let result = 0;
    for (value in values) {
        result = result + value;
    }
    return result;
}

let scores = [8, 9, 10];
let profile = {"language": "ASHZ"};
show profile["language"] + " total: " + total(scores);
```

## Current features
- Relative local module imports with one-time loading and cycle detection
- Project initialization with `ashz init`, JSON manifest (`ashz.json`) and reproducible local dependency lockfile (`ashz.lock`)
- Local package vendoring with `ashz pkg add`, `ashz pkg list` and `ashz pkg remove`; remote registries are not supported yet
- Optional type annotations for variables, function parameters and return values (`number`, `string`, `boolean`, `nil`, `array`, `map`, `function`, `any`)
- Static checks for annotated variable declarations, assignments, function arguments and return values, plus runtime enforcement in both execution engines
- Variables, reassignment and lexical block scopes
- Numbers, strings, booleans and `nil`
- Arithmetic, comparison, equality and short-circuit logical operators
- `show`, `if`/`else`, `while` and `for (item in collection)`
- Lexer and parser diagnostics with line/column locations and source-line caret pointers
- Canonical AST-based source formatter with idempotence and a non-mutating `format --check` mode; standalone line comments are preserved, while unsupported inline-comment cases are conservatively left unchanged
- Named functions, parameters, returns, closures and recursion
- Mutable arrays, maps, indexing and indexed assignment
- Built-ins: `len`, `type`, `str`, `number`, `clock`, `keys`, `values`, `has`, `push`, `pop`, `contains`, `upper`, `lower`, `trim`, `split`, `join`, `replace`, `starts_with`, `ends_with`, `abs`, `round`, `min`, `max`, `sqrt`, `json_parse`, `json_stringify`
- Module syntax: `import "relative/path.ashz";` (modules share the importing program's global environment)
- `ashz check` performs lightweight static type analysis without executing the program; unresolved dynamic values and imported symbols are treated as `any`.
- Single-line `//` comments
- Experimental localhost HTTP server with request maps, response maps, JSON responses, a 1 MiB request-body limit, malformed-length rejection and 10-second socket timeouts (`serve`)

## Editor integration

ASHZ includes a stdio Language Server Protocol server with document diagnostics, keyword and built-in completion, hover documentation, local go-to-definition, document symbols and document formatting, signature help, rename and Find All References. Some cross-file and scope cases remain incomplete. Start it manually with `python ashz.py lsp`.

An initial Visual Studio Code extension is available in [`vscode-extension/`](vscode-extension/README.md). It adds `.ashz` recognition, syntax highlighting, snippets, editor bracket/indent support and an LSP client. Open the ASHZ repository folder in VS Code, build the extension from that directory with `npm install` and `npm run compile`, then press F5 to launch an Extension Development Host. Python 3.10+ is required to run the language server. The formatter conservatively avoids edits when comment placement cannot be safely preserved.

## CLI commands

Check a source file for lexical, syntax and supported static type errors without executing it:

```powershell
python ashz.py check examples/basics.ashz
```

Run a source file or inspect its bytecode:

```powershell
python ashz.py run examples/basics.ashz
python ashz.py run examples/basics.ashz --engine vm
python ashz.py disassemble examples/basics.ashz
```

## Tests
```powershell
python -m unittest discover -s tests -v
```

GitHub Actions runs the test suite on Python 3.10–3.13 and validates the source distribution and wheel build.

## Execution engines
The default `interpreter` engine executes the full currently implemented language using the Python tree-walking runtime. An experimental stack-based bytecode compiler and VM can be selected with `python ashz.py run examples/basics.ashz --engine vm`. The VM supports declarations and assignments with runtime type annotations, typed function parameters and return values, lexical block scopes, control flow, collections, named functions, recursion, closures, short-circuit logical operators, standard built-ins, and relative module imports. VM module loading uses one-time import caching, nested relative paths, cycle detection, `.ashz` extension checks, and project-root path protections. HTTP `serve` remains interpreter-only. Inspect compiled instructions with `python ashz.py disassemble examples/basics.ashz`. Run the local benchmark with `python benchmarks/benchmark_vm.py`; results depend on your machine and are not a performance claim.

## Architecture
Source → Lexer → Tokens → Parser → AST → (Tree-walking Interpreter or Bytecode Compiler → Stack VM).

## Project governance and security

See [contributing](CONTRIBUTING.md), [security policy](SECURITY.md), and the [v1.0 release checklist](docs/release-checklist.md) before proposing changes or reporting vulnerabilities. See the [Code of Conduct](CODE_OF_CONDUCT.md) for community expectations.

The free [ASHZ developer website](https://aswinva26.github.io/ASHZ/) includes the project overview, getting-started guide, language basics, examples and community links. Website source and deployment instructions are in [`website/`](website/README.md); GitHub Pages deploys it from the `main` branch. Do not use the experimental HTTP server as a public production service.

## Roadmap and AI tooling
See [web development guide](docs/web-development.md), [language specification](docs/language-spec-v0.3.md), [roadmap](docs/roadmap.md), [AI tooling plan](docs/ai-tooling.md), and [llms.txt](llms.txt).

The HTTP server is an experimental single-threaded development server bound to localhost, not a production deployment server. The Python interpreter is a bootstrap, not a speed claim. The performance path is profiling, bytecode compilation, a dedicated VM and measured optimization. Adoption depends on real developer value, reliable tooling, libraries, interoperability and community support. AI recommendations cannot be guaranteed.

## Contributing
Issues and pull requests are welcome. Until 1.0, syntax and behavior may change. Please include regression tests for bug fixes and run the full test suite before submitting changes.

## License
ASHZ is distributed under the MIT License. See [LICENSE](LICENSE).
