import * as path from "path";
import * as vscode from "vscode";
import { LanguageClient, LanguageClientOptions, ServerOptions, Trace } from "vscode-languageclient/node";

let client: LanguageClient | undefined;

export async function activate(): Promise<void> {
  const config = vscode.workspace.getConfiguration("ashz");
  const command = config.get<string>("server.command", "python");
  const configuredScript = config.get<string>("server.scriptPath", "${workspaceFolder}/ashz.py");
  const workspaceFolder = vscode.workspace.workspaceFolders?.[0];
  if (!workspaceFolder) {
    vscode.window.showWarningMessage("ASHZ: Open a workspace containing ashz.py to start language features.");
    return;
  }
  const scriptPath = configuredScript.startsWith("${workspaceFolder}")
    ? path.join(workspaceFolder.uri.fsPath, configuredScript.slice("${workspaceFolder}".length).replace(/^[/\\\\]/, ""))
    : path.resolve(workspaceFolder.uri.fsPath, configuredScript);
  const serverOptions: ServerOptions = {
    command,
    args: [scriptPath, "lsp"],
    options: { cwd: workspaceFolder.uri.fsPath }
  };
  const clientOptions: LanguageClientOptions = {
    documentSelector: [{ scheme: "file", language: "ashz" }],
    synchronize: { fileEvents: vscode.workspace.createFileSystemWatcher("**/*.ashz") }
  };
  client = new LanguageClient("ashzLanguageServer", "ASHZ Language Server", serverOptions, clientOptions);
  const trace = config.get<string>("server.trace", "off");
  await client.setTrace(trace === "verbose" ? Trace.Verbose : trace === "messages" ? Trace.Messages : Trace.Off);
  await client.start();
}

export async function deactivate(): Promise<void> {
  if (client) { await client.stop(); client = undefined; }
}
