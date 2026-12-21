"""Minimal stdio-based Language Server Protocol support for ASHZ."""
import json
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse
from urllib.request import url2pathname

from .tokens import TokenType

from .errors import ASHZError
from .lexer import Lexer
from .parser import Parser
from .type_checker import TypeChecker
from .formatter import Formatter
from . import ast_nodes as nodes

KEYWORDS = [
    ("let", "Declare a variable"), ("show", "Print a value"),
    ("fun", "Declare a function"), ("return", "Return from a function"),
    ("if", "Conditional statement"), ("else", "Alternative branch"),
    ("while", "While loop"), ("for", "For-in loop"), ("in", "Iteration keyword"),
    ("true", "Boolean true"), ("false", "Boolean false"), ("nil", "Nil value"),
    ("and", "Logical AND"), ("or", "Logical OR"), ("import", "Import a local module"),
]
BUILTINS = [
    ("len", "Return collection or string length"), ("type", "Return the ASHZ type name"),
    ("str", "Convert a value to a string"), ("number", "Convert a value to a number"),
    ("clock", "Return the current time"), ("keys", "Return map keys"),
    ("values", "Return map values"), ("has", "Check whether a map contains a key"),
    ("push", "Append an array item"), ("pop", "Remove the final array item"),
    ("contains", "Check whether a value is contained"), ("upper", "Uppercase a string"),
    ("lower", "Lowercase a string"), ("trim", "Trim surrounding whitespace"),
    ("split", "Split a string"), ("join", "Join strings"), ("replace", "Replace text"),
    ("starts_with", "Check a string prefix"), ("ends_with", "Check a string suffix"),
    ("abs", "Absolute value"), ("round", "Round a number"), ("min", "Smallest number"),
    ("max", "Largest number"), ("sqrt", "Square root"), ("json_parse", "Parse JSON"),
    ("json_stringify", "Serialize a value as JSON"),
]


