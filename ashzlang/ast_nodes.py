from dataclasses import dataclass


@dataclass
class Literal:
    value: object


@dataclass
class Variable:
    name: object


@dataclass
class Unary:
    operator: object
    right: object


@dataclass
class Binary:
    left: object
    operator: object
    right: object


@dataclass
class Let:
    name: object
    initializer: object


@dataclass
class Show:
    expression: object


@dataclass
class ExpressionStatement:
    expression: object


@dataclass
class Block:
    statements: list


@dataclass
class If:
    condition: object
    then_branch: object
    else_branch: object = None
