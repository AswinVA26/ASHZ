import io
import json
import unittest

from ashzlang.lsp import ASHZLanguageServer


class LanguageServerTests(unittest.TestCase):
    def make_server(self):
        output = io.BytesIO()
        return ASHZLanguageServer(input_stream=io.BytesIO(), output_stream=output), output

    def test_initialize_advertises_editor_capabilities(self):
        server, output = self.make_server()
        server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        payload = output.getvalue().split(b"\r\n\r\n", 1)[1]
        response = json.loads(payload)
        self.assertTrue(response["result"]["capabilities"]["hoverProvider"])
        self.assertTrue(response["result"]["capabilities"]["completionProvider"])

    def test_completion_includes_ashz_keywords_and_builtins(self):
        result = ASHZLanguageServer._completion()
        labels = {item["label"] for item in result["items"]}
        self.assertIn("fun", labels)
        self.assertIn("show", labels)
        self.assertIn("json_parse", labels)

    def test_hover_documents_keywords_builtins_and_types(self):
        self.assertIn("Declare a function", ASHZLanguageServer._hover("fun")["contents"]["value"])
        self.assertIn("Square root", ASHZLanguageServer._hover("sqrt")["contents"]["value"])
        self.assertIn("Convert a value to a number", ASHZLanguageServer._hover("number")["contents"]["value"])
        self.assertIn("Mutable ordered collection", ASHZLanguageServer._hover("array")["contents"]["value"])
        self.assertIsNone(ASHZLanguageServer._hover("not_a_keyword"))

    def test_diagnostics_report_valid_and_invalid_source(self):
        self.assertEqual(ASHZLanguageServer._diagnostics("let count: number = 3; show count;"), [])
        diagnostics = ASHZLanguageServer._diagnostics("let count: number = \"wrong\";")
        self.assertEqual(len(diagnostics), 1)
        self.assertEqual(diagnostics[0]["severity"], 1)
        self.assertIn("declared number", diagnostics[0]["message"])

    def test_go_to_definition_resolves_variable_and_function_names(self):
        server, output = self.make_server()
        uri = "file:///demo.ashz"
        source = "fun greet(name: string) { show name; }\nlet answer = 42;\nshow answer;"
        server.documents[uri] = source
        result = server._definition(uri, source, {"line": 2, "character": 7})
        self.assertEqual(result["uri"], uri)
        self.assertEqual(result["range"]["start"], {"line": 1, "character": 4})
        parameter = server._definition(uri, source, {"line": 0, "character": 32})
        self.assertEqual(parameter["range"]["start"], {"line": 0, "character": 10})

    def test_go_to_definition_resolves_imported_module_function(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "math.ashz").write_text(
                "fun double(value) { return value * 2; }\n", encoding="utf-8"
            )
            server, _ = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            source = 'import "math.ashz";\nshow double(4);'
            result = server._definition(uri, source, {"line": 1, "character": 8})
            self.assertEqual(result["uri"], (root / "math.ashz").as_uri())
            self.assertEqual(result["range"]["start"], {"line": 0, "character": 4})

    def test_go_to_definition_does_not_follow_import_outside_workspace(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "workspace"
            root.mkdir()
            outside = Path(directory) / "outside.ashz"
            outside.write_text("fun secret() { return 1; }", encoding="utf-8")
            server, _ = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            source = 'import "../outside.ashz";\nshow secret();'
            self.assertIsNone(server._definition(uri, source, {"line": 1, "character": 7}))

    def test_document_symbols_lists_functions_variables_and_parameters(self):
        server, output = self.make_server()
        symbols = server._document_symbols(
            "fun greet(name: string) { show name; }\nlet answer = 42;"
        )
        names = [item["name"] for item in symbols]
        self.assertEqual(names, ["greet", "name", "answer"])

    def test_initialize_advertises_document_formatting(self):
        server, output = self.make_server()
        server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertTrue(response["result"]["capabilities"]["documentFormattingProvider"])

    def test_document_formatting_returns_full_document_edit(self):
        server, output = self.make_server()
        uri = "file:///demo.ashz"
        server.documents[uri] = "let total=1;show total;"
        server._handle({
            "jsonrpc": "2.0", "id": 2, "method": "textDocument/formatting",
            "params": {
                "textDocument": {"uri": uri},
                "options": {"tabSize": 2, "insertSpaces": True},
            },
        })
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertEqual(response["result"][0]["newText"], "let total = 1;\nshow total;\n")

    def test_document_formatting_leaves_unsupported_comments_unchanged(self):
        server, output = self.make_server()
        uri = "file:///demo.ashz"
        server.documents[uri] = "show 1; // keep this comment"
        server._handle({
            "jsonrpc": "2.0", "id": 3, "method": "textDocument/formatting",
            "params": {"textDocument": {"uri": uri}, "options": {"tabSize": 4}},
        })
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertEqual(response["result"], [])


    def test_document_formatting_preserves_standalone_comments(self):
        server, output = self.make_server()
        uri = "file:///demo.ashz"
        server.documents[uri] = "// keep this header\nfun greet(name){\n// keep this body note\nshow name;\n}"
        server._handle({
            "jsonrpc": "2.0", "id": 4, "method": "textDocument/formatting",
            "params": {"textDocument": {"uri": uri}, "options": {"tabSize": 2}},
        })
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertEqual(
            response["result"][0]["newText"],
            "// keep this header\nfun greet(name) {\n  // keep this body note\n  show name;\n}\n",
        )

    def test_document_open_publishes_diagnostics(self):
        server, output = self.make_server()
        server._handle({
            "jsonrpc": "2.0", "method": "textDocument/didOpen",
            "params": {"textDocument": {"uri": "file:///demo.ashz", "text": "show @"}},
        })
        payload = output.getvalue().split(b"\r\n\r\n", 1)[1]
        notification = json.loads(payload)
        self.assertEqual(notification["method"], "textDocument/publishDiagnostics")
        self.assertEqual(notification["params"]["uri"], "file:///demo.ashz")
        self.assertTrue(notification["params"]["diagnostics"])

    def test_references_lists_identifier_occurrences_and_can_exclude_declaration(self):
        server, output = self.make_server()
        uri = "file:///demo.ashz"
        server.documents[uri] = 'let total = 4; show total; show "total"; // total'
        result = server._references(server.documents[uri], {"line": 0, "character": 5})
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["range"]["start"], {"line": 0, "character": 4})
        without_declaration = server._references(
            server.documents[uri], {"line": 0, "character": 5}, False)
        self.assertEqual(len(without_declaration), 1)

    def test_references_include_directly_imported_module_occurrences(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            imported_path = root / "math.ashz"
            imported_path.write_text("fun double(value) { return value * 2; }", encoding="utf-8")
            server, output = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            source = 'import "math.ashz"; show double(4);'
            server.documents[uri] = source
            server._handle({
                "jsonrpc": "2.0", "id": 9, "method": "textDocument/references",
                "params": {
                    "textDocument": {"uri": uri},
                    "position": {"line": 0, "character": 27},
                    "context": {"includeDeclaration": True},
                },
            })
            response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
            refs = response["result"]
            self.assertEqual({item["uri"] for item in refs}, {uri, imported_path.as_uri()})
            imported_refs = [item for item in refs if item["uri"] == imported_path.as_uri()]
            self.assertEqual(len(imported_refs), 1)
            self.assertEqual(imported_refs[0]["range"]["start"], {"line": 0, "character": 4})
    def test_references_do_not_mix_same_named_imported_declarations(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "first.ashz"
            second = root / "second.ashz"
            first.write_text("fun shared() { return 1; }", encoding="utf-8")
            second.write_text("fun shared() { return 2; }", encoding="utf-8")
            server, output = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            source = 'import "first.ashz"; import "second.ashz"; show shared();'
            server.documents[uri] = source
            server._handle({
                "jsonrpc": "2.0", "id": 10, "method": "textDocument/references",
                "params": {
                    "textDocument": {"uri": uri},
                    "position": {"line": 0, "character": 48},
                    "context": {"includeDeclaration": True},
                },
            })
            response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
            self.assertEqual(
                {item["uri"] for item in response["result"]},
                {uri, first.as_uri()},
            )
            self.assertNotIn(second.as_uri(), {item["uri"] for item in response["result"]})

    def test_rename_updates_selected_import_and_caller_without_touching_other_import(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "first.ashz"
            second = root / "second.ashz"
            first.write_text("fun shared() { return 1; }", encoding="utf-8")
            second.write_text("fun shared() { return 2; }", encoding="utf-8")
            server, output = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            source = ('import "first.ashz"; import "second.ashz"; '
                      'show shared(); let shared_local = 3; show shared_local;')
            server.documents[uri] = source
            server._handle({
                "jsonrpc": "2.0", "id": 11, "method": "textDocument/rename",
                "params": {
                    "textDocument": {"uri": uri},
                    "position": {"line": 0, "character": 50},
                    "newName": "renamed",
                },
            })
            response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
            changes = response["result"]["changes"]
            self.assertIn(first.as_uri(), changes)
            self.assertNotIn(second.as_uri(), changes)
            self.assertEqual(len(changes[first.as_uri()]), 1)
            self.assertEqual(len(changes[uri]), 1)
            self.assertEqual(changes[first.as_uri()][0]["newText"], "renamed")
            self.assertEqual(changes[uri][0]["newText"], "renamed")

    def test_rename_follows_transitive_import_and_uses_open_buffer(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "lib").mkdir()
            (root / "lib" / "deep").mkdir()
            bridge = root / "lib" / "bridge.ashz"
            core = root / "lib" / "deep" / "core.ashz"
            bridge.write_text('import "deep/core.ashz";', encoding="utf-8")
            core.write_text("fun disk_name() { return 42; }", encoding="utf-8")
            server, output = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            core_uri = core.as_uri()
            source = 'import "lib/bridge.ashz"; show reveal();'
            server.documents[uri] = source
            # The editor buffer, not the stale disk declaration, is authoritative.
            server.documents[core_uri] = "fun reveal() { return 42; }"
            server._handle({
                "jsonrpc": "2.0", "id": 12, "method": "textDocument/rename",
                "params": {
                    "textDocument": {"uri": uri},
                    "position": {"line": 0, "character": 33},
                    "newName": "expose",
                },
            })
            response = json.loads(output.getvalue().split(b"\\r\\n\\r\\n", 1)[1])
            changes = response["result"]["changes"]
            self.assertIn(core_uri, changes)
            self.assertEqual(len(changes[core_uri]), 1)
            self.assertEqual(changes[core_uri][0]["range"]["start"],
                             {"line": 0, "character": 4})
            self.assertEqual(len(changes[uri]), 1)
            self.assertEqual(changes[uri][0]["newText"], "expose")

    def test_initialize_advertises_references(self):
        server, output = self.make_server()
        server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertTrue(response["result"]["capabilities"]["referencesProvider"])
    def test_initialize_advertises_prepare_rename(self):
        server, output = self.make_server()
        server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertTrue(response["result"]["capabilities"]["renameProvider"]["prepareProvider"])

    def test_initialize_advertises_signature_help(self):
        server, output = self.make_server()
        server._handle({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        response = json.loads(output.getvalue().split(b"\r\n\r\n", 1)[1])
        self.assertEqual(response["result"]["capabilities"]["signatureHelpProvider"]["triggerCharacters"], ["(", ","])

    def test_signature_help_for_builtin_tracks_active_parameter(self):
        result = ASHZLanguageServer._signature_help("show push(items, 42);", {"line": 0, "character": 18})
        self.assertEqual(result["signatures"][0]["label"], "push(array, value)")
        self.assertEqual(result["activeParameter"], 1)

    def test_signature_help_for_user_function(self):
        source = "fun greet(name: string, age: number) { show name; }\ngreet(\"Ash\", "
        result = ASHZLanguageServer._signature_help(source, {"line": 1, "character": 13})
        self.assertEqual(result["signatures"][0]["label"], "greet(name, age)")
        self.assertEqual(result["activeParameter"], 1)

    def test_prepare_rename_returns_identifier_range(self):
        source = "let total = 4; show total;"
        result = ASHZLanguageServer._prepare_rename(source, {"line": 0, "character": 21})
        self.assertEqual(result["placeholder"], "total")
        self.assertEqual(result["range"]["start"], {"line": 0, "character": 20})

    def test_rename_changes_identifiers_but_not_strings_or_comments(self):
        server, _ = self.make_server()
        uri = "file:///demo.ashz"
        source = 'let total = 4; show total; show "total"; // total'
        result = server._rename(uri, source, {"line": 0, "character": 5}, "sum")
        edits = result["changes"][uri]
        self.assertEqual(len(edits), 2)
        self.assertTrue(all(edit["newText"] == "sum" for edit in edits))

    def test_rename_respects_function_parameter_shadowing(self):
        server, _ = self.make_server()
        uri = "file:///demo.ashz"
        source = "let score = 1;\nfun play(score) {\n  show score;\n  let extra = score;\n}\nshow score;"
        result = server._rename(uri, source, {"line": 1, "character": 10}, "points")
        edits = result["changes"][uri]
        self.assertEqual(len(edits), 3)
        edited_lines = [item["range"]["start"]["line"] for item in edits]
        self.assertEqual(edited_lines, [1, 2, 3])

    def test_references_respect_nested_block_shadowing(self):
        server, _ = self.make_server()
        source = "let item = 1;\n{ let item = 2; show item; }\nshow item;"
        result = server._references(source, {"line": 1, "character": 8})
        self.assertEqual(len(result), 2)
        self.assertEqual([item["range"]["start"]["line"] for item in result], [1, 1])
    def test_rename_rejects_invalid_new_identifier(self):
        server, _ = self.make_server()
        uri = "file:///demo.ashz"
        result = server._rename(uri, "let total = 4;", {"line": 0, "character": 5}, "not valid")
        self.assertIsNone(result)



    def test_go_to_definition_follows_nested_imports(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.ashz").write_text('import "lib/bridge.ashz";\nshow reveal();', encoding="utf-8")
            (root / "lib").mkdir()
            (root / "lib" / "bridge.ashz").write_text('import "deep/core.ashz";', encoding="utf-8")
            (root / "lib" / "deep").mkdir()
            (root / "lib" / "deep" / "core.ashz").write_text(
                "fun reveal() { return 42; }", encoding="utf-8"
            )
            server, _ = self.make_server()
            server.root_path = root.resolve()
            uri = (root / "main.ashz").as_uri()
            source = (root / "main.ashz").read_text(encoding="utf-8")
            result = server._definition(uri, source, {"line": 1, "character": 7})
            self.assertEqual(result["uri"], (root / "lib" / "deep" / "core.ashz").as_uri())
            self.assertEqual(result["range"]["start"], {"line": 0, "character": 4})

    def test_import_index_handles_cycles_and_uses_open_buffers(self):
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "main.ashz").write_text('import "a.ashz";', encoding="utf-8")
            (root / "a.ashz").write_text('import "b.ashz"; fun disk_value() {}', encoding="utf-8")
            (root / "b.ashz").write_text('import "a.ashz"; fun disk_other() {}', encoding="utf-8")
            server, _ = self.make_server()
            server.root_path = root.resolve()
            server.documents[(root / "a.ashz").as_uri()] = 'import "b.ashz"; fun buffer_value() {}'
            imported = server._imported_documents(
                (root / "main.ashz").as_uri(), (root / "main.ashz").read_text(encoding="utf-8")
            )
            self.assertEqual([item[0] for item in imported],
                             [(root / "a.ashz").as_uri(), (root / "b.ashz").as_uri()])
            self.assertIn("buffer_value", imported[0][1])
            self.assertNotIn("disk_value", imported[0][1])


    def test_go_to_definition_respects_nested_block_shadowing(self):
        server, _ = self.make_server()
        uri = "file:///demo.ashz"
        source = "let item = 1;\n{\n  let item = 2;\n  show item;\n}\nshow item;"
        result = server._definition(uri, source, {"line": 3, "character": 7})
        self.assertEqual(result["uri"], uri)
        self.assertEqual(result["range"]["start"], {"line": 2, "character": 6})

    def test_go_to_definition_resolves_function_parameter_binding(self):
        server, _ = self.make_server()
        uri = "file:///demo.ashz"
        source = "let value = 1;\nfun display(value) { show value; }"
        result = server._definition(uri, source, {"line": 1, "character": 28})
        self.assertEqual(result["uri"], uri)
        self.assertEqual(result["range"]["start"], {"line": 1, "character": 12})


if __name__ == "__main__":
    unittest.main()
