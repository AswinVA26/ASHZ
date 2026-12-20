"""Stack-based bytecode compiler and virtual machine for ASHZ."""
from dataclasses import dataclass
import json
import math
import time
from pathlib import Path

from .ast_nodes import (
    Assign, Binary, Block, Call, ExpressionStatement, For, Function, If,
    Import, Index, IndexAssign, Let, ListLiteral, Literal, Logical, MapLiteral,
    Return, Show, Unary, Variable, While,
)
from .errors import RuntimeAshError
from .tokens import TokenType


@dataclass(frozen=True)
class Instruction:
    opcode: str
    operand: object = None


@dataclass
class VMFunction:
    name: str
    params: list
    param_types: list
    return_type: object
    entry: int
    closure: list
    type_closure: list


@dataclass
class NativeFunction:
    name: str
    arity: int
    callback: object


class BytecodeCompiler:
    """Compile ASHZ statements and expressions to stack bytecode."""
    def compile(self, statements, module_dir=None):
        self.code = []
        self.module_root = Path(module_dir or Path.cwd()).resolve()
        self.module_dirs = [self.module_root]
        self.imported_modules = set()
        self.active_modules = []
        for statement in statements:
            self._statement(statement)
        self._emit("HALT")
        return self.code

    def _import_module(self, statement):
        requested = Path(statement.path.literal)
        line = statement.path.line
        if requested.is_absolute():
            raise RuntimeAshError(f"Imports must use relative paths at line {line}.")
        candidate = (self.module_dirs[-1] / requested).resolve()
        try:
            candidate.relative_to(self.module_root)
        except ValueError:
            raise RuntimeAshError(f"Import path escapes the project directory at line {line}.")
        if candidate.suffix != ".ashz":
            raise RuntimeAshError(f"ASHZ modules must use the .ashz extension at line {line}.")
        if not candidate.is_file():
            raise RuntimeAshError(f"Module not found: {requested} at line {line}.")
        if candidate in self.active_modules:
            chain = " -> ".join(p.name for p in self.active_modules + [candidate])
            raise RuntimeAshError(f"Cyclic module import: {chain}.")
        if candidate in self.imported_modules:
            return
        from .lexer import Lexer
        from .parser import Parser
        try:
            source = candidate.read_text(encoding="utf-8")
            statements = Parser(Lexer(source).scan_tokens()).parse()
        except OSError as exc:
            raise RuntimeAshError(f"Could not read module {requested}: {exc}")
        self.active_modules.append(candidate)
        self.module_dirs.append(candidate.parent)
        try:
            for child in statements:
                self._statement(child)
            self.imported_modules.add(candidate)
        finally:
            self.module_dirs.pop()
            self.active_modules.pop()

    def _emit(self, opcode, operand=None):
        self.code.append(Instruction(opcode, operand))
        return len(self.code) - 1

    def _patch(self, index, target):
        self.code[index] = Instruction(self.code[index].opcode, target)

    def _statement(self, statement):
        if isinstance(statement, Import):
            self._import_module(statement)
        elif isinstance(statement, Let):
            self._expression(statement.initializer)
            self._emit("DEFINE", (statement.name.lexeme, statement.type_name.lexeme if statement.type_name else None))
        elif isinstance(statement, Function):
            skip = self._emit("JUMP", None)
            entry = len(self.code)
            for child in statement.body:
                self._statement(child)
            self._emit("CONST", None)
            self._emit("RETURN")
            self._patch(skip, len(self.code))
            param_types = [t.lexeme if t else None for t in (statement.param_types or [None] * len(statement.params))]
            return_type = statement.return_type.lexeme if statement.return_type else None
            self._emit("MAKE_FUNCTION", (statement.name.lexeme, [p.lexeme for p in statement.params], param_types, return_type, entry))
            self._emit("DEFINE", (statement.name.lexeme, None))
        elif isinstance(statement, Return):
            if statement.value is None:
                self._emit("CONST", None)
            else:
                self._expression(statement.value)
            self._emit("RETURN")
        elif isinstance(statement, Show):
            self._expression(statement.expression)
            self._emit("PRINT")
        elif isinstance(statement, ExpressionStatement):
            self._expression(statement.expression)
            self._emit("POP")
        elif isinstance(statement, Block):
            self._emit("ENTER_SCOPE")
            for child in statement.statements:
                self._statement(child)
            self._emit("EXIT_SCOPE")
        elif isinstance(statement, If):
            self._expression(statement.condition)
            jf = self._emit("JUMP_IF_FALSE", None)
            self._statement(statement.then_branch)
            if statement.else_branch is not None:
                je = self._emit("JUMP", None)
                self._patch(jf, len(self.code))
                self._statement(statement.else_branch)
                self._patch(je, len(self.code))
            else:
                self._patch(jf, len(self.code))
        elif isinstance(statement, While):
            start = len(self.code)
            self._expression(statement.condition)
            end = self._emit("JUMP_IF_FALSE", None)
            self._statement(statement.body)
            self._emit("JUMP", start)
            self._patch(end, len(self.code))
        elif isinstance(statement, For):
            self._emit("ENTER_SCOPE")
            self._expression(statement.iterable)
            self._emit("ITER_INIT")
            start = len(self.code)
            end = self._emit("ITER_NEXT", None)
            self._emit("DEFINE", statement.name.lexeme)
            self._statement(statement.body)
            self._emit("JUMP", start)
            self._patch(end, len(self.code))
            self._emit("EXIT_SCOPE")
        else:
            raise RuntimeAshError(f"The bytecode VM does not support {type(statement).__name__} statements.")

    def _expression(self, expression):
        if isinstance(expression, Literal):
            self._emit("CONST", expression.value)
        elif isinstance(expression, Variable):
            self._emit("LOAD", expression.name.lexeme)
        elif isinstance(expression, Assign):
            self._expression(expression.value)
            self._emit("DUP")
            self._emit("SET", expression.name.lexeme)
        elif isinstance(expression, Unary):
            self._expression(expression.right)
            self._emit("NEGATE" if expression.operator.type == TokenType.MINUS else "NOT")
        elif isinstance(expression, Logical):
            self._expression(expression.left)
            jump = self._emit("JUMP_IF_FALSE" if expression.operator.type == TokenType.AND else "JUMP_IF_TRUE", None)
            self._emit("POP")
            self._expression(expression.right)
            self._patch(jump, len(self.code))
        elif isinstance(expression, Binary):
            self._expression(expression.left)
            self._expression(expression.right)
            operations = {
                TokenType.PLUS: "ADD", TokenType.MINUS: "SUB", TokenType.STAR: "MUL",
                TokenType.SLASH: "DIV", TokenType.PERCENT: "MOD",
                TokenType.EQUAL_EQUAL: "EQ", TokenType.BANG_EQUAL: "NE",
                TokenType.GREATER: "GT", TokenType.GREATER_EQUAL: "GE",
                TokenType.LESS: "LT", TokenType.LESS_EQUAL: "LE",
            }
            opcode = operations.get(expression.operator.type)
            if opcode is None:
                raise RuntimeAshError("Unsupported binary operator in bytecode compiler.")
            self._emit(opcode, expression.operator.line)
        elif isinstance(expression, Call):
            self._expression(expression.callee)
            for arg in expression.arguments:
                self._expression(arg)
            self._emit("CALL", (len(expression.arguments), expression.paren.line))
        elif isinstance(expression, ListLiteral):
            for item in expression.elements: self._expression(item)
            self._emit("BUILD_ARRAY", len(expression.elements))
        elif isinstance(expression, MapLiteral):
            for key, value in expression.entries:
                self._expression(key)
                self._expression(value)
            self._emit("BUILD_MAP", len(expression.entries))
        elif isinstance(expression, Index):
            self._expression(expression.collection)
            self._expression(expression.index)
            self._emit("GET_INDEX", expression.bracket.line)
        elif isinstance(expression, IndexAssign):
            self._expression(expression.collection)
            self._expression(expression.index)
            self._expression(expression.value)
            self._emit("SET_INDEX", expression.bracket.line)
        else:
            raise RuntimeAshError(f"The bytecode VM does not support {type(expression).__name__} expressions.")


