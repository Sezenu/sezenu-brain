# Sezenu beside built-in memory

Claude Code has auto memory and Codex has memories. Sezenu can run beside either one. Built-in memory stays in its client. Sezenu keeps what both clients should know: project decisions, open work, evidence, and the facts and choices about you in `Brain/Owner/`.

## Copy Claude's auto memory

Off by default. By default Sezenu never reads built-in memory, and it never writes or switches it. To copy one project's Claude memory, run this from the release folder:

```sh
python start.py policy "WORKSPACE" --project "Print Studio" --builtin-memory import
```

From then on a Claude Code session start copies new or changed files from that project's auto memory folder (`projects/<name>/memory` under `CLAUDE_CONFIG_DIR` or `~/.claude`).

- `feedback` files become notes of the project. `user` files become notes in `Owner/`, which every connected project reads. Other types are not read beyond their front matter.
- Each copy is marked `Said: agent` with an `Origin:` line, because Claude wrote the text.
- Private marks and [credential screening](../SECURITY.md#credential-screening) apply.
- With several connected folders of one project, each folder keeps its own copies, and an identical file is copied once.
- A copy you edited is not overwritten. A copy you removed with `forget` is not made again.
- One start reads at most 40 files of 64 KB for about one second.
- Nothing is found for a folder inside a larger Git repository or for a Git worktree used as the connected folder, or if you moved auto memory with `autoMemoryDirectory` or `CLAUDE_CODE_PROJECT_DIR_NAME`.

Turn it off with `--builtin-memory off`. Copies already made stay.

## When they disagree

The dated Sezenu source and the current code decide. Open the cited note, check its date and compare it with the code. Then correct whichever copy is wrong. Record a changed decision with `--replaces`, as in [using your memory](GUIDE.md#when-a-decision-changes).

## Project separation and Codex memories

Codex memories, when enabled, can summarize shell output into one store shared by all projects. Text returned by `agent-search` or `recall-detail` may reach that store. If you rely on project separation, you can turn memories off for a chat with `/memories`.

This comes from reading Codex source code. It was not tested.

See [project memory](PROJECT-MEMORY.md) and [local exclusions](../SECURITY.md#local-exclusions).
