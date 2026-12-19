from .ast_nodes import Literal, Variable, Unary, Binary, Let, Show, ExpressionStatement, Block, If
from .tokens import TokenType
from .errors import RuntimeAshError


class Environment:
    def __init__(self, parent=None):
        self.values = {}
        self.parent = parent

    def define(self, name, value):
        self.values[name] = value

    def get(self, token):
        if token.lexeme in self.values:
            return self.values[token.lexeme]
        if self.parent:
            return self.parent.get(token)
        raise RuntimeAshError(f"Undefined variable '{token.lexeme}' at line {token.line}.")


class Interpreter:
    def __init__(self):
        self.environment = Environment()

    def interpret(self, statements):
        for statement in statements:
            self._execute(statement)

    def _execute(self, statement):
        if isinstance(statement, Let):
            self.environment.define(statement.name.lexeme, self._eval(statement.initializer))
        elif isinstance(statement, Show):
            print(self._stringify(self._eval(statement.expression)))
        elif isinstance(statement, ExpressionStatement):
            self._eval(statement.expression)
        elif isinstance(statement, Block):
            previous = self.environment
            self.environment = Environment(previous)
            try:
                self.interpret(statement.statements)
            finally:
                self.environment = previous
        elif isinstance(statement, If):
            if self._truthy(self._eval(statement.condition)):
                self._execute(statement.then_branch)
            elif statement.else_branch is not None:
                self._execute(statement.else_branch)
        else:
            raise RuntimeAshError(f"Unsupported statement {type(statement).__name__}.")

    def _eval(self, expr):
        if isinstance(expr, Literal):
            return expr.value
        if isinstance(expr, Variable):
            return self.environment.get(expr.name)
        if isinstance(expr, Unary):
            right = self._eval(expr.right)
            if expr.operator.type == TokenType.BANG:
                return not self._truthy(right)
            if expr.operator.type == TokenType.MINUS:
                self._number(right, expr.operator)
                return -right
        if isinstance(expr, Binary):
            left = self._eval(expr.left)
            right = self._eval(expr.right)
            op = expr.operator.type
            if op == TokenType.PLUS:
                if isinstance(left, (int, float)) and not isinstance(left, bool) and isinstance(right, (int, float)) and not isinstance(right, bool):
                    return left + right
                if isinstance(left, str) or isinstance(right, str):
                    return self._stringify(left) + self._stringify(right)
                raise RuntimeAshError(f"Invalid '+' operands at line {expr.operator.line}.")
            if op in (TokenType.MINUS, TokenType.STAR, TokenType.SLASH, TokenType.GREATER, TokenType.GREATER_EQUAL, TokenType.LESS, TokenType.LESS_EQUAL):
                self._number(left, expr.operator)
                self._number(right, expr.operator)
                if op == TokenType.MINUS:
                    return left - right
                if op == TokenType.STAR:
                    return left * right
                if op == TokenType.SLASH:
                    if right == 0:
                        raise RuntimeAshError(f"Division by zero at line {expr.operator.line}.")
                    return left / right
                if op == TokenType.GREATER:
                    return left > right
                if op == TokenType.GREATER_EQUAL:
                    return left >= right
                if op == TokenType.LESS:
                    return left < right
                if op == TokenType.LESS_EQUAL:
                    return left <= right
            if op == TokenType.EQUAL_EQUAL:
                return left == right
            if op == TokenType.BANG_EQUAL:
                return left != right
        raise RuntimeAshError(f"Unsupported expression {type(expr).__name__}.")

    def _number(self, value, token):
        if not isinstance(value, (int, float)) or isinstance(value, bool):
            raise RuntimeAshError(f"Operand must be a number at line {token.line}.")

    def _truthy(self, value):
        return value is not None and value is not False

    def _stringify(self, value):
        if value is None:
            return "nil"
        if value is True:
            return "true"
        if value is False:
            return "false"
        return str(value)
