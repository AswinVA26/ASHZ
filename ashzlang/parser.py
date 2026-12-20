from .tokens import TokenType
from .ast_nodes import *
from .errors import ParseError


class Parser:
    def __init__(self,tokens): self.tokens=tokens; self.current=0

    def parse(self):
        out=[]
        while not self._check(TokenType.EOF): out.append(self._declaration())
        return out

    def _declaration(self):
        if self._match(TokenType.IMPORT):
            path=self._consume(TokenType.STRING, 'Expected a quoted module path after import.')
            self._match(TokenType.SEMICOLON)
            return Import(path)
        if self._match(TokenType.FUN): return self._function()
        if self._match(TokenType.LET):
            name=self._consume(TokenType.IDENTIFIER,"Expected variable name.")
            type_name=self._type_annotation() if self._match(TokenType.COLON) else None
            self._consume(TokenType.EQUAL,"Expected '=' after variable name.")
            value=self._expression(); self._match(TokenType.SEMICOLON)
            return Let(name,value,type_name)
        return self._statement()

    def _function(self):
        name=self._consume(TokenType.IDENTIFIER,"Expected function name.")
        self._consume(TokenType.LEFT_PAREN,"Expected '(' after function name.")
        params=[]; param_types=[]
        if not self._check(TokenType.RIGHT_PAREN):
            while True:
                if len(params)>=255: raise self._error(self._peek(),"Maximum 255 parameters.")
                params.append(self._consume(TokenType.IDENTIFIER,"Expected parameter name."))
                param_types.append(self._type_annotation() if self._match(TokenType.COLON) else None)
                if not self._match(TokenType.COMMA): break
        self._consume(TokenType.RIGHT_PAREN,"Expected ')' after parameters.")
        return_type=self._type_annotation() if self._match(TokenType.COLON) else None
        self._consume(TokenType.LEFT_BRACE,"Expected '{' before function body.")
        return Function(name,params,self._block(),param_types,return_type)

    def _type_annotation(self):
        token=self._consume(TokenType.IDENTIFIER,"Expected a type name.")
        allowed={"number","string","boolean","nil","array","map","function","any"}
        if token.lexeme not in allowed:
            raise self._error(token,f"Unknown type '{token.lexeme}'.")
        return token

    def _statement(self):
        if self._match(TokenType.SHOW):
            e=self._expression(); self._match(TokenType.SEMICOLON); return Show(e)
        if self._match(TokenType.RETURN):
            kw=self._previous(); value=None if self._check(TokenType.SEMICOLON) or self._check(TokenType.RIGHT_BRACE) else self._expression()
            self._match(TokenType.SEMICOLON); return Return(kw,value)
        if self._match(TokenType.IF): return self._if()
        if self._match(TokenType.WHILE):
            self._consume(TokenType.LEFT_PAREN,"Expected '(' after while.")
            cond=self._expression(); self._consume(TokenType.RIGHT_PAREN,"Expected ')' after condition.")
            return While(cond,self._statement())
        if self._match(TokenType.FOR): return self._for()
        if self._match(TokenType.LEFT_BRACE): return Block(self._block())
        e=self._expression(); self._match(TokenType.SEMICOLON); return ExpressionStatement(e)

    def _for(self):
        self._consume(TokenType.LEFT_PAREN,"Expected '(' after for.")
        self._match(TokenType.LET)
        name=self._consume(TokenType.IDENTIFIER,"Expected loop variable.")
        self._consume(TokenType.IN,"Expected 'in' after loop variable.")
        iterable=self._expression()
        self._consume(TokenType.RIGHT_PAREN,"Expected ')' after iterable.")
        return For(name,iterable,self._statement())

    def _if(self):
        self._consume(TokenType.LEFT_PAREN,"Expected '(' after if.")
        cond=self._expression(); self._consume(TokenType.RIGHT_PAREN,"Expected ')' after condition.")
        yes=self._statement(); no=self._statement() if self._match(TokenType.ELSE) else None
        return If(cond,yes,no)

    def _block(self):
        items=[]
        while not self._check(TokenType.RIGHT_BRACE) and not self._check(TokenType.EOF): items.append(self._declaration())
        self._consume(TokenType.RIGHT_BRACE,"Expected '}' after block.")
        return items

    def _expression(self): return self._assignment()
    def _assignment(self):
        e=self._or()
        if self._match(TokenType.EQUAL):
            equals=self._previous(); value=self._assignment()
            if isinstance(e,Variable): return Assign(e.name,value)
            if isinstance(e,Index): return IndexAssign(e.collection,e.index,value,e.bracket)
            raise self._error(equals,"Invalid assignment target.")
        return e
    def _or(self):
        e=self._and()
        while self._match(TokenType.OR): op=self._previous(); e=Logical(e,op,self._and())
        return e
    def _and(self):
        e=self._equality()
        while self._match(TokenType.AND): op=self._previous(); e=Logical(e,op,self._equality())
        return e
    def _equality(self):
        e=self._comparison()
        while self._match(TokenType.EQUAL_EQUAL,TokenType.BANG_EQUAL): op=self._previous(); e=Binary(e,op,self._comparison())
        return e
    def _comparison(self):
        e=self._term()
        while self._match(TokenType.GREATER,TokenType.GREATER_EQUAL,TokenType.LESS,TokenType.LESS_EQUAL): op=self._previous(); e=Binary(e,op,self._term())
        return e
    def _term(self):
        e=self._factor()
        while self._match(TokenType.PLUS,TokenType.MINUS): op=self._previous(); e=Binary(e,op,self._factor())
        return e
    def _factor(self):
        e=self._unary()
        while self._match(TokenType.STAR,TokenType.SLASH,TokenType.PERCENT): op=self._previous(); e=Binary(e,op,self._unary())
        return e
    def _unary(self):
        if self._match(TokenType.BANG,TokenType.MINUS): op=self._previous(); return Unary(op,self._unary())
        return self._call()
    def _call(self):
        e=self._primary()
        while True:
            if self._match(TokenType.LEFT_PAREN):
                args=[]
                if not self._check(TokenType.RIGHT_PAREN):
                    while True:
                        if len(args)>=255: raise self._error(self._peek(),"Maximum 255 arguments.")
                        args.append(self._expression())
                        if not self._match(TokenType.COMMA): break
                paren=self._consume(TokenType.RIGHT_PAREN,"Expected ')' after arguments.")
                e=Call(e,paren,args)
            elif self._match(TokenType.LEFT_BRACKET):
                bracket=self._previous(); idx=self._expression()
                self._consume(TokenType.RIGHT_BRACKET,"Expected ']' after index.")
                e=Index(e,idx,bracket)
            else: break
        return e
    def _primary(self):
        if self._match(TokenType.FALSE): return Literal(False)
        if self._match(TokenType.TRUE): return Literal(True)
        if self._match(TokenType.NIL): return Literal(None)
        if self._match(TokenType.NUMBER,TokenType.STRING): return Literal(self._previous().literal)
        if self._match(TokenType.IDENTIFIER): return Variable(self._previous())
        if self._match(TokenType.LEFT_BRACKET):
            elements=[]
            if not self._check(TokenType.RIGHT_BRACKET):
                while True:
                    elements.append(self._expression())
                    if not self._match(TokenType.COMMA): break
                    if self._check(TokenType.RIGHT_BRACKET): break
            self._consume(TokenType.RIGHT_BRACKET,"Expected ']' after array.")
            return ListLiteral(elements)
        if self._match(TokenType.LEFT_BRACE):
            entries=[]
            if not self._check(TokenType.RIGHT_BRACE):
                while True:
                    key=self._expression()
                    self._consume(TokenType.COLON,"Expected ':' between map key and value.")
                    value=self._expression(); entries.append((key,value))
                    if not self._match(TokenType.COMMA): break
                    if self._check(TokenType.RIGHT_BRACE): break
            self._consume(TokenType.RIGHT_BRACE,"Expected '}' after map.")
            return MapLiteral(entries)
        if self._match(TokenType.LEFT_PAREN):
            e=self._expression(); self._consume(TokenType.RIGHT_PAREN,"Expected ')'."); return e
        raise self._error(self._peek(),"Expected an expression.")

    def _match(self,*types):
        for t in types:
            if self._check(t): self._advance(); return True
        return False
    def _check(self,t): return self._peek().type==t
    def _advance(self):
        if not self._check(TokenType.EOF): self.current+=1
        return self._previous()
    def _peek(self): return self.tokens[self.current]
    def _previous(self): return self.tokens[self.current-1]
    def _consume(self,t,msg):
        if self._check(t): return self._advance()
        raise self._error(self._peek(),msg)
    def _error(self,token,msg): return ParseError(f"{msg} Found {token.lexeme!r} at line {token.line}, column {token.column}.", token.line, token.column)
