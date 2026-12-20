# Changelog

## 0.7.0 · Local preview

- Shared theme-aware selection menus, keyboard navigation, range sliders and task confirmations across the viewer.

- A collapsible sidebar, command palette, shortcuts, quick previews, focus mode and session bookmarks. Search results and project lists are no longer silently capped.
- Resize the reading pane and reposition graph nodes. Theme options live in Settings. The single-file viewer embeds Geist, Geist Mono and Lucide with their licenses.
- Profile updates serialize cooperating writers. Upgrades stage new files and keep runtime recovery copies outside the restore manifest.

## 0.6.0 · Local preview

- Replay note creation, export a text-free graph, inspect evidence and edit one project from the dashboard.
- Explore related notes and duplicates with keywords or an optional local multilingual encoder. Local chat requires a separate model.
- Profile sharing requires explicit project approval. Consolidation creates a new note without rewriting its sources.
- Review documents, talk captions, local recordings, screenshots and public web sources before saving.
- Optional phone, Telegram and Chrome tools live in the extracted package. No service starts at installation.

## 0.5.0 · Local preview

- A new animated introduction and two terminal walkthroughs with fictional data.
- The offline Explorer separates personal folders and the Harbor demo. The optional local dashboard follows your installed vault.
- Ask for passages, explore suggested connections and review the week, handoffs, old decisions and possible gaps.
- Save explicit decision replacements, split rough notes, attribute receipts and capture documents or captioned videos.
- Four more workspace skills and a reproducible local recall check. [Usage and limits](DAILY.md)

## 0.4.0 · Local preview

- Dark Monochrome is the new Explorer default. Choose Light, Sezenu or Paper in the header.
- Start with your own project, import reviewed Markdown, and collect links or local video captions in an inbox.
- Explore tasks by status, browse decisions and open source notes in the offline dashboard.
- Save receipts from a connected folder, choose recall modes and build an optional SQLite index.
- Four new workspace skills cover onboarding, migration, inbox processing and source-linked results.
- Upgrade known 0.3.0 files with preflight checks. Version checks remain opt-in.

## 0.3.0 · 20 December 2026

[Download](https://github.com/Sezenu/sezenu-brain/releases/tag/v0.3.0) · [Upgrade](SETUP.md#update-an-existing-workspace)

- Eight [workspace skills](skills/README.md) for Claude Code and Codex, plus [opt-in project hooks](HOOKS.md) for automatic recall and source-only checkpoints.
- A fictional playground with a decision, handoff and open task. Try a fresh session without exposing personal notes.
- Project task IDs, completion receipts, open tasks in context and full-note reading by relative path.
- Four [read-only MCP tools](MCP.md) for compatible local clients.
- [Windows and macOS launchers and a Linux shell entry point](PLATFORMS.md). Windows and Linux exercised. Native macOS validation remains open.

Updating does not opt you into hooks or change global client settings. Existing notes, local instructions and the original no-hook CLI remain usable.

## 0.2.0 · 20 December 2026

[Download the release](https://github.com/Sezenu/sezenu-brain/releases/tag/v0.2.0) · [Upgrade an existing workspace](SETUP.md#update-an-existing-workspace)

- Explore the Harbor notebook or your own Markdown files in a standalone, offline [Explorer](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html). Follow links in both directions, search titles and text, and focus on a note's neighbors.
- Search for a phrase, filter decisions and handoffs by kind, list recent notes or read structured JSON. Context output now caps long pinned notes and the number of results.
- Check project summaries and run a content-free vault diagnostic. Oversized and unsupported files are skipped.
- Create local backups, restore to a new workspace and update the original engine while preserving notes and client instructions.
- Use the new issue forms, community discussions and troubleshooting guide.

**Compatibility.** Existing Markdown files stay in place. The installer still uses an empty destination. The updater recognizes the original published engine. Backups are local folders. The Explorer folder picker is intended for modern desktop browsers. It does not write notes.

## Original publication · 20 December 2026

The initial source release introduced Markdown notes, English search, handoffs, project workspaces and the Harbor demo.
