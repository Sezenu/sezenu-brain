# Portable preferences

Start with an empty catalog of saved preferences. Nothing is inferred from notes,
sessions, learning, or other projects. Each default applies to all participating
projects in this workspace, including future projects. A project override wins
for its key. Explicit instructions and local rules always take precedence.
A preference never authorizes actions, spending or access.

## Review and save

Run these commands from the installed workspace. Inspect the scope, previous
value and proposed choice before using the returned approval token.

```sh
python brain.py global-memory catalog
python brain.py global-memory preview --key response-style --value concise
python brain.py global-memory confirm --key response-style --value concise --approve TOKEN
python brain.py global-memory list
```

The token covers the workspace, current store and proposal. Preview again after
a change. Only confirm a choice the owner has reviewed. Tokens prevent accidental
mismatches. Anyone with write access to the workspace can change local data.

The catalog lists supported choices for response style, planning, review,
component reuse, SOLID or simple design, verification and preserving existing
work. Use lowercase two- or three-letter ISO language codes for
`conversation-language` and `artifact-language`. The command checks the code
format only. Free text, personal profiles, paths and executable instructions
have no input field. Never enter sensitive data on the command line.

## Manage one project

Use an existing project name. Include the same project on preview and confirm.

```sh
python brain.py global-memory preview --project North --key response-style --value detailed
python brain.py global-memory confirm --project North --key response-style --value detailed --approve TOKEN
python brain.py global-memory list --project North
python brain.py global-memory opt-out --project North
python brain.py global-memory opt-in --project North
python brain.py global-memory remove --project North --key response-style
python brain.py global-memory remove --key response-style
```

Opting out suppresses both defaults and overrides while retaining saved choices.
Opting back in restores participation. Removing an override uncovers the current
default. Removing a default leaves overrides in place. Scope follows the
case-insensitive project name. Review participation after a rename or name reuse.

Only active projects with automatic recall can receive preferences. They arrive
as one "Owner defaults:" line. The byte budget includes its label and separators. Overrides are considered first.
A missing or invalid store produces no automatic preference context.

## Local storage

`Brain/.global-memory.json` is separate from Markdown notes and included in
private workspace backups. Keep backups private. Restoring an older copy can
bring back removed choices or earlier participation settings. The command
stores hashed project names for scope lookup. These hashes are not encryption.
Use the command to edit choices. If a writer crashes, verify that no writer
is running before removing an empty `Brain/.global-memory.lock` directory.
