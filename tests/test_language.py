import io
import json
import unittest
import socket
import threading
import time
import tempfile
import sys
import subprocess
from unittest.mock import patch
from pathlib import Path
from urllib.request import urlopen
from contextlib import redirect_stdout, redirect_stderr

from ashzlang.lexer import Lexer
from ashzlang.parser import Parser
from ashzlang.interpreter import Interpreter
from ashzlang.bytecode import BytecodeCompiler, BytecodeVM
from ashzlang.errors import RuntimeAshError
from ashzlang.cli import main as cli_main
from ashzlang.formatter import Formatter, FormatError
from ashzlang.type_checker import TypeChecker, TypeCheckError
from ashzlang.packages import PackageError, init_project, add_local_package, list_packages, remove_package


def execute(source):
    program = Parser(Lexer(source).scan_tokens()).parse()
    output = io.StringIO()
    with redirect_stdout(output):
        Interpreter().interpret(program)
    return output.getvalue()


class LanguageTests(unittest.TestCase):
    def test_lexer_tracks_columns_across_lines(self):
        tokens = Lexer("let value = 1;\n  show value;").scan_tokens()
        show_token = next(token for token in tokens if token.lexeme == "show")
        self.assertEqual((show_token.line, show_token.column), (2, 3))

    def test_lexer_error_includes_line_and_column(self):
        from ashzlang.errors import LexError
        with self.assertRaises(LexError) as caught:
            Lexer("let value = 1;\n  show @;").scan_tokens()
        self.assertEqual((caught.exception.line, caught.exception.column), (2, 8))

    def test_unknown_string_escape_includes_line_and_column(self):
        from ashzlang.errors import LexError
        with self.assertRaises(LexError) as caught:
            Lexer('show "bad\\q";').scan_tokens()
        self.assertEqual((caught.exception.line, caught.exception.column), (1, 11))

    def test_formatter_is_idempotent_and_preserves_program_behavior(self):
        source = 'let total=2+3*4;show total;'
        formatter = Formatter()
        formatted = formatter.format_source(source)
        self.assertEqual(formatter.format_source(formatted), formatted)
        self.assertEqual(execute(formatted), execute(source))

    def test_formatter_formats_functions_and_blocks(self):
        source = 'fun add(a,b){return a+b;}show add(2,3);'
        formatted = Formatter().format_source(source)
        self.assertIn('fun add(a, b) {', formatted)
        self.assertIn('return (a + b);', formatted)
        self.assertEqual(execute(formatted), "5\n")

    def test_formatter_refuses_to_drop_comments(self):
        with self.assertRaises(FormatError):
            Formatter().format_source('show 1; // keep this comment')

    def test_cli_format_check_detects_unformatted_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "format.ashz"
            source.write_text('show 1;', encoding="utf-8")
            errors = io.StringIO()
            with patch.object(sys, "argv", ["ashz", "format", "--check", str(source)]):
                with redirect_stdout(errors):
                    self.assertEqual(cli_main(), 1)
            self.assertIn("ASHZ format needed:", errors.getvalue())

    def test_parser_error_includes_line_and_column(self):
        from ashzlang.errors import ParseError
        with self.assertRaises(ParseError) as caught:
            Parser(Lexer("let = 1;").scan_tokens()).parse()
        self.assertEqual((caught.exception.line, caught.exception.column), (1, 5))

    def test_cli_check_prints_source_caret_for_syntax_error(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "invalid.ashz"
            source.write_text("let = 1;", encoding="utf-8")
            errors = io.StringIO()
            with patch.object(sys, "argv", ["ashz", "check", str(source)]):
                with redirect_stderr(errors):
                    self.assertEqual(cli_main(), 1)
            self.assertIn(f"{source}:1:5", errors.getvalue())
            self.assertIn("1 | let = 1;", errors.getvalue())
            self.assertIn("^", errors.getvalue())

    def test_root_script_exposes_check_command(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "valid.ashz"
            source.write_text('show "not executed";', encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(Path(__file__).resolve().parents[1] / "ashz.py"), "check", str(source)],
                capture_output=True, text=True, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("ASHZ check passed:", result.stdout)
            self.assertNotIn("not executed", result.stdout)

    def test_cli_check_accepts_valid_source_without_running_it(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "valid.ashz"
            source.write_text('show "not executed";', encoding="utf-8")
            output = io.StringIO()
            with patch.object(sys, "argv", ["ashz", "check", str(source)]):
                with redirect_stdout(output):
                    self.assertEqual(cli_main(), 0)
            self.assertIn("ASHZ check passed:", output.getvalue())
            self.assertNotIn("not executed", output.getvalue())

    def test_cli_check_reports_invalid_source(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "invalid.ashz"
            source.write_text("let = ;", encoding="utf-8")
            errors = io.StringIO()
            with patch.object(sys, "argv", ["ashz", "check", str(source)]):
                with redirect_stderr(errors):
                    self.assertEqual(cli_main(), 1)
            self.assertIn("ASHZ error:", errors.getvalue())

    def test_static_type_checker_accepts_typed_program(self):
        source = """
let score: number = 10;
fun double(value: number): number {
    return value * 2;
}
let result: number = double(score);
show result;
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_rejects_wrong_initializer_and_assignment(self):
        for source in [
            'let score: number = "high";',
            'let score: number = 10; score = "high";',
        ]:
            program = Parser(Lexer(source).scan_tokens()).parse()
            with self.assertRaises(TypeCheckError):
                TypeChecker().check(program)

    def test_static_type_checker_infers_homogeneous_array_elements(self):
        source = """
let scores = [10, 20, 30];
let first: number = scores[0];
for (score in scores) {
    let doubled: number = score * 2;
}
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_rejects_wrong_array_element_assignment(self):
        source = 'let scores = [10, 20]; scores[0] = "high";'
        program = Parser(Lexer(source).scan_tokens()).parse()
        with self.assertRaisesRegex(TypeCheckError, "array element of type number"):
            TypeChecker().check(program)

    def test_static_type_checker_rejects_incompatible_array_reassignment(self):
        source = 'let scores = [10, 20]; scores = ["high", "low"];'
        program = Parser(Lexer(source).scan_tokens()).parse()
        with self.assertRaises(TypeCheckError):
            TypeChecker().check(program)

    def test_static_type_checker_uses_any_for_mixed_array_elements(self):
        source = 'let values = [10, "mixed", true]; let item: any = values[0];'
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_infers_array_concatenation(self):
        source = 'let values = [1, 2] + [3, 4]; let item: number = values[0];'
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_infers_map_key_and_value_types(self):
        source = """
let profile = {"name": "ASHZ", "language": "AshZ"};
let name: string = profile["name"];
let fields = keys(profile);
let field_values = values(profile);
for (key in profile) {
    let field: string = key;
}
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_validates_array_and_string_indexes(self):
        for source in [
            'let scores = [10, 20]; show scores["first"];',
            'let text = "ASHZ"; show text[true];',
            'let text = "ASHZ"; text[0] = "X";',
        ]:
            program = Parser(Lexer(source).scan_tokens()).parse()
            with self.assertRaises(TypeCheckError):
                TypeChecker().check(program)

    def test_static_type_checker_rejects_invalid_map_key_and_value_types(self):
        for source in [
            'let profile = {"name": "ASHZ"}; show profile[1];',
            'let profile = {"name": "ASHZ"}; profile["name"] = 42;',
            'let profile = {"name": "ASHZ"}; has(profile, 1);',
        ]:
            program = Parser(Lexer(source).scan_tokens()).parse()
            with self.assertRaises(TypeCheckError):
                TypeChecker().check(program)

    def test_static_type_checker_checks_collection_helper_types(self):
        valid = 'let scores = [1, 2]; push(scores, 3); let last: number = pop(scores); let profile = {"name": "ASHZ"}; let names = keys(profile);'
        program = Parser(Lexer(valid).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))
        for source in [
            'let scores = [1, 2]; push(scores, "bad");',
            'let scores = [1, 2]; contains(scores, "bad");',
            'let profile = {"name": "ASHZ"}; has(profile, 1);',
        ]:
            program = Parser(Lexer(source).scan_tokens()).parse()
            with self.assertRaises(TypeCheckError):
                TypeChecker().check(program)

    def test_static_type_checker_infers_unannotated_function_return_type(self):
        source = """
fun get_score() {
    return 42;
}
let score: number = get_score();
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_infers_chained_forward_function_returns(self):
        source = """
let score: number = get_score();
fun get_score() {
    return calculate_score();
}
fun calculate_score() {
    return 42;
}
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_rejects_mismatch_before_function_declaration(self):
        source = """
let score: string = get_score();
fun get_score() {
    return 42;
}
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        with self.assertRaisesRegex(TypeCheckError, "initialized with number"):
            TypeChecker().check(program)

    def test_static_type_checker_rejects_inferred_return_type_mismatch(self):
        source = """
fun get_score() {
    return 42;
}
let score: string = get_score();
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        with self.assertRaisesRegex(TypeCheckError, "initialized with number"):
            TypeChecker().check(program)

    def test_static_type_checker_keeps_mixed_function_returns_dynamic(self):
        source = """
fun choose(flag: boolean) {
    if (flag) { return 42; } else { return "unknown"; }
}
let result: any = choose(true);
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_rejects_missing_return_path(self):
        source = 'fun score(active: boolean): number { if (active) { return 10; } }'
        program = Parser(Lexer(source).scan_tokens()).parse()
        with self.assertRaisesRegex(TypeCheckError, "does not return a value on every path"):
            TypeChecker().check(program)

    def test_static_type_checker_accepts_returns_from_both_if_branches(self):
        source = """
fun score(active: boolean): number {
    if (active) {
        return 10;
    } else {
        return 0;
    }
}
show score(true);
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        self.assertTrue(TypeChecker().check(program))

    def test_static_type_checker_rejects_wrong_function_argument_and_return(self):
        bad_argument = 'fun greet(name: string): string { return name; } greet(42);'
        program = Parser(Lexer(bad_argument).scan_tokens()).parse()
        with self.assertRaises(TypeCheckError):
            TypeChecker().check(program)
        bad_return = 'fun score(): number { return "ten"; }'
        program = Parser(Lexer(bad_return).scan_tokens()).parse()
        with self.assertRaises(TypeCheckError):
            TypeChecker().check(program)

    def test_cli_check_reports_static_type_error(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "wrong-type.ashz"
            source.write_text('let score: number = "high";', encoding="utf-8")
            errors = io.StringIO()
            with patch.object(sys, "argv", ["ashz", "check", str(source)]):
                with redirect_stderr(errors):
                    self.assertEqual(cli_main(), 1)
            self.assertIn("declared number but initialized with string", errors.getvalue())
            self.assertIn(f"{source}:1:", errors.getvalue())

    def test_project_init_creates_manifest_entry_and_lockfile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "sample-app"
            manifest = init_project(root)
            self.assertTrue(manifest.is_file())
            self.assertTrue((root / "main.ashz").is_file())
            self.assertTrue((root / "ashz.lock").is_file())
            self.assertEqual(list_packages(root), {})

    def test_local_package_add_list_and_remove(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "app"
            source = Path(directory) / "math-kit"
            init_project(root)
            source.mkdir()
            (source / "main.ashz").write_text('fun double(value) { return value * 2; }\\n', encoding="utf-8")
            installed = add_local_package(root, "math-kit", source)
            self.assertTrue((installed / "main.ashz").is_file())
            self.assertEqual(list_packages(root)["math-kit"]["path"], "packages/math-kit")
            lock = __import__("json").loads((root / "ashz.lock").read_text(encoding="utf-8"))
            self.assertIn("math-kit", lock["dependencies"])
            remove_package(root, "math-kit")
            self.assertEqual(list_packages(root), {})
            self.assertFalse(installed.exists())

    def test_local_package_removal_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            init_project(root)
            outside = Path(directory) / "keep.txt"
            outside.write_text("do not delete", encoding="utf-8")
            manifest = root / "ashz.json"
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["dependencies"]["../keep.txt"] = {"type": "path", "path": "../keep.txt"}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(PackageError):
                remove_package(root, "../keep.txt")
            self.assertEqual(outside.read_text(encoding="utf-8"), "do not delete")

    def test_package_manifest_rejects_unsafe_dependency_entries(self):
        invalid_dependencies = [
            {"../outside": {"type": "path", "path": "../outside"}},
            {"math-kit": {"type": "git", "path": "packages/math-kit"}},
            {"math-kit": {"type": "path", "path": "../outside"}},
            {"math-kit": "packages/math-kit"},
        ]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            init_project(root)
            manifest = root / "ashz.json"
            for dependencies in invalid_dependencies:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                data["dependencies"] = dependencies
                manifest.write_text(json.dumps(data), encoding="utf-8")
                with self.assertRaises(PackageError):
                    list_packages(root)
            data = json.loads(manifest.read_text(encoding="utf-8"))
            data["dependencies"] = {}
            manifest.write_text(json.dumps(data), encoding="utf-8")

    def test_package_manager_rejects_out_of_sync_lockfile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            init_project(root)
            lockfile = root / "ashz.lock"
            lock = json.loads(lockfile.read_text(encoding="utf-8"))
            lock["dependencies"]["stale"] = {
                "type": "path", "path": "packages/stale"
            }
            lockfile.write_text(json.dumps(lock), encoding="utf-8")
            with self.assertRaisesRegex(PackageError, "out of sync"):
                list_packages(root)
            with self.assertRaisesRegex(PackageError, "out of sync"):
                remove_package(root, "missing")

    def test_package_manager_rejects_malformed_lockfile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            init_project(root)
            (root / "ashz.lock").write_text('{"lockfile_version": 2}', encoding="utf-8")
            with self.assertRaisesRegex(PackageError, "lockfile_version 1"):
                list_packages(root)

    def test_package_manager_accepts_missing_legacy_lockfile(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            init_project(root)
            (root / "ashz.lock").unlink()
            self.assertEqual(list_packages(root), {})

    def test_local_package_rejects_invalid_or_incomplete_source(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "app"
            source = Path(directory) / "empty-package"
            init_project(root)
            source.mkdir()
            with self.assertRaises(PackageError):
                add_local_package(root, "../escape", source)
            with self.assertRaises(PackageError):
                add_local_package(root, "empty", source)

    def test_cli_init_creates_project(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "new-app"
            with patch.object(sys, "argv", ["ashz", "init", str(target)]):
                self.assertEqual(cli_main(), 0)
            self.assertTrue((target / "ashz.json").is_file())

    def test_keyword_lexemes_keep_first_character(self):
        tokens = Lexer("return true false type").scan_tokens()
        self.assertEqual([token.lexeme for token in tokens[:-1]], ["return", "true", "false", "type"])
        self.assertEqual([token.type.name for token in tokens[:-1]], ["RETURN", "TRUE", "FALSE", "IDENTIFIER"])
    def test_string(self):
        self.assertEqual(execute('show "hello";'), "hello\n")

    def test_string_escape_sequences(self):
        self.assertEqual(execute('show "line\nquote: \\"";'), 'line\nquote: "\n')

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

    def test_array_index_and_mutation(self):
        self.assertEqual(execute("let a = [2, 4]; a[1] = 9; show a[1];"), "9\n")

    def test_map_lookup_and_assignment(self):
        self.assertEqual(execute('let m = {"name": "ASHZ"}; m["version"] = 3; show m["name"]; show m["version"];'), "ASHZ\n3\n")

    def test_for_in_and_len(self):
        self.assertEqual(execute("let a = [1, 2, 3]; let s = 0; for (n in a) { s = s + n; } show s; show len(a);"), "6\n3\n")

    def test_http_server_routes_and_json(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]

        source = f'''
fun handle(request) {{
    if (request["path"] == "/health") {{
        return {{"status": 200, "body": {{"ok": true, "language": "ASHZ"}}}};
    }}
    return {{"status": 404, "body": "missing"}};
}}
serve({port}, handle);
'''
        interpreter = Interpreter()
        program = Parser(Lexer(source).scan_tokens()).parse()
        server_thread = threading.Thread(
            target=interpreter.interpret, args=(program,), daemon=True
        )
        server_thread.start()

        response = None
        for _ in range(50):
            try:
                with urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as result:
                    response = result.read().decode("utf-8")
                break
            except OSError:
                time.sleep(0.05)

        self.assertIsNotNone(response, "ASHZ HTTP server did not start")
        self.assertIn('"ok": true', response)
        self.assertIn('"language": "ASHZ"', response)

    def test_json_parse_and_stringify(self):
        source = r'''
let data = json_parse("{\"name\":\"ASHZ\",\"items\":[1,2,3],\"active\":true}");
show data["name"];
show len(data["items"]);
show json_stringify(data);
'''
        output = execute(source)
        self.assertIn("ASHZ\n3\n", output)
        self.assertIn('"active": true', output)
        self.assertIn('"items": [1, 2, 3]', output)

    def test_json_parse_rejects_invalid_json(self):
        program = Parser(Lexer('show json_parse("{bad json}");').scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            Interpreter().interpret(program)

    def test_collection_helpers(self):
        source = """
let items = [3, 5];
show push(items, 8);
show pop(items);
show len(items);
let profile = {"name": "ASHZ", "version": 4};
show keys(profile);
show values(profile);
show has(profile, "name");
show contains(profile, "missing");
show contains(items, 3);
show contains("ASHZ", "HZ");
"""
        self.assertEqual(
            execute(source),
            '3\n8\n2\n[name, version]\n[ASHZ, 4]\ntrue\nfalse\ntrue\ntrue\n'
        )

    def test_collection_helpers_validate_types(self):
        program = Parser(Lexer('show push("no", 1);').scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            Interpreter().interpret(program)
        program = Parser(Lexer('show pop([]);').scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            Interpreter().interpret(program)

    def test_string_and_math_standard_library(self):
        source = """
show upper("ashz");
show lower("LANGUAGE");
show trim("  hello  ");
show split("red,green,blue", ",");
show join("-", ["a", "b", "c"]);
show replace("hello world", "world", "ASHZ");
show starts_with("ASHZ", "AS");
show ends_with("ASHZ", "HZ");
show abs(-7);
show round(3.6);
show min(4, 9);
show max(4, 9);
show sqrt(81);
"""
        self.assertEqual(
            execute(source),
            'ASHZ\nlanguage\nhello\n[red, green, blue]\na-b-c\nhello ASHZ\ntrue\ntrue\n7\n4\n4\n9\n9.0\n'
        )

    def test_string_and_math_helpers_validate_inputs(self):
        for source in ['show upper(4);', 'show split("abc", "");', 'show sqrt(-1);']:
            program = Parser(Lexer(source).scan_tokens()).parse()
            with self.assertRaises(RuntimeAshError):
                Interpreter().interpret(program)

    def test_relative_module_imports_and_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "shared.ashz").write_text(
                'show "loaded"; fun greet(name) { return "Hello " + name; }',
                encoding="utf-8",
            )
            source = 'import "shared.ashz"; import "shared.ashz"; show greet("ASHZ");'
            program = Parser(Lexer(source).scan_tokens()).parse()
            output = io.StringIO()
            with redirect_stdout(output):
                Interpreter(module_dir=root).interpret(program)
            self.assertEqual(output.getvalue(), "loaded\nHello ASHZ\n")

    def test_missing_module_raises_runtime_error(self):
        with tempfile.TemporaryDirectory() as directory:
            program = Parser(Lexer('import "missing.ashz";').scan_tokens()).parse()
            with self.assertRaises(RuntimeAshError):
                Interpreter(module_dir=directory).interpret(program)

    def test_typed_variables_and_function_signatures(self):
        source = """
let score: number = 98;
fun greet(name: string): string {
    return "Hello " + name;
}
show score;
show greet("ASHZ");
"""
        self.assertEqual(execute(source), "98\nHello ASHZ\n")

    def test_typed_variable_rejects_wrong_assignment(self):
        source = 'let score: number = 10; score = "high";'
        program = Parser(Lexer(source).scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            Interpreter().interpret(program)

    def test_typed_function_rejects_wrong_argument_and_return(self):
        bad_argument = 'fun greet(name: string) { return name; } greet(42);'
        program = Parser(Lexer(bad_argument).scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            Interpreter().interpret(program)
        bad_return = 'fun score(): number { return "ten"; } score();'
        program = Parser(Lexer(bad_return).scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            Interpreter().interpret(program)

    def test_bytecode_vm_arithmetic_variables_and_output(self):
        source = 'let base = 7; let total = base * 6 + 2; show total; show "ASHZ " + "VM";'
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "44\nASHZ VM\n")

    def test_bytecode_vm_assignment_and_comparison(self):
        source = 'let score = 10; score = score + 5; show score >= 15;'
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "true\n")

    def test_bytecode_vm_if_else_and_while(self):
        source = """
let n = 0;
let total = 0;
while (n < 4) {
    if (n == 2) { total = total + 10; } else { total = total + n; }
    n = n + 1;
}
show total;
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "14\n")

    def test_bytecode_vm_collections_and_for_in(self):
        source = """
let items = [2, 3, 4];
items[1] = 8;
let total = 0;
for (value in items) { total = total + value; }
let profile = {"name": "ASHZ"};
profile["version"] = 8;
show total;
show profile["name"];
show profile["version"];
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "14\nASHZ\n8\n")

    def test_bytecode_vm_logical_short_circuit(self):
        source = 'show false and (1 / 0); show true or (1 / 0);'
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "false\ntrue\n")

    def test_bytecode_vm_functions_recursion_and_closures(self):
        source = """
fun factorial(n) {
    if (n <= 1) { return 1; }
    return n * factorial(n - 1);
}
fun make_adder(base) {
    fun add(value) { return base + value; }
    return add;
}
let add_five = make_adder(5);
show factorial(5);
show add_five(7);
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "120\n12\n")

    def test_bytecode_vm_builtin_functions(self):
        source = """
let items = [2, 4];
show len(items);
show push(items, 8);
show pop(items);
show upper("ashz");
show join("-", ["A", "B"]);
show type(items);
show number("42");
"""
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "2\n3\n8\nASHZ\nA-B\narray\n42\n")

    def test_bytecode_vm_typed_variables_and_assignments(self):
        source = 'let score: number = 10; score = score + 2; let label: string = "ASHZ"; show score; show label;'
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "12\nASHZ\n")

    def test_bytecode_vm_rejects_wrong_typed_assignment(self):
        program = Parser(Lexer('let score: number = 10; score = "wrong";').scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            BytecodeVM().run(BytecodeCompiler().compile(program))

    def test_bytecode_vm_typed_function_parameters_and_return(self):
        source = 'fun double(value: number): number { return value * 2; } show double(6);'
        program = Parser(Lexer(source).scan_tokens()).parse()
        output = io.StringIO()
        with redirect_stdout(output):
            BytecodeVM().run(BytecodeCompiler().compile(program))
        self.assertEqual(output.getvalue(), "12\n")
        bad = Parser(Lexer('fun bad(): number { return "no"; } bad();').scan_tokens()).parse()
        with self.assertRaises(RuntimeAshError):
            BytecodeVM().run(BytecodeCompiler().compile(bad))

    def test_bytecode_disassembler(self):
        from ashzlang.bytecode import disassemble
        program = Parser(Lexer('let answer = 42; show answer;').scan_tokens()).parse()
        listing = disassemble(BytecodeCompiler().compile(program))
        self.assertIn("CONST 42", listing)
        self.assertIn("PRINT", listing)
        self.assertTrue(listing.endswith("HALT"))

    def test_bytecode_vm_relative_module_imports_and_cache(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "shared.ashz").write_text(
                'show "loaded"; fun greet(name) { return "Hello " + name; }',
                encoding="utf-8",
            )
            source = 'import "shared.ashz"; import "shared.ashz"; show greet("ASHZ");'
            program = Parser(Lexer(source).scan_tokens()).parse()
            code = BytecodeCompiler().compile(program, module_dir=root)
            output = io.StringIO()
            with redirect_stdout(output):
                BytecodeVM().run(code)
            self.assertEqual(output.getvalue(), "loaded\nHello ASHZ\n")

    def test_bytecode_vm_nested_relative_module_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "lib").mkdir()
            (root / "lib" / "nested.ashz").write_text(
                'fun nested_value() { return "nested"; }', encoding="utf-8"
            )
            (root / "lib" / "main.ashz").write_text(
                'import "nested.ashz"; fun module_value() { return nested_value(); }',
                encoding="utf-8",
            )
            program = Parser(Lexer('import "lib/main.ashz"; show module_value();').scan_tokens()).parse()
            output = io.StringIO()
            with redirect_stdout(output):
                BytecodeVM().run(BytecodeCompiler().compile(program, module_dir=root))
            self.assertEqual(output.getvalue(), "nested\n")

    def test_bytecode_vm_rejects_missing_module(self):
        with tempfile.TemporaryDirectory() as directory:
            program = Parser(Lexer('import "missing.ashz";').scan_tokens()).parse()
            with self.assertRaisesRegex(RuntimeAshError, "Module not found"):
                BytecodeCompiler().compile(program, module_dir=directory)

    def test_bytecode_vm_rejects_module_path_escape(self):
        with tempfile.TemporaryDirectory() as directory:
            program = Parser(Lexer('import "../outside.ashz";').scan_tokens()).parse()
            with self.assertRaisesRegex(RuntimeAshError, "escapes the project directory"):
                BytecodeCompiler().compile(program, module_dir=directory)

    def test_bytecode_vm_rejects_invalid_module_extension(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory) / "module.txt").write_text("show 1;", encoding="utf-8")
            program = Parser(Lexer('import "module.txt";').scan_tokens()).parse()
            with self.assertRaisesRegex(RuntimeAshError, "must use the .ashz extension"):
                BytecodeCompiler().compile(program, module_dir=directory)

    def test_bytecode_vm_detects_circular_module_imports(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "a.ashz").write_text('import "b.ashz";', encoding="utf-8")
            (root / "b.ashz").write_text('import "a.ashz";', encoding="utf-8")
            program = Parser(Lexer('import "a.ashz";').scan_tokens()).parse()
            with self.assertRaisesRegex(RuntimeAshError, "Cyclic module import"):
                BytecodeCompiler().compile(program, module_dir=root)

    def test_cli_vm_resolves_imports_relative_to_source_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            elsewhere = root / "elsewhere"
            project.mkdir()
            elsewhere.mkdir()
            (project / "math.ashz").write_text(
                "fun double(value) { return value * 2; }", encoding="utf-8"
            )
            source = project / "main.ashz"
            source.write_text(
                'import "math.ashz"; show double(21);', encoding="utf-8"
            )
            output = io.StringIO()
            with patch("pathlib.Path.cwd", return_value=elsewhere), patch.object(
                sys, "argv", ["ashz", "run", str(source), "--engine", "vm"]
            ), redirect_stdout(output):
                self.assertEqual(cli_main(), 0)
            self.assertEqual(output.getvalue(), "42\n")

    def test_cli_vm_disassemble_resolves_imports_relative_to_source_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "project"
            elsewhere = root / "elsewhere"
            project.mkdir()
            elsewhere.mkdir()
            (project / "math.ashz").write_text(
                "fun double(value) { return value * 2; }", encoding="utf-8"
            )
            source = project / "main.ashz"
            source.write_text('import "math.ashz"; show double(21);', encoding="utf-8")
            output = io.StringIO()
            with patch("pathlib.Path.cwd", return_value=elsewhere), patch.object(
                sys, "argv", ["ashz", "disassemble", str(source)]
            ), redirect_stdout(output):
                self.assertEqual(cli_main(), 0)
            self.assertIn("MAKE_FUNCTION", output.getvalue())
            self.assertIn("double", output.getvalue())

    def test_http_server_accepts_normal_request(self):
        interpreter = Interpreter()
        program = Parser(Lexer('fun handler(request) { return {"status": 200, "body": "ASHZ OK"}; }').scan_tokens()).parse()
        interpreter.interpret(program)
        handler = interpreter.environment.values["handler"]
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        thread = threading.Thread(target=interpreter._serve, args=(port, handler), daemon=True)
        with redirect_stdout(io.StringIO()):
            thread.start()
            deadline = time.time() + 3
            response = None
            while time.time() < deadline:
                try:
                    response = urlopen(f"http://127.0.0.1:{port}/health", timeout=1)
                    break
                except OSError:
                    time.sleep(0.05)
            self.assertIsNotNone(response)
            self.assertEqual(response.status, 200)
            self.assertEqual(response.read().decode(), "ASHZ OK")

    def test_http_server_rejects_oversized_request_body(self):
        interpreter = Interpreter()
        program = Parser(Lexer('fun handler(request) { return {"status": 200, "body": "accepted"}; }').scan_tokens()).parse()
        interpreter.interpret(program)
        handler = interpreter.environment.values["handler"]
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        thread = threading.Thread(target=interpreter._serve, args=(port, handler), daemon=True)
        with redirect_stdout(io.StringIO()):
            thread.start()
            deadline = time.time() + 3
            connected = False
            while time.time() < deadline:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        connected = True
                    break
                except OSError:
                    time.sleep(0.05)
            self.assertTrue(connected)
            with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
                client.sendall(
                    b"POST / HTTP/1.1\r\nHost: localhost\r\n"
                    b"Content-Length: 1048577\r\nConnection: close\r\n\r\n"
                )
                chunks = []
                while True:
                    chunk = client.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
                result = b"".join(chunks)
            self.assertTrue(result.startswith(b"HTTP/1.1 413 "), result)
            self.assertIn(b"1 MiB limit", result)

    def test_http_server_rejects_malformed_content_length(self):
        interpreter = Interpreter()
        program = Parser(Lexer('fun handler(request) { return {"status": 200, "body": "accepted"}; }').scan_tokens()).parse()
        interpreter.interpret(program)
        handler = interpreter.environment.values["handler"]
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        thread = threading.Thread(target=interpreter._serve, args=(port, handler), daemon=True)
        with redirect_stdout(io.StringIO()):
            thread.start()
            deadline = time.time() + 3
            while time.time() < deadline:
                try:
                    with socket.create_connection(("127.0.0.1", port), timeout=1):
                        break
                except OSError:
                    time.sleep(0.05)
            with socket.create_connection(("127.0.0.1", port), timeout=2) as client:
                client.sendall(
                    b"POST / HTTP/1.1\r\nHost: localhost\r\n"
                    b"Content-Length: -1\r\nConnection: close\r\n\r\n"
                )
                chunks = []
                while True:
                    chunk = client.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
                result = b"".join(chunks)
            self.assertIn(b"400 Bad Request", result)
            self.assertIn(b"Invalid Content-Length", result)

    def test_type_and_number(self):
        self.assertEqual(execute('show type([1]); show number("42");'), "array\n42\n")


if __name__ == "__main__":
    unittest.main()
