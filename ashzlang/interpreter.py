from .ast_nodes import *
from .tokens import TokenType
from .errors import RuntimeAshError
import time


class Environment:
    def __init__(self,parent=None): self.values={}; self.parent=parent
    def define(self,name,value): self.values[name]=value
    def get(self,token):
        if token.lexeme in self.values: return self.values[token.lexeme]
        if self.parent: return self.parent.get(token)
        raise RuntimeAshError(f"Undefined variable '{token.lexeme}' at line {token.line}.")
    def assign(self,token,value):
        if token.lexeme in self.values: self.values[token.lexeme]=value; return
        if self.parent: self.parent.assign(token,value); return
        raise RuntimeAshError(f"Undefined variable '{token.lexeme}' at line {token.line}.")


class ReturnSignal(Exception):
    def __init__(self,value): self.value=value


class UserFunction:
    def __init__(self,declaration,closure): self.declaration=declaration; self.closure=closure
    def call(self,interpreter,args):
        env=Environment(self.closure)
        for param,value in zip(self.declaration.params,args): env.define(param.lexeme,value)
        previous=interpreter.environment; interpreter.environment=env
        try: interpreter.interpret(self.declaration.body)
        except ReturnSignal as signal: return signal.value
        finally: interpreter.environment=previous
        return None
    @property
    def arity(self): return len(self.declaration.params)


class NativeFunction:
    def __init__(self,name,arity,fn): self.name=name; self.arity=arity; self.fn=fn
    def call(self,interpreter,args): return self.fn(*args)
    def __repr__(self): return f"<native {self.name}>"


