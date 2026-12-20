# Project hooks for Claude Code and Codex

A skill tells an assistant how to carry out a task. A hook runs a local command on a client event. Both can use the same Markdown notebook. You choose which project a hook can recall.

The table below describes Balanced mode. [Choose how much runs](WORKFLOWS.md#choose-what-runs) or opt into [release notices](WORKFLOWS.md#release-notices). No automatic network request is enabled by default.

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

| Event | Behavior |
| --- | --- |
| SessionStart | Supply recent work, open tasks, current decisions and allowed preferences. Include a session work ID when reminders are on and space permits. |
| UserPromptSubmit | Share up to two records and one byte budget across both searches. Request English lookup for eligible prompts with weak or missing evidence. |
| SubagentStart | Supply up to four project records using available task text or role and session hints. Never directly inject the shared personal profile here. |
| PostToolUse | On recognized edit tools, mark the session pending and return a short save reminder. |
| Stop | Check the English lookup ticket. Allow one retry for a missed question or an explicit recall cue. Other missed tickets warn only. Autonomous requests one continuation for missing saves. The save hint can share the lookup retry. A separate bounded review can be requested after a save. |
| PreCompact / SessionEnd | Refresh a checkpoint with event time, the current work ID, its saved handoff if available and up to twenty open task IDs. Outstanding edits remain visible as gaps after exit. |

The runner ignores transcript paths. With learning disabled it keeps no prompt excerpts. [Learning on fresh Autonomous projects](AUTONOMOUS.md) retains reviewable excerpts locally. The runner stores session history, timestamps, health counters, opaque session markers, hashes of up to three matched source paths and relative checkpoint references under .sezenu-state. Shared text may still be sent to your assistant provider. A child may inherit messages from its parent independently of these hooks.

Use [no-memory] in a prompt to suppress that prompt and later events with the same session key until another ordinary prompt or session end. The runner tracks suppression using an empty local marker. This cannot undo startup context or affect another tool, another client or a child with a different session ID. Malformed events, missing session IDs and inputs above 8 MiB are ignored and cannot set a mute. Prompts in envelopes above 128 KiB through 8 MiB are treated as opt-outs. Disconnect or use manual mode before private work. Secret detection is heuristic.

The edit signal recognizes Write, Edit, MultiEdit, NotebookEdit and apply_patch. Shell commands, external editors, missed events and unsupported tools can change files without a reminder. A reminder does not verify the edit, record its result or inspect your Git history. Only the assistant or user can write the actual handoff. The separate [English lookup check](AUTOMATION.md#verify-an-english-lookup) can continue a turn once. Set --agent-search warn to request a warning only.

Prompt and subagent handlers allow 15 seconds for the worker and fallback. SessionEnd is capped at three seconds. Closing a tab may not end a session. Check [Claude Code hooks](https://code.claude.com/docs/en/hooks) and [Codex hooks](https://developers.openai.com/codex/hooks/) for client-specific trust, scope and event delivery. This package targets local command hooks.

See [global registration, role hints and budgets](AUTOMATION.md).

## Connect another folder

From the release directory:

```sh
python start.py connect "My workspace" --project "Print Studio" --target "My design project" --client codex
```

Use a trusted, existing directory. This writes only the selected project settings there. The skills and memory files stay in the installed workspace. The target receives automatic recall, not a copy of the skills. The startup message includes the private interpreter, engine and vault paths for explicit project writes from the target. The assistant can use the argument array to save a decision or a source-linked receipt if its permissions allow access. For skills, open the installed workspace. The settings contain local absolute paths. Keep them private and out of shared Git history. Never give a client access to a folder you do not trust. Project filtering is not a filesystem sandbox.

## Disconnect or switch

Choose a dedicated target. The runtime accepts the folder and its ordinary subdirectories, stopping at recognized nested project boundaries, and may include shared preferences at startup. Avoid a parent directory that contains unrelated work. Remove or disable the configuration before sharing that folder.

Close active client sessions. Run the matching command from the release directory, using the same interpreter, project, target and client selection.

```sh
python start.py disconnect "My workspace" --project "Print Studio"
python start.py disconnect "My workspace" --project "Print Studio" --target "My design project" --client codex
```

Only unchanged settings written in the expected format can be removed. For the older four-event definition, disconnect first and reconnect to install the new events. Recheck trust. If you moved the workspace, changed Python or edited the file, review it manually and remove only the matching Sezenu entries. Other settings and notes stay in place. Start a fresh session after a change. To switch projects, disconnect the old one before connecting the new one.

See [Codex hooks](https://developers.openai.com/codex/hooks/), [Claude Code hooks](https://code.claude.com/docs/en/hooks), the [configuration writer](../app/clients.py) and the [local runtime](../app/integrations.py).

## Connectivity and policy

English rewrites distinguish recognized online, offline and mixed conditions from prohibitions. A missing network connection and a ban on network requests have different meanings. These language patterns are limited. If a lookup is rejected, report that the search did not complete. Do not claim that no record exists. See [Windows access](PLATFORMS.md#restricted-windows-shells) for local permission issues.

## Shell changes

Fresh connections can pair shell events by tool ID. The observer compares file metadata before and after a command, including failed commands when the client reports them. It keeps no command, tool output, file body or diff. Changes are evidence of activity in a window, not proof of authorship. Missing IDs, incomplete scans, ignored folders and unchanged metadata can hide edits. Review the [merge preview](CONNECTIONS.md) to update older event definitions.
