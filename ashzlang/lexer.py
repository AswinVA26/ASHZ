from .tokens import Token, TokenType
from .errors import LexError

KEYWORDS = {
    "let":TokenType.LET, "show":TokenType.SHOW, "if":TokenType.IF,
    "else":TokenType.ELSE, "while":TokenType.WHILE, "for":TokenType.FOR,
    "in":TokenType.IN, "fun":TokenType.FUN, "return":TokenType.RETURN,
    "true":TokenType.TRUE, "false":TokenType.FALSE, "nil":TokenType.NIL,
    "and":TokenType.AND, "or":TokenType.OR, "import":TokenType.IMPORT,
}


class Lexer:
    def __init__(self, source):
        self.source=source; self.tokens=[]; self.start=0; self.current=0; self.line=1; self.column=1; self.start_line=1; self.start_column=1

    def scan_tokens(self):
        while not self._end():
            self.start=self.current; self.start_line=self.line; self.start_column=self.column; self._scan()
        self.tokens.append(Token(TokenType.EOF,"",None,self.line,self.column))
        return self.tokens

    def _end(self): return self.current >= len(self.source)
    def _advance(self):
        c=self.source[self.current]; self.current+=1
        if c=="\n": self.line+=1; self.column=1
        else: self.column+=1
        return c
    def _peek(self): return "\0" if self._end() else self.source[self.current]
    def _match(self,c):
        if self._end() or self.source[self.current]!=c: return False
        self._advance(); return True
    def _add(self,k,v=None): self.tokens.append(Token(k,self.source[self.start:self.current],v,self.start_line,self.start_column))

    def _scan(self):
        c=self._advance()
        singles={"(":TokenType.LEFT_PAREN,")":TokenType.RIGHT_PAREN,"{":TokenType.LEFT_BRACE,
                 "}":TokenType.RIGHT_BRACE,"[":TokenType.LEFT_BRACKET,"]":TokenType.RIGHT_BRACKET,
                 ",":TokenType.COMMA,".":TokenType.DOT,":":TokenType.COLON,
                 ";":TokenType.SEMICOLON,"+":TokenType.PLUS,"-":TokenType.MINUS,
                 "*":TokenType.STAR,"%":TokenType.PERCENT}
        if c in singles: self._add(singles[c])
        elif c=="!": self._add(TokenType.BANG_EQUAL if self._match("=") else TokenType.BANG)
        elif c=="=": self._add(TokenType.EQUAL_EQUAL if self._match("=") else TokenType.EQUAL)
        elif c==">": self._add(TokenType.GREATER_EQUAL if self._match("=") else TokenType.GREATER)
        elif c=="<": self._add(TokenType.LESS_EQUAL if self._match("=") else TokenType.LESS)
        elif c=="/":
            if self._match("/"):
                while self._peek()!="\n" and not self._end(): self._advance()
            else: self._add(TokenType.SLASH)
        elif c in " \r\t": pass
        elif c=="\n": pass
        elif c=='"': self._string()
        elif c.isdigit(): self._number()
        elif c.isalpha() or c=="_":
            # Build from the already-consumed first character. This avoids
            # depending on the scanner's start/current slice boundaries.
            chars = [c]
            while not self._end() and (self._peek().isalnum() or self._peek()=="_"):
                chars.append(self._advance())
            word = "".join(chars)
            self.tokens.append(Token(KEYWORDS.get(word, TokenType.IDENTIFIER), word, None, self.start_line, self.start_column))
        else: raise LexError(f"Unexpected character {c!r} at line {self.start_line}, column {self.start_column}.", self.start_line, self.start_column)

    def _string(self):
        chars = []
        escapes = {'"': '"', "\\": "\\", "n": "\n", "r": "\r", "t": "\t", "0": "\0"}
        while self._peek() != '"' and not self._end():
            if self._peek() == "\n":
                chars.append(self._advance())
            elif self._peek() == "\\":
                self._advance()
                if self._end():
                    raise LexError(f"Unterminated escape sequence at line {self.line}, column {self.column}.", self.line, self.column)
                escaped = self._advance()
                if escaped not in escapes:
                    raise LexError(f"Unknown escape sequence '\\{escaped}' at line {self.line}, column {self.column - 1}.", self.line, self.column - 1)
                chars.append(escapes[escaped])
            else:
                chars.append(self._advance())
        if self._end():
            raise LexError(f"Unterminated string at line {self.start_line}, column {self.start_column}.", self.start_line, self.start_column)
        self._advance()
        self._add(TokenType.STRING, "".join(chars))

    def _number(self):
        while self._peek().isdigit(): self._advance()
        if self._peek()=="." and self.current+1<len(self.source) and self.source[self.current+1].isdigit():
            self._advance()
            while self._peek().isdigit(): self._advance()
        n=float(self.source[self.start:self.current])
        self._add(TokenType.NUMBER,int(n) if n.is_integer() else n)
