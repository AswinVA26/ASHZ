class ASHZError(Exception):
    """Base class for ASHZ language errors."""


class LexError(ASHZError):
    """Raised when source text cannot be tokenized."""

    def __init__(self, message, line=None, column=None):
        super().__init__(message)
        self.line = line
        self.column = column


class ParseError(ASHZError):
    """Raised when tokens do not match the grammar."""

    def __init__(self, message, line=None, column=None):
        super().__init__(message)
        self.line = line
        self.column = column


class RuntimeAshError(ASHZError):
    """Raised when a program fails during execution."""
