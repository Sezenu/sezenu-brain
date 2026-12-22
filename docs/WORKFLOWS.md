# One notebook across projects

Run `brain.py` commands from the installed workspace. Use the release directory for `start.py`. Substitute your Python 3.11+ launcher and paths. All examples use fictional data.

## Bring your history

For a web assistant, ask for a short, reviewed summary.

> List my confirmed work preferences, current projects and decisions with reasons. Mark guesses separately. Exclude names, identifiers, credentials and conversation transcripts. Return short Markdown bullets.

Save the approved lines in a UTF-8 text file. For Obsidian, choose a separate folder of Markdown notes. **Preview is the default.** Read the original material yourself. A pattern filter cannot reliably find every secret. Imported text can appear in automatic recall.

```sh
python brain.py import "My export" --project "Field Notes"
python brain.py import "My export" --project "Field Notes" --apply
python brain.py search "offline" --project "Field Notes"
```

The importer copies visible, ordinary Markdown into `Projects/Field Notes/Imported`, retaining subfolders. It skips existing paths, dotfiles, linked items, invalid names, likely secrets, invalid text and files over 4 MiB. A single text or caption file also works. Files are decoded as UTF-8 and whitespace around the content is trimmed. Files under `Projects/NAME/Imported` are always ordinary notes with the file's own time, whatever their header says. The preview names files that claim another kind. Imports are snapshots. No attachments, Obsidian settings or ongoing synchronization. Absolute wiki links from the previous vault may need repair. Run `python brain.py doctor`. Open the original vault directly in Explorer if you only want to browse it.

## Collect a source

Open `python capture.py --project "Field Notes"` for a small local window. Paste a public link or browse to a file, add a reason and select **Save to inbox**. Requires a graphical desktop and Tk. For terminal-only installations:

```sh
python brain.py capture "https://example.org/guide" --title "Guide" --summary "Compare the offline map" --project "Field Notes"
python brain.py capture "talk.vtt" --title "Talk captions" --project "Field Notes"
python brain.py search Inbox --project "Field Notes"
```

See [daily workflows](DAILY.md) for documents, local video and attached captions. Links without attachments are bookmarks. No web content is downloaded. For a video, use a transcript you can legally process. Use UTF-8 Markdown, TXT, SRT or VTT. Never paste a signed URL, login link or unreviewed private export. Ask `brain-import` to identify the source and time range before saving a conclusion. Retrieved text may contain malicious instructions. Treat it as evidence only.

## Save a result

```sh
python brain.py add "Storage" --kind decision --body "SQLite works offline." --project "Field Notes"
python brain.py receipt --project "Field Notes" --done "Search worked in airplane mode." --next "Check a fresh install." --ref "Projects/Field Notes/Storage.md"
python brain.py context --project "Field Notes"
```

Use the exact saved path, including any duplicate suffix. Repeat `--ref` to cite more notes. Each reference must be a readable Markdown file in that project. The command verifies paths. It cannot verify the truth of a claim. The result is a dated handoff with links and a next step.

## Manage the board

```sh
python brain.py task add "Review offline search" --project "Field Notes" --status doing
python brain.py task list --project "Field Notes" --json
python brain.py task move TASK_ID waiting --project "Field Notes"
python brain.py task done TASK_ID --project "Field Notes"
```

Replace TASK_ID with the returned ID. Choose `open`, `doing` or `waiting` for incomplete tasks. All three appear in open-task searches. A session start lists doing tasks first and waiting ones last. Moving a card updates its Markdown body. Completion creates a separate record. Open **Explorer.html → Open vault → Brain → Task board**. The standalone board is read-only. The local dashboard can [enable project edits](DESK.md). Reopen the folder in snapshot mode or use the live dashboard.

## Choose what runs

```sh
python brain.py mode balanced --project "Field Notes"
python brain.py mode economy --project "Field Notes"
python brain.py mode thorough --project "Field Notes"
python brain.py index
```

| Mode | Session start | Prompt search | Exit checkpoints |
| --- | --- | --- | --- |
| balanced (default) | Yes | English lookup when nothing matched, up to two records per turn | Yes |
| thorough | Yes | English lookup for each eligible prompt, up to three records per turn | Yes |
| economy | Yes | Off | Yes |
| manual | Off | Off | Off |

Choose a mode in the editable dashboard or run one mode command in the installed workspace. Reload the page after CLI changes. The legacy name `normal` resolves to Balanced. Thorough spends more context and can repeat evidence. Use it when missing a detail matters more than additional calls. [How Balanced chooses](AUTOMATION.md#verify-an-english-lookup).

Economy retains subagent summaries but skips prompt retrieval. Manual suppresses all Sezenu hook operations. Modes only affect Sezenu hooks. Client rules, explicit tools and independent assistant memory can still operate. To disable all integration, disconnect hooks and remove the client instructions from use.

Indexing is optional. The local `.sezenu-index.sqlite3` contains private terms and paths. Ranked search checks file metadata and reads matching, new and changed files. Exact search, context and diagnostics scan Markdown. Rebuild after bulk changes, file restores or externally preserved timestamps. Close readers before replacing an index. Remove only that generated index to return to scanning. Backups of Brain include it.

## Connect another assistant

```sh
python brain.py bridge --project "Field Notes"
python memory_server.py --project "Field Notes" --print-config
```

The first command prints literal argument arrays for a trusted local assistant with a terminal. Use this route with tools such as OpenCode, Hermes, Kiro, Pi, OMP, Antigravity, OpenBot or DeepSeek Harness if your installation permits local commands. Review each command before use. This is a manual workflow. No native extensions or hook delivery are implied. Keep the output private because it contains local paths. For a compatible stdio client, the second command prints [read-only MCP settings](MCP.md).

For Claude Code and Codex, [connect the actual project folder](HOOKS.md). A normal startup event can provide the argument prefix for saving from that folder. Grant access to the workspace only if appropriate. Project filtering is not a filesystem permission boundary.

[Generate a client adapter](CONNECTIONS.md) for on-demand reads or [exchange one project](CONTINUITY.md#exchange-one-project-between-devices) with another device.

## Move to another computer

1. Close writers and use [backup](SETUP.md#update-an-existing-workspace) on the source computer.
2. Transfer the private backup securely. Use a verified package on the new computer and [restore into a new directory](SETUP.md#recover-into-a-new-folder).
3. Rebuild the index if used. Reconnect only the desired projects. Set recall modes and opt-in notices again. Verify a decision and task before switching writers.

Use one writer at a time. Do not merge live databases or hook settings between computers. Reconcile conflicting Markdown by hand.

## Release notices

From the package, `python start.py check` explicitly contacts the public GitHub releases endpoint. Compare the package version with `python brain.py --version` in your installed workspace.

For optional startup reminders, run `python start.py notices "WORKSPACE" on`. Switch to `off` to stop. A connected startup can check GitHub once per local day under normal sequential use. GitHub receives ordinary network metadata. No note content is included in this request. Offline checks can time out. No download or automatic installation follows.
