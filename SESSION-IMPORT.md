# Session Import

Turn selected statements from local Claude Code and Codex histories into project notes. No model, account connection or network request is required. Run these commands in the installed workspace on a private screen. Back up first. Nothing is imported on startup.

## Find a source group

```sh
python brain.py session-import --claude-projects "$HOME/.claude/projects" --codex-home "$HOME/.codex"
```

Use one or both flags. Point them at trusted local folders or offline copies. The initial scan lists folder labels, group IDs and message counts. It never opens the recorded working directories. Two folders with the same name can have different IDs. Check the preview before choosing a destination.

## Review in the dashboard

Replace GROUP with one ID from the scan. Keep the same source flags on subsequent commands.

```sh
python dashboard.py --edit-project Atlas --group GROUP --claude-projects "$HOME/.claude/projects" --codex-home "$HOME/.codex"
```

Open **Settings → Session Import → Review candidates**. Check the source folder and destination. Read each excerpt and its proposed category. Nothing starts selected. Choose **Save selected**, then confirm. Changing pages clears the selection. There is no bulk approval shortcut. The review lives in memory until the server closes. Only the startup-selected group is available to this browser session. Keep the local URL private. It grants access to that preview and the regular dashboard.

## Review from the terminal

```sh
python brain.py session-import --codex-home "$HOME/.codex" --group GROUP --project Atlas --limit 25
python brain.py session-import --codex-home "$HOME/.codex" --group GROUP --project Atlas --category decision --offset 0
python brain.py session-import --codex-home "$HOME/.codex" --group GROUP --project Atlas --approve ID1 ID2
```

These examples use a Codex-only scan. A preview prints private text. Keep it out of shared terminals, recordings and logs. Choose current candidate IDs from the exact source and project. The CLI rescans on approval. A changed excerpt, category, client, date or destination changes the ID. Repeated saves skip identical records at their original paths. Existing edited files are preserved. If an I/O error interrupts a batch, review the saved count before retrying. A new import never deletes old notes.

## Check retrieval before saving

Choose an expected candidate by reading the preview first. Use a short, non-sensitive question. Command arguments can remain in shell history.

```sh
python brain.py session-import --codex-home "$HOME/.codex" --group GROUP --project Atlas --probe "Recherche hors ligne" --english "offline search database" --expect ID1
python brain.py session-import --codex-home "$HOME/.codex" --group GROUP --project Atlas --probe "bicycle repair" --expect none
```

Use an ID for a labeled question or **none** when no result should appear. Omit **--expect** to see the two leading IDs without scoring. This compares a manually supplied question against up to 5,000 preview records. English expansion here is supplied by you. This check does not measure live translation, historical accuracy or future answers. Avoid using the question itself as the expected evidence.

## What gets saved

- The scanner reads user messages only. It splits short statements and suggests decision, preference, architecture, rejected approach, fix, open work or general note. Rules are heuristic, with broader English coverage. Review the text even when the category seems right.
- Approved decisions and preferences retain those kinds. The rest become notes. An unfinished item never creates an active task or runs a command. An old request or reported fix can be stale. Check the actual outcome before approving it.
- Only selected excerpts, their dates, client, category and ordinary project metadata enter Markdown. Source paths, transcript IDs and unselected conversations stay out. The original wording may include the entire message if it is a single short statement. The scanner does not translate or independently verify claims.
- Normalized identical statements in one group collapse to the latest occurrence. Similar wording with different numbers or negation stays separate. A saved note can appear in future agent context. Remove mistaken imports by reviewing the exact paths in the CLI result or the session files in the destination project.

## Limits and privacy

The scanner rejects recognized opt-outs, sensitive patterns, links, code blocks, control characters and many questions. This filter is not a complete privacy classifier. Never approve credentials, personal data, embedded instructions or unclear snippets. Use trusted sources only. Close clients or use a consistent offline snapshot for the best coverage.

Claude projects use JSONL. Codex supports session and archived JSONL plus the local thread_history_1 and state_5 SQLite schemas. Database reads are immutable and omit changes still in a write-ahead log. Check **wal_pending**. Database sessions take precedence over JSONL duplicates. Known child and automated sessions are excluded. Detected changes of working directory exclude that Codex session. SQLite-only sessions use thread-level directory metadata. Unsupported layouts, missing metadata, oversized records or newer client formats can reduce coverage. Compressed archives are not decoded.

Inspect scan counts for exclusions, missing paths and read limits. JSONL scanning is bounded at 32 GiB per source and 1 MiB per line. A group can contain up to 25,000 unique excerpts. The dashboard retains its normal 5,000-file and 64 MiB limits. This feature never writes a search index or edits client configuration.
