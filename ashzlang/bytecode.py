"""Small stack-based bytecode compiler and virtual machine for the ASHZ core."""
from dataclasses import dataclass

from .ast_nodes import Assign, Binary, ExpressionStatement, Let, Literal, Show, Unary, Variable
from .errors import RuntimeAshError
from .tokens import TokenType


@dataclass(frozen=True)
class Instruction:
    opcode: str
    operand: object = None


class BytecodeCompiler:
    """Compile the currently supported straight-line ASHZ subset."""
    def compile(self, statements):
        code = []
        for statement in statements:
            if isinstance(statement, Let):
                if statement.type_name is not None:
                    raise RuntimeAshError("The bytecode VM does not yet support typed declarations.")
                self._expression(statement.initializer, code)
                code.append(Instruction("STORE", statement.name.lexeme))
            elif isinstance(statement, Show):
                self._expression(statement.expression, code)
                code.append(Instruction("PRINT"))
            elif isinstance(statement, ExpressionStatement):
                self._expression(statement.expression, code)
                code.append(Instruction("POP"))
            else:
                raise RuntimeAshError(
                    f"The bytecode VM does not yet support {type(statement).__name__} statements."
                )
        code.append(Instruction("HALT"))
        return code

    def _expression(self, expression, code):
        if isinstance(expression, Literal):
            code.append(Instruction("CONST", expression.value))
        elif isinstance(expression, Variable):
            code.append(Instruction("LOAD", expression.name.lexeme))
        elif isinstance(expression, Assign):
            self._expression(expression.value, code)
            code.append(Instruction("DUP"))
            code.append(Instruction("SET", expression.name.lexeme))
        elif isinstance(expression, Unary):
            self._expression(expression.right, code)
            if expression.operator.type == TokenType.MINUS:
                code.append(Instruction("NEGATE"))
            elif expression.operator.type == TokenType.BANG:
                code.append(Instruction("NOT"))
            else:
                raise RuntimeAshError("Unsupported unary operator in bytecode compiler.")
        elif isinstance(expression, Binary):
            self._expression(expression.left, code)
            self._expression(expression.right, code)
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
            code.append(Instruction(opcode, expression.operator.line))
        else:
            raise RuntimeAshError(
                f"The bytecode VM does not yet support {type(expression).__name__} expressions."
            )


class BytecodeVM:
    def __init__(self):
        self.stack = []
        self.globals = {}

    def run(self, code):
        self.stack = []
        for instruction in code:
            op, arg = instruction.opcode, instruction.operand
            if op == "HALT":
                break
            if op == "CONST":
                self.stack.append(arg)
            elif op == "LOAD":
                if arg not in self.globals:
                    raise RuntimeAshError(f"Undefined variable '{arg}'.")
                self.stack.append(self.globals[arg])
            elif op == "STORE":
                self.globals[arg] = self._pop()
            elif op == "SET":
                if arg not in self.globals:
                    raise RuntimeAshError(f"Undefined variable '{arg}'.")
                self.globals[arg] = self._pop()
            elif op == "DUP":
                if not self.stack: raise RuntimeAshError("Bytecode stack underflow.")
                self.stack.append(self.stack[-1])
            elif op == "POP":
                self._pop()
            elif op == "PRINT":
                print(self._stringify(self._pop()))
            elif op == "NEGATE":
                value = self._pop()
                self._number(value, 0)
                self.stack.append(-value)
            elif op == "NOT":
                self.stack.append(not self._truthy(self._pop()))
            else:
                right, left = self._pop(), self._pop()
                self.stack.append(self._binary(op, left, right, arg))
        return self.globals

    def _pop(self):
        if not self.stack: raise RuntimeAshError("Bytecode stack underflow.")
        return self.stack.pop()

    def _binary(self, op, left, right, line):
        if op == "ADD":
            if self._is_number(left) and self._is_number(right): return left + right
            if isinstance(left, str) or isinstance(right, str): return self._stringify(left) + self._stringify(right)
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
        return str(value)
