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
class ListLiteral: elements: list
@dataclass
class MapLiteral: entries: list
@dataclass
class Index: collection: object; index: object; bracket: object
@dataclass
class IndexAssign: collection: object; index: object; value: object; bracket: object
@dataclass
class Import: path: object
@dataclass
class Let: name: object; initializer: object; type_name: object = None
@dataclass
class Function: name: object; params: list; body: list; param_types: list = None; return_type: object = None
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
@dataclass
class For: name: object; iterable: object; body: object
