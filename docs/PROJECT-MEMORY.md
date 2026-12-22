# Project memory

Save a preference with its project when it should guide work there. For example, from the installed workspace run

```sh
python brain.py add "Chart labels" --kind preference --project "Atlas" --body "Use sentence case in chart labels."
```

A preference saved without a project stays in `Notes/`. Starting a project session no longer imports it. Existing files stay in place. To keep using an older preference in one project, review its wording and save a project copy.

## What reaches a session

- Startup draws from the selected project, including the latest handoff, open tasks, current decisions and preferences. [Notes about you](GUIDE.md#what-memory-knows-about-you) in `Brain/Owner/` are listed first, in every connected project.
- A topic search can include evidence from an archive mounted for that project. Verify the source before relying on a match.
- A delegated search uses the selected project's evidence. A remembered source identifier cannot pull a sibling project's note into the child session. A subagent gets no list of owner notes.
- A saved preference or choice is eligible at once in the project where it was saved, or in every project if it is in `Owner/`.

When project decisions disagree, check both sources. A newer timestamp alone does not retire the older decision. An explicit same-project replacement can supersede it. Use `add --kind decision --replaces SOURCE`, or `supersede --project PROJECT --new SOURCE --old SOURCE` for a decision already saved. A limited context budget may omit evidence.

## Privacy

Use `[no-memory]` on a prompt to suppress automatic recall for that request. The filter checks note content, titles and path components for [sensitive material](../SECURITY.md#credential-screening). A long path made of short components can pass, while a credential-like filename can still block the note. Custom privacy terms can match the full path, including slashes.

These filters are heuristics. Keep sensitive data out of notes. Project scope controls automatic recall and does not restrict direct filesystem access. See [Automation](AUTOMATION.md) for budgets, project routing and explicit lookups.
