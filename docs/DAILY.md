# From a first decision to a weekly review

Run these examples from an installed workspace. Use a disposable project for practice. Assistant skills are optional.

## Decide and check

```sh
python brain.py add "Storage" --project Atlas --kind decision --body "PostgreSQL for the hosted service."
python brain.py add "Storage" --project Atlas --kind decision --body "SQLite because search must work offline." --replaces "Projects/Atlas/Storage.md"
python brain.py search "Why SQLite?" --project Atlas
```

The second decision creates a separate linked file. Only explicit replacement retires a decision. The original stays readable by path. Use the actual path printed by the first command.

## Collect

```sh
python brain.py capture "minutes.docx" --project Atlas
python brain.py capture "schedule.csv" --project Atlas
python brain.py capture "talk.mp4" --captions "talk.vtt" --project Atlas
python brain.py capture "https://example.org/talk" --captions "talk.srt" --project Atlas
```

Use trusted documents and authorized captions. The inbox reads text from Markdown, TXT, CSV, DOCX, VTT and SRT. For text PDFs, install the optional `pypdf` package in your own Python environment and use `python brain.py capture "paper.pdf" --project Atlas`. Up to 100 pages. No OCR. Text inputs and documents are limited to 4 MiB each. For local video, supply captions or a summary. The file stays in place and only its name and supplied text enter the inbox. Links alone remain bookmarks. No downloading or transcription.

Use [bulk import](WORKFLOWS.md#bring-your-history) for Markdown trees. Repeating it skips identical destination files, flags different contents and continues with missing files. It never replaces an existing import.

## Review work

```sh
python brain.py receipt --agent Codex --project Atlas --done "Checked offline search" --next "Test airplane mode" --ref "Projects/Atlas/Storage (2).md"
python brain.py context --project Atlas
python brain.py recent --project Atlas --limit 10
python brain.py doctor
```

Agent labels are supplied by the writer. Use Claude Code, Codex, Human or Other. Nothing reads calendars, inspects chat history or schedules jobs.
