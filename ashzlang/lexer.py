from .tokens import Token, TokenType
from .errors import LexError

KEYWORDS = {
    "let": TokenType.LET, "show": TokenType.SHOW, "if": TokenType.IF,
    "else": TokenType.ELSE, "true": TokenType.TRUE,
    "false": TokenType.FALSE, "nil": TokenType.NIL,
}


class Lexer:
    def __init__(self, source):
        self.source = source
        self.tokens = []
        self.start = 0
        self.current = 0
        self.line = 1

    def scan_tokens(self):
        while not self._end():
            self.start = self.current
            self._scan()
        self.tokens.append(Token(TokenType.EOF, "", None, self.line))
        return self.tokens

    def _end(self):
        return self.current >= len(self.source)

    def _advance(self):
        char = self.source[self.current]
        self.current += 1
        return char

    def _peek(self):
        return "\0" if self._end() else self.source[self.current]

    def _match(self, char):
        if self._end() or self.source[self.current] != char:
            return False
        self.current += 1
        return True

    def _add(self, kind, literal=None):
        self.tokens.append(Token(kind, self.source[self.start:self.current], literal, self.line))

    def _scan(self):
        char = self._advance()
        singles = {
            "(": TokenType.LEFT_PAREN, ")": TokenType.RIGHT_PAREN,
            "{": TokenType.LEFT_BRACE, "}": TokenType.RIGHT_BRACE,
            ";": TokenType.SEMICOLON, "+": TokenType.PLUS,
            "-": TokenType.MINUS, "*": TokenType.STAR,
        }
        if char in singles:
            self._add(singles[char])
        elif char == "!":
            self._add(TokenType.BANG_EQUAL if self._match("=") else TokenType.BANG)
        elif char == "=":
            self._add(TokenType.EQUAL_EQUAL if self._match("=") else TokenType.EQUAL)
        elif char == ">":
            self._add(TokenType.GREATER_EQUAL if self._match("=") else TokenType.GREATER)
        elif char == "<":
            self._add(TokenType.LESS_EQUAL if self._match("=") else TokenType.LESS)
        elif char == "/":
            if self._match("/"):
                while self._peek() != "\n" and not self._end():
                    self._advance()
            else:
                self._add(TokenType.SLASH)
        elif char in " \r\t":
            pass
        elif char == "\n":
            self.line += 1
        elif char == '"':
            self._string()
        elif char.isdigit():
            self._number()
        elif char.isalpha() or char == "_":
            self._identifier()
        else:
            raise LexError(f"Unexpected character {char!r} at line {self.line}")

    def _string(self):
        while self._peek() != '"' and not self._end():
            if self._peek() == "\n":
                self.line += 1
            self._advance()
        if self._end():
            raise LexError(f"Unterminated string at line {self.line}")
        self._advance()
        self._add(TokenType.STRING, self.source[self.start + 1:self.current - 1])

    def _number(self):
        while self._peek().isdigit():
            self._advance()
        if self._peek() == "." and self.current + 1 < len(self.source) and self.source[self.current + 1].isdigit():
            self._advance()
            while self._peek().isdigit():
                self._advance()
        number = float(self.source[self.start:self.current])
        self._add(TokenType.NUMBER, int(number) if number.is_integer() else number)

    def _identifier(self):
        while self._peek().isalnum() or self._peek() == "_":
            self._advance()
        word = self.source[self.start:self.current]
        self._add(KEYWORDS.get(word, TokenType.IDENTIFIER))
