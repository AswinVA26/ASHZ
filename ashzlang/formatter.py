"""Canonical source formatter for ASHZ.

Comments are not yet represented in the AST, so formatting refuses files
containing line comments rather than silently deleting them.
"""
import json

from .errors import ASHZError
from .ast_nodes import (
    Assign, Binary, Block, Call, ExpressionStatement, For, Function, If,
    Import, Index, IndexAssign, Let, ListLiteral, Literal, Logical, MapLiteral,
    Return, Show, Unary, Variable, While,
)
from .lexer import Lexer
from .parser import Parser


class FormatError(ASHZError):
    pass


class Formatter:
    def __init__(self, indent="    "):
        self.indent = indent

    def format_source(self, source):
        if re.search(r"(?m)^\s*//|(?<!:)//", source):
            raise FormatError("Formatting files with // comments is not supported yet; remove comments or leave the file unchanged.")
        statements = Parser(Lexer(source).scan_tokens()).parse()
        rendered = self._statements(statements, 0)
        return rendered + ("\n" if rendered else "")

    @staticmethod
    def _has_line_comment(source):
        in_string = False
        escaped = False
        i = 0
        while i < len(source):
            char = source[i]
            if in_string:
                if escaped:
                    escaped = False
                elif char == "\\\\":
                    escaped = True
                elif char == '"':
                    in_string = False
            elif char == '"':
                in_string = True
            elif char == "/" and i + 1 < len(source) and source[i + 1] == "/":
                return True
            i += 1
        return False

    def _statements(self, statements, level):
        return "\n".join(self._statement(node, level) for node in statements)

    def _pad(self, level):
        return self.indent * level

    def _block(self, statements, level):
        if not statements:
            return "{}"
        return "{\n" + self._statements(statements, level + 1) + "\n" + self._pad(level) + "}"

    def _statement(self, node, level):
        p = self._pad(level)
        if isinstance(node, Import):
            return p + "import " + json.dumps(node.path.literal, ensure_ascii=False) + ";"
        if isinstance(node, Let):
            annotation = ": " + node.type_name.lexeme if node.type_name else ""
            return p + f"let {node.name.lexeme}{annotation} = {self._expr(node.initializer)};"
        if isinstance(node, Function):
            params = []
            for i, param in enumerate(node.params):
                annotation = node.param_types[i].lexeme if node.param_types and node.param_types[i] else None
                params.append(param.lexeme + (": " + annotation if annotation else ""))
            result = ": " + node.return_type.lexeme if node.return_type else ""
            return p + f"fun {node.name.lexeme}({', '.join(params)}){result} " + self._block(node.body, level)
        if isinstance(node, Show):
            return p + "show " + self._expr(node.expression) + ";"
        if isinstance(node, Return):
            return p + "return" + (" " + self._expr(node.value) if node.value is not None else "") + ";"
        if isinstance(node, ExpressionStatement):
            return p + self._expr(node.expression) + ";"
        if isinstance(node, Block):
            return p + self._block(node.statements, level)
        if isinstance(node, If):
            result = p + f"if ({self._expr(node.condition)}) " + self._body(node.then_branch, level)
            if node.else_branch is not None:
                result += " else " + self._body(node.else_branch, level)
            return result
        if isinstance(node, While):
            return p + f"while ({self._expr(node.condition)}) " + self._body(node.body, level)
        if isinstance(node, For):
            return p + f"for ({node.name.lexeme} in {self._expr(node.iterable)}) " + self._body(node.body, level)
        raise FormatError(f"Unsupported statement node: {type(node).__name__}")

    def _body(self, node, level):
        if isinstance(node, Block):
            return self._block(node.statements, level)
        return "\n" + self._statement(node, level + 1)

    def _expr(self, node):
        if isinstance(node, Literal):
            if node.value is None: return "nil"
            if node.value is True: return "true"
            if node.value is False: return "false"
            if isinstance(node.value, str): return json.dumps(node.value, ensure_ascii=False)
            return repr(node.value)
        if isinstance(node, Variable): return node.name.lexeme
        if isinstance(node, Assign): return f"({node.name.lexeme} = {self._expr(node.value)})"
        if isinstance(node, Unary): return f"({node.operator.lexeme}{self._expr(node.right)})"
        if isinstance(node, (Binary, Logical)): return f"({self._expr(node.left)} {node.operator.lexeme} {self._expr(node.right)})"
        if isinstance(node, Call): return f"{self._expr(node.callee)}({', '.join(self._expr(a) for a in node.arguments)})"
        if isinstance(node, ListLiteral): return "[" + ", ".join(self._expr(v) for v in node.elements) + "]"
        if isinstance(node, MapLiteral): return "{" + ", ".join(f"{self._expr(k)}: {self._expr(v)}" for k, v in node.entries) + "}"
        if isinstance(node, Index): return f"{self._expr(node.collection)}[{self._expr(node.index)}]"
        if isinstance(node, IndexAssign): return f"({self._expr(node.collection)}[{self._expr(node.index)}] = {self._expr(node.value)})"
        raise FormatError(f"Unsupported expression node: {type(node).__name__}")
