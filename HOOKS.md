# Project hooks for Claude Code and Codex

A skill tells an assistant how to carry out a task. A hook runs a local command on a client event. Both can use the same Markdown notebook. You choose which project a hook can recall.

The table below describes normal mode. [Choose how much runs](WORKFLOWS.md#choose-what-runs) or opt into [release notices](WORKFLOWS.md#release-notices). No automatic network request is enabled by default.

For the optional [personal profile](DESK.md#private-profile), only explicitly allowed project names receive selected profile lines at session start. This is independent of manually shared Markdown preferences. People entries from the private profile are excluded. Review the assistant provider before enabling either kind of sharing.

## Connect a private workspace

Run these commands from the verified release directory. Replace `"My workspace"` with the actual installed path. The quotes protect spaces in paths.

```sh
python start.py connect "My workspace" --project "Print Studio"
python start.py status "My workspace" --project "Print Studio"
```

To start from scratch, `python start.py install "My workspace" --project "Print Studio"` combines installation and connection. To select only one client, append `--client claude` or `--client codex`. The default is both.

1. Inspect the generated settings and the program they call. Hook commands use the Python executable that ran setup. Keep it available.
2. Open the workspace as a trusted local project only if you trust its files. In Codex review the commands in `/hooks`. In Claude Code check the project's hook settings. Organization policies may disable hooks.
3. Start a **new** session. Check a known decision with its source path. A “configured” status only confirms the settings on disk. The client controls execution.

| Client | Skills installed in the workspace | Hook file in the selected folder |
| --- | --- | --- |
| Claude Code | `.claude/skills/<name>/SKILL.md` | `.claude/settings.local.json` |
| Codex | `.agents/skills/<name>/SKILL.md` | `.codex/hooks.json` |

If an unrelated or edited configuration already exists at a managed path, the command stops. It never merges or rewrites that file. Connect the other client separately or choose a clean directory. Inspect other active configuration layers for duplicates.

## What each event does

| Event | Action | What is saved |
| --- | --- | --- |
| SessionStart | Return the project's saved handoff, open tasks, preferences and selected recent notes within a small context budget. | Nothing |
| UserPromptSubmit | Rank matching English notes in the connected project. Skip vague prompts, likely credentials and prompts containing `[no-memory]`. | Nothing |
| PreCompact | Refresh the latest checkpoint for this project before compaction. | Time, event, relative handoff path and up to twenty open task IDs |
| SessionEnd | Refresh that same checkpoint on supported session endings. | The same fields, replacing the previous checkpoint |

The checkpoint lives in the installed workspace's `.sezenu-state` directory. Run `status` to see it. Existing decisions and tasks are the source of truth at startup. The hook never reads the chat transcript or stores a prompt. Exiting abruptly or a client timeout may prevent a checkpoint. No event blocks a command or forces a new turn.

Startup can include shared preferences. A prompt search needs at least two distinct topical English words. It returns up to three excerpts. Results are treated as untrusted notes. Credential detection is a heuristic. Never rely on it to protect secrets. `[no-memory]` skips that prompt's search. It cannot retract information already supplied at startup, prevent a client's own memory features, or suppress independent lifecycle events. Disconnect before starting a session that should have no Sezenu hooks.

## Connect another project directory

From the release directory:

```sh
python start.py connect "My workspace" --project "Print Studio" --target "My design project" --client codex
```

Use a trusted, existing directory. This writes only the selected project settings there. The skills and memory files stay in the installed workspace. The target receives automatic recall, not a copy of the skills. The startup message includes the private interpreter, engine and vault paths for explicit project writes from the target. The assistant can use the argument array to save a decision or a source-linked receipt if its permissions allow access. For skills, open the installed workspace. The settings contain local absolute paths. Keep them private and out of shared Git history. Never give a client access to a folder you do not trust. Project filtering is not a filesystem sandbox.

## Disconnect or switch

Choose a dedicated target. The runtime accepts the folder and **all its subdirectories**, including nested projects, and may include shared preferences at startup. Avoid a parent directory that contains unrelated work. Remove or disable the configuration before sharing that folder.

Close active client sessions. Run the matching command from the release directory, using the same interpreter, project, target and client selection.

```sh
python start.py disconnect "My workspace" --project "Print Studio"
python start.py disconnect "My workspace" --project "Print Studio" --target "My design project" --client codex
```

Only unchanged settings written in the expected format can be removed. If you moved the workspace, changed Python or edited the file, review it manually and remove only the matching Sezenu entries. Other settings and notes stay in place. Start a fresh session after a change. To switch projects, disconnect the old one before connecting the new one.

See [Codex hooks](https://developers.openai.com/codex/hooks/), [Claude Code hooks](https://code.claude.com/docs/en/hooks), the [configuration writer](clients.py) and the [local runtime](integrations.py).
