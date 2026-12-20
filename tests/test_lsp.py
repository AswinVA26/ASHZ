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


if __name__ == "__main__":
    unittest.main()
