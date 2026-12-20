# From a first decision to a weekly review

Read [workspace and edit controls](DESK.md), [optional AI](AI.md) and [source adapters](CAPTURE.md) for the additional 0.6 capabilities. Run these examples from an installed workspace. Use a disposable project for practice. Assistant skills are optional.

## Open your notebook

Run `python dashboard.py`. Your browser opens the adjacent Brain folder. The live view reads visible Markdown every five seconds while the tab is visible. It preserves the selected note when possible. Only a changed snapshot is transferred. Close the server with Ctrl+C. It stops after 15 minutes without requests. Reopen it if the page reports a lost connection.

- Use `python dashboard.py --vault "EXISTING_VAULT"` with an initialized or [adopted vault](OBSIDIAN.md). Use `--no-browser` to print the private address without opening a tab.
- Keep the address private. Anyone with the address and local access can read the snapshot. The server listens on 127.0.0.1 with a new random address each time. Never forward its port.
- The standalone Explorer has no server. **Open vault** loads a snapshot. Reopen the folder to refresh it. **Try demo** opens only fictional Harbor data. Both viewers support up to 5,000 Markdown files, 4 MiB each, 64 MiB total.
- The theme is a browser preference. A new live server port may start with Dark Monochrome.

## Ask and check

```sh
python brain.py decide Storage --project Atlas --body "PostgreSQL for the hosted service."
python brain.py decide Storage --project Atlas --body "SQLite because search must work offline." --replaces "Projects/Atlas/Storage.md"
python brain.py ask "Why SQLite?" --project Atlas
python brain.py timeline --project Atlas
```

The second decision creates a separate linked file. Only explicit replacement retires a decision. The original is still readable by path and visible in history. Use the actual path printed by the first command. Timestamps record when the note was saved.

Ask returns excerpts using local keyword overlap. It does not call a language model. A gap means too little matching text, not proof that the information does not exist. In Explorer, choose a project to narrow the search. The browser checks titles and the first 6,000 characters of each displayed note. Browser and CLI ranking can differ. Search in the graph can also locate historical files.

## Collect and organize

Ask `brain-save` to sort a rough note into proposed lines. Or prepare a short UTF-8 file outside Brain:

```text
Decision: Print the guide on recycled stock.
Task: Check contrast in low light.
Preference: Use local departure times.
Note: The museum closes earlier on Fridays.
```

```sh
python brain.py dump "ideas.txt" --project Atlas
python brain.py dump "ideas.txt" --project Atlas --apply
```

Preview first. Unmarked lines become notes. The command creates one entry per nonblank line, with a maximum of 100 lines and 16,000 characters. Applying twice can create duplicates. After an interruption, check saved paths before continuing.

```sh
python brain.py capture "minutes.docx" --project Atlas
python brain.py capture "schedule.csv" --project Atlas
python brain.py capture "talk.mp4" --captions "talk.vtt" --project Atlas
python brain.py capture "https://example.org/talk" --captions "talk.srt" --project Atlas
```

Use trusted documents and authorized captions. The inbox reads text from Markdown, TXT, CSV, DOCX, VTT and SRT. For text PDFs, install the optional `pypdf` package in your own Python environment and use `python brain.py capture "paper.pdf" --project Atlas`. Up to 100 pages. No OCR. Text inputs and documents are limited to 4 MiB each. For local video, supply captions or a summary. The file stays in place and only its name and supplied text enter the inbox. Links alone remain bookmarks. No downloading, transcription or autonomous URL fetching.

Use [bulk import](WORKFLOWS.md#bring-your-history) for Markdown trees. Repeating it skips identical destination files, flags different contents and continues with missing files. It never replaces an existing import.

## Review work

```sh
python brain.py receipt --agent Codex --project Atlas --done "Checked offline search" --next "Test airplane mode" --ref "Projects/Atlas/Storage (2).md"
python brain.py brief --project Atlas
python brain.py weekly --project Atlas
python brain.py activity --project Atlas
python brain.py health --project Atlas
python brain.py suggest "Projects/Atlas/Storage (2).md" --project Atlas
```

Agent labels are supplied by the writer. Use Claude Code, Codex, Human or Other. Handoffs without a label remain unattributed. Activity reflects saved work only. A brief and weekly review run on demand. They do not read calendars, inspect chat history or schedule jobs.

In the browser, **Review → Knowledge gaps** lists empty notes and references with missing or ambiguous targets. The command-line health report flags unresolved links within the selected project, disconnected content and active decisions older than 90 days or sharing a title with differing text. These are review suggestions, not automatic contradiction detection. Suggested connections require shared words and never modify the graph. Verify sources before adding links.
