# Project hooks for Claude Code and Codex

A skill tells an assistant how to carry out a task. A hook runs a local command on a client event. Both can use the same Markdown notebook. You choose which project a hook can recall.

The table below describes Balanced mode. [Choose how much runs](WORKFLOWS.md#choose-what-runs) or opt into [release notices](WORKFLOWS.md#release-notices). No automatic network request is enabled by default.

## Connect a private workspace

Run these commands from the verified release directory. Replace `"My workspace"` with the actual installed path. The quotes protect spaces in paths.

```sh
python start.py connect "My workspace" --project "Print Studio"
python start.py status "My workspace" --project "Print Studio"
```

To start from scratch, `python start.py install "My workspace" --project "Print Studio"` combines installation and connection. To select only one client, append `--client claude` or `--client codex`. The default is both.

1. Inspect the generated settings and the program they call. Hook commands use the Python executable that ran setup. Keep it available. Claude Code starts it directly, without a shell (`command` plus `args`), which needs [Claude Code 2.1.139](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md) or later. `verify-setup` reports the version of a `claude` command on PATH. Codex keeps one command line.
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
| SessionStart | Supply the [notes about you](GUIDE.md#what-memory-knows-about-you) first, then the latest handoff, project preferences and choices, decisions and open tasks (doing first, waiting last). Ask for a `choice` when you correct the assistant. The whole text stays under 9,500 bytes. Subagents do not get the owner block. Notes are computed first and still arrive if later housekeeping runs out of time. Include a session work ID when reminders are on and space permits. |
| UserPromptSubmit | Share up to three records, which may be owner notes, and one more from the English lookup. Keep keyed hashes of the typed prompt for [quote checks](#quote-checks). Balanced requests an English lookup when the first search found nothing or only a partial match in another language. "Commit and push" and other routine messages request none. |
| SubagentStart | Supply up to four project records (no owner notes) using available task text, a configured role hint and session hints. |
| PostToolUse | On recognized edit tools, mark the session pending and return a short save reminder. A subagent's edit counts for the session that started it. No reminder within 20 minutes of a handoff. |
| Stop | Compare the project's files with the last [stamp](#changes-without-an-edit-tool). Check the English lookup ticket. Allow one retry for a missed question or an explicit recall cue. Other missed tickets warn only. Request one continuation for missing saves. The save hint can share the lookup retry. No save request while a subagent, workflow, teammate or cloud session still runs, or within 20 minutes of a handoff. Later edits stay pending in continuity. |
| PreCompact / SessionEnd | Refresh a checkpoint with event time, the current work ID, its saved handoff if available and up to twenty open task IDs. Outstanding edits remain visible as gaps after exit. In Claude Code, PreCompact also adds one line to the compaction instructions when reminders are on. |

Every delivered record says who said it in its kind, for example `preference · quotes the owner` or `decision · agent's summary`.

## Quote checks

At each prompt the runner stores HMAC hashes of its three-word runs, in order, and the word numbers where sentences start and end, for the current work ID, with a random key in `.sezenu-state`. No text is stored. At most the first 2,000 words of a prompt are kept. Pasted blocks, task notifications, system reminders, editor context and messages from other sessions are left out. The hashes are removed at session end and after a no-memory request. After 48 hours they are no longer used, and a later session start or prompt removes them. A later `add` or `choice` with `--quote` quotes you only if the whole quote is one run of words between those blocks in one of those prompts. Text you paste without such a block counts as typed. Languages written without spaces between words cannot be checked and stay an agent's summary.

Recall stays in the connected project unless you [group projects or share titles](WORKSPACES.md#share-notes-between-projects).

The runner ignores transcript paths and keeps no prompt excerpts. It stores session history, timestamps, health counters, opaque session markers, hashes of up to three matched source paths, keyed hashes of the notes that passed privacy screening, [their words](LEXICAL.md#the-word-index), the dates and source paths of the last 20 deliveries per project and relative checkpoint references under .sezenu-state. Shared text may still be sent to your assistant provider. A child may inherit messages from its parent independently of these hooks.

A phrase that names memory suppresses the prompt and later events with the same session key until another ordinary prompt or session end. It also discards the edit window. The session cannot save with its work ID during such a turn. A save you ask for without a work ID, and the MCP `save_handoff` tool, still write. The phrases are [no-memory], no memory, without memory, do not remember, sin memoria, sans memoire, ohne speicher and non memorizzare. "Do not save" or "do not store" pauses the current turn only. So does a plain request to leave the notes out, such as "don't use my notes for this", "no uses mis notas" or "ignore my notes", in about 25 languages. The full list is `NO_NOTES` in `recall.py`. "Never answer without checking my notes" asks for them and changes nothing. It covers common wordings, so `[no-memory]` remains the sure way. A prompt that merely contains a word such as token or password, or is longer than 16,000 characters, skips the lookup for that prompt. Its edits are still noticed.

The runner tracks suppression using an empty local marker. This cannot undo startup context or affect another tool, another client or a child with a different session ID. Malformed events, missing session IDs and inputs above 8 MiB are ignored and cannot set a mute. Prompts in envelopes above 128 KiB through 8 MiB pause the turn. Disconnect or use manual mode before private work. Secret detection is heuristic. Read [what screening misses](../SECURITY.md#credential-screening).

Some clients write prompts themselves. A prompt that is entirely one Claude Code background-task notice or one report from a helper agent, or a Codex prompt starting with `This is an app-generated request for a suggested next user message.` without an opt-out, changes no memory state and requests no lookup. Any text before or after a notice receives the normal checks.

The edit signal recognizes Write, Edit, MultiEdit, NotebookEdit and apply_patch. Other changes are noticed once per turn, at Stop. A reminder does not verify the edit, record its result or inspect your Git history. Only the assistant or user can write the actual handoff. The separate [English lookup check](AUTOMATION.md#verify-an-english-lookup) can continue a turn once. Set --agent-search warn to request a warning only.

The client allows 20 seconds for SessionStart, UserPromptSubmit, SubagentStart, Stop and PreCompact, 10 for PostToolUse and 3 for SessionEnd. These are limits, not the usual duration. A hook leaves a start stamp that it clears when it ends, so one the client cut off stays visible: `python brain.py doctor` counts unfinished hooks by event among the last 20, and a session start says so when there are three or more. Closing a tab may not end a session. Check [Claude Code hooks](https://code.claude.com/docs/en/hooks) and [Codex hooks](https://developers.openai.com/codex/hooks/) for client-specific trust, scope and event delivery. This package targets local command hooks.

A note whose front matter or properties mark it private (`visibility: private`, `private: true`, `is_private: true`, `confidential: true`, `exclude: true`, `remote_allowed: false`, a `status` such as `private` or `archived`, a `sensitivity` such as `high` or `restricted`, `privacy` or `access` set to `private`, `confidential` or `secret`, or a `private` or `confidential` tag) is never sent by a hook, a lookup, `recall-detail` or MCP. `read` run by hand still shows it, and `doctor --names` lists it. The words for private, secret and confidential also count in about 30 other languages, as the property, its value or a tag, for example `privado: true` or `tags: [privé]`. The full list is `_PRIVATE_WORDS` in `brain.py`. A word that mostly means "personal" does not count. One that also means "special", as in Turkish or Arabic, does. A misspelled `private`, `visibility` or `confidential` counts when its value is clear, as in `visibilty: private`. Live project notes come before imported archive notes.

The mark also holds in a file with unresolved merge conflicts, when either version has it. A copy beside the marked note keeps it too: for names with `sync-conflict` or `conflicted copy`, and for names such as `Trip 2.md`, `Trip (1).md`, `Trip - Copy.md`, `Copy of Trip.md` or `Trip-COMPUTER.md` when half of the lines are the same. Other names are not recognized. Mark a copy that you renamed or rewrote yourself.

See [global registration, role hints and budgets](AUTOMATION.md).

## Connect another folder

From the release directory:

```sh
python start.py connect "My workspace" --project "Print Studio" --target "My design project" --client codex
```

Use a trusted, existing directory. This writes only the selected project settings there. The skills and memory files stay in the installed workspace. The target receives automatic recall, not a copy of the skills. The startup message includes the private interpreter, engine and vault paths for explicit project writes from the target. The assistant can use the argument array to save a decision or a source-linked receipt if its permissions allow access. For skills, open the installed workspace. The settings contain local absolute paths. Keep them private and out of shared Git history. Never give a client access to a folder you do not trust. Project filtering is not a filesystem sandbox.

## Disconnect or switch

Choose a dedicated target. The runtime accepts the folder and its ordinary subdirectories, stopping at recognized nested project boundaries. A linked Git worktree uses the memory of its main checkout. Startup may include confirmed defaults with project overrides at startup. Avoid a parent directory that contains unrelated work. Remove or disable the configuration before sharing that folder.

Close active client sessions. Run the matching command from the release directory, using the same interpreter, project, target and client selection.

```sh
python start.py disconnect "My workspace" --project "Print Studio"
python start.py disconnect "My workspace" --project "Print Studio" --target "My design project" --client codex
```

Only unchanged settings written by a Sezenu release can be removed this way. For merged files use `merge-hooks --remove`. If you edited a Sezenu entry, review it manually and remove only the matching entries. Other settings and notes stay in place. Start a fresh session after a change. To switch projects, disconnect the old one before connecting the new one.

## Connections from earlier releases

Updating a workspace replaces the Sezenu entries of 2.x, and earlier, in the workspace, in linked folders and in the user settings of both clients (`CLAUDE_CONFIG_DIR` or `~/.claude`, `CODEX_HOME` or `~/.codex`). Other hooks and settings stay. The earlier file is kept beside it in a `.sezenu-recovery-*` folder. An entry you edited is reported and left as it is. The update does not search for other project folders: run `connect` or `merge-hooks` for each, and until then the old entries keep their old limits. Codex asks you to approve changed definitions again.

See [Codex hooks](https://developers.openai.com/codex/hooks/), [Claude Code hooks](https://code.claude.com/docs/en/hooks), the [configuration writer](../app/clients.py) and the [local runtime](../app/integrations.py).

## Connectivity and policy

English rewrites distinguish recognized online, offline and mixed conditions from prohibitions. A missing network connection and a ban on network requests have different meanings. These language patterns are limited.

Negation words are listed for a few languages and written numbers for fewer. When a request appears to be mostly in another language, the check compares only identifiers, the request's digits and online or offline conditions. A rewrite with the opposite meaning, or with a different number written as a word, can then pass. The language test is a small word and letter heuristic. Short or mixed requests may get the full comparison, so write digits and include an accurate rewrite. Short approvals in a number of languages request no lookup in Balanced mode.

If a lookup is rejected, report that the search did not complete. Do not claim that no record exists. See [Windows access](PLATFORMS.md#restricted-windows-shells) for local permission issues.

## Codex after installation or an update

Project trust and hook approval are separate. Open the folder that contains the generated `.codex/hooks.json`. For external projects, this can be a different folder from the notebook. Review the project before trusting it. In the CLI open `/hooks`. In Desktop open **Review hooks** or **Settings → Hooks**. Inspect the program, arguments and destination before approving the Sezenu handlers you want. For automatic retrieval check **SessionStart** and **UserPromptSubmit**. **Stop** handles a missed lookup retry when enabled.

[Codex records approval for a specific hook definition](https://developers.openai.com/codex/hooks/). A changed command, path or matcher can prompt another review. A new version alone does not mean the definition changed. Review the updated runtime even if the client keeps the approval. Sezenu never sets trust for you.

Open a fresh session. Ask for a known decision in a different language without giving away the answer. Confirm the cited note. From the release folder, use the same Python interpreter as setup and substitute your workspace and project.

```sh
python start.py verify-setup "WORKSPACE" --project Atlas --client codex
```

For a separate repository append `--target "PROJECT_FOLDER"`. Keep the output private. The local configuration check compares generated commands. It cannot confirm global routing, hook approval or sandbox permissions.

| Observation | What to check |
| --- | --- |
| No observed events | Check project trust, hook review and the selected folder. The [global bridge](AUTOMATION.md) also needs an active route. |
| Events but no lookup | Check the mode. Balanced may already have an answer. Ask a new question in a fresh session. |
| Pending, expired or missed lookup | The request reached the local ledger. Check command execution and access to the workspace and its local state. |
| Searched | Check the timestamp, number of hits and actual answer. Old entries from the same project do not prove a new session worked. |

**Windows.** Hook execution and the assistant's shell may have different permissions. In the actual client, first run a harmless command such as `Write-Output READY`. If that fails, resolve the [Windows sandbox setup](https://developers.openai.com/codex/windows/) before changing the notebook. When launching a CLI from inside an app, also try a normal terminal with the standalone CLI.

If the shell works, review and run the exact `codex.runtime_check_argv` from the report inside the client. This reads the installed version without reading notes. Python under a restricted user directory may work in a terminal yet be inaccessible in the sandbox. Choose a trusted interpreter the client can execute. Use it for setup and verification. For existing connections, back up first and compare the original and proposed handlers. Follow [the connection guide](CONNECTIONS.md) to replace only previously generated entries you own. Review changed definitions again. For a separate workspace, grant only the required local access. Never disable sandboxing, broaden access to a user profile or scan files to work around a denial.

## Changes without an edit tool

No hook runs around shell commands. Instead the start of a session records a stamp of the project's files, and each Stop compares and renews it. In a Git checkout the stamp covers HEAD, `git status` and the size and time of each listed file, with a 2 second limit. Elsewhere it covers file metadata: common build and cache folders such as target, build, dist and .next do not count, and a folder with more than 4,000 entries, or one that takes over a second to read, is not compared. The workspace's own notes and state do not count. When a stamp is unknown, nothing is said. A change without a recorded edit counts as an edit for the save reminder, which asks to verify ownership, because another session or program may have made it. Ignored files are not seen. A handoff with a work ID covers what changed before it.

## Recovery and memory layers

Folder ownership is client-specific. If a child directory has only a local Codex connection, a Claude global route can still belong to the parent. Register the child folder explicitly for both clients when project boundaries matter.

A main-session prompt can refresh the work ID even when startup was missed. The next startup may suggest a [recovery check](COVERAGE.md). Never infer a completed task from this hint.

The primary startup hook receives [portable defaults](GLOBAL.md) after project overrides, as one "Owner defaults:" line when space permits. The project handoff and current work ID retain priority. No unscoped Markdown preferences are loaded by default.
