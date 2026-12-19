"""Stack-based bytecode compiler and virtual machine for ASHZ."""
from dataclasses import dataclass

from .ast_nodes import (
    Assign, Binary, Block, ExpressionStatement, For, If, Index, IndexAssign,
    Let, ListLiteral, Literal, Logical, MapLiteral, Show, Unary, Variable, While,
)
from .errors import RuntimeAshError
from .tokens import TokenType


@dataclass(frozen=True)
class Instruction:
    opcode: str
    operand: object = None


class BytecodeCompiler:
    """Compile the supported statement and collection subset into bytecode."""
    def compile(self, statements):
        self.code = []
        for statement in statements:
            self._statement(statement)
        self.code.append(Instruction("HALT"))
        return self.code

    def _emit(self, opcode, operand=None):
        self.code.append(Instruction(opcode, operand))
        return len(self.code) - 1

    def _patch(self, index, target):
        old = self.code[index]
        self.code[index] = Instruction(old.opcode, target)

    def _statement(self, statement):
        if isinstance(statement, Let):
            if statement.type_name is not None:
                raise RuntimeAshError("The bytecode VM does not yet support typed declarations.")
            self._expression(statement.initializer)
            self._emit("DEFINE", statement.name.lexeme)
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
            jump_false = self._emit("JUMP_IF_FALSE", None)
            self._statement(statement.then_branch)
            if statement.else_branch is not None:
                jump_end = self._emit("JUMP", None)
                self._patch(jump_false, len(self.code))
                self._statement(statement.else_branch)
                self._patch(jump_end, len(self.code))
            else:
                self._patch(jump_false, len(self.code))
        elif isinstance(statement, While):
            start = len(self.code)
            self._expression(statement.condition)
            exit_jump = self._emit("JUMP_IF_FALSE", None)
            self._statement(statement.body)
            self._emit("JUMP", start)
            self._patch(exit_jump, len(self.code))
        elif isinstance(statement, For):
            self._emit("ENTER_SCOPE")
            self._expression(statement.iterable)
            self._emit("ITER_INIT")
            start = len(self.code)
            next_item = self._emit("ITER_NEXT", None)
            self._emit("DEFINE", statement.name.lexeme)
            self._statement(statement.body)
            self._emit("JUMP", start)
            self._patch(next_item, len(self.code))
            self._emit("EXIT_SCOPE")
        else:
            raise RuntimeAshError(
                f"The bytecode VM does not yet support {type(statement).__name__} statements."
            )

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
            if expression.operator.type == TokenType.OR:
                self._emit("POP")
            self._expression(expression.right)
            self._patch(jump, len(self.code))
        elif isinstance(expression, Binary):
            self._expression(expression.left)
            self._expression(expression.right)
            operations = {
                TokenType.PLUS: "ADD", TokenType.MINUS: "SUB",
                TokenType.STAR: "MUL", TokenType.SLASH: "DIV",
                TokenType.PERCENT: "MOD", TokenType.EQUAL_EQUAL: "EQ",
                TokenType.BANG_EQUAL: "NE", TokenType.GREATER: "GT",
                TokenType.GREATER_EQUAL: "GE", TokenType.LESS: "LT",
                TokenType.LESS_EQUAL: "LE",
            }
            opcode = operations.get(expression.operator.type)
            if opcode is None:
                raise RuntimeAshError("Unsupported binary operator in bytecode compiler.")
            self._emit(opcode, expression.operator.line)
        elif isinstance(expression, ListLiteral):
            for item in expression.elements:
                self._expression(item)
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
            raise RuntimeAshError(
                f"The bytecode VM does not yet support {type(expression).__name__} expressions."
            )


