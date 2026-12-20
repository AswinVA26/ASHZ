"""Lightweight static type checker for ASHZ source ASTs.

The checker validates declared types and catches straightforward type errors
before execution. Dynamic values and unresolved imported symbols remain 'any'.
"""
from .ast_nodes import *
from .errors import ASHZError


class TypeCheckError(ASHZError):
    def __init__(self, message, line=None, column=None):
        super().__init__(message)
        self.line = line
        self.column = column


ANY = "any"
BUILTINS = {
    "len", "type", "str", "number", "clock", "serve", "json_parse",
    "json_stringify", "keys", "values", "has", "push", "pop", "contains",
    "upper", "lower", "trim", "split", "join", "replace", "starts_with",
    "ends_with", "abs", "round", "min", "max", "sqrt",
}


def _token_location(token):
    return (getattr(token, "line", None), getattr(token, "column", None))


class TypeChecker:
    def __init__(self):
        self.scopes = [{}]
        self.functions = {}
        self.return_types = []
        self.inferred_returns = []

    def check(self, statements):
        # Register top-level function signatures first, enabling forward calls.
        for statement in statements:
            if isinstance(statement, Function):
                self.functions[statement.name.lexeme] = (
                    [t.lexeme if t else ANY for t in (statement.param_types or [None] * len(statement.params))],
                    statement.return_type.lexeme if statement.return_type else ANY,
                )
        self._statements(statements)

        # Resolve forward function dependencies to a fixed point. The first
        # pass preserves the existing source-order checks; later passes update
        # only function signatures, then top-level expressions are rechecked.
        functions = [item for item in statements if isinstance(item, Function)]
        for _ in range(len(functions) + 1):
            before = dict(self.functions)
            for function in functions:
                self._statement(function)
            if self.functions == before:
                break

        # Recheck non-function statements so calls appearing before a function
        # declaration benefit from the now-resolved signature as well.
        self.scopes = [{}]
        self._statements([item for item in statements if not isinstance(item, Function)])
        return True

    def _error(self, message, token=None):
        line, column = _token_location(token) if token is not None else (None, None)
        raise TypeCheckError(message, line, column)

    def _define(self, name, type_name):
        self.scopes[-1][name] = type_name

    def _lookup(self, token):
        for scope in reversed(self.scopes):
            if token.lexeme in scope:
                return scope[token.lexeme]
        if token.lexeme in BUILTINS or token.lexeme in self.functions:
            return "function"
        self._error(f"Undefined variable '{token.lexeme}' during static type checking.", token)
        return ANY

    def _statements(self, statements):
        for statement in statements:
            self._statement(statement)

    def _statement(self, node):
        if isinstance(node, Import):
            return
        if isinstance(node, Let):
            actual = self._expr(node.initializer)
            expected = node.type_name.lexeme if node.type_name else actual
            if node.type_name and not self._compatible(actual, expected):
                self._error(f"Variable '{node.name.lexeme}' is declared {expected} but initialized with {actual}.", node.type_name)
            self._define(node.name.lexeme, expected)
            return
        if isinstance(node, Function):
            signature = self.functions.get(node.name.lexeme, ([], ANY))
            self._define(node.name.lexeme, "function")
            self.scopes.append({})
            for index, param in enumerate(node.params):
                self._define(param.lexeme, signature[0][index])
            self.return_types.append(signature[1])
            self.inferred_returns.append([])
            self._statements(node.body)
            observed_returns = self.inferred_returns.pop()
            if signature[1] == ANY and observed_returns:
                inferred = observed_returns[0]
                if any(item != inferred for item in observed_returns[1:]):
                    inferred = ANY
                self.functions[node.name.lexeme] = (signature[0], inferred)
            if signature[1] not in (ANY, "nil") and not self._always_returns(node.body):
                self._error(
                    f"Function '{node.name.lexeme}' declares return type {signature[1]} "
                    "but does not return a value on every path.",
                    node.name,
                )
            self.return_types.pop()
            self.scopes.pop()
            return
        if isinstance(node, Show):
            self._expr(node.expression)
            return
        if isinstance(node, ExpressionStatement):
            self._expr(node.expression)
            return
        if isinstance(node, Return):
            actual = "nil" if node.value is None else self._expr(node.value)
            if not self.return_types:
                self._error("Return statement is only valid inside a function.", node.keyword)
            expected = self.return_types[-1]
            if self.inferred_returns:
                self.inferred_returns[-1].append(actual)
            if expected != ANY and not self._compatible(actual, expected):
                self._error(f"Function return type is {expected}, but returned value is {actual}.", node.keyword)
            return
        if isinstance(node, Block):
            self.scopes.append({})
            self._statements(node.statements)
            self.scopes.pop()
            return
        if isinstance(node, If):
            self._expr(node.condition)
            self._statement(node.then_branch)
            if node.else_branch is not None:
                self._statement(node.else_branch)
            return
        if isinstance(node, While):
            self._expr(node.condition)
            self._statement(node.body)
            return
        if isinstance(node, For):
            iterable_type = self._expr(node.iterable)
            if iterable_type.startswith("array<"):
                element_type = self._array_element_type(iterable_type)
            elif iterable_type.startswith("map<"):
                element_type = self._map_parts(iterable_type)[0]
            else:
                element_type = {"array": ANY, "string": "string", "map": "string"}.get(iterable_type)
            if element_type is None and iterable_type != ANY:
                self._error(f"Cannot iterate over a value of type {iterable_type}.", node.name)
            self.scopes.append({})
            self._define(node.name.lexeme, element_type or ANY)
            self._statement(node.body)
            self.scopes.pop()
            return

    @staticmethod
    def _always_returns(statements):
        """Return whether a statement sequence guarantees a return."""
        for statement in statements:
            if isinstance(statement, Return):
                return True
            if isinstance(statement, Block):
                if TypeChecker._always_returns(statement.statements):
                    return True
            if isinstance(statement, If):
                if (
                    statement.else_branch is not None
                    and TypeChecker._statement_always_returns(statement.then_branch)
                    and TypeChecker._statement_always_returns(statement.else_branch)
                ):
                    return True
        return False

    @staticmethod
    def _statement_always_returns(statement):
        if isinstance(statement, Return):
            return True
        if isinstance(statement, Block):
            return TypeChecker._always_returns(statement.statements)
        if isinstance(statement, If):
            return (
                statement.else_branch is not None
                and TypeChecker._statement_always_returns(statement.then_branch)
                and TypeChecker._statement_always_returns(statement.else_branch)
            )
        return False

    @staticmethod
    def _array_element_type(type_name):
        if type_name.startswith("array<") and type_name.endswith(">"):
            return type_name[6:-1]
        return ANY

    @staticmethod
    def _map_parts(type_name):
        if type_name.startswith("map<") and type_name.endswith(">"):
            parts = type_name[4:-1].split(",", 1)
            if len(parts) == 2:
                return parts[0], parts[1]
        return ANY, ANY

    @staticmethod
    def _compatible(actual, expected):
        return (actual == expected or actual == ANY or expected == ANY
                or (expected == "array" and actual.startswith("array<"))
                or (expected == "map" and actual.startswith("map<")))

    def _expr(self, node):
        if isinstance(node, Literal):
            if node.value is None: return "nil"
            if isinstance(node.value, bool): return "boolean"
            if isinstance(node.value, (int, float)): return "number"
            if isinstance(node.value, str): return "string"
            return ANY
        if isinstance(node, Variable):
            return self._lookup(node.name)
        if isinstance(node, Assign):
            actual = self._expr(node.value)
            expected = self._lookup(node.name)
            if not self._compatible(actual, expected):
                self._error(f"Cannot assign {actual} to variable '{node.name.lexeme}' of type {expected}.", node.name)
            return expected
        if isinstance(node, Unary):
            operand = self._expr(node.right)
            if node.operator.lexeme == "-" and operand not in ("number", ANY):
                self._error(f"Unary '-' requires number, got {operand}.", node.operator)
            if node.operator.lexeme == "!" and operand not in ("boolean", ANY):
                self._error(f"Unary '!' requires boolean, got {operand}.", node.operator)
            return "number" if node.operator.lexeme == "-" else "boolean"
        if isinstance(node, (Binary, Logical)):
            left = self._expr(node.left)
            right = self._expr(node.right)
            op = node.operator.lexeme
            if isinstance(node, Logical):
                for value in (left, right):
                    if value not in ("boolean", ANY):
                        self._error(f"Logical operator '{op}' requires boolean operands, got {value}.", node.operator)
                return "boolean"
            if op in ("+", "-", "*", "/", "%"):
                if op == "+" and left == right == "string":
                    return "string"
                if op == "+" and left.startswith("array<") and right.startswith("array<"):
                    left_element = self._array_element_type(left)
                    right_element = self._array_element_type(right)
                    merged = left_element if left_element == right_element else ANY
                    return f"array<{merged}>"
                for value in (left, right):
                    if value not in ("number", ANY):
                        self._error(f"Operator '{op}' requires number operands, got {value}.", node.operator)
                return "number"
            if op in ("<", "<=", ">", ">="):
                if left != right and ANY not in (left, right):
                    self._error(f"Cannot compare {left} with {right} using '{op}'.", node.operator)
                if left not in ("number", "string", ANY):
                    self._error(f"Operator '{op}' does not support {left}.", node.operator)
                return "boolean"
            if op in ("==", "!="):
                return "boolean"
        if isinstance(node, Call):
            callee_name = node.callee.name.lexeme if isinstance(node.callee, Variable) else None
            if callee_name in self.functions:
                params, result = self.functions[callee_name]
                if len(node.arguments) != len(params):
                    self._error(f"Function '{callee_name}' expects {len(params)} arguments, got {len(node.arguments)}.", node.paren)
                for index, argument in enumerate(node.arguments):
                    actual = self._expr(argument)
                    expected = params[index]
                    if not self._compatible(actual, expected):
                        self._error(f"Argument {index + 1} to '{callee_name}' expects {expected}, got {actual}.", node.paren)
                return result
            if callee_name in {"push", "pop", "keys", "values", "has", "contains"}:
                counts = {"push": 2, "pop": 1, "keys": 1, "values": 1, "has": 2, "contains": 2}
                if len(node.arguments) != counts[callee_name]:
                    self._error(f"Built-in '{callee_name}' expects {counts[callee_name]} arguments, got {len(node.arguments)}.", node.paren)
                args = [self._expr(argument) for argument in node.arguments]
                collection = args[0]
                if callee_name in {"push", "pop"} and collection != ANY and collection != "array" and not collection.startswith("array<"):
                    self._error(f"Built-in '{callee_name}' requires an array, got {collection}.", node.paren)
                if callee_name in {"keys", "values"} and collection != ANY and collection != "map" and not collection.startswith("map<"):
                    self._error(f"Built-in '{callee_name}' requires a map, got {collection}.", node.paren)
                if callee_name == "push":
                    element = self._array_element_type(collection)
                    if collection.startswith("array<") and not self._compatible(args[1], element):
                        self._error(f"Built-in 'push' expects array element type {element}, got {args[1]}.", node.paren)
                    return "number"
                if callee_name == "pop":
                    return self._array_element_type(collection) if collection.startswith("array<") else ANY
                if callee_name in {"keys", "values"}:
                    if collection.startswith("map<"):
                        key_type, value_type = self._map_parts(collection)
                        return f"array<{key_type if callee_name == 'keys' else value_type}>"
                    return "array<any>"
                if callee_name in {"has", "contains"}:
                    if collection.startswith("map<"):
                        key_type, _ = self._map_parts(collection)
                        if not self._compatible(args[1], key_type):
                            self._error(f"Built-in '{callee_name}' expects map key type {key_type}, got {args[1]}.", node.paren)
                    elif collection.startswith("array<") and callee_name == "contains":
                        element = self._array_element_type(collection)
                        if not self._compatible(args[1], element):
                            self._error(f"Built-in 'contains' expects array element type {element}, got {args[1]}.", node.paren)
                    return "boolean"
            self._expr(node.callee)
            for argument in node.arguments:
                self._expr(argument)
            return ANY
        if isinstance(node, ListLiteral):
            element_types = [self._expr(value) for value in node.elements]
            if not element_types:
                return f"array<{ANY}>"
            element_type = element_types[0]
            if any(not self._compatible(value, element_type) for value in element_types[1:]):
                element_type = ANY
            return f"array<{element_type}>"
        if isinstance(node, MapLiteral):
            key_types = [self._expr(key) for key, _ in node.entries]
            value_types = [self._expr(value) for _, value in node.entries]
            if not key_types:
                return f"map<{ANY},{ANY}>"
            key_type, value_type = key_types[0], value_types[0]
            if any(item != key_type for item in key_types[1:]):
                key_type = ANY
            if any(item != value_type for item in value_types[1:]):
                value_type = ANY
            return f"map<{key_type},{value_type}>"
        if isinstance(node, (Index, IndexAssign)):
            collection = self._expr(node.collection)
            index_type = self._expr(node.index)
            value_type = self._expr(node.value) if isinstance(node, IndexAssign) else ANY
            if collection not in ("array", "map", "string", ANY) and not collection.startswith(("array<", "map<")):
                self._error(f"Indexing is not supported for {collection}.", node.bracket)
            if collection.startswith("map<"):
                key_type, map_value_type = self._map_parts(collection)
                if not self._compatible(index_type, key_type):
                    self._error(f"Map index expects key type {key_type}, got {index_type}.", node.bracket)
                if isinstance(node, IndexAssign) and not self._compatible(value_type, map_value_type):
                    self._error(f"Cannot assign {value_type} to map value of type {map_value_type}.", node.bracket)
                return map_value_type
            if collection.startswith("array<"):
                if index_type not in ("number", ANY):
                    self._error(f"Array index must be number, got {index_type}.", node.bracket)
                element_type = self._array_element_type(collection)
                if isinstance(node, IndexAssign) and not self._compatible(value_type, element_type):
                    self._error(f"Cannot assign {value_type} to array element of type {element_type}.", node.bracket)
                return element_type
            if collection == "array" and index_type not in ("number", ANY):
                self._error(f"Array index must be number, got {index_type}.", node.bracket)
            if collection == "string":
                if index_type not in ("number", ANY):
                    self._error(f"String index must be number, got {index_type}.", node.bracket)
                if isinstance(node, IndexAssign):
                    self._error("Strings do not support indexed assignment.", node.bracket)
                return "string"
            return ANY
        return ANY
