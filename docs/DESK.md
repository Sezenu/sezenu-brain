# The private workspace

Open Explorer.html for a read-only snapshot or launch the live dashboard from the installed workspace. No extra packages, model, remote account or service is required for the core.

## A useful first minute

1. Open **Try demo** and choose **Home**. Review the next task and the latest handoff.
2. Choose **Brain Replay**. Move the slider or play the sequence. Open the displayed event to inspect the original note.
3. Expand **Source details** for its path, date, explicit source or agent fields and wiki neighbors. Links alone do not prove that a source supports a claim.
4. Use **Projects** to jump to a project question. **Insights** lists hubs and repeated text. In live mode, select a current project note in Graph and open Insights for smart links, serendipity and duplicate checks within its project.
5. **Inbox** shows captured material. **People** lists ordinary project notes titled “Person - Name”. These notes can be searched and may enter recall. Store only reviewed, non-sensitive information.

Replay orders the files present now by the Created field. Undated items appear first. The graph uses today's links and layout. It cannot recover deleted notes, link creation times or historical edits. The animation shows up to 4,000 edges. Export creates a local animated SVG with the graph structure and count, without titles, paths or note bodies. Review before sharing, as even the shape can be recognizable.

## Navigate

Use the sidebar or its menu button on small screens. In a selection menu type the start of an option or use the arrow keys. Enter applies the highlighted item and Escape cancels. A check mark identifies the current value. The project selector below the graph lists every project. Drag the divider or use its arrow keys to resize the reading pane. In All notes drag a node to reposition it. Neighbors uses a fixed radial layout. Large graphs and reduced-motion mode skip the settling animation.

Hover over a connection or use its eye button for a quick preview. Bookmark and Recent lists stay in memory in this tab for the current vault. Loading another folder or closing the tab clears them. Open **Settings** to change the theme. The standalone viewer stores only that theme preference.

| Shortcut | Action |
| --- | --- |
| Ctrl K | Search notes and commands |
| Ctrl P or / | Open a note |
| Ctrl F | Find in the selected note |
| Ctrl B | Toggle the sidebar |
| Ctrl N or Alt N | New note in an editable session |
| Ctrl Enter | Save the active editor |
| Shift F / Shift S | Focus / bookmark the selected note |
| G then H, G, T or B | Home, Graph, Tasks or Bookmarks |
| ? / Esc | Shortcuts / close |

Use Command in place of Ctrl on Mac. Some browsers reserve shortcuts. The sidebar, search button and on-screen controls remain available.

## Control writes

```sh
python dashboard.py
python dashboard.py --edit-project "Print Studio"
```

Choose one command. The first starts a read-only session. The second lets someone with the private address add entries to Print Studio, edit ordinary generated notes in that project, change open task columns or record completion. Use **+ New** or the move menu below a task. Imported and custom-format notes, decisions and receipts use their original editors. The project setting limits changes. The whole eligible vault is still visible to the local viewer.

Keep the private address secret. Never forward this port. The server rejects stale snapshots on a change. If a save is rejected, copy your draft, close the form and check the latest file before retrying. Avoid simultaneous editing. Keep backups. Restart without flags to turn editing off. Settings displays current capabilities and allows a project recall mode change when editing the installed workspace.

## Private profile

```sh
python brain.py profile add --section "Working Style" --text "Start with a small example."
python brain.py profile add --section Goals --text "Publish one field guide this season."
python brain.py profile propose --project Atlas
python brain.py profile show
python brain.py profile allow --project Atlas
python brain.py profile deny --project Atlas
python brain.py profile forget --id ENTRY_ID
```

Profile, Preferences, Working Style, Goals and People live in the unencrypted hidden **.personal.json** in Brain. They are excluded from normal Markdown search and the dashboard snapshot. Backups include them. Show the profile only on a private display. An allowed project receives up to five eligible lines at session start, subject to space limits. This can send profile text to the assistant provider. People entries stay private. The project name must match the connected name. Deny affects future sessions. It cannot retract past messages or backups.

Propose looks for repeated identical project preference notes. The user decides whether to save them. Unscoped Markdown preferences under Notes stay local to the notebook. Set a portable preference through [global memory](GLOBAL.md). Use project notes for decisions that should stay within one project.

## Keep memory useful

```sh
python brain.py maintenance --project Atlas
python brain.py explain "Projects/Atlas/Storage.md" --project Atlas
python brain.py consolidate "Projects/Atlas/Storage.md" "Projects/Atlas/Requirements.md" --title "Offline plan" --summary "Keep search local." --project Atlas
```

Maintenance flags older records, exact repeats and differing active claims under one title. These are candidates for review, not proof of factual contradictions. Keyword ranking gradually reduces the score of older entries by at most 15%. Open tasks and preferences are exempt. Nothing is removed. Use [decision history](DAILY.md) for explicit replacements.

Explain prints the saved text, timestamp and matching references. Consolidate previews a synthesis based on your proposed summary. Add `--apply` to create a new linked note. Preserve the originals. The [discovery commands](AI.md) can propose links between existing files without modifying them.

## Memory Inspector

Open Settings in a live dashboard started with `--edit-project`. Refresh history after another prompt. The panel combines the latest local or reused summary with recent English tickets for that project. It shows up to five events. A standalone snapshot has no history.

A match is a ranked candidate. A duplicate was skipped. A record can be omitted for space or sent with title and source only. Notes emitted counts records in the output, including compact references. A linked candidate can be selected and later omitted. Multiple channels can match the same note. The pattern check measures recognized constraints only. A completed search cannot establish what the assistant actually used. Context estimates divide output bytes by three and round up. Model tokenization and pricing vary.

## Session Import

[Start with one history group](SESSION-IMPORT.md#review-in-the-dashboard) to enable the private review panel in Settings. The normal dashboard and offline Explorer do not scan client history.

## Session controls

Open Settings in an editable installed dashboard. Hook Health summarizes observed events. Recent work shows pending work first and lets you open an older saved handoff or skip a reminder. Learning is enabled on fresh Autonomous projects. The inbox shows exceptions for manual review. Independent reviews use the agent workflow. See [continuity and retention](CONTINUITY.md).
