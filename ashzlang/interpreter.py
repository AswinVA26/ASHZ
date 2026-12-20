from .ast_nodes import *
from .tokens import TokenType
from .errors import RuntimeAshError
import time
import json
import math
import re
from pathlib import Path
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit, parse_qs


def ashz_type_name(value):
    if value is None: return "nil"
    if isinstance(value,bool): return "boolean"
    if isinstance(value,(int,float)): return "number"
    if isinstance(value,str): return "string"
    if isinstance(value,list): return "array"
    if isinstance(value,dict): return "map"
    if isinstance(value,(UserFunction,NativeFunction)): return "function"
    return "unknown"


def value_matches_type(value, expected):
    return expected == "any" or ashz_type_name(value) == expected


class Environment:
    def __init__(self,parent=None): self.values={}; self.types={}; self.parent=parent
    def define(self,name,value,type_name=None):
        if type_name and not value_matches_type(value,type_name.lexeme):
            raise RuntimeAshError(f"Variable '{name}' expects {type_name.lexeme}, got {ashz_type_name(value)} at line {type_name.line}.")
        self.values[name]=value
        if type_name: self.types[name]=type_name.lexeme
    def get(self,token):
        if token.lexeme in self.values: return self.values[token.lexeme]
        if self.parent: return self.parent.get(token)
        raise RuntimeAshError(f"Undefined variable '{token.lexeme}' at line {token.line}.")
    def assign(self,token,value):
        if token.lexeme in self.values:
            expected=self.types.get(token.lexeme)
            if expected and not value_matches_type(value,expected):
                raise RuntimeAshError(f"Variable '{token.lexeme}' expects {expected}, got {ashz_type_name(value)} at line {token.line}.")
            self.values[token.lexeme]=value
            return
        if self.parent: self.parent.assign(token,value); return
        raise RuntimeAshError(f"Undefined variable '{token.lexeme}' at line {token.line}.")


class ReturnSignal(Exception):
    def __init__(self,value): self.value=value


class UserFunction:
    def __init__(self,declaration,closure): self.declaration=declaration; self.closure=closure
    def call(self,interpreter,args):
        env=Environment(self.closure)
        for index,(param,value) in enumerate(zip(self.declaration.params,args)):
            param_type=(self.declaration.param_types or [None]*len(self.declaration.params))[index]
            env.define(param.lexeme,value,param_type)
        previous=interpreter.environment; interpreter.environment=env
        try: interpreter.interpret(self.declaration.body)
        except ReturnSignal as signal:
            expected=self.declaration.return_type
            if expected and not value_matches_type(signal.value,expected.lexeme):
                raise RuntimeAshError(f"Function '{self.declaration.name.lexeme}' returns {ashz_type_name(signal.value)}, expected {expected.lexeme} at line {expected.line}.")
            return signal.value
        finally: interpreter.environment=previous
        return None
    @property
    def arity(self): return len(self.declaration.params)


class NativeFunction:
    def __init__(self,name,arity,fn): self.name=name; self.arity=arity; self.fn=fn
    def call(self,interpreter,args): return self.fn(*args)
    def __repr__(self): return f"<native {self.name}>"


