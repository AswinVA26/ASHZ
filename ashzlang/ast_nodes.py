from dataclasses import dataclass


@dataclass
class Literal: value: object

@dataclass
class Variable: name: object

@dataclass
class Assign: name: object; value: object

@dataclass
class Unary: operator: object; right: object

@dataclass
class Binary: left: object; operator: object; right: object

@dataclass
class Logical: left: object; operator: object; right: object

@dataclass
class Call: callee: object; paren: object; arguments: list

@dataclass
class Let: name: object; initializer: object

@dataclass
class Function: name: object; params: list; body: list

@dataclass
class Return: keyword: object; value: object

@dataclass
class Show: expression: object

@dataclass
class ExpressionStatement: expression: object

@dataclass
class Block: statements: list

@dataclass
class If: condition: object; then_branch: object; else_branch: object = None

@dataclass
class While: condition: object; body: object