class BytecodeVM:
    def __init__(self):
        self.stack = []
        self.scopes = [{}]
        self.type_scopes = [{}]
        self._install_builtins()

    def _install_builtins(self):
        self.builtins = {
            "len": NativeFunction("len", 1, lambda x: len(x) if isinstance(x, (str, list, dict)) else self._bad("len() expects a string, array or map.")),
            "type": NativeFunction("type", 1, self._type_name),
            "str": NativeFunction("str", 1, self._stringify),
            "number": NativeFunction("number", 1, self._to_number),
            "clock": NativeFunction("clock", 0, lambda: time.time()),
            "keys": NativeFunction("keys", 1, lambda x: list(x.keys()) if isinstance(x, dict) else self._bad("keys() expects a map.")),
            "values": NativeFunction("values", 1, lambda x: list(x.values()) if isinstance(x, dict) else self._bad("values() expects a map.")),
            "has": NativeFunction("has", 2, lambda x, k: k in x if isinstance(x, dict) else self._bad("has() expects a map.")),
            "push": NativeFunction("push", 2, self._push),
            "pop": NativeFunction("pop", 1, self._array_pop),
            "contains": NativeFunction("contains", 2, self._contains),
            "upper": NativeFunction("upper", 1, lambda x: x.upper() if isinstance(x, str) else self._bad("upper() expects a string.")),
            "lower": NativeFunction("lower", 1, lambda x: x.lower() if isinstance(x, str) else self._bad("lower() expects a string.")),
            "trim": NativeFunction("trim", 1, lambda x: x.strip() if isinstance(x, str) else self._bad("trim() expects a string.")),
            "split": NativeFunction("split", 2, self._split),
            "join": NativeFunction("join", 2, self._join),
            "replace": NativeFunction("replace", 3, self._replace),
            "starts_with": NativeFunction("starts_with", 2, lambda x, y: x.startswith(y) if isinstance(x, str) and isinstance(y, str) else self._bad("starts_with() expects strings.")),
            "ends_with": NativeFunction("ends_with", 2, lambda x, y: x.endswith(y) if isinstance(x, str) and isinstance(y, str) else self._bad("ends_with() expects strings.")),
            "abs": NativeFunction("abs", 1, lambda x: abs(x) if self._is_number(x) else self._bad("abs() expects a number.")),
            "round": NativeFunction("round", 1, lambda x: round(x) if self._is_number(x) else self._bad("round() expects a number.")),
            "min": NativeFunction("min", 2, lambda x, y: min(x, y) if self._is_number(x) and self._is_number(y) else self._bad("min() expects numbers.")),
            "max": NativeFunction("max", 2, lambda x, y: max(x, y) if self._is_number(x) and self._is_number(y) else self._bad("max() expects numbers.")),
            "sqrt": NativeFunction("sqrt", 1, lambda x: math.sqrt(x) if self._is_number(x) and x >= 0 else self._bad("sqrt() expects a non-negative number.")),
            "json_parse": NativeFunction("json_parse", 1, self._json_parse),
            "json_stringify": NativeFunction("json_stringify", 1, lambda x: json.dumps(x, ensure_ascii=False, allow_nan=False)),
        }

    def run(self, code):
        self.stack = []
        self.scopes = [dict(self.builtins)]
        self.type_scopes = [{}]
        self.iterators = []
        self.frames = []
        self.code = code
        self.ip = 0
        while self.ip < len(code):
            ins = code[self.ip]
            self.ip += 1
            op, arg = ins.opcode, ins.operand
            if op == "HALT": break
            if op == "CONST": self.stack.append(arg)
            elif op == "DEFINE":
                name, expected = arg if isinstance(arg, tuple) else (arg, None)
                value = self._pop()
                self._check_type(name, value, expected, 0)
                self.scopes[-1][name] = value
                if expected: self.type_scopes[-1][name] = expected
            elif op == "LOAD": self.stack.append(self._get(arg))
            elif op == "SET": self._set(arg, self._pop())
            elif op == "ENTER_SCOPE":
                self.scopes.append({})
                self.type_scopes.append({})
            elif op == "EXIT_SCOPE":
                if len(self.scopes) > 1:
                    self.scopes.pop()
                    self.type_scopes.pop()
            elif op == "DUP":
                if not self.stack: raise RuntimeAshError("Bytecode stack underflow.")
                self.stack.append(self.stack[-1])
            elif op == "POP": self._pop()
            elif op == "PRINT": print(self._stringify(self._pop()))
            elif op == "JUMP": self.ip = arg
            elif op == "JUMP_IF_FALSE":
                if not self._truthy(self.stack[-1]): self.ip = arg
            elif op == "JUMP_IF_TRUE":
                if self._truthy(self.stack[-1]): self.ip = arg
            elif op == "MAKE_FUNCTION":
                name, params, param_types, return_type, entry = arg
                self.stack.append(VMFunction(name, params, param_types, return_type, entry, list(self.scopes), list(self.type_scopes)))
            elif op == "CALL": self._call(arg[0], arg[1])
            elif op == "RETURN":
                value = self._pop()
                if not self.frames: raise RuntimeAshError("return used outside a function.")
                frame = self.frames.pop()
                del self.stack[frame["stack_base"]:]
                self.scopes = frame["scopes"]
                self.type_scopes = frame["type_scopes"]
                self.iterators = frame["iterators"]
                self.ip = frame["ip"]
                expected = frame["return_type"]
                if expected:
                    self._check_type(frame["function_name"], value, expected, frame["line"])
                self.stack.append(value)
            elif op == "NEGATE":
                value = self._pop(); self._number(value, 0); self.stack.append(-value)
            elif op == "NOT": self.stack.append(not self._truthy(self._pop()))
            elif op == "BUILD_ARRAY": self.stack.append(self._take(arg))
            elif op == "BUILD_MAP":
                values = self._take(arg * 2); result = {}
                try:
                    for i in range(0, len(values), 2): result[values[i]] = values[i + 1]
                except TypeError: raise RuntimeAshError("Map keys must be hashable.")
                self.stack.append(result)
            elif op == "GET_INDEX":
                index, collection = self._pop(), self._pop()
                try:
                    if isinstance(collection, list):
                        self._integer_index(index, arg); self.stack.append(collection[index])
                    elif isinstance(collection, (str, dict)): self.stack.append(collection[index])
                    else: raise RuntimeAshError(f"Value is not indexable at line {arg}.")
                except IndexError: raise RuntimeAshError(f"Index out of range at line {arg}.")
                except KeyError: raise RuntimeAshError(f"Map key not found at line {arg}.")
                except TypeError: raise RuntimeAshError(f"Invalid index or map key at line {arg}.")
            elif op == "SET_INDEX":
                value, index, collection = self._pop(), self._pop(), self._pop()
                try:
                    if isinstance(collection, list):
                        self._integer_index(index, arg); collection[index] = value
                    elif isinstance(collection, dict): collection[index] = value
                    else: raise RuntimeAshError(f"Only arrays and maps support indexed assignment at line {arg}.")
                except IndexError: raise RuntimeAshError(f"Index out of range at line {arg}.")
                except TypeError: raise RuntimeAshError(f"Invalid index or map key at line {arg}.")
                self.stack.append(value)
            elif op == "ITER_INIT":
                value = self._pop()
                if isinstance(value, dict): value = list(value.keys())
                if not isinstance(value, (list, str)): raise RuntimeAshError("for-in expects an array, map or string.")
                self.iterators.append(iter(value))
            elif op == "ITER_NEXT":
                try: self.stack.append(next(self.iterators[-1]))
                except StopIteration:
                    self.iterators.pop(); self.ip = arg
            else:
                right, left = self._pop(), self._pop()
                self.stack.append(self._binary(op, left, right, arg))
        return {k: v for k, v in self.scopes[0].items() if k not in self.builtins}

    def _call(self, count, line):
        args = self._take(count)
        callee = self._pop()
        if isinstance(callee, NativeFunction):
            if len(args) != callee.arity:
                raise RuntimeAshError(f"{callee.name}() expected {callee.arity} arguments but got {len(args)} at line {line}.")
            try: self.stack.append(callee.callback(*args))
            except (ValueError, TypeError, OverflowError) as exc: raise RuntimeAshError(f"{callee.name}() failed: {exc}")
            return
        if not isinstance(callee, VMFunction):
            raise RuntimeAshError(f"Can only call functions at line {line}.")
        if len(args) != len(callee.params):
            raise RuntimeAshError(f"Function '{callee.name}' expected {len(callee.params)} arguments but got {len(args)} at line {line}.")
        local = dict(zip(callee.params, args))
        local_types = {}
        for name, value, expected in zip(callee.params, args, callee.param_types):
            if expected:
                self._check_type(name, value, expected, line)
                local_types[name] = expected
        self.frames.append({"ip": self.ip, "scopes": self.scopes, "type_scopes": self.type_scopes, "iterators": self.iterators, "stack_base": len(self.stack), "return_type": callee.return_type, "function_name": callee.name, "line": line})
        self.scopes = list(callee.closure) + [local]
        self.type_scopes = list(callee.type_closure) + [local_types]
        self.iterators = []
        self.ip = callee.entry

    def _get(self, name):
        for scope in reversed(self.scopes):
            if name in scope: return scope[name]
        raise RuntimeAshError(f"Undefined variable '{name}'.")

    def _set(self, name, value):
        for index in range(len(self.scopes) - 1, -1, -1):
            if name in self.scopes[index]:
                self._check_type(name, value, self.type_scopes[index].get(name), 0)
                self.scopes[index][name] = value
                return
        raise RuntimeAshError(f"Undefined variable '{name}'.")

    def _check_type(self, name, value, expected, line):
        if expected and expected != "any" and self._type_name(value) != expected:
            raise RuntimeAshError(f"'{name}' expects {expected}, got {self._type_name(value)} at line {line}.")

    def _pop(self):
        if not self.stack: raise RuntimeAshError("Bytecode stack underflow.")
        return self.stack.pop()

    def _take(self, count):
        if len(self.stack) < count: raise RuntimeAshError("Bytecode stack underflow.")
        values = self.stack[-count:] if count else []
        if count: del self.stack[-count:]
        return values

    def _bad(self, message): raise RuntimeAshError(message)
    def _integer_index(self, value, line):
        if not isinstance(value, int) or isinstance(value, bool):
            raise RuntimeAshError(f"Array index must be an integer at line {line}.")
    def _is_number(self, value): return isinstance(value, (int, float)) and not isinstance(value, bool)
    def _number(self, value, line):
        if not self._is_number(value): raise RuntimeAshError(f"Operand must be a number at line {line}.")
    def _truthy(self, value): return value is not None and value is not False
    def _stringify(self, value):
        if value is None: return "nil"
        if value is True: return "true"
        if value is False: return "false"
        if isinstance(value, list): return "[" + ", ".join(self._stringify(x) for x in value) + "]"
        if isinstance(value, dict): return "{" + ", ".join(self._stringify(k) + ": " + self._stringify(v) for k, v in value.items()) + "}"
        return str(value)
    def _type_name(self, value):
        if value is None: return "nil"
        if isinstance(value, bool): return "boolean"
        if self._is_number(value): return "number"
        if isinstance(value, str): return "string"
        if isinstance(value, list): return "array"
        if isinstance(value, dict): return "map"
        if isinstance(value, (VMFunction, NativeFunction)): return "function"
        return "unknown"
    def _to_number(self, value):
        if self._is_number(value): return value
        if isinstance(value, str):
            try: return float(value) if "." in value else int(value)
            except ValueError: raise RuntimeAshError(f"Cannot convert {value!r} to a number.")
        raise RuntimeAshError("number() expects a number or numeric string.")
    def _push(self, value, item):
        if not isinstance(value, list): return self._bad("push() expects an array.")
        value.append(item); return len(value)
    def _array_pop(self, value):
        if not isinstance(value, list) or not value: return self._bad("pop() expects a non-empty array.")
        return value.pop()
    def _contains(self, value, item):
        if isinstance(value, (list, str)): return item in value
        if isinstance(value, dict):
            try: return item in value
            except TypeError: return False
        return self._bad("contains() expects an array, map or string.")
    def _split(self, value, separator):
        if not isinstance(value, str) or not isinstance(separator, str) or not separator: return self._bad("split() expects a string and non-empty separator.")
        return value.split(separator)
    def _join(self, separator, values):
        if not isinstance(separator, str) or not isinstance(values, list) or not all(isinstance(x, str) for x in values): return self._bad("join() expects a string and an array of strings.")
        return separator.join(values)
    def _replace(self, value, old, new):
        if not all(isinstance(x, str) for x in (value, old, new)): return self._bad("replace() expects three strings.")
        return value.replace(old, new)
    def _json_parse(self, value):
        if not isinstance(value, str): return self._bad("json_parse() expects a string.")
        try: return json.loads(value)
        except (ValueError, TypeError) as exc: raise RuntimeAshError(f"json_parse() received invalid JSON: {exc}")
    def _binary(self, op, left, right, line):
        if op == "ADD":
            if self._is_number(left) and self._is_number(right): return left + right
            if isinstance(left, str) or isinstance(right, str): return self._stringify(left) + self._stringify(right)
            if isinstance(left, list) and isinstance(right, list): return left + right
            raise RuntimeAshError(f"Invalid '+' operands at line {line}.")
        if op in ("SUB", "MUL", "DIV", "MOD", "GT", "GE", "LT", "LE"):
            self._number(left, line); self._number(right, line)
            if op == "SUB": return left - right
            if op == "MUL": return left * right
            if op in ("DIV", "MOD") and right == 0: raise RuntimeAshError(f"Division by zero at line {line}.")
            if op == "DIV": return left / right
            if op == "MOD": return left % right
            if op == "GT": return left > right
            if op == "GE": return left >= right
            if op == "LT": return left < right
            return left <= right
        if op == "EQ": return left == right
        if op == "NE": return left != right
        raise RuntimeAshError(f"Unknown bytecode instruction '{op}'.")

def disassemble(code):
    """Return a readable, stable listing of bytecode instructions."""
    lines = []
    width = max(1, len(str(max(0, len(code) - 1))))
    for index, instruction in enumerate(code):
        operand = "" if instruction.operand is None else " " + repr(instruction.operand)
        lines.append(f"{index:0{width}d}  {instruction.opcode}{operand}")
    return "\\n".join(lines)
