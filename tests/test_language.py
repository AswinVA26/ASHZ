import io
import unittest
from contextlib import redirect_stdout

from ashzlang.lexer import Lexer
from ashzlang.parser import Parser
from ashzlang.interpreter import Interpreter


def execute(source):
    program = Parser(Lexer(source).scan_tokens()).parse()
    output = io.StringIO()
    with redirect_stdout(output):
        Interpreter().interpret(program)
    return output.getvalue()


class LanguageTests(unittest.TestCase):
    def test_string(self):
        self.assertEqual(execute('show "hello";'), "hello\n")

    def test_operator_precedence(self):
        self.assertEqual(execute("let x = 2 + 3 * 4; show x;"), "14\n")

    def test_if_else(self):
        self.assertEqual(execute('if (20 >= 18) { show "adult"; } else { show "minor"; }'), "adult\n")

    def test_string_concatenation(self):
        self.assertEqual(execute('let n = "Ash"; show "Hi " + n;'), "Hi Ash\n")

    def test_while_and_assignment(self):
        self.assertEqual(execute("let n = 0; while (n < 3) { n = n + 1; } show n;"), "3\n")

    def test_logical_operators(self):
        self.assertEqual(execute('show true and (false or true);'), "true\n")

    def test_function_call(self):
        self.assertEqual(execute("fun add(a, b) { return a + b; } show add(4, 5);"), "9\n")

    def test_recursion(self):
        source = "fun fact(n) { if (n <= 1) { return 1; } return n * fact(n - 1); } show fact(5);"
        self.assertEqual(execute(source), "120\n")


if __name__ == "__main__":
    unittest.main()
