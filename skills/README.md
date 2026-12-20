# Workspace skills

Seven entry points cover the original twenty workflows. Open the matching guide only when needed. The CLI commands remain available independently.

| Entry point | Request | Guides |
|---|---|---|
| [brain](brain/SKILL.md) | Resume a project, prepare a daily brief, set up a workspace or select a memory workflow. | [resume](brain/references/resume.md) · [brief](brain/references/brief.md) · [welcome](brain/references/welcome.md) |
| [brain-recall](brain-recall/SKILL.md) | Find a past fact, explain a choice, trace a decision or discover related project sources. | [search](brain-recall/references/search.md) · [discover](brain-recall/references/discover.md) · [history](brain-recall/references/history.md) |
| [brain-save](brain-save/SKILL.md) | Remember decisions and preferences or finish a work session with a source-linked handoff. | [save](brain-save/references/save.md) · [handoff](brain-save/references/handoff.md) · [receipt](brain-save/references/receipt.md) · [organize](brain-save/references/organize.md) · [profile](brain-save/references/profile.md) |
| [brain-tasks](brain-tasks/SKILL.md) | Track commitments and list, add or complete project tasks by ID. | [tasks](brain-tasks/references/tasks.md) |
| [brain-audit](brain-audit/SKILL.md) | Verify memory against source evidence, review the week, or reconcile stale and contradictory notes. | [audit](brain-audit/references/audit.md) · [weekly](brain-audit/references/weekly.md) · [synthesis](brain-audit/references/synthesis.md) |
| [brain-import](brain-import/SKILL.md) | Import selected histories and files or collect sources from media, documents and URLs. | [import](brain-import/references/import.md) · [capture](brain-import/references/capture.md) · [inbox](brain-import/references/inbox.md) |
| [brain-doctor](brain-doctor/SKILL.md) | Diagnose installation, hook and index failures. Upgrade, back up or restore only by explicit request. | [diagnose](brain-doctor/references/diagnose.md) · [maintenance](brain-doctor/references/maintenance.md) |

## Upgrading

The installer copies seven skill directories and their reference files into both supported clients. Update moves unchanged former entry points into the upgrade recovery directory. Custom skill files are kept. Review any extra entry points reported by the updater. Open a fresh client session after updating.

## Previous commands

These are routing equivalents. Former slash commands are no longer registered on fresh installs.

- `brain-brief` → `brain`
- `brain-welcome` → `brain`
- `brain-discover` → `brain-recall`
- `brain-history` → `brain-recall`
- `brain-handoff` → `brain-save`
- `brain-receipt` → `brain-save`
- `brain-dump` → `brain-save`
- `brain-profile` → `brain-save`
- `brain-review` → `brain-audit`
- `brain-synthesis` → `brain-audit`
- `brain-capture` → `brain-import`
- `brain-inbox` → `brain-import`
- `brain-update` → `brain-doctor`
