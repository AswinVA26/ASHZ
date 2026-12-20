"""Minimal stdio-based Language Server Protocol support for ASHZ."""
import json
import sys

from .errors import ASHZError
from .lexer import Lexer
from .parser import Parser
from .type_checker import TypeChecker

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

    def _handle(self, message):
        method = message.get("method")
        params = message.get("params") or {}
        request_id = message.get("id")
        if method == "initialize":
            result = {
                "capabilities": {
                    "textDocumentSync": 1,
                    "completionProvider": {"resolveProvider": False, "triggerCharacters": ["."]},
                    "hoverProvider": True,
                },
                "serverInfo": {"name": "ASHZ Language Server", "version": "0.16.0"},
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
        elif method == "shutdown":
            self._send({"jsonrpc": "2.0", "id": request_id, "result": None})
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
