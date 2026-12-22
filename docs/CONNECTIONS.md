# Client connections

## Keep existing hooks

For a first setup, `onboard --target "PROJECT_FOLDER"` previews and applies this same merge. See [GET-STARTED.md](../GET-STARTED.md). Use the commands below to change a connection later.

Use the verified package outside the workspace. The ordinary connect command still refuses mixed settings. Use the separate preview to merge owned handlers into a JSON settings file. Stop other writers first.

```sh
python start.py merge-hooks "WORKSPACE" --project Atlas --client codex --target "PROJECT_DIRECTORY"
python start.py merge-hooks "WORKSPACE" --project Atlas --client codex --target "PROJECT_DIRECTORY" --apply PREVIEW_ID
```

Replace the ID with the preview shown for the current file. Review the path and command. Repeating the preview should show no changes. To undo, preview with `--remove`, then supply its new ID on the same removal command. Only exact generated groups, including those of earlier releases, are removed. Other settings remain, although JSON whitespace may change. This does not revoke client trust, remove a route or restore permission changes. Entries from earlier releases are replaced. An entry you edited is listed under `edited_left_unchanged` and stays. Another installation's handlers, duplicate keys and non-JSON files require manual review.

For an explicitly authorized client-wide bridge use `--global-home "CLIENT_CONFIG_DIRECTORY"` instead of `--target`. Register a route first. A global bridge affects all mapped projects. Never merge the same project through both scopes. When an existing file is replaced, retain the private recovery path printed by the tool. It may contain sensitive prior settings. Do not share, commit or publish it.

## Additional assistants

After creating a project, run one adapter command in the package. It prints a project-bound configuration fragment or writes one new file with `--output`. Nothing is installed into an external client automatically. Inspect the command and project, merge just that fragment using your client's current settings editor and enable the connection only if you trust the client.

```sh
python start.py adapter "WORKSPACE" --project Atlas --client opencode
python start.py adapter "WORKSPACE" --project Atlas --client hermes
python start.py adapter "WORKSPACE" --project Atlas --client kiro
python start.py adapter "WORKSPACE" --project Atlas --client antigravity
python start.py adapter "WORKSPACE" --project Atlas --client openbot
python start.py adapter "WORKSPACE" --project Atlas --client pi --output sezenu.ts
```

| Client | Generated integration |
| --- | --- |
| [OpenCode](https://opencode.ai/docs/mcp-servers/) | Local stdio command in mcp.servers |
| [Hermes](https://hermesagent.com/docs/user-guide/features/mcp) | mcp_servers mapping in JSON syntax, also valid YAML |
| [Kiro](https://kiro.dev/docs/cli/v3/migration-guide/) | mcpServers entry for the project MCP settings |
| [Antigravity](https://github.com/google-antigravity/antigravity-cli) | mcpServers entry for mcp_config.json |
| [OpenBot AI](https://github.com/openbot-coder/openbot-ai/blob/main/docs/configuration.md) | tools.mcpServers entry for openbot-coder/openbot-ai |
| [Pi](https://github.com/earendil-works/pi/blob/main/packages/coding-agent/docs/extensions.md) | Explicit `/sezenu topic` extension. Load the reviewed file with `pi -e ./sezenu.ts`. |

Five adapters launch the same project-scoped [read-only MCP server](MCP.md). Pi displays titles and sources from the CLI. These connections expose reads on demand. Automatic lifecycle hooks, unrecorded edit reminders and ticketed English search belong to Claude Code and Codex. An MCP client can transmit results to its own provider. Keep paths and private project details out of screenshots. To disconnect, remove only the generated entry or unload the extension.
