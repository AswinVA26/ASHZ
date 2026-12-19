class ASHZError(Exception):
    """Base class for ASHZ language errors."""


class LexError(ASHZError):
    """Raised when source text cannot be tokenized."""


class ParseError(ASHZError):
    """Raised when tokens do not match the grammar."""


class RuntimeAshError(ASHZError):
    """Raised when a program fails during execution."""
