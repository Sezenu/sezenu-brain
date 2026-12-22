# Sezenu beside built-in memory

Claude Code has auto memory and Codex has memories. Sezenu can run beside either one. Each holds a different kind of fact.

| Store | What belongs there |
| --- | --- |
| Built-in memory | How you like to work in that client. |
| Sezenu | What the project decided, what is open and where the evidence is. It works in both clients. |

Do not save the same fact in both. Two copies drift apart, and only one of them gets corrected.

Sezenu never reads, writes or switches built-in memory. Manage it in the client's own settings.

## When they disagree

The dated Sezenu source and the current code decide. Open the cited note, check its date and compare it with the code. Then correct whichever copy is wrong. Record a changed decision with `--replaces`, as in [using your memory](GUIDE.md#when-a-decision-changes).

## Project separation and Codex memories

Codex memories, when enabled, can summarize shell output into one store shared by all projects. Text returned by `agent-search` or `recall-detail` may reach that store. If you rely on project separation, you can turn memories off for a chat with `/memories`.

This comes from reading Codex source code. It was not tested.

See [project memory](PROJECT-MEMORY.md) and [local exclusions](../SECURITY.md#local-exclusions).
