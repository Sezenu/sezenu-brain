# Workspace skills

Open the **installed workspace** in Claude Code or Codex. A new session can discover these skills there. Ask in plain English or select a skill from the client menu. For example, use `/brain-recall` in Claude Code or `$brain-recall` in Codex. Client versions and trust settings determine discovery.

| Skill | Try asking | What to look for |
| --- | --- | --- |
| [brain](brain/SKILL.md) | Where did Weekend Letter leave off? | Completed work, blockers and next action with sources |
| [brain-recall](brain-recall/SKILL.md) | Why did we choose Free After Five? | A specific reason and the original Markdown path |
| [brain-save](brain-save/SKILL.md) | Remember that we use local times in Weekend Letter. | A scoped note or the existing matching source |
| [brain-handoff](brain-handoff/SKILL.md) | Save the decision and what the next editor needs to do. | A dated handoff, with unfinished work still open |
| [brain-tasks](brain-tasks/SKILL.md) | Which tasks still need checking before the newsletter goes out? | Open IDs and conditions for completion |
| [brain-audit](brain-audit/SKILL.md) | Does our saved departure time still match this updated timetable? | A comparison against the supplied source, with unknowns identified |
| [brain-doctor](brain-doctor/SKILL.md) | Why is my project missing from the next session? | The smallest relevant checks, with private data kept local |
| [brain-update](brain-update/SKILL.md) | How can I protect my notes before updating? | A backup and a recovery path before changing the engine |
| [brain-welcome](brain-welcome/SKILL.md) | Help me set up my first project. | A short interview and fresh-session check |
| [brain-import](brain-import/SKILL.md) | Bring over my reviewed assistant preferences. | Preview before copying a clean export |
| [brain-inbox](brain-inbox/SKILL.md) | Keep this transcript for my next article. | A local source with attribution |
| [brain-receipt](brain-receipt/SKILL.md) | Save the test result with the decision that led to it. | A handoff linking back to the source |
| [brain-brief](brain-brief/SKILL.md) | What should I pick up today? | Last handoff and open tasks |
| [brain-dump](brain-dump/SKILL.md) | Sort these rough notes before saving. | A preview separated by kind |
| [brain-history](brain-history/SKILL.md) | When did we switch databases? | Prior decisions with source paths |
| [brain-review](brain-review/SKILL.md) | Summarize the week and check stale notes. | Seven days of work and review flags |
| [brain-discover](brain-discover/SKILL.md) | What else connects to this idea? | Ranked matches and possible duplicates |
| [brain-capture](brain-capture/SKILL.md) | Preview this talk or screenshot. | Reviewed source extraction with optional tools |
| [brain-profile](brain-profile/SKILL.md) | Share my writing preferences with Atlas. | Explicit scope and revocable preferences |
| [brain-synthesis](brain-synthesis/SKILL.md) | Pull these findings into one note. | Linked summary with originals preserved |

## What gets installed

Each folder here contains one source skill. [Setup](../SETUP.md) copies it to each client's project directory. The release itself does not register a skill globally. Your client's trust and permission prompts still apply. [Hooks](../HOOKS.md) are a separate choice.

If a skill is missing, open a fresh session in the directory that contains `brain.py`, `AGENTS.md` and `CLAUDE.md`. Check the client skill list and the output of `python start.py status "WORKSPACE" --project "PROJECT"` from the release. For direct control, use the [CLI](../GUIDE.md).

[Claude Code skills](https://code.claude.com/docs/en/skills) · [Codex skills](https://developers.openai.com/codex/skills/)
