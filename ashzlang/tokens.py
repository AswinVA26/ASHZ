from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    LEFT_PAREN = auto(); RIGHT_PAREN = auto(); LEFT_BRACE = auto(); RIGHT_BRACE = auto()
    SEMICOLON = auto(); PLUS = auto(); MINUS = auto(); STAR = auto(); SLASH = auto()
    BANG = auto(); BANG_EQUAL = auto(); EQUAL = auto(); EQUAL_EQUAL = auto()
    GREATER = auto(); GREATER_EQUAL = auto(); LESS = auto(); LESS_EQUAL = auto()
    IDENTIFIER = auto(); STRING = auto(); NUMBER = auto()
    LET = auto(); SHOW = auto(); IF = auto(); ELSE = auto()
    TRUE = auto(); FALSE = auto(); NIL = auto(); EOF = auto()


@dataclass(frozen=True)
class Token:
    type: TokenType
    lexeme: str
    literal: object
    line: int
