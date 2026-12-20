from dataclasses import dataclass
from enum import Enum, auto


class TokenType(Enum):
    LEFT_PAREN=auto(); RIGHT_PAREN=auto(); LEFT_BRACE=auto(); RIGHT_BRACE=auto()
    LEFT_BRACKET=auto(); RIGHT_BRACKET=auto(); COMMA=auto(); DOT=auto(); COLON=auto(); SEMICOLON=auto()
    PLUS=auto(); MINUS=auto(); STAR=auto(); SLASH=auto(); PERCENT=auto()
    BANG=auto(); BANG_EQUAL=auto(); EQUAL=auto(); EQUAL_EQUAL=auto()
    GREATER=auto(); GREATER_EQUAL=auto(); LESS=auto(); LESS_EQUAL=auto()
    IDENTIFIER=auto(); STRING=auto(); NUMBER=auto()
    LET=auto(); SHOW=auto(); IF=auto(); ELSE=auto(); WHILE=auto(); FOR=auto(); IN=auto()
    FUN=auto(); RETURN=auto(); TRUE=auto(); FALSE=auto(); NIL=auto()
    AND=auto(); OR=auto(); IMPORT=auto(); EOF=auto()


@dataclass(frozen=True)
class Token:
    type: TokenType
    lexeme: str
    literal: object
    line: int
    column: int = 1
