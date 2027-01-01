# Changelog

## 3.4.0

**Fewer unrelated notes**

- A note now needs two words of the subject before it arrives by itself. Words that belong to any request, such as "short", "first" or "explain", no longer count as a subject, in 28 languages, and neither does an ending behind an apostrophe. A name with a number, such as `build-1228`, counts as two.
- In a trial with 200 new messages that need no note, in nine languages, one came 8 times instead of 21. The right note still came for 43 of 80 new questions, before 44. With the English lookup it is 74, as before.
- The language of a long message is recognized more often.

**Speed**

- A prompt reads only the notes that changed since the last one. In a project with 950 notes it waits 0.7 seconds instead of 1.3, and in a hub with 15 projects 0.8 instead of 1.8, on one Windows computer.
- For this, the words of your notes are kept in `.sezenu-state/words.sqlite3`. Withheld notes leave their path, but no title and no word there. Each note is read from its file and checked again before it is shown. `forget` and a backup leave nothing of it behind. See [the word index](docs/LEXICAL.md#the-word-index).
- A session starts faster too, 0.9 seconds instead of 1.4 in the same project.

## 3.3.0

**Finding notes**

- The prompt hook has a new way to choose notes. It finds more of the right ones and brings fewer unrelated ones. A word with another ending is the same word, in any language that puts endings at the end. Rare words decide, and everyday words of 28 languages and common software words count little. When nothing stands out, no note arrives.
- A prompt gets up to three notes instead of two. One of them can be a newer note on the subject, so a decision that changed seldom arrives alone in its old form.
- Search words for every note. `choice` and `handoff` take `--alias` too, the session start asks your assistant for two to four, and `brain.py alias` adds them to a note you already have. Old notes have none: tell your assistant "Add search words to my old notes." `alias --missing` lists them, `alias --from` adds many at once, and `doctor` and the update say how many are left. In a trial with 81 new questions, asked in another language than the notes, the right note came at once 55 times with them and 11 times without. Unrelated messages brought a note 10 times in 80 instead of 2.
- An English lookup is no longer refused for a few words too many or for a word such as "token" or "password" alone. One that holds a secret still is.
- "3 December", in about 25 languages, finds the note dated 2026-12-03. "Lab 4" prefers Lab 4 over Lab 5.
- Messages such as "commit and push" or "thanks, looks good" bring no note, ask for no lookup and do not wait for a search, in many languages.
- The wait at each prompt is shorter in a large project. Several note files are opened at once: 1.8 instead of 2.9 seconds with 930 notes on one busy Windows computer. Nothing new is stored on disk for it.

**Projects**

- A hub: one folder whose sessions read the notes of the projects you name, or of all, and save each note in the project it is about. The others do not see the hub or each other through it. Off until you approve it with `workspace set --reads`.

**Privacy**

- "Don't use my notes for this" now works in plain words, in about 25 languages. It holds for that turn. `[no-memory]` works as before.
- A private note stays private in a file with unresolved merge conflicts and in copies such as `Trip 2.md`, `Trip - Copy.md` or a `sync-conflict` file. Project sync keeps those copies here too.
- A password alone on the line below its label or heading is withheld, and so are `DbPass: …`, `SmtpPwd=…` and a table with a column for PIN codes.
- A note is no longer withheld for a version or commit after "pin", for "Cookie: accept only essential ones", for "no memory cliff" or for a picture embedded in it. Embedded pictures and drawings are left out of the text that assistants read.
- A report from a helper agent that quotes `[no-memory]` no longer mutes your session in Claude Code.

**Tasks and handoffs**

- `Status: done`, written by hand in a task, closes it.
- `--done`, `--next` or `--decision` given twice keeps both texts. The first one used to be lost.
- When a hook continues a turn, it tells the assistant how to end it: with the complete answer in Codex, which folds earlier messages, and with one short line in Claude Code.

**Update** with `python -I -B update.py --apply` in your workspace, then open a new session and ask your assistant to add search words to your old notes. If you use the optional index, run `python brain.py index` once. Hook definitions did not change.

## 3.2.0

**Finding notes**

- A long, chatty prompt finds its note more often. The search kept only the twelve rarest words of a prompt and then asked for several of them in one passage. It now keeps 24, also counts words spread over the note, and asks a long prompt for more evidence than a short one. Short prompts bring fewer unrelated notes.
- Letters such as ı, ł, ø and đ match i, l, o and d, so text typed without them is found. The optional [index](docs/WORKFLOWS.md) of an earlier release is ignored until you rebuild it.

**Privacy**

- `private: true` also works in about 30 other languages, as a property, a value or a tag: `privado: true`, `vertraulich: ja`, `tags: [privé]`. So do `sensitive: true`, `secret: true` and slips such as `visibilty: private`. An archive import now honors every mark that notes do, tags included.
- More spellings of a password are withheld: a remark or a number after the label (`Password (guest): …`, `Password 2: …`), `user/pass: …`, encoded signs such as `%3D`, CDATA, PHP `define`, SQL `IDENTIFIED BY`, names such as `DB_PASS` and signed storage links.
- A note is no longer withheld for a mask or a variable alone on its line, such as `password: [REDACTED]` or `password: ${DB_PASS}`, or for `Total tokens: 12,500,000`.

**Between machines**

- New and off by default: [project sync](docs/PROJECT-SYNC.md) carries the screened notes of one project through a private GitHub repository, with `sync --project NAME --repository OWNER/REPO --repository-id ID --apply --enable`. A project can go on at another computer or in a Cloud session. If two places change the same note, both versions stay for you to review.
- Every reader of that repository can read the notes, and Git history keeps shared versions. Projects stay local until you connect them. It needs Git and a signed-in GitHub CLI.
- The source repository has a helper that builds a small runtime for private Cloud adapters.

**Update** with `python -I -B update.py --apply` in your workspace, then open a new session. If you use the optional index, run `python brain.py index` once. Hook definitions did not change.

## 3.1.0

**Finding notes**

- A partial match in another language no longer ends the search. The hook used to show an unrelated note and stop there. It now shows that note and asks your assistant for an English lookup as well, with room for two more notes.
- The assistant may skip a lookup that needs nothing from earlier work, such as small talk or a general question. Skipping it is silent. Only a prompt that names the past in English still insists.
- A match that rests on words inside a quote alone comes last and no longer starts a conflict warning.

**Projects**

- Projects of one group can read each other's notes, with `workspace set --project NAME --group GROUP --approve`. A session start adds the newest handoff of up to two of them.
- A project can let others learn the titles of its notes, with `--titles shared --approve`. A lookup, or a prompt that found nothing, then names up to two paths, never their text.
- Both are off until you set them. Without them nothing changes.

**Privacy**

- Notes with a password on a command line, such as `sshpass -p`, `docker login -p` or `curl -u name:value`, are withheld. So are wallet recovery phrases and table rows with a secret word in one of the added languages beside a value. Variables and stand-ins such as `<password>` pass.
- More marks keep a note private: a `private` or `confidential` tag, `is_private`, `confidential`, `sensitivity`, `privacy`, `access` and `remote_allowed: false`. `doctor --names` lists the notes that are left out, and why.

**Speed**

- A prompt takes about half the processor time. Reading a note no longer reserves 4 MB, a note that passed screening is not checked again until it or a rule changes, and a prompt starts one process instead of two. Only keyed hashes of passed notes are kept, never their text.

**Update** with `python -I -B update.py --apply` in your workspace, then open a new session. Hook definitions did not change.

## 3.0.0

The memory now runs itself and knows who said what.

**Your memory**

- Every note and delivered record says `quotes the owner` or `agent's summary`. A note quotes you only when its `--quote` is one run of words in a prompt you typed in that session; a quote cut from inside a sentence is marked with "…". Imitated labels are removed from what an agent writes. Prompts are kept as keyed hashes, never as text.
- Notes about you live in `Brain/Owner/`, reach every connected project and open each session.
- `choice` records a correction or a different pick. Only a new checked quote that says more than an approval replaces a note that quotes you.
- `known` shows what memory would send and what it sent. `forget` removes a note and its records.
- Optional: copy Claude's `feedback` and `user` memory files into notes with `--builtin-memory import`.
- `search`, `context` and `recall-detail` leave private notes out and say how many.
- MCP can save notes when started with `--write`, and speaks protocol 2026-07-28.

**Delivery**

- Claude Code starts the hook directly, without a shell. Needs Claude Code 2.1.139 or later.
- Hooks get 20 seconds (10 after an edit), and `doctor` shows the ones that did not finish.
- No hook runs around shell commands. Changed files are compared once per turn.
- A note marked private never reaches hooks, lookups or MCP. Live notes come before archive notes.
- A locked ledger no longer reports failure after the note was written.

**Removed**, because these waited for a person or went unused: the Explorer, dashboard, desktop shortcut and inbox window (still in [v2.5.1](https://github.com/Sezenu/sezenu-brain/releases/tag/v2.5.1)), memory reviews and nightly maintenance, learning drafts and lessons, the profile, engines, the repository wiki, embeddings and local chat, device exchange, connectors and collectors, and the developer checks and demo. Their commands are gone. Delete an old desktop shortcut yourself.

**Update** with `python -I -B update.py --apply` in your workspace, then open a new session. It removes unchanged retired files, keeps the ones you edited, moves earlier hooks and never touches your notes or `.sezenu-state`. Codex asks you to approve the changed hooks again.

## 2.5.1

- Fix updates on Windows that stopped with "Runtime permissions differ from the folder" although the permissions were the same. No file was changed when this happened. Repeat the update command.

## 2.5.0

**Notes that were found now arrive**

- Give the English lookup request its own allowance. It used to take the space of the note it asked about, so a match often arrived as a bare title, gave way to a weaker note or did not arrive.
- Balanced asks for a lookup only when the first search found nothing. A project without notes and an ordinary English instruction no longer ask.
- Put a date on every record, so an older decision can be told from a newer one.

**Starting and continuing a session**

- Prepare notes before housekeeping and deliver them even if the time limit is reached. A start uses one process instead of two, screens only the notes it can show and no longer slows down with every past session.
- After compaction or resume, show the session its own last handoff before the newest one from another session. Claude Code also keeps the work ID in its summary.
- If the newest handoff is withheld by screening, show the previous one and say so.
- Show work in progress before newer open tasks. Remove standing reminders from the start text.
- Share memory with a linked Git worktree of a connected project.

**Saving**

- Notice edits made by subagents, and edits after a prompt that mentions a word such as token.
- "I don't remember what we decided" and "no memory leaks" no longer count as a request to skip memory.
- Do not ask for a handoff while a helper is still working or within 20 minutes of the last one.
- Say so when a saved note will be withheld from hooks, and why. `doctor --names` lists such notes.
- Name current decisions on a similar topic when saving a decision. Replace one with `add --replaces` or `supersede`.
- Handoffs no longer enter the review queue, and no client is asked to delegate a review at the end of a turn.

**Search**

- Find Japanese and Chinese text, port and error numbers, and hand-written notes by file name.
- A standard such as UTF-8 in a question no longer hides every note without it.
- Keep the kind, date and task state of a note after Obsidian adds properties to it. Read UTF-16 notes.

**Safety and updates**

- An interrupted update can be repeated with the same command. It used to report "Already current" while memory was silent.
- A finished update no longer fails on a cleanup error, and an open session no longer stops a backup.
- Read files under Imported as ordinary notes. An imported file could present itself as the latest handoff or replace a decision.
- Apply private terms to `context`, `search`, `recent` and phone questions. Label and indent notes in their output.
- Keep folder permissions when rewriting tasks, notes and settings on Windows. Quote typographic apostrophes in hook commands.
- Answer a refused request on the local servers instead of dropping the connection.

**Setup**

- Connect the project you work in with `onboard --target PROJECT_FOLDER`, in the same preview and apply.
- A slow computer no longer ends a finished setup with a traceback. The result names the check to repeat.

**Before you update**

- Saved notes that only talk about tokens, passwords or keys are now recalled. A note with a value is still withheld. To keep the stricter rule, add the words to your [private terms](SECURITY.md#credential-screening).
- "Do not save this yet" pauses the current turn and keeps drafts. Use `[no-memory]` to discard them.
- Imported decisions and preferences become ordinary notes. Save the ones you rely on again.
- If you use the optional index, run `python brain.py index` once. Import a Japanese or Chinese collection again to search it.
- An unchanged AGENTS.md and CLAUDE.md in the workspace are replaced by a much shorter version.

## 2.4.1

- Stop treating ordinary long paths, UUIDs, joined names and tool-call IDs as credentials, so they no longer mute a session or hide a note. Some random strings still pass screening. [What screening misses](SECURITY.md#credential-screening).
- Screen secret words in more languages when a value follows them.
- Leave memory state unchanged for a Claude Code background-task notice or a Codex suggestion prompt. A suggestion prompt with an opt-out is still honored.
- No longer ask Claude Code to delegate a memory review at the end of a turn. Its subagent start does not supply the task text a review grant needs.
- Around shell commands, compare a folder only if it has at most 4,000 entries and can be read within one second.
- State the 24-word limit in the lookup request and report ticket and query errors separately.
- Accept an English lookup for a request in more languages. Where negation and number words are not listed, only identifiers, digits and online or offline conditions are compared.
- Skip the lookup for short approvals in more languages.

## 2.4.0

- [Update an installed workspace](docs/UPDATE.md) with a single command from 2.4 onward.

- Apply portable preferences to participating projects. Override a key locally or opt a project out.
- Keep unscoped Markdown preferences out of project startup and context. Existing notes remain in place. [Review older preferences](docs/PROJECT-MEMORY.md) before choosing which defaults to carry forward.
- Deliver a generalized lesson automatically after independent review in another session. This is **on by default** for all active projects. No existing note or ordinary review approval is promoted automatically. Review the policy and controls.
- Keep normal project paths from accidentally triggering credential screening across directory boundaries.
- Return to the notebook hub when choosing All projects in the graph. Keep that choice through refresh.

## 2.3.0

- Capture eligible discussion excerpts for review even when no file changed. A host assistant can propose a concise summary in the conversation language.
- Recover one interrupted session by work ID. Check pending drafts, prior handoffs and outstanding edits without marking the work complete.
- See which sessions the hooks actually observed and where records may be missing.
- Read relevant lines from a linked repository wiki with explicit permission for that folder.
- Share a reviewed lesson with one project. The original source stays outside the destination’s lesson results.

**Upgrade note.** Autonomous projects with learning enabled can retain additional short excerpts. Review retention and controls before connecting. Wiki excerpts and lessons require separate opt-in. Existing notebook files stay in place.

## 2.2.0

- Preserve destination permissions when staging Windows runtime updates. Stop on conflicting file permissions before replacing the affected file.

- Guide Codex users through project trust and changed hook review. Diagnose missing lookups separately from sandbox access and completed searches.

- Stage the verified stable package with one prompt. Preview a first project, review an update or restore a backup to a new folder.
- Run a disposable client trial before and after a source edit. Check the returned citation and the English lookup independently.
- Index safe aliases from JSON front matter in new Markdown snapshots. Keep those labels out of the quoted body. Existing snapshots keep their original index until imported again under a new name.
- Group application code, guides, examples and tests. The root start.py and brain.py commands stay available. Installed workspaces keep the existing layout.

## 2.1.0

- Compare original queries, supplied translations and observed rewrites locally. Exercise both directions of a simulated session handoff.
- Preview a local hook switch between compatible installations and restore the original settings if unchanged.
- Detect paired shell changes from bounded file metadata. Keep work IDs and project scope under small startup budgets.
- Track superseded reviews by content revision and distinguish deferred maintenance from the last successful run.
- Add a fictional contribution example and a local exclusion list. Review your language-specific filters before updating. Use [no-memory] for portable opt-out.

## 2.0.1

This release brings together the changes since 0.3.0. Read the Autonomous defaults before connecting agents and the [upgrade instructions](docs/SETUP.md#update-an-existing-workspace) before replacing a previous installation.

- Keep eligible sentences from mixed-content summaries and independent sections from longer documents. Preserve record-level privacy and opt-out exclusions.
- Index long projections in overlapping pages. Existing archives stay pinned until a fresh collection is explicitly approved.

## 2.0.0

- Route twenty workflows through seven modular skills and migrate recognized stock installations with recovery copies.
- Track project metadata, lifecycle, linked folders, approved guides and library scope.
- Register internal or external engines and select skill, workflow, agent and reference documents by topic, working directory or explicit selector.
- Preserve a separate Markdown snapshot, verify copied files and mount a filtered search projection for selected projects. Increase viewer capacity to 5,000 files and 64 MiB.

## 1.5.0

- 1.1 · New connected projects start in Balanced + Autonomous. Save continuations, narrowly scoped learning and a switch back to Assisted are available without the dashboard.
- 1.2 · Independent, item-bound review uses short-lived grants and leases. Factual corrections retain the previous decision. Protected changes are escalated.
- 1.3 · Local nightly maintenance builds project links and a topic index, flags duplicates and potential conflicts, and checks outstanding edits. The watcher is optional.
- 1.4 · A soft context budget reduces repeated injections, warns before handoff and supports thread-specific resumption.
- 1.5 · Separate retrieval events from evidence-based ratings. Learn alternate search hints from misses and revalidate corrected sources before reuse.

The intermediate versions are milestones in this package. They were not published separately.

## 1.0 development snapshot

- Track edits by session, resume prior work, surface gaps and expose client health. Search dated historical handoffs without pinning all of them at startup.
- Review possible preferences and corrections in a disabled-by-default Learning Inbox. Approve individual entries and review earlier decisions.
- Exchange a flat project through a user-selected directory, preview existing hook merges and generate settings for additional clients.
- Add guided setup, a disposable readback check, routine-message filtering and written quantity checks.

## 0.11.0 · Local preview

- Review local Claude Code and Codex session excerpts by project. Select individual notes and check retrieval before saving.
- Distinguish connectivity conditions from policy negation in ticketed and local rewrites. Retire incompatible pre-upgrade tickets.
- Adjust Windows Codex command quoting, detect older definitions and offer inherited access for new Windows workspaces.

## 0.10.0 · Local preview

- Keep recognized identifiers, numbers and negation in English rewrites. Surface potential decision conflicts and relevant linked evidence.
- Share a per-turn budget, favor distinct passages, shorten reuse for changing information and request details by exact project source.
- Inspect retrieval counters in Settings and replay a multilingual fixture without installing a model.

## 0.9.2 · Local preview

- Balanced is the default for connected projects. Choose Economy, Thorough or Manual in the dashboard or CLI. Existing normal settings map to Balanced.
- Reuse fresh evidence within a session. Reduce duplicate passages, short routine requests and unnecessary continuations. English searches still use the connected assistant.

## 0.9.1 · Local preview

- Connected normal-mode sessions now ask the host assistant to run a second search with an English paraphrase. No translator installation is needed.
- Check actual retrieval completion, including zero matches, with recall-audit. A missed lookup can request one continuation. Choose warn or off to avoid automatic retries.
- This is local execution evidence, not proof of translation quality or live client delivery.

## 0.9.0 · Local preview

- Search the original topic and an English paraphrase together. Save optional aliases and bring your own glossary.
- Retrieve passages by exact identifiers, distinctive words, nearby spelling and rare terms in long input. Review [matching limits](docs/LEXICAL.md).
- Optional local query rewriting, multilingual passage indexing, incremental rebuilds and a temporary warm encoder.
- Compare positive, unrelated and ambiguous inputs across ten languages in a self-contained evaluation.

## 0.8.0 · Local preview

- Project-specific startup summaries, subagent recall, optional local semantic retrieval and separate budgets for each event.
- A folder registry for opt-in global hooks. Unknown projects receive no context. Local hook registration and global installation remain separate.
- Non-blocking reminders after recognized edits. Pair a saved handoff or receipt with its session ID using --work-id.
- Optional desktop shortcuts and an interactive installation command builder. [Guide](docs/AUTOMATION.md)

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
- Four more workspace skills and a reproducible local recall check. [Usage and limits](docs/DAILY.md)

## 0.4.0 · Local preview

- Dark Monochrome is the new Explorer default. Choose Light, Sezenu or Paper in the header.
- Start with your own project, import reviewed Markdown, and collect links or local video captions in an inbox.
- Explore tasks by status, browse decisions and open source notes in the offline dashboard.
- Save receipts from a connected folder, choose recall modes and build an optional SQLite index.
- Four new workspace skills cover onboarding, migration, inbox processing and source-linked results.
- Upgrade known 0.3.0 files with preflight checks. Version checks remain opt-in.

## 0.3.0 · 20 December 2026

[Download](https://github.com/Sezenu/sezenu-brain/releases/tag/v0.3.0) · [Upgrade](docs/SETUP.md#update-an-existing-workspace)

- Eight [workspace skills](skills/README.md) for Claude Code and Codex, plus [opt-in project hooks](docs/HOOKS.md) for automatic recall and source-only checkpoints.
- A fictional playground with a decision, handoff and open task. Try a fresh session without exposing personal notes.
- Project task IDs, completion receipts, open tasks in context and full-note reading by relative path.
- Four [read-only MCP tools](docs/MCP.md) for compatible local clients.
- [Windows and macOS launchers and a Linux shell entry point](docs/PLATFORMS.md). Windows and Linux exercised. Native macOS validation remains open.

Updating does not opt you into hooks or change global client settings. Existing notes, local instructions and the original no-hook CLI remain usable.

## 0.2.0 · 20 December 2026

[Download the release](https://github.com/Sezenu/sezenu-brain/releases/tag/v0.2.0) · [Upgrade an existing workspace](docs/SETUP.md#update-an-existing-workspace)

- Explore the Harbor notebook or your own Markdown files in a standalone, offline [Explorer](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html). Follow links in both directions, search titles and text, and focus on a note's neighbors.
- Search for a phrase, filter decisions and handoffs by kind, list recent notes or read structured JSON. Context output now caps long pinned notes and the number of results.
- Check project summaries and run a content-free vault diagnostic. Oversized and unsupported files are skipped.
- Create local backups, restore to a new workspace and update the original engine while preserving notes and client instructions.
- Use the new issue forms, community discussions and troubleshooting guide.

**Compatibility.** Existing Markdown files stay in place. The installer still uses an empty destination. The updater recognizes the original published engine. Backups are local folders. The Explorer folder picker is intended for modern desktop browsers. It does not write notes.

## Original publication · 20 December 2026

The initial source release introduced Markdown notes, English search, handoffs, project workspaces and the Harbor demo.
