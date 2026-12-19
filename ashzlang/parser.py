from .tokens import TokenType
from .ast_nodes import Literal, Variable, Unary, Binary, Let, Show, ExpressionStatement, Block, If
from .errors import ParseError


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.current = 0

    def parse(self):
        statements = []
        while not self._check(TokenType.EOF):
            statements.append(self._declaration())
        return statements

    def _declaration(self):
        if self._match(TokenType.LET):
            name = self._consume(TokenType.IDENTIFIER, "Expected variable name.")
            self._consume(TokenType.EQUAL, "Expected '=' after variable name.")
            value = self._expression()
            self._match(TokenType.SEMICOLON)
            return Let(name, value)
        return self._statement()

    def _statement(self):
        if self._match(TokenType.SHOW):
            value = self._expression()
            self._match(TokenType.SEMICOLON)
            return Show(value)
        if self._match(TokenType.IF):
            return self._if()
        if self._match(TokenType.LEFT_BRACE):
            return self._block()
        value = self._expression()
        self._match(TokenType.SEMICOLON)
        return ExpressionStatement(value)

    def _if(self):
        self._consume(TokenType.LEFT_PAREN, "Expected '(' after if.")
        condition = self._expression()
        self._consume(TokenType.RIGHT_PAREN, "Expected ')' after condition.")
        yes = self._statement()
        no = self._statement() if self._match(TokenType.ELSE) else None
        return If(condition, yes, no)

    def _block(self):
        statements = []
        while not self._check(TokenType.RIGHT_BRACE) and not self._check(TokenType.EOF):
            statements.append(self._declaration())
        self._consume(TokenType.RIGHT_BRACE, "Expected '}' after block.")
        return Block(statements)

    def _expression(self):
        return self._equality()

    def _equality(self):
        expr = self._comparison()
        while self._match(TokenType.EQUAL_EQUAL, TokenType.BANG_EQUAL):
            operator = self._previous()
            expr = Binary(expr, operator, self._comparison())
        return expr

    def _comparison(self):
        expr = self._term()
        while self._match(TokenType.GREATER, TokenType.GREATER_EQUAL, TokenType.LESS, TokenType.LESS_EQUAL):
            operator = self._previous()
            expr = Binary(expr, operator, self._term())
        return expr

    def _term(self):
        expr = self._factor()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            operator = self._previous()
            expr = Binary(expr, operator, self._factor())
        return expr

    def _factor(self):
        expr = self._unary()
        while self._match(TokenType.STAR, TokenType.SLASH):
            operator = self._previous()
            expr = Binary(expr, operator, self._unary())
        return expr

    def _unary(self):
        if self._match(TokenType.BANG, TokenType.MINUS):
            operator = self._previous()
            return Unary(operator, self._unary())
        return self._primary()

    def _primary(self):
        if self._match(TokenType.FALSE):
            return Literal(False)
        if self._match(TokenType.TRUE):
            return Literal(True)
        if self._match(TokenType.NIL):
            return Literal(None)
        if self._match(TokenType.NUMBER, TokenType.STRING):
            return Literal(self._previous().literal)
        if self._match(TokenType.IDENTIFIER):
            return Variable(self._previous())
        if self._match(TokenType.LEFT_PAREN):
            expr = self._expression()
            self._consume(TokenType.RIGHT_PAREN, "Expected ')'.")
            return expr
        raise self._error(self._peek(), "Expected an expression.")

    def _match(self, *types):
        for token_type in types:
            if self._check(token_type):
                self._advance()
                return True
        return False

    def _check(self, token_type):
        return self._peek().type == token_type

    def _advance(self):
        if not self._check(TokenType.EOF):
            self.current += 1
        return self._previous()

    def _peek(self):
        return self.tokens[self.current]

    def _previous(self):
        return self.tokens[self.current - 1]

    def _consume(self, token_type, message):
        if self._check(token_type):
            return self._advance()
        raise self._error(self._peek(), message)

    def _error(self, token, message):
        return ParseError(f"{message} Found {token.lexeme!r} at line {token.line}.")
