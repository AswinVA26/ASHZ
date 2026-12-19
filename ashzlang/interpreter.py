from .ast_nodes import *
from .tokens import TokenType
from .errors import RuntimeAshError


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
        try:
            interpreter.interpret(self.declaration.body)
        except ReturnSignal as signal:
            return signal.value
        finally:
            interpreter.environment=previous
        return None
    @property
    def arity(self): return len(self.declaration.params)


class Interpreter:
    def __init__(self): self.environment=Environment()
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
        else: raise RuntimeAshError(f"Unsupported statement {type(s).__name__}.")

    def _eval(self,e):
        if isinstance(e,Literal): return e.value
        if isinstance(e,Variable): return self.environment.get(e.name)
        if isinstance(e,Assign):
            value=self._eval(e.value); self.environment.assign(e.name,value); return value
        if isinstance(e,Unary):
            right=self._eval(e.right)
            if e.operator.type==TokenType.BANG: return not self._truthy(right)
            self._number(right,e.operator); return -right
        if isinstance(e,Logical):
            left=self._eval(e.left)
            if e.operator.type==TokenType.OR:
                return left if self._truthy(left) else self._eval(e.right)
            return self._eval(e.right) if self._truthy(left) else left
        if isinstance(e,Call):
            callee=self._eval(e.callee); args=[self._eval(a) for a in e.arguments]
            if not isinstance(callee,UserFunction): raise RuntimeAshError(f"Can only call functions at line {e.paren.line}.")
            if len(args)!=callee.arity: raise RuntimeAshError(f"Expected {callee.arity} arguments but got {len(args)} at line {e.paren.line}.")
            return callee.call(self,args)
        if isinstance(e,Binary):
            left=self._eval(e.left); right=self._eval(e.right); op=e.operator.type
            if op==TokenType.PLUS:
                if self._is_number(left) and self._is_number(right): return left+right
                if isinstance(left,str) or isinstance(right,str): return self._stringify(left)+self._stringify(right)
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
        return str(v)
