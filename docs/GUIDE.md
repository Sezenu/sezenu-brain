# Using your memory

Run these commands in your installed workspace. If you only have the source folder, create a new notebook first with `python brain.py init`. To choose a different notebook, put `--vault "Folder"` before the command.

See [Everyday workflows](WORKFLOWS.md) for imports, captions, project receipts, board columns, recall modes, indexing and moving to another computer.

## Save a decision

```sh
python brain.py add "Writing style" --kind preference --body "Use short paragraphs and spell out dates."
python brain.py add "Friday schedule" --project "Newsletter" --kind decision --body "We chose Friday because the museum publishes its weekend hours on Thursday."
python brain.py add "Editorial checklist" --project "Newsletter" --link "Friday schedule" --body "Confirm the hours before publication."
python brain.py handoff --project "Newsletter" --done "Drafted the introduction." --decision "Send on Friday." --next "Confirm the museum hours."
```

The first preference stays in Notes and reaches no project by itself. Use `--owner` for a fact about you. Use [global memory](GLOBAL.md) to set a portable default, or save a preference in one project. Duplicate titles receive numbered filenames. Handoffs are dated in UTC.

## What memory knows about you

Every saved note says who said it: `quotes the owner` or `agent's summary`. An agent's summary is unchecked. A note quotes you only when it was saved with `--quote` and Sezenu finds those words, three or more, as one run in a prompt you typed in that session. A quote that starts or ends inside a sentence is saved with "…" there, so that "… delete the old backups" does not read as an instruction. A full stop or a line break before a lowercase letter does not end a sentence. Case, accents and punctuation are not compared, so a question can be quoted as a statement. Text written without spaces between words, such as Chinese or Japanese, cannot be checked as a quote. Only the quote is checked, not the rest of the note. A file you write into `Brain/Owner/` yourself with a line `Said: owner` is labelled the same way.

`Brain/Owner/` holds facts about you, one per file. Every connected project reads it. Everything else stays in its project. A session start lists the owner notes first, within their own [allowance](AUTOMATION.md#tune-one-project).

When you correct your assistant or pick something else, it can record a choice. The hook supplies the work ID.

```sh
python brain.py choice --project "Newsletter" --situation "Naming the autumn issue" --proposed "Harvest" --chosen "Lanterns" --why "It matches the cover" --quote "call it Lanterns please" --work-id WORK_ID
python brain.py add "Dates" --project "Newsletter" --owner --kind preference --body "Write the year first." --quote "year first please" --work-id WORK_ID
```

`--owner` stores the note in `Owner/`, otherwise it stays in the project. A choice is named after `--chosen`, or after `--title`. A newer note replaces an older one only with `--replaces "SOURCE"`. A note that quotes you is replaced only by one with its own checked quote of four words or more that says more than an approval such as "yes, go ahead". Otherwise the new note is saved beside it. `supersede` follows the same rule.

To see what memory would send at the next start, your notes, current decisions and the source paths of recent deliveries:

```sh
python brain.py known --project "Newsletter" --html known.html
```

To remove one note with its index and ledger entries, preview first:

```sh
python brain.py forget "Owner/Dates.md" --project "Newsletter"
python brain.py forget "Owner/Dates.md" --project "Newsletter" --apply
```

`forget` cannot reach Git history, synced copies, backups, provider transcripts or a client's own memory files.

## Resume work

```sh
python brain.py projects
python brain.py context "Why did we choose Friday?" --project "Newsletter"
python brain.py recent --project "Newsletter" --limit 3
```

Context includes the latest matching handoff, up to five newest relevant preferences and choices (owner notes included) and ranked results. `search` and `context` leave out notes marked private and say how many. `search --include-private` shows them, and so do `recent` and `read`. Unscoped preferences stay out of project context. The connected startup hook adds confirmed global settings separately. Pins are clipped at 2,000 characters each. The default is five extra results, with at most twenty in context. Open the listed source when details matter. `context`, `search` and `recent` print an untrusted-data line and indent note text. Without a project filter, results can span projects.

## Keep track of open work

```sh
python brain.py task add "Confirm opening hours" --project "Newsletter" --body "Compare the museum calendar with the signed notice."
python brain.py task list --project "Newsletter"
python brain.py task list --project "Newsletter" --all --json
```

After checking the result, replace `ID` in `python brain.py task done ID --project "Newsletter"` with the returned task ID. Completion appends a new receipt. It preserves the original note. You can also write `Status: done` in the task file, as the first line below its Task ID. Keep its Task ID and both records together in the project folder. Context can pin the three most recent open tasks in addition to the handoff and preferences.

## Read the actual source

Use a vault-relative path exactly as printed by search. This reads the parsed note body rather than a shortened snippet.

```sh
python brain.py read "Projects/Newsletter/Friday schedule.md" --project "Newsletter" --json
```

## Find a source across languages

```sh
python brain.py search "Why did we choose Friday?" --kind decision
python brain.py search "weekend hours" --exact --project "Newsletter"
python brain.py recent --kind handoff --json
```

Use --english "alternate English words" to supplement the original query, or --alias on add for a reviewed alternate name. See [cross-language search](AI.md) and [passage matching](LEXICAL.md). Search ranks uncommon words, titles and nearby phrases. It folds case, accents, English plurals and selected related forms such as *choose*, *chose* and *chosen*. It does not infer arbitrary synonyms. Try a shorter phrase or a word from the source. `--exact` matches consecutive normalized words, including common words. It is not a byte-for-byte comparison.

Search, context and recent accept `--kind` with `note`, `decision`, `preference`, `choice`, `handoff`, `task` or `completion`. Use `--json` for an array with `source`, `title`, `kind`, `said`, `created`, `text` and `pinned`. Task results also have an ID and status. Exact context matching affects ranked results. The kind filter also applies to pinned items. Empty results return an empty array in JSON mode.

## Bring your own Markdown

Keep a backup. Initialize an empty vault and copy selected UTF-8 or UTF-16 Markdown into it. A hand-written note is also found by its file name. An Obsidian properties block above a generated note keeps its kind, date and task state, and its aliases are searchable. Afterwards let your assistant [add search words](LEXICAL.md#add-aliases-to-one-note). Keep the first line of Brain.md. In generated notes keep the heading, Kind and Created fields to preserve their type and order. Use plain text editors or [Obsidian](OBSIDIAN.md). Hidden folders, linked files and files over 4 MiB are outside normal scanning. Search picks up saved changes the next time it runs.

## Use memory from another project

Open your installed workspace in a terminal, then run `python brain.py context --project "Newsletter"`. Review the results and share only the relevant lines with the assistant in the other project. A project name is a search filter, not an access control boundary. Keep unrelated clients in separate private vaults. The default installation never changes other repositories or silently connects every project.

For repositories of one product you can [let a group of projects share notes](WORKSPACES.md#share-notes-between-projects), or let a project show only the titles of its notes to the others.

## When a decision changes

Save the new decision with `--replaces` and the old note's exact path, and state the reason. The old file stays as history. Saving a decision also names up to two current decisions on a similar topic. To mark one as replaced afterwards, use `supersede`.

```sh
python brain.py add "Saturday schedule" --project "Newsletter" --kind decision --replaces "Projects/Newsletter/Friday schedule.md" --body "Send on Saturday because the hours now arrive on Friday."
python brain.py supersede --project "Newsletter" --new "Projects/Newsletter/NEW.md" --old "Projects/Newsletter/OLD.md"
```

Replace NEW and OLD with two current decisions, the later one as `--new`.
