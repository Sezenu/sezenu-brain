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

The first preference stays in Notes. Use [global memory](GLOBAL.md) to set a portable default, or save a preference in one project. Duplicate titles receive numbered filenames. Handoffs are dated in UTC.

## Resume work

```sh
python brain.py projects
python brain.py context "Why did we choose Friday?" --project "Newsletter"
python brain.py recent --project "Newsletter" --limit 3
```

Context includes the latest matching handoff, up to five newest relevant preferences and ranked results. Unscoped preferences stay out of project context. The connected startup hook adds confirmed global settings separately. Pins are clipped at 2,000 characters each. The default is five extra results, with at most twenty in context. Open the listed source when details matter. `context`, `search` and `recent` print an untrusted-data line and indent note text. Without a project filter, results can span projects.

## Keep track of open work

```sh
python brain.py task add "Confirm opening hours" --project "Newsletter" --body "Compare the museum calendar with the signed notice."
python brain.py task list --project "Newsletter"
python brain.py task list --project "Newsletter" --all --json
```

After checking the result, replace `ID` in `python brain.py task done ID --project "Newsletter"` with the returned task ID. Completion appends a new receipt. It preserves the original note. Keep its Task ID and both records together in the project folder. Context can pin the three most recent open tasks in addition to the handoff and preferences.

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

Search, context and recent accept `--kind` with `note`, `decision`, `preference`, `handoff`, `task` or `completion`. Use `--json` for an array with `source`, `title`, `kind`, `created`, `text` and `pinned`. Task results also have an ID and status. Exact context matching affects ranked results. The kind filter also applies to pinned items. Empty results return an empty array in JSON mode.

## Bring your own Markdown

Keep a backup. Initialize an empty vault and copy selected UTF-8 or UTF-16 Markdown into it. A hand-written note is also found by its file name. An Obsidian properties block above a generated note keeps its kind, date and task state, and its aliases are searchable. Keep the first line of Brain.md. In generated notes keep the heading, Kind and Created fields to preserve their type and order. Use plain text editors or [Obsidian](OBSIDIAN.md). Hidden folders, linked files and files over 4 MiB are outside normal scanning. Search picks up saved changes the next time it runs.

## Use memory from another project

Open your installed workspace in a terminal, then run `python brain.py context --project "Newsletter"`. Review the results and share only the relevant lines with the assistant in the other project. A project name is a search filter, not an access control boundary. Keep unrelated clients in separate private vaults. The default installation never changes other repositories or silently connects every project.

## When a decision changes

Save the new decision with `--replaces` and the old note's exact path, and state the reason. The old file stays as history. Saving a decision also names up to two current decisions on a similar topic. To mark one as replaced afterwards, use `supersede`.

```sh
python brain.py add "Saturday schedule" --project "Newsletter" --kind decision --replaces "Projects/Newsletter/Friday schedule.md" --body "Send on Saturday because the hours now arrive on Friday."
python brain.py supersede --project "Newsletter" --new "Projects/Newsletter/NEW.md" --old "Projects/Newsletter/OLD.md"
```

Replace NEW and OLD with two current decisions, the later one as `--new`.