class BytecodeVM:
    def __init__(self):
        self.stack = []
        self.scopes = [{}]

    def run(self, code):
        self.stack = []
        self.scopes = [{}]
        iterators = []
        ip = 0
        while ip < len(code):
            instruction = code[ip]
            op, arg = instruction.opcode, instruction.operand
            ip += 1
            if op == "HALT":
                break
            if op == "CONST":
                self.stack.append(arg)
            elif op == "DEFINE":
                self.scopes[-1][arg] = self._pop()
            elif op == "LOAD":
                self.stack.append(self._get(arg))
            elif op == "SET":
                self._set(arg, self._pop())
            elif op == "ENTER_SCOPE":
                self.scopes.append({})
            elif op == "EXIT_SCOPE":
                if len(self.scopes) > 1:
                    self.scopes.pop()
            elif op == "DUP":
                if not self.stack: raise RuntimeAshError("Bytecode stack underflow.")
                self.stack.append(self.stack[-1])
            elif op == "POP":
                self._pop()
            elif op == "PRINT":
                print(self._stringify(self._pop()))
            elif op == "JUMP":
                ip = arg
            elif op == "JUMP_IF_FALSE":
                if not self._truthy(self.stack[-1]): ip = arg
            elif op == "JUMP_IF_TRUE":
                if self._truthy(self.stack[-1]): ip = arg
            elif op == "NEGATE":
                value = self._pop()
                self._number(value, 0)
                self.stack.append(-value)
            elif op == "NOT":
                self.stack.append(not self._truthy(self._pop()))
            elif op == "BUILD_ARRAY":
                values = self._take(arg)
                self.stack.append(values)
            elif op == "BUILD_MAP":
                values = self._take(arg * 2)
                result = {}
                try:
                    for i in range(0, len(values), 2): result[values[i]] = values[i + 1]
                except TypeError:
                    raise RuntimeAshError("Map keys must be hashable.")
                self.stack.append(result)
            elif op == "GET_INDEX":
                index, collection = self._pop(), self._pop()
                try:
                    if isinstance(collection, list):
                        self._integer_index(index, arg)
                        self.stack.append(collection[index])
                    elif isinstance(collection, (str, dict)):
                        self.stack.append(collection[index])
                    else:
                        raise RuntimeAshError(f"Value is not indexable at line {arg}.")
                except IndexError:
                    raise RuntimeAshError(f"Index out of range at line {arg}.")
                except KeyError:
                    raise RuntimeAshError(f"Map key not found at line {arg}.")
                except TypeError:
                    raise RuntimeAshError(f"Invalid index or map key at line {arg}.")
            elif op == "SET_INDEX":
                value, index, collection = self._pop(), self._pop(), self._pop()
                try:
                    if isinstance(collection, list):
                        self._integer_index(index, arg)
                        collection[index] = value
                    elif isinstance(collection, dict):
                        collection[index] = value
                    else:
                        raise RuntimeAshError(f"Only arrays and maps support indexed assignment at line {arg}.")
                except IndexError:
                    raise RuntimeAshError(f"Index out of range at line {arg}.")
                except TypeError:
                    raise RuntimeAshError(f"Invalid index or map key at line {arg}.")
                self.stack.append(value)
            elif op == "ITER_INIT":
                value = self._pop()
                if isinstance(value, dict): value = list(value.keys())
                if not isinstance(value, (list, str)):
                    raise RuntimeAshError("for-in expects an array, map or string.")
                iterators.append(iter(value))
            elif op == "ITER_NEXT":
                try:
                    self.stack.append(next(iterators[-1]))
                except StopIteration:
                    iterators.pop()
                    ip = arg
            else:
                right, left = self._pop(), self._pop()
                self.stack.append(self._binary(op, left, right, arg))
        return dict(self.scopes[0])

    def _get(self, name):
        for scope in reversed(self.scopes):
            if name in scope: return scope[name]
        raise RuntimeAshError(f"Undefined variable '{name}'.")

    def _set(self, name, value):
        for scope in reversed(self.scopes):
            if name in scope:
                scope[name] = value
                return
        raise RuntimeAshError(f"Undefined variable '{name}'.")

    def _pop(self):
        if not self.stack: raise RuntimeAshError("Bytecode stack underflow.")
        return self.stack.pop()

    def _take(self, count):
        if len(self.stack) < count: raise RuntimeAshError("Bytecode stack underflow.")
        values = self.stack[-count:] if count else []
        if count: del self.stack[-count:]
        return values

    def _integer_index(self, value, line):
        if not isinstance(value, int) or isinstance(value, bool):
            raise RuntimeAshError(f"Array index must be an integer at line {line}.")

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

    def _is_number(self, value):
        return isinstance(value, (int, float)) and not isinstance(value, bool)

    def _number(self, value, line):
        if not self._is_number(value):
            raise RuntimeAshError(f"Operand must be a number at line {line}.")

    def _truthy(self, value):
        return value is not None and value is not False

    def _stringify(self, value):
        if value is None: return "nil"
        if value is True: return "true"
        if value is False: return "false"
        if isinstance(value, list): return "[" + ", ".join(self._stringify(x) for x in value) + "]"
        if isinstance(value, dict): return "{" + ", ".join(self._stringify(k) + ": " + self._stringify(v) for k, v in value.items()) + "}"
        return str(value)
