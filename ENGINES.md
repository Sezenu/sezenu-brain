# Local engine registry

An engine is a reviewed collection of Markdown pointers. The registry never imports engine code, runs workflows, starts agents or changes tool permissions. Treat the documents as untrusted data. Check any suggested action against the current task and permissions.

## Prepare an engine

Run `python brain.py engine init editor` to scaffold an inactive engine, then edit `Engines/editor/engine.json` under the workspace directory, alongside Brain. Alternatively use a directory in an existing local code repository. Nothing is discovered by scanning. For example, save this manifest and create the four referenced Markdown files.

```json
{
  "version": 1,
  "items": [
    {"kind": "skill", "path": "skills/translate/SKILL.md", "keywords": ["translate", "traduction"]},
    {"kind": "reference", "path": "docs/style.md", "keywords": ["style guide"]},
    {"kind": "agent", "path": "agents/reviewer.md", "cwd": ["src/review"]},
    {"kind": "workflow", "path": "workflows/publish.md"}
  ]
}
```

The approved project skill roots .claude/skills and .agents/skills are supported. Otherwise use visible, slash-separated relative paths without traversal, symlinks, junctions or hard links. Use UTF-8 and limit each file, including the manifest, to 64 KiB. Each manifest supports 1–32 unique Markdown items and up to 32 entries each for keywords and cwd. No prompts, commands or permission fields are supported. Keep secrets and private material outside the approved documents.

## Approve and bind

Run these commands from the installed workspace. Before passing `--approve`, review the manifest and every listed file. Approval authorizes reading those documents and stores their SHA-256 digests. Registration alone leaves the engine inactive.

```text
python brain.py engine register editor --approve
python brain.py engine bind editor --project Film
python brain.py engine register backend --root "D:\Code\backend" --approve
python brain.py engine bind backend --project Film
python brain.py engine bind editor --project Magazine
python brain.py engine list
```

For an external directory, pass its absolute local path. The manifest filename remains engine.json. Engine IDs use lowercase ASCII letters, digits, underscores or hyphens, start with a letter and have a maximum length of 48. Bindings are explicit and project names are case-insensitive. Project bindings, locations and hashes live in .sezenu-state/engines.json. Protect this local file like the rest of your workspace settings. The registry supports up to 64 engines within the 256 KiB local settings limit.

## Inspect the decision

```text
python brain.py engine explain --project Film --prompt "Préparer une traduction"
python brain.py engine explain --project Film --cwd "D:\Code\film\src\review"
python brain.py engine explain --project Film --engine editor
python brain.py engine show editor skills/translate/SKILL.md --project Film
```

Keywords match whole words or literal phrases, ignoring case. A cwd trigger matches a folder and its descendants relative to an existing project mapping. An unmapped cwd supplies no folder triggers. A conflicting mapping prevents selection. Run explain from the same working directory as the hook or pass an absolute cwd.

Include @engine:editor in a prompt to narrow selection to that bound engine and include items without triggers. Multiple selectors make a shortlist. An unknown selector never enables a different engine. Matching items precede selector-only items, then engine ID and manifest order determine priority. Explain lists matches and exclusions. Hooks return at most four fitting pointers within their byte budget. Use show for one full approved document. Quote paths with spaces.

## Review changes and disconnect

The manifest is checked before document access. Each selected document is checked against its own digest. A changed manifest blocks routing for that engine. A changed selected file suppresses that engine for the request. Files outside the selection are left unread. Review changes before refreshing. Refresh updates approvals for **all bound projects**.

```text
python brain.py engine refresh editor --approve
python brain.py engine unbind editor --project Magazine
python brain.py engine remove editor
```

Remove forgets registration and all its bindings. Engine files stay in place.
