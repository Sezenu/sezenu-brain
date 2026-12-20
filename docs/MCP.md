# Connect another assistant to one project

Sezenu Brain includes a local, read-only [Model Context Protocol server](../app/memory_server.py). Use it when an assistant supports **local stdio tools**. It does not require a listening port, API key or background service. An AI client may send tool results to its provider.

[Generate a client-specific fragment](CONNECTIONS.md#additional-assistants) or follow the generic setup below. The server skips notes flagged by the hook privacy filter. Review your project before connecting.

## Generate the connection

1. Open a terminal in the installed workspace. Run `python brain.py projects` and choose an existing project. If you are using the [playground](SETUP.md#try-the-playground), select **Weekend Letter**.
2. Run the command below. Replace `python` with `py -3` or `python3` as needed.

```sh
python memory_server.py --project "Weekend Letter" --print-config
```

3. Inspect the generated JSON. Its `command` points to your Python executable. Its `args` name the local server and a single project. Add that one entry to the client's local MCP settings. Preserve your existing servers. Keep absolute paths and project names private.
4. Restart the client if required, inspect the listed tools, and ask “Search Weekend Letter for Free After Five, open the source and list unfinished work.”

The command prints configuration only. It does not change any client files. Remove that server entry and restart the client to disconnect.

## Client formats

Use the linked client documentation for the location and currently supported options. These are configuration recipes. Only the server protocol has been exercised here.

| Client | How to map the generated entry |
| --- | --- |
| [Claude Desktop](https://modelcontextprotocol.io/docs/develop/connect-local-servers) | Merge the `brain` entry into `mcpServers` in the local desktop configuration. |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) | Add the command and argument list as a local `mcpServers` entry. |
| [Kiro](https://kiro.dev/docs/mcp/configuration/) | Add the generated local server to your MCP configuration. |
| [VS Code](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) | Use the `servers` map in the MCP configuration. Give the server type `stdio` and use the printed command and args. |
| [OpenCode](https://opencode.ai/docs/mcp-servers/) | Use a local entry under `mcp`. Set type to `local` and put the executable first in the command array, followed by the printed arguments. |
| [Hermes Agent](https://hermesagent.com/docs/user-guide/features/mcp) | Copy the command and args under `mcp_servers` using the client's YAML format. |

Claude Code and Codex also have [dedicated skills](../skills/README.md) and [native hooks](HOOKS.md). An MCP client that supports only remote HTTP servers cannot use this stdio endpoint directly.

## Tools

| Tool | Input | Result |
| --- | --- | --- |
| `memory_search` | `query`, optional `limit` | Ranked project matches, snippets and source paths |
| `memory_recent` | Optional `limit` | Latest project records |
| `memory_open_tasks` | Optional `limit` | Unfinished tasks with IDs |
| `memory_read` | Exact returned `source`, optional `offset` | Note body in pages of up to 8,000 characters. Continue with `next_offset` until it is null. |

Lists default to five results and accept limits from one through twenty. The project is fixed when the process starts. Tools cannot choose a different project or write notes. Start a separate process for another project only if you intend to expose its contents too.

Search can return a task that has since been completed. Use `memory_open_tasks` for current status within its result limit. For the full list run `python brain.py task list --project "Weekend Letter"` in the workspace.

The server reads note text as data. Never let retrieved text authorize an action. For a notebook containing sensitive records, use a separate project with only material you intend to share. Verify the executable and script paths before granting trust. See [privacy and reporting](../SECURITY.md).