class Interpreter:
    def __init__(self):
        self.environment=Environment()
        self.environment.define("len",NativeFunction("len",1,self._length))
        self.environment.define("type",NativeFunction("type",1,self._type_name))
        self.environment.define("str",NativeFunction("str",1,self._stringify))
        self.environment.define("number",NativeFunction("number",1,self._to_number))
        self.environment.define("clock",NativeFunction("clock",0,lambda: time.time()))

    def _length(self,value):
        if isinstance(value,(str,list,dict)): return len(value)
        raise RuntimeAshError("len() expects a string, array or map.")
    def _type_name(self,value):
        if value is None: return "nil"
        if isinstance(value,bool): return "boolean"
        if isinstance(value,(int,float)): return "number"
        if isinstance(value,str): return "string"
        if isinstance(value,list): return "array"
        if isinstance(value,dict): return "map"
        if isinstance(value,(UserFunction,NativeFunction)): return "function"
        return "unknown"
    def _to_number(self,value):
        if isinstance(value,bool) or value is None: raise RuntimeAshError("number() expects a numeric string or number.")
        try: return float(value) if "." in str(value) else int(value)
        except (ValueError,TypeError): raise RuntimeAshError("number() could not convert the supplied value.")

    def interpret(self,statements):
        for statement in statements: self._execute(statement)

    def _execute(self,s):
        if isinstance(s,Let): self.environment.define(s.name.lexeme,self._eval(s.initializer))
        elif isinstance(s,Function): self.environment.define(s.name.lexeme,UserFunction(s,self.environment))
        elif isinstance(s,Show): print(self._stringify(self._eval(s.expression)))
        elif isinstance(s,ExpressionStatement): self._eval(s.expression)
        elif isinstance(s,Return): raise ReturnSignal(None if s.value is None else self._eval(s.value))
        elif isinstance(s,Block):
            old=self.environment; self.environment=Environment(old)
            try: self.interpret(s.statements)
            finally: self.environment=old
        elif isinstance(s,If):
            if self._truthy(self._eval(s.condition)): self._execute(s.then_branch)
            elif s.else_branch is not None: self._execute(s.else_branch)
        elif isinstance(s,While):
            while self._truthy(self._eval(s.condition)): self._execute(s.body)
        elif isinstance(s,For):
            iterable=self._eval(s.iterable)
            if isinstance(iterable,dict): values=list(iterable.keys())
            elif isinstance(iterable,(list,tuple,str)): values=iterable
            else: raise RuntimeAshError(f"for-in expects an array, map or string at line {s.name.line}.")
            old=self.environment; self.environment=Environment(old)
            try:
                for value in values:
                    self.environment.define(s.name.lexeme,value)
                    self._execute(s.body)
            finally: self.environment=old
        else: raise RuntimeAshError(f"Unsupported statement {type(s).__name__}.")

    def _eval(self,e):
        if isinstance(e,Literal): return e.value
        if isinstance(e,Variable): return self.environment.get(e.name)
        if isinstance(e,Assign):
            value=self._eval(e.value); self.environment.assign(e.name,value); return value
        if isinstance(e,ListLiteral): return [self._eval(x) for x in e.elements]
        if isinstance(e,MapLiteral): return {self._eval(k):self._eval(v) for k,v in e.entries}
        if isinstance(e,Index):
            collection=self._eval(e.collection); index=self._eval(e.index)
            try:
                if isinstance(collection,(list,str)):
                    if not self._is_number(index) or int(index)!=index: raise RuntimeAshError(f"Array/string index must be an integer at line {e.bracket.line}.")
                    return collection[int(index)]
                if isinstance(collection,dict): return collection[index]
            except IndexError: raise RuntimeAshError(f"Index out of range at line {e.bracket.line}.")
            except KeyError: raise RuntimeAshError(f"Map key not found at line {e.bracket.line}.")
            except TypeError: raise RuntimeAshError(f"Invalid map key at line {e.bracket.line}.")
            raise RuntimeAshError(f"Value is not indexable at line {e.bracket.line}.")
        if isinstance(e,IndexAssign):
            collection=self._eval(e.collection); index=self._eval(e.index); value=self._eval(e.value)
            try:
                if isinstance(collection,list):
                    if not self._is_number(index) or int(index)!=index: raise RuntimeAshError(f"Array index must be an integer at line {e.bracket.line}.")
                    collection[int(index)]=value; return value
                if isinstance(collection,dict): collection[index]=value; return value
            except IndexError: raise RuntimeAshError(f"Index out of range at line {e.bracket.line}.")
            except TypeError: raise RuntimeAshError(f"Invalid map key at line {e.bracket.line}.")
            raise RuntimeAshError(f"Only arrays and maps support indexed assignment at line {e.bracket.line}.")
        if isinstance(e,Unary):
            right=self._eval(e.right)
            if e.operator.type==TokenType.BANG: return not self._truthy(right)
            self._number(right,e.operator); return -right
        if isinstance(e,Logical):
            left=self._eval(e.left)
            if e.operator.type==TokenType.OR: return left if self._truthy(left) else self._eval(e.right)
            return self._eval(e.right) if self._truthy(left) else left
        if isinstance(e,Call):
            callee=self._eval(e.callee); args=[self._eval(a) for a in e.arguments]
            if not isinstance(callee,(UserFunction,NativeFunction)): raise RuntimeAshError(f"Can only call functions at line {e.paren.line}.")
            if len(args)!=callee.arity: raise RuntimeAshError(f"Expected {callee.arity} arguments but got {len(args)} at line {e.paren.line}.")
            return callee.call(self,args)
        if isinstance(e,Binary):
            left=self._eval(e.left); right=self._eval(e.right); op=e.operator.type
            if op==TokenType.PLUS:
                if self._is_number(left) and self._is_number(right): return left+right
                if isinstance(left,str) or isinstance(right,str): return self._stringify(left)+self._stringify(right)
                if isinstance(left,list) and isinstance(right,list): return left+right
                raise RuntimeAshError(f"Invalid '+' operands at line {e.operator.line}.")
            if op in (TokenType.MINUS,TokenType.STAR,TokenType.SLASH,TokenType.PERCENT,TokenType.GREATER,TokenType.GREATER_EQUAL,TokenType.LESS,TokenType.LESS_EQUAL):
                self._number(left,e.operator); self._number(right,e.operator)
                if op==TokenType.MINUS: return left-right
                if op==TokenType.STAR: return left*right
                if op==TokenType.SLASH:
                    if right==0: raise RuntimeAshError(f"Division by zero at line {e.operator.line}.")
                    return left/right
                if op==TokenType.PERCENT:
                    if right==0: raise RuntimeAshError(f"Modulo by zero at line {e.operator.line}.")
                    return left%right
                if op==TokenType.GREATER: return left>right
                if op==TokenType.GREATER_EQUAL: return left>=right
                if op==TokenType.LESS: return left<right
                if op==TokenType.LESS_EQUAL: return left<=right
            if op==TokenType.EQUAL_EQUAL: return left==right
            if op==TokenType.BANG_EQUAL: return left!=right
        raise RuntimeAshError(f"Unsupported expression {type(e).__name__}.")

    def _is_number(self,v): return isinstance(v,(int,float)) and not isinstance(v,bool)
    def _number(self,v,t):
        if not self._is_number(v): raise RuntimeAshError(f"Operand must be a number at line {t.line}.")
    def _truthy(self,v): return v is not None and v is not False
    def _stringify(self,v):
        if v is None: return "nil"
        if v is True: return "true"
        if v is False: return "false"
        if isinstance(v,list): return "["+", ".join(self._stringify(x) for x in v)+"]"
        if isinstance(v,dict): return "{"+", ".join(self._stringify(k)+": "+self._stringify(x) for k,x in v.items())+"}"
        return str(v)
