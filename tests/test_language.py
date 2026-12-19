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

    def test_precedence(self):
        self.assertEqual(execute("let x = 2 + 3 * 4; show x;"), "14\n")

    def test_if_else(self):
        source = 'if (20 >= 18) { show "adult"; } else { show "minor"; }'
        self.assertEqual(execute(source), "adult\n")

    def test_concat(self):
        self.assertEqual(execute('let n = "Ash"; show "Hi " + n;'), "Hi Ash\n")


if __name__ == "__main__":
    unittest.main()
