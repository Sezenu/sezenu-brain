# Workspaces and existing Markdown libraries

Use one installed workspace for several projects. Keep production code and domain skills in their repositories. The local registry controls which project a connected client sees. The library registry exposes approved read-only source material.

## Connect the project

From the verified package, link only the trusted working directories. For a global bridge follow [client setup](AUTOMATION.md#connect-many-repositories-without-adding-project-files). A link alone does not enable client hooks.

```sh
python start.py link "WORKSPACE" --target "/full/path/channel" --project Channel
python start.py link "WORKSPACE" --target "/full/path/editor" --project Channel
```

From the installed workspace, set and inspect the project.

```sh
python brain.py workspace set --project Channel --kind channel
python brain.py workspace set --project Channel --rules "/full/path/channel/GUIDE.md" --approve
python brain.py workspace explain --cwd "/full/path/channel"
python brain.py workspace show --project Channel
python brain.py workspace rules --project Channel
python brain.py workspace list
```

Only approve a guide you have inspected. A content change, a different mapping or a newly nested repository invalidates the guide. Reapprove the reviewed version or use --clear-rules. The working directory resolves to the nearest linked ancestor, stopping at a nested repository. Use separate project names for unrelated work. Linking two directories to Channel shares Channel's project memory. Mark a project paused or archived with `workspace set --project Channel --status paused` to suspend automatic hook routing. Restore --status active to resume. Direct local commands remain available.

## Share notes between projects

A product with several repositories can stay several projects and still read each other's notes. Put each of them in one group. The name is lowercase.

```sh
python brain.py workspace set --project shop-api --group shop --approve
python brain.py workspace set --project shop-web --group shop --approve
python brain.py workspace set --project shop-web --no-group
```

Projects of one group, at most eight besides your own, share their notes in prompt recall, lookups, `recall-detail` and `search --project`. Your own project's matches are ranked apart, so a note of the group stands beside them and never replaces the best one. A session start adds the newest handoff of up to two of the projects, marked `From shop-web`. Replaced notes, closed tasks and private notes stay out as before. Not shared are their mounted libraries, their other notes at a session start, helper starts and anything through MCP. Both projects must be active. A prompt spends at most about two seconds on the group, so a very large project may join only after a few prompts. `workspace show` lists `shares_with`.

## Work on all projects from one folder

If you open one folder and work on several projects from there, make its project a hub.

```sh
python brain.py workspace set --project desk --reads shop-api --reads shop-web --approve
python brain.py workspace set --project desk --reads all --approve
python brain.py workspace set --project desk --reads none
```

A hub reads the notes of those projects in prompt recall, lookups, `recall-detail` and `search --project`, and the newest handoffs of up to two of them at a session start. `all` includes projects that you register later. A project is known once its folder is linked or `workspace set` was run for it. It works one way: the other projects see neither the hub's notes nor each other's through it. A hub that is also in a group still shares with that group both ways. Private, withheld and replaced notes stay out, and paused or archived projects are not read. The session is told which projects it reads and to save each note in the project that it is about, with the same work ID. Your assistant's provider receives what the hub delivers, so leave out a project whose notes should not reach it. A prompt spends at most about two seconds on the other projects, the smallest first.

## Let other projects see titles

A project can also let other projects learn that it holds an answer. This is off until you approve it on the project that owns the notes.

```sh
python brain.py workspace set --project ledger --titles shared --approve
python brain.py workspace set --project ledger --titles hidden
```

A lookup elsewhere may then name up to two of its note paths, which include the titles, never their text. The prompt hook does so only when it found nothing and requests no lookup. In Balanced a session gets the same path once in ten minutes. Private and withheld notes are never named. Review the titles before you approve: a title alone can say a lot. `known --project NAME` shows both settings.

## Copy an existing notebook without replacing it

1. Stop writers. Use a dedicated offline copy of a trusted Markdown folder. Back up all attachments and the original application separately. Do not connect a second set of hooks to a live project during the trial.
2. From the installed Sezenu workspace, run the preview. It lists source groups and counts. No collection is created yet.

```sh
python brain.py library import old --source "/absolute/path/to/copy"
python brain.py library import old --source "/absolute/path/to/copy" --apply PREVIEW_ID
python brain.py library verify old
```

3. Use the returned ID only if the local source and destination are correct. Verification compares the copied Markdown against the saved manifest. Look for **exact** and **index** to be true. Use a fresh collection name for a later snapshot. The original folder and its hidden client settings are not modified.
4. Mount individual roots after review. The full collection is off by default. Root names and path case must match exactly. A mount applies at the project level, including other linked repositories that share that project.

```sh
python brain.py workspace mount --library old --path knowledge --project Channel --approve
python brain.py workspace mount --library old --path projects/Channel --project Channel --approve
python brain.py search "storyboard" --project Channel --json
python brain.py recall-detail --project Channel --source "Library/old/RETURNED_ID.md"
python brain.py workspace unmount --library old --path knowledge --project Channel
```

Use `--path .` only to deliberately expose all searchable collections to that project. Verify a different project cannot retrieve the same source. Unmounting affects future reads. It cannot retract context already sent to a client.

## Scope and limits

- **Originals** live under `Libraries/old/originals` beside Brain, with relative paths and visible Markdown bytes preserved. This is a sensitive private copy, including documents omitted from search. Keep it out of repositories and cloud shares. Opening it in an external agent can expose the raw files independently of Sezenu. There is no operating system access boundary between projects.
- **Index** lives beside the originals. It is a derived snapshot of eligible text. It skips recognized opt-outs, private records, protected instructions, credential fields, code and unusable records. It strips front matter and redacts some other content. When one field is sensitive, safe preceding material and later independent sections can remain. A projection can be partial. Inspect the private original if completeness matters. Review the source scope before connecting. These heuristics cannot guarantee removal of private information. Changed index bytes fail the stored approval check. Run verify after a transfer. An offline copy never tracks edits to the source automatically.
- **Recall** treats imported content as historical evidence. It never turns an old work record into a confirmed new handoff, reopens a task or enables a skill. Search uses bounded local postings, then ranks passages. Exact search tests the selected text without the ordinary candidate cutoff. A returned Library path is a virtual source ID for CLI and read-only MCP access. Use the actual Markdown originals to inspect layout and links.
- **Coverage** is limited to visible, regular, unlinked Markdown. Up to 5,000 files, 4 MiB per file and 64 MiB total. Long text projections are indexed in overlapping pages of up to 65,536 characters. Individual pages can have different source IDs. Non-Markdown attachments, executable extensions, plugin data, credentials, old session databases and application settings are not migrated as running components.
- **Originals** are plain Markdown. Opening the whole folder in an editor is a local view of all its content. A project filter is not an access control.
- **Recovery** includes Libraries, the local state directory and an Engines folder left by 2.x in a verified backup. Restore keeps recovered settings inactive under .recovered-state. Reapprove paths and remount collections before use. Back up external repositories and custom skills separately. Only switch active providers after validating the work you need in a fresh session.

## Refresh a previous projection

Updates leave approved, immutable collections alone. To use revised filters on an existing collection, choose a new label and a verified external source copy. Preview, import and verify the new label. Test it in a separate project before switching your mounts. Unmount the old roots when switching to avoid double matches. Preserve the original files and attachments. A hidden or withheld record is not a deletion candidate.

## Search labels in imported notes

New snapshots use short aliases from JSON front matter as search terms. The source body stays unchanged. Labels do not become quoted passages. Keep aliases free of sensitive information. Invalid or oversized JSON headers are withheld. The header limit is 32 KiB. Ranking accounts for term frequency in mounted sections. Existing archives keep their original index. To try the new index, preview a fresh import under a different name and verify it before switching mounts.