class ASHZLanguageServer:
    def __init__(self, input_stream=None, output_stream=None):
        self.input = input_stream or sys.stdin.buffer
        self.output = output_stream or sys.stdout.buffer
        self.documents = {}
        self.root_path = None

    def _send(self, payload):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        self.output.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
        self.output.flush()

    def _read(self):
        headers = {}
        while True:
            line = self.input.readline()
            if not line:
                return None
            if line in (b"\r\n", b"\n"):
                break
            try:
                key, value = line.decode("ascii").split(":", 1)
                headers[key.strip().lower()] = value.strip()
            except (UnicodeDecodeError, ValueError):
                return None
        try:
            length = int(headers.get("content-length", "-1"))
        except ValueError:
            return None
        if length < 0 or length > 8 * 1024 * 1024:
            return None
        body = self.input.read(length)
        if len(body) != length:
            return None
        try:
            return json.loads(body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None

    @staticmethod
    def _diagnostics(source):
        try:
            tokens = Lexer(source).scan_tokens()
            program = Parser(tokens).parse()
            TypeChecker().check(program)
            return []
        except ASHZError as exc:
            line = getattr(exc, "line", None)
            column = getattr(exc, "column", None)
            if line is None or column is None:
                line, column = 1, 1
            return [{
                "range": {
                    "start": {"line": max(0, line - 1), "character": max(0, column - 1)},
                    "end": {"line": max(0, line - 1), "character": max(0, column)},
                },
                "severity": 1,
                "source": "ashz",
                "message": str(exc),
            }]

    def _publish(self, uri):
        source = self.documents.get(uri, "")
        self._send({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
                    "params": {"uri": uri, "diagnostics": self._diagnostics(source)}})

    @staticmethod
    def _completion():
        items = []
        for label, detail in KEYWORDS:
            items.append({"label": label, "kind": 14, "detail": detail})
        for label, detail in BUILTINS:
            items.append({"label": label, "kind": 3, "detail": detail, "insertText": label + "($0)",
                          "insertTextFormat": 2})
        return {"isIncomplete": False, "items": items}

    @staticmethod
    def _hover(word):
        for label, detail in KEYWORDS + BUILTINS:
            if word == label:
                return {"contents": {"kind": "markdown", "value": f"**{label}** — {detail}"}}
        types = {"number": "Numeric value", "string": "Text value", "boolean": "Boolean value",
                 "nil": "Absence of a value", "array": "Mutable ordered collection",
                 "map": "Key/value collection", "function": "Callable value", "any": "Dynamic type"}
        if word in types:
            return {"contents": {"kind": "markdown", "value": f"**{word}** — {types[word]}"}}
        return None

    @staticmethod
    def _declarations(source):
        """Return simple top-level and local declaration locations from source tokens."""
        try:
            tokens = Lexer(source).scan_tokens()
        except ASHZError:
            return []
        declarations = []
        i = 0
        while i < len(tokens):
            token = tokens[i]
            kind = None
            name = None
            if token.type == TokenType.FUN and i + 1 < len(tokens):
                name, kind = tokens[i + 1], 12
            elif token.type == TokenType.LET and i + 1 < len(tokens):
                name, kind = tokens[i + 1], 13
            elif token.type == TokenType.FOR:
                j = i + 1
                if j < len(tokens) and tokens[j].type == TokenType.LEFT_PAREN:
                    j += 1
                if j < len(tokens) and tokens[j].type == TokenType.LET:
                    j += 1
                if j < len(tokens) and tokens[j].type == TokenType.IDENTIFIER:
                    name, kind = tokens[j], 13
            if name is not None and name.type == TokenType.IDENTIFIER:
                declarations.append({
                    "name": name.lexeme, "kind": kind, "line": name.line - 1,
                    "character": name.column - 1, "token": name,
                })
            if token.type == TokenType.FUN and i + 2 < len(tokens) and tokens[i + 2].type == TokenType.LEFT_PAREN:
                j = i + 3
                depth = 1
                expect_name = True
                while j < len(tokens) and depth:
                    current = tokens[j]
                    if current.type == TokenType.LEFT_PAREN:
                        depth += 1
                    elif current.type == TokenType.RIGHT_PAREN:
                        depth -= 1
                    elif depth == 1 and expect_name and current.type == TokenType.IDENTIFIER:
                        declarations.append({
                            "name": current.lexeme, "kind": 13, "line": current.line - 1,
                            "character": current.column - 1, "token": current,
                        })
                        expect_name = False
                    elif depth == 1 and current.type == TokenType.COMMA:
                        expect_name = True
                    j += 1
            i += 1
        return declarations

    @staticmethod
    def _word_at(source, position):
        lines = source.splitlines()
        line = position.get("line", -1)
        character = position.get("character", -1)
        if line < 0 or line >= len(lines) or character < 0 or character > len(lines[line]):
            return None
        text = lines[line]
        start = character
        end = character
        while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
            start -= 1
        while end < len(text) and (text[end].isalnum() or text[end] == "_"):
            end += 1
        return text[start:end] if start != end else None

    def _uri_to_path(self, uri):
        parsed = urlparse(uri)
        if parsed.scheme != "file":
            return None
        return Path(url2pathname(unquote(parsed.path)))

    def _imported_documents(self, uri, source):
        """Load the transitive relative-import graph inside the workspace.

        Documents are returned once in breadth-first import order. Open editor
        buffers take precedence over disk contents, and cycles are bounded by
        the visited URI set.
        """
        if self.root_path is None:
            return []
        root_path = self.root_path.resolve()
        start_path = self._uri_to_path(uri)
        if start_path is None:
            return []
        results = []
        visited = {start_path.resolve().as_uri()}
        pending = [(start_path.resolve(), source)]
        while pending:
            current_path, current_source = pending.pop(0)
            try:
                tokens = Lexer(current_source).scan_tokens()
            except ASHZError:
                continue
            for index, token in enumerate(tokens[:-1]):
                if token.type != TokenType.IMPORT or tokens[index + 1].type != TokenType.STRING:
                    continue
                relative = tokens[index + 1].literal
                if not isinstance(relative, str):
                    continue
                candidate = (current_path.parent / relative).resolve()
                if candidate.suffix != ".ashz":
                    candidate = candidate.with_suffix(".ashz")
                try:
                    candidate.relative_to(root_path)
                except ValueError:
                    continue
                imported_uri = candidate.as_uri()
                if imported_uri in visited:
                    continue
                visited.add(imported_uri)
                imported_source = self.documents.get(imported_uri)
                if imported_source is None:
                    try:
                        if not candidate.is_file():
                            continue
                        imported_source = candidate.read_text(encoding="utf-8")
                    except (OSError, UnicodeError):
                        continue
                results.append((imported_uri, imported_source))
                pending.append((candidate, imported_source))
        return results

    def _definition(self, uri, source, position):
        word = self._word_at(source, position)
        if not word:
            return None
        # Prefer the lexical binding selected by the scope resolver. This
        # prevents a same-named declaration in another block or function from
        # being mistaken for the target. Keep the declaration-token fallback
        # for forward references that the sequential resolver cannot bind yet.
        locations = self._resolved_occurrences(source, position)
        if locations:
            line, character = locations[0]
            return {"uri": uri, "range": {
                "start": {"line": line, "character": character},
                "end": {"line": line, "character": character + len(word)},
            }}
        declarations = [item for item in self._declarations(source) if item["name"] == word]
        if declarations:
            line = position.get("line", 0)
            character = position.get("character", 0)
            before = [item for item in declarations
                      if (item["line"], item["character"]) <= (line, character)]
            target = before[-1] if before else declarations[0]
            return {"uri": uri, "range": {
                "start": {"line": target["line"], "character": target["character"]},
                "end": {"line": target["line"], "character": target["character"] + len(word)},
            }}
        for imported_uri, imported_source in self._imported_documents(uri, source):
            for target in self._declarations(imported_source):
                if target["name"] == word:
                    return {"uri": imported_uri, "range": {
                        "start": {"line": target["line"], "character": target["character"]},
                        "end": {"line": target["line"], "character": target["character"] + len(word)},
                    }}
        return None

    @staticmethod
    def _resolved_occurrences(source, position):
        """Resolve a selected identifier to its lexical binding in one document.

        The AST walk models function, block and for-loop scopes. Invalid or
        unsupported source returns None so editor operations can fail safely.
        """
        try:
            program = Parser(Lexer(source).scan_tokens()).parse()
        except ASHZError:
            return None
        lines = source.splitlines()
        line = position.get("line", -1)
        character = position.get("character", -1)
        if line < 0 or line >= len(lines) or character < 0 or character > len(lines[line]):
            return None
        selected = ASHZLanguageServer._word_at(source, position)
        if not selected:
            return None
        scopes = [{}]
        occurrences = {}
        selected_binding = None

        def token_key(token):
            return (token.line - 1, token.column - 1)

        def resolve(name):
            for scope in reversed(scopes):
                if name in scope:
                    return scope[name]
            return None

        def bind(token):
            binding = {"name": token.lexeme, "declaration": token_key(token), "uses": []}
            scopes[-1].setdefault(token.lexeme, binding)
            occurrences[token_key(token)] = binding
            return scopes[-1][token.lexeme]

        def expression(node):
            if node is None:
                return
            if isinstance(node, nodes.Variable):
                binding = resolve(node.name.lexeme)
                if binding is not None:
                    binding["uses"].append(token_key(node.name))
                    occurrences[token_key(node.name)] = binding
            elif isinstance(node, nodes.Assign):
                binding = resolve(node.name.lexeme)
                if binding is not None:
                    binding["uses"].append(token_key(node.name))
                    occurrences[token_key(node.name)] = binding
                expression(node.value)
            elif isinstance(node, nodes.Call):
                expression(node.callee)
                for item in node.arguments: expression(item)
            elif isinstance(node, (nodes.Unary,)):
                expression(node.right)
            elif isinstance(node, (nodes.Binary, nodes.Logical)):
                expression(node.left); expression(node.right)
            elif isinstance(node, nodes.ListLiteral):
                for item in node.elements: expression(item)
            elif isinstance(node, nodes.MapLiteral):
                for key, value in node.entries: expression(key); expression(value)
            elif isinstance(node, nodes.Index):
                expression(node.collection); expression(node.index)
            elif isinstance(node, nodes.IndexAssign):
                expression(node.collection); expression(node.index); expression(node.value)

        def statement(node):
            if isinstance(node, nodes.Let):
                expression(node.initializer)
                bind(node.name)
            elif isinstance(node, nodes.Function):
                bind(node.name)
                scopes.append({})
                for param in node.params: bind(param)
                for child in node.body: statement(child)
                scopes.pop()
            elif isinstance(node, nodes.Block):
                scopes.append({})
                for child in node.statements: statement(child)
                scopes.pop()
            elif isinstance(node, nodes.For):
                expression(node.iterable)
                scopes.append({})
                bind(node.name)
                statement(node.body)
                scopes.pop()
            elif isinstance(node, nodes.If):
                expression(node.condition); statement(node.then_branch)
                if node.else_branch is not None: statement(node.else_branch)
            elif isinstance(node, nodes.While):
                expression(node.condition); statement(node.body)
            elif isinstance(node, nodes.Show):
                expression(node.expression)
            elif isinstance(node, nodes.ExpressionStatement):
                expression(node.expression)
            elif isinstance(node, nodes.Return):
                expression(node.value)

        for item in program:
            statement(item)
        selected_key = (line, character)
        binding = occurrences.get(selected_key)
        if binding is None:
            # Cursor may be on any character within the identifier.
            for key, candidate in occurrences.items():
                if key[0] == line and key[1] <= character < key[1] + len(candidate["name"]):
                    binding = candidate
                    break
        if binding is None or binding["name"] != selected:
            return None
        return sorted(set([binding["declaration"]] + binding["uses"]))
    def _rename(self, uri, source, position, new_name):
        """Rename only the selected lexical binding in the current document."""
        import re
        if not isinstance(new_name, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", new_name):
            return None
        locations = self._resolved_occurrences(source, position)
        if not locations:
            return None
        word = self._word_at(source, position)
        edits = []
        for line, start in locations:
            edits.append({"range": {
                "start": {"line": line, "character": start},
                "end": {"line": line, "character": start + len(word)},
            }, "newText": new_name})
        return {"changes": {uri: edits}}
    def _references(self, source, position, include_declaration=True):
        """Find references to the selected lexical binding in this document."""
        locations = self._resolved_occurrences(source, position)
        if not locations:
            return []
        if not include_declaration:
            locations = locations[1:]
        word = self._word_at(source, position)
        return [{"uri": None, "range": {
            "start": {"line": line, "character": character},
            "end": {"line": line, "character": character + len(word)},
        }} for line, character in locations]
    @staticmethod
    def _signature_help(source, position):
        """Return signature help for a built-in or user-defined function call."""
        try:
            tokens = Lexer(source).scan_tokens()
        except ASHZError:
            return None

        line = position.get("line", -1)
        character = position.get("character", -1)
        if line < 0 or character < 0:
            return None
        lines = source.splitlines()
        if line >= len(lines) or character > len(lines[line]):
            return None
        cursor_offset = sum(len(item) + 1 for item in lines[:line]) + character

        stack = []
        for index, token in enumerate(tokens):
            if token.type == TokenType.EOF:
                break
            token_offset = sum(len(item) + 1 for item in lines[:token.line - 1]) + token.column - 1
            if token_offset >= cursor_offset:
                break
            if token.type == TokenType.LEFT_PAREN:
                stack.append((index, token_offset))
            elif token.type == TokenType.RIGHT_PAREN and stack:
                stack.pop()
        if not stack:
            return None

        open_index, _ = stack[-1]
        if open_index == 0:
            return None
        callee = tokens[open_index - 1]
        if callee.type != TokenType.IDENTIFIER:
            return None

        active_parameter = 0
        nested_depth = 0
        for token in tokens[open_index + 1:]:
            if token.type == TokenType.EOF:
                break
            token_offset = sum(len(item) + 1 for item in lines[:token.line - 1]) + token.column - 1
            if token_offset >= cursor_offset:
                break
            if token.type in (TokenType.LEFT_PAREN, TokenType.LEFT_BRACKET, TokenType.LEFT_BRACE):
                nested_depth += 1
            elif token.type in (TokenType.RIGHT_PAREN, TokenType.RIGHT_BRACKET, TokenType.RIGHT_BRACE):
                if nested_depth:
                    nested_depth -= 1
            elif token.type == TokenType.COMMA and nested_depth == 0:
                active_parameter += 1

        signatures = {
            "len": ["value"], "type": ["value"], "str": ["value"],
            "number": ["value"], "clock": [], "keys": ["map"],
            "values": ["map"], "has": ["map", "key"],
            "push": ["array", "value"], "pop": ["array"],
            "contains": ["collection", "value"], "upper": ["text"],
            "lower": ["text"], "trim": ["text"], "split": ["text", "separator"],
            "join": ["array", "separator"], "replace": ["text", "old", "new"],
            "starts_with": ["text", "prefix"], "ends_with": ["text", "suffix"],
            "abs": ["number"], "round": ["number"], "min": ["a", "b"],
            "max": ["a", "b"], "sqrt": ["number"], "json_parse": ["text"],
            "json_stringify": ["value"],
        }
        parameters = signatures.get(callee.lexeme)
        if parameters is None:
            for index, token in enumerate(tokens[:-1]):
                if token.type == TokenType.FUN and index + 2 < len(tokens):
                    name = tokens[index + 1]
                    if name.type != TokenType.IDENTIFIER or name.lexeme != callee.lexeme:
                        continue
                    if tokens[index + 2].type != TokenType.LEFT_PAREN:
                        continue
                    parameters = []
                    depth = 0
                    expect_parameter = True
                    for param in tokens[index + 3:]:
                        if param.type == TokenType.RIGHT_PAREN and depth == 0:
                            break
                        if param.type == TokenType.LEFT_PAREN:
                            depth += 1
                        elif param.type == TokenType.RIGHT_PAREN:
                            depth -= 1
                        elif depth == 0 and expect_parameter and param.type == TokenType.IDENTIFIER:
                            parameters.append(param.lexeme)
                            expect_parameter = False
                        elif depth == 0 and param.type == TokenType.COMMA:
                            expect_parameter = True
                    break
        if parameters is None:
            return None
        label = callee.lexeme + "(" + ", ".join(parameters) + ")"
        parameter_labels = [{"label": item} for item in parameters]
        return {
            "signatures": [{
                "label": label,
                "parameters": parameter_labels,
                "activeParameter": min(active_parameter, max(0, len(parameters) - 1)),
            }],
            "activeSignature": 0,
            "activeParameter": min(active_parameter, max(0, len(parameters) - 1)),
        }

    @staticmethod
    def _prepare_rename(source, position):
        word = ASHZLanguageServer._word_at(source, position)
        if not word:
            return None
        lines = source.splitlines()
        line = position.get("line", -1)
        character = position.get("character", -1)
        if line < 0 or line >= len(lines):
            return None
        start = character
        end = character
        while start > 0 and (lines[line][start - 1].isalnum() or lines[line][start - 1] == "_"):
            start -= 1
        while end < len(lines[line]) and (lines[line][end].isalnum() or lines[line][end] == "_"):
            end += 1
        return {"range": {"start": {"line": line, "character": start},
                          "end": {"line": line, "character": end}},
                "placeholder": word}

    def _document_symbols(self, source):
        symbols = []
        for item in self._declarations(source):
            line = item["line"]
            character = item["character"]
            symbols.append({
                "name": item["name"], "kind": item["kind"],
                "range": {"start": {"line": line, "character": character},
                          "end": {"line": line, "character": character + len(item["name"])}},
                "selectionRange": {"start": {"line": line, "character": character},
                                   "end": {"line": line, "character": character + len(item["name"])}},
            })
        return symbols

    def _handle(self, message):
        method = message.get("method")
        params = message.get("params") or {}
        request_id = message.get("id")
        if method == "initialize":
            folders = params.get("workspaceFolders") or []
            root_uri = params.get("rootUri") or (folders[0].get("uri") if folders else None)
            if root_uri:
                root_path = self._uri_to_path(root_uri)
                if root_path is not None:
                    self.root_path = root_path.resolve()
            result = {
                "capabilities": {
                    "textDocumentSync": 1,
                    "completionProvider": {"resolveProvider": False, "triggerCharacters": ["."]},
                    "hoverProvider": True,
                    "definitionProvider": True,
                    "documentSymbolProvider": True,
                    "documentFormattingProvider": True,
                    "referencesProvider": True,
                    "renameProvider": {"prepareProvider": True},
                    "signatureHelpProvider": {"triggerCharacters": ["(", ","]},
                },
                "serverInfo": {"name": "ASHZ Language Server", "version": "0.17.0"},
            }
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "initialized":
            return
        elif method == "textDocument/didOpen":
            doc = params.get("textDocument", {})
            uri, source = doc.get("uri"), doc.get("text", "")
            if uri:
                self.documents[uri] = source
                self._publish(uri)
        elif method == "textDocument/didChange":
            doc = params.get("textDocument", {})
            uri = doc.get("uri")
            changes = params.get("contentChanges", [])
            if uri and changes:
                self.documents[uri] = changes[-1].get("text", self.documents.get(uri, ""))
                self._publish(uri)
        elif method == "textDocument/didClose":
            uri = params.get("textDocument", {}).get("uri")
            if uri:
                self.documents.pop(uri, None)
                self._send({"jsonrpc": "2.0", "method": "textDocument/publishDiagnostics",
                            "params": {"uri": uri, "diagnostics": []}})
        elif method == "textDocument/completion":
            self._send({"jsonrpc": "2.0", "id": request_id, "result": self._completion()})
        elif method == "textDocument/hover":
            uri = params.get("textDocument", {}).get("uri")
            position = params.get("position", {})
            source = self.documents.get(uri, "")
            lines = source.splitlines()
            line = position.get("line", -1)
            character = position.get("character", -1)
            result = None
            if 0 <= line < len(lines) and 0 <= character <= len(lines[line]):
                text = lines[line]
                start = character
                end = character
                while start > 0 and (text[start - 1].isalnum() or text[start - 1] == "_"):
                    start -= 1
                while end < len(text) and (text[end].isalnum() or text[end] == "_"):
                    end += 1
                result = self._hover(text[start:end]) if start != end else None
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/definition":
            doc = params.get("textDocument", {})
            uri = doc.get("uri")
            result = self._definition(uri, self.documents.get(uri, ""),
                                      params.get("position", {}))
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/documentSymbol":
            uri = params.get("textDocument", {}).get("uri")
            result = self._document_symbols(self.documents.get(uri, ""))
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/signatureHelp":
            uri = params.get("textDocument", {}).get("uri")
            result = self._signature_help(self.documents.get(uri, ""),
                                          params.get("position", {}))
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/prepareRename":
            uri = params.get("textDocument", {}).get("uri")
            source = self.documents.get(uri, "")
            result = self._prepare_rename(source, params.get("position", {}))
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/rename":
            uri = params.get("textDocument", {}).get("uri")
            source = self.documents.get(uri, "")
            position = params.get("position", {})
            new_name = params.get("newName", "")
            result = self._rename(uri, source, position, new_name)
            # Imported symbols are resolved to one declaration. Rename only
            # that module's lexical binding and unresolved call sites in the
            # requesting document; never sweep unrelated same-named imports.
            target = self._definition(uri, source, position)
            target_uri = target.get("uri") if target else None
            word = self._word_at(source, position)
            if target_uri and target_uri != uri and word and isinstance(new_name, str):
                import re
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", new_name):
                    result = {"changes": {}}
                else:
                    result = None
            if (result is not None and target_uri and target_uri != uri
                    and word and isinstance(new_name, str)):
                imported_documents = self._imported_documents(uri, source)
                target_source = next(
                    (text for imported_uri, text in imported_documents
                     if imported_uri == target_uri), None
                )
                if target_source is not None:
                    declaration = target.get("range", {}).get("start", {})
                    target_locations = self._resolved_occurrences(
                        target_source, declaration
                    )
                    if target_locations:
                        target_edits = [{
                            "range": {
                                "start": {"line": line, "character": character},
                                "end": {"line": line, "character": character + len(word)},
                            },
                            "newText": new_name,
                        } for line, character in target_locations]
                        result["changes"][target_uri] = target_edits
                    try:
                        local_tokens = Lexer(source).scan_tokens()
                    except ASHZError:
                        local_tokens = []
                    local_bound = set(self._resolved_occurrences(source, position) or [])
                    caller_edits = []
                    for token in local_tokens:
                        if token.type != TokenType.IDENTIFIER or token.lexeme != word:
                            continue
                        key = (token.line - 1, token.column - 1)
                        if key in local_bound:
                            continue
                        caller_edits.append({
                            "range": {
                                "start": {"line": key[0], "character": key[1]},
                                "end": {"line": key[0], "character": key[1] + len(word)},
                            },
                            "newText": new_name,
                        })
                    if caller_edits:
                        result["changes"][uri] = caller_edits
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/references":
            uri = params.get("textDocument", {}).get("uri")
            source = self.documents.get(uri, "")
            position = params.get("position", {})
            include_declaration = (params.get("context") or {}).get("includeDeclaration", True)
            result = self._references(source, position, include_declaration)
            for item in result:
                item["uri"] = uri
            word = self._word_at(source, position)
            if word:
                imported_documents = self._imported_documents(uri, source)
                # Resolve the selected imported symbol to one declaration first.
                # Do not merge every same-named identifier from every imported
                # file: that would report unrelated declarations as references.
                target = self._definition(uri, source, position)
                target_uri = target.get("uri") if target else None
                if target_uri and target_uri != uri:
                    target_source = next(
                        (text for imported_uri, text in imported_documents
                         if imported_uri == target_uri), None
                    )
                    if target_source is not None:
                        declaration = target.get("range", {}).get("start", {})
                        target_locations = self._resolved_occurrences(
                            target_source, declaration
                        )
                        if target_locations:
                            if not include_declaration:
                                target_locations = target_locations[1:]
                            for line, character in target_locations:
                                result.append({"uri": target_uri, "range": {
                                    "start": {"line": line, "character": character},
                                    "end": {"line": line, "character": character + len(word)},
                                }})
                    # The importing document's matching call sites are the
                    # unresolved occurrences of this imported symbol. Avoid
                    # reporting identifiers already bound to local variables.
                    try:
                        local_tokens = Lexer(source).scan_tokens()
                    except ASHZError:
                        local_tokens = []
                    local_bound = set(self._resolved_occurrences(source, position) or [])
                    for token in local_tokens:
                        if token.type != TokenType.IDENTIFIER or token.lexeme != word:
                            continue
                        key = (token.line - 1, token.column - 1)
                        if key in local_bound:
                            continue
                        result.append({"uri": uri, "range": {
                            "start": {"line": key[0], "character": key[1]},
                            "end": {"line": key[0], "character": key[1] + len(word)},
                        }})
            self._send({"jsonrpc": "2.0", "id": request_id, "result": result})
        elif method == "textDocument/formatting":
            uri = params.get("textDocument", {}).get("uri")
            source = self.documents.get(uri, "")
            options = params.get("options", {})
            tab_size = options.get("tabSize", 4)
            insert_spaces = options.get("insertSpaces", True)
            if not isinstance(tab_size, int) or isinstance(tab_size, bool) or not 1 <= tab_size <= 16:
                tab_size = 4
            indent = " " * tab_size if insert_spaces else "\t"
            try:
                formatted = Formatter(indent=indent).format_source(source)
                edits = [] if formatted == source else [{
                    "range": {
                        "start": {"line": 0, "character": 0},
                        "end": {"line": len(source.splitlines()), "character": 0},
                    },
                    "newText": formatted,
                }]
            except ASHZError:
                edits = []
            self._send({"jsonrpc": "2.0", "id": request_id, "result": edits})
        elif method == "exit":
            return False
        elif request_id is not None:
            self._send({"jsonrpc": "2.0", "id": request_id,
                        "error": {"code": -32601, "message": f"Method not found: {method}"}})
        return True

    def serve(self):
        while True:
            message = self._read()
            if message is None:
                return 0
            if not self._handle(message):
                return 0


def main():
    return ASHZLanguageServer().serve()