class Interpreter:
    def __init__(self, module_dir=None):
        self.environment=Environment()
        self.module_dir=Path(module_dir).resolve() if module_dir else Path.cwd().resolve()
        self._module_dirs=[self.module_dir]
        self._imported_modules=set()
        self._active_modules=[]
        self.environment.define("len",NativeFunction("len",1,self._length))
        self.environment.define("type",NativeFunction("type",1,self._type_name))
        self.environment.define("str",NativeFunction("str",1,self._stringify))
        self.environment.define("number",NativeFunction("number",1,self._to_number))
        self.environment.define("clock",NativeFunction("clock",0,lambda: time.time()))
        self.environment.define("serve",NativeFunction("serve",2,self._serve))
        self.environment.define("json_parse",NativeFunction("json_parse",1,self._json_parse))
        self.environment.define("json_stringify",NativeFunction("json_stringify",1,self._json_stringify))
        self.environment.define("keys",NativeFunction("keys",1,self._keys))
        self.environment.define("values",NativeFunction("values",1,self._values))
        self.environment.define("has",NativeFunction("has",2,self._has))
        self.environment.define("push",NativeFunction("push",2,self._push))
        self.environment.define("pop",NativeFunction("pop",1,self._pop))
        self.environment.define("contains",NativeFunction("contains",2,self._contains))
        self.environment.define("upper",NativeFunction("upper",1,lambda value: self._string_method(value, "upper")))
        self.environment.define("lower",NativeFunction("lower",1,lambda value: self._string_method(value, "lower")))
        self.environment.define("trim",NativeFunction("trim",1,lambda value: self._string_method(value, "strip")))
        self.environment.define("split",NativeFunction("split",2,self._split))
        self.environment.define("join",NativeFunction("join",2,self._join))
        self.environment.define("replace",NativeFunction("replace",3,self._replace))
        self.environment.define("starts_with",NativeFunction("starts_with",2,lambda value, prefix: self._string_predicate(value, prefix, "startswith")))
        self.environment.define("ends_with",NativeFunction("ends_with",2,lambda value, suffix: self._string_predicate(value, suffix, "endswith")))
        self.environment.define("abs",NativeFunction("abs",1,self._abs))
        self.environment.define("round",NativeFunction("round",1,self._round))
        self.environment.define("min",NativeFunction("min",2,self._min))
        self.environment.define("max",NativeFunction("max",2,self._max))
        self.environment.define("sqrt",NativeFunction("sqrt",1,self._sqrt))

    def _serve(self, port, handler):
        """Start a bounded single-process development HTTP server."""
        if not self._is_number(port) or int(port) != port or not 1 <= port <= 65535:
            raise RuntimeAshError("serve() expects a valid TCP port between 1 and 65535.")
        if not isinstance(handler, UserFunction):
            raise RuntimeAshError("serve() expects an ASHZ function as its request handler.")

        max_body_bytes = 1024 * 1024
        request_timeout = 10
        interpreter = self

        class RequestHandler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def handle(self):
                try:
                    super().handle()
                except (OSError, TimeoutError):
                    self.close_connection = True

            def _send_error_response(self, status, message):
                payload = message.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(payload)
                self.close_connection = True

            def _handle(self):
                try:
                    if self.headers.get("Transfer-Encoding") is not None:
                        self._send_error_response(501, "Transfer-Encoding is not supported.")
                        return
                    lengths = self.headers.get_all("Content-Length", [])
                    if len(lengths) > 1:
                        self._send_error_response(400, "Multiple Content-Length headers are not allowed.")
                        return
                    raw_length = lengths[0].strip() if lengths else "0"
                    if not raw_length.isascii() or not raw_length.isdigit():
                        self._send_error_response(400, "Invalid Content-Length header.")
                        return
                    length = int(raw_length)
                    if length > max_body_bytes:
                        self._send_error_response(413, "Request body exceeds the 1 MiB limit.")
                        return
                    raw_body = self.rfile.read(length) if length else b""
                    if len(raw_body) != length:
                        self._send_error_response(400, "Incomplete request body.")
                        return
                    try:
                        body_text = raw_body.decode("utf-8")
                    except UnicodeDecodeError:
                        self._send_error_response(400, "Request body must be valid UTF-8.")
                        return

                    parsed = urlsplit(self.path)
                    request = {
                        "method": self.command,
                        "path": parsed.path or "/",
                        "query": {key: values[0] if len(values) == 1 else values
                                  for key, values in parse_qs(parsed.query, keep_blank_values=True).items()},
                        "headers": {key.lower(): value for key, value in self.headers.items()},
                        "body": body_text,
                    }
                    response = handler.call(interpreter, [request])
                    if not isinstance(response, dict):
                        raise RuntimeAshError("HTTP handler must return a response map.")
                    status = response.get("status", 200)
                    body = response.get("body", "")
                    headers = response.get("headers", {})
                    if isinstance(status, bool) or not isinstance(status, int) or not 100 <= status <= 599:
                        raise RuntimeAshError("HTTP response status must be an integer from 100 to 599.")
                    if not isinstance(headers, dict):
                        raise RuntimeAshError("HTTP response headers must be a map.")
                    safe_headers = {}
                    for key, value in headers.items():
                        name = str(key)
                        text_value = str(value)
                        if (not re.fullmatch(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", name)
                                or any(ch in text_value for ch in "\r\n")
                                or name.lower() in ("content-length", "transfer-encoding", "connection")):
                            raise RuntimeAshError("Invalid or reserved HTTP response header.")
                        safe_headers[name] = text_value
                    if isinstance(body, (dict, list)):
                        body = json.dumps(body, ensure_ascii=False, allow_nan=False)
                        safe_headers.setdefault("Content-Type", "application/json; charset=utf-8")
                    else:
                        body = interpreter._stringify(body)
                        safe_headers.setdefault("Content-Type", "text/plain; charset=utf-8")
                    payload = body.encode("utf-8")
                    self.send_response(status)
                    for key, value in safe_headers.items():
                        self.send_header(key, value)
                    self.send_header("Content-Length", str(len(payload)))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(payload)
                    self.close_connection = True
                except (OSError, TimeoutError):
                    self.close_connection = True
                except Exception:
                    self._send_error_response(500, "ASHZ server error.")

            do_GET = _handle
            do_POST = _handle
            do_PUT = _handle
            do_PATCH = _handle
            do_DELETE = _handle
            do_HEAD = _handle
            do_OPTIONS = _handle

            def log_message(self, format, *args):
                print("[ASHZ HTTP]", format % args)

        class BoundedHTTPServer(HTTPServer):
            def get_request(self):
                connection, address = super().get_request()
                connection.settimeout(request_timeout)
                return connection, address

        print(f"ASHZ development server listening on http://127.0.0.1:{int(port)}")
        print(f"ASHZ limits: request body <= {max_body_bytes} bytes; socket timeout {request_timeout}s")
        try:
            BoundedHTTPServer(("127.0.0.1", int(port)), RequestHandler).serve_forever()
        except OSError as exc:
            raise RuntimeAshError(f"Could not start HTTP server: {exc}")

    def _json_parse(self,value):
        if not isinstance(value,str):
            raise RuntimeAshError("json_parse() expects a JSON string.")
        try:
            return json.loads(value, parse_constant=lambda item: (_ for _ in ()).throw(ValueError(f"Invalid JSON constant: {item}")))
        except (json.JSONDecodeError, ValueError) as exc:
            raise RuntimeAshError(f"json_parse() received invalid JSON: {exc}")

    def _json_stringify(self,value):
        try:
            return json.dumps(value, ensure_ascii=False, allow_nan=False)
        except (TypeError, ValueError) as exc:
            raise RuntimeAshError(f"json_stringify() cannot encode this value: {exc}")

    def _keys(self,value):
        if not isinstance(value,dict):
            raise RuntimeAshError("keys() expects a map.")
        return list(value.keys())

    def _values(self,value):
        if not isinstance(value,dict):
            raise RuntimeAshError("values() expects a map.")
        return list(value.values())

    def _has(self,value,key):
        if not isinstance(value,dict):
            raise RuntimeAshError("has() expects a map as its first argument.")
        try:
            return key in value
        except TypeError:
            return False

    def _push(self,value,item):
        if not isinstance(value,list):
            raise RuntimeAshError("push() expects an array as its first argument.")
        value.append(item)
        return len(value)

    def _pop(self,value):
        if not isinstance(value,list):
            raise RuntimeAshError("pop() expects an array.")
        if not value:
            raise RuntimeAshError("pop() cannot remove an item from an empty array.")
        return value.pop()

    def _contains(self,value,item):
        if isinstance(value,dict):
            try:
                return item in value
            except TypeError:
                return False
        if isinstance(value,(list,str)):
            return item in value
        raise RuntimeAshError("contains() expects an array, map or string.")

    def _string_method(self,value,method):
        if not isinstance(value,str):
            raise RuntimeAshError(f"{method}() expects a string.")
        return getattr(value,method)()

    def _string_predicate(self,value,other,method):
        if not isinstance(value,str) or not isinstance(other,str):
            raise RuntimeAshError(f"{method}() expects two strings.")
        return getattr(value,method)(other)

    def _split(self,value,separator):
        if not isinstance(value,str) or not isinstance(separator,str):
            raise RuntimeAshError("split() expects a string and a string separator.")
        if separator == "":
            raise RuntimeAshError("split() separator cannot be empty.")
        return value.split(separator)

    def _join(self,separator,items):
        if not isinstance(separator,str) or not isinstance(items,list) or not all(isinstance(x,str) for x in items):
            raise RuntimeAshError("join() expects a string separator and an array of strings.")
        return separator.join(items)

    def _replace(self,value,old,new):
        if not all(isinstance(x,str) for x in (value,old,new)):
            raise RuntimeAshError("replace() expects three strings.")
        return value.replace(old,new)

    def _abs(self,value):
        self._number(value, type("T", (), {"line": 0})())
        return abs(value)

    def _round(self,value):
        self._number(value, type("T", (), {"line": 0})())
        return round(value)

    def _min(self,left,right):
        self._number(left, type("T", (), {"line": 0})())
        self._number(right, type("T", (), {"line": 0})())
        return min(left,right)

    def _max(self,left,right):
        self._number(left, type("T", (), {"line": 0})())
        self._number(right, type("T", (), {"line": 0})())
        return max(left,right)

    def _sqrt(self,value):
        self._number(value, type("T", (), {"line": 0})())
        if value < 0:
            raise RuntimeAshError("sqrt() expects a non-negative number.")
        return math.sqrt(value)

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

    def _import_module(self, statement):
        requested = Path(statement.path.literal)
        if requested.is_absolute():
            raise RuntimeAshError(f"Imports must use relative paths at line {statement.path.line}.")
        candidate = (self._module_dirs[-1] / requested).resolve()
        try:
            candidate.relative_to(self.module_dir)
        except ValueError:
            raise RuntimeAshError(f"Import path escapes the project directory at line {statement.path.line}.")
        if candidate.suffix != ".ashz":
            raise RuntimeAshError(f"ASHZ modules must use the .ashz extension at line {statement.path.line}.")
        if not candidate.is_file():
            raise RuntimeAshError(f"Module not found: {requested} at line {statement.path.line}.")
        if candidate in self._active_modules:
            chain = " -> ".join(p.name for p in self._active_modules + [candidate])
            raise RuntimeAshError(f"Cyclic module import: {chain}.")
        if candidate in self._imported_modules:
            return
        from .lexer import Lexer
        from .parser import Parser
        try:
            source = candidate.read_text(encoding="utf-8")
        except OSError as exc:
            raise RuntimeAshError(f"Could not read module {requested}: {exc}")
        self._active_modules.append(candidate)
        self._module_dirs.append(candidate.parent)
        try:
            self.interpret(Parser(Lexer(source).scan_tokens()).parse())
            self._imported_modules.add(candidate)
        finally:
            self._module_dirs.pop()
            self._active_modules.pop()

    def _execute(self,s):
        if isinstance(s,Import): self._import_module(s)
        elif isinstance(s,Let): self.environment.define(s.name.lexeme,self._eval(s.initializer),s.type_name)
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
