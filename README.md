# Sezenu Brain

**A second brain your coding agents share.** It keeps your decisions, your corrections and unfinished work in local Markdown, and hands them to the next session, whichever agent runs it.

![In Claude Code somebody decides “Use SQLite for storage. Trains lose signal.” It is saved as a Markdown note. In a new Codex session the question “Why SQLite?” is answered with “Because trains lose signal.” and the name of that note.](assets/hero.webp)

[Install](#install-with-one-prompt) · [What it does](#what-it-does) · [First five minutes](#your-first-five-minutes) · [Stay in control](#stay-in-control) · [Connect an agent](#connect-an-agent) · [What is tested](#what-is-tested) · [Questions](#questions) · [Help](SUPPORT.md)

Python 3.11+, no third-party packages, no account · [MIT](LICENSE) · [Latest release](https://github.com/Sezenu/sezenu-brain/releases/latest)

## Install with one prompt

Paste this into an assistant that can download files and run commands.

> Follow https://raw.githubusercontent.com/Sezenu/sezenu-brain/main/INSTALL.md to install the latest stable Sezenu Brain. Verify the package. Ask which project and client I use. Preview changes and wait for approval before running downloaded code or changing settings. Preserve existing notes and hooks. Check recall in a fresh session.

**Using Codex?** After setup or an update, review new and changed Sezenu commands in `/hooks` or **Settings → Hooks**. Codex waits for that approval. [Check automatic recall](docs/HOOKS.md#codex-after-installation-or-an-update).

[Manual setup](docs/SETUP.md) · [Update](#update-or-remove) · [Keep existing hooks](docs/CONNECTIONS.md#keep-existing-hooks)

## What it does

After setup, hooks deliver the notes and ask your agent to save. You work as usual.

![One brain, every repo you link. A lever is thrown and three repositories light up. Each shows a note of its own, and all three show the same rule: lowercase names with hyphens. No files are added to the repositories.](assets/repos.webp)

- **Continues where you stopped.** A new session opens with the last handoff, open tasks and current decisions of that project. After compaction a session gets its own handoff back.
- **Learns from your corrections.** When you say no and pick something else, the agent is asked to save what it proposed, what you chose and the words you typed.
- **Knows you in every project.** Facts about you live in `Brain/Owner/` and open each session. Everything else stays in its project unless you share it.
- **One brain for all your repositories.** Link each folder once and put the hooks into Claude Code or Codex instead of into the project. A session in any linked repository opens with that repository's notes and with what you saved about yourself. No file is added to the repository, and a folder you did not link gets nothing. [Set it up](docs/AUTOMATION.md#connect-many-repositories-without-adding-project-files).
- **Shares between repositories when you say so.** Put the api, web and app of one product in a [group](docs/WORKSPACES.md#share-notes-between-projects) and they read each other's notes. Any project can also let others see its note titles, so an agent learns where the answer is without reading it. Both are off by default.
- **Works on everything from one folder.** Make one project a [hub](docs/WORKSPACES.md#work-on-all-projects-from-one-folder) and a session there reads the notes of the projects you choose, and saves each note where it belongs. The others stay apart. Off by default.
- **Moves between your machines when you say so.** [Project sync](docs/PROJECT-SYNC.md) carries the screened notes of one project through a private GitHub repository of yours. New and off by default. Everyone who can read that repository can read the notes, and Git history keeps what was shared.
- **Says who said it.** `quotes the owner` means that the quoted words, in that order, are in a prompt you typed in that session, or that you marked your own file in `Brain/Owner/` with `Said: owner`. The agent writes the rest of its note. An agent's summary never replaces a note that quotes you.
- **Finds notes the way you ask.** A long, chatty message or text typed without accents can still find its note. So can a word with another ending, in many languages. Everyday words of 28 languages count little. "3 December" finds that day's handoff. When a decision has changed, the later note comes along. Your agent gives each note a few [search words](docs/LEXICAL.md#add-aliases-to-one-note) in your language, so a question in one language finds a note in another. If the first search finds nothing or only a weak match, the hook asks your agent for an English lookup. The agent skips it when a message needs nothing from earlier work. No extra model is needed.
- **Belongs to you.** Plain Markdown files, readable in any editor or in [Obsidian](docs/OBSIDIAN.md). Change agents and keep the memory.

<img src="assets/correction.webp" width="410" alt="In the project Atlas somebody corrects OfflineBanner.tsx: “no, always use lowercase names with hyphens”. A new session in another project, Newsletter, names its file signup-form.tsx from the start."> <img src="assets/changed.webp" width="410" alt="The note “Update timetables at every station” takes the place of “Update timetables once a day”. The old note is kept.">

## Your first five minutes

Connect a disposable project called **Atlas**, then try these requests in order.

| Step | What to ask |
| --- | --- |
| Remember | “Save that Atlas uses SQLite because trains lose signal.” |
| Plan | “Add an Atlas task to test a tunnel crossing.” |
| Correct | Ask for a file name, then say “no, always use lowercase names with hyphens”. |
| Start a new session | “Why did Atlas choose SQLite? Show me the source.” |
| Check yourself | “What does my memory know about me?” |

## Stay in control

Run these in the installed workspace.

```sh
python brain.py known --project Atlas                      # what the next session will receive
python brain.py forget "Owner/Dates.md" --project Atlas    # preview, then repeat with --apply
python brain.py doctor                                     # notes, links and hooks that did not finish
```

- Say "don't use my notes for this", in [about 25 languages](docs/HOOKS.md), and that turn goes without them. Add `[no-memory]` to a request to keep it out of memory for certain. Mark a note `private: true`, or tag it `private`, to keep it from hooks, lookups and MCP. Its sync copies and conflicting versions stay private too. The word works in [about 30 languages](docs/HOOKS.md). Notes that look like they hold a password, key or recovery phrase are held back too, and `doctor --names` lists them. This is a heuristic, so keep secrets out of notes.
- Sezenu contacts GitHub only when you install, update or check for a release, or turn on release notices or project sync. Only project sync sends notes. Your agent sends the notes it receives to its own provider. Review [local exclusions](SECURITY.md#local-exclusions) and [what the labels can and cannot prove](SECURITY.md#who-said-a-note) first.
- To check quotes, Sezenu keeps keyed hashes of your prompts in `.sezenu-state` until the session ends. After 48 hours they are no longer used, and a later session start or prompt removes them. It does not keep the text.
- Notes are unencrypted local files. `forget` does not reach Git history, backups or provider transcripts.

<img src="assets/private.webp" width="410" alt="A note marked private: true is covered. Codex receives only the other note, and is told that one private note was left out.">

## Connect an agent

| Agent | How |
| --- | --- |
| Claude Code, Codex | [Hooks](docs/HOOKS.md) deliver automatically and ask the agent to save, with [seven skills](skills/README.md). Claude Code 2.1.139 or later. |
| Any MCP client | [Local MCP server](docs/MCP.md), read-only unless you start it with `--write`. |
| OpenCode, Hermes, Kiro, Antigravity, OpenBot, Pi | [Generated configuration](docs/CONNECTIONS.md#additional-assistants) for reading on request. |
| Anything that can run a command | [Command line](docs/GUIDE.md) |

Work in several repositories? [Link them all to one brain](docs/AUTOMATION.md#connect-many-repositories-without-adding-project-files). Already have history? [Import it](docs/WORKFLOWS.md#bring-your-history) or copy [Claude's own memory](docs/BUILT-IN-MEMORY.md).

## What is tested

| Part | State in 3.3.0 |
| --- | --- |
| Commands, hooks, update from 3.2.0 on Windows | Tested with real processes |
| Project sync | Tested on Windows with a disposable repository and used in one private project |
| macOS and Linux | Supported by the code, not run natively |
| Live sessions | A few in Claude Code on Windows. Codex and MCP clients not yet |

Measured with spoken-style questions in a language other than English:

| Question | Result |
| --- | --- |
| Does the hook alone bring the right note, in the language of the question? | 55 of 89 unseen questions |
| And when the notes are in English, with search words? | 55 of 81 unseen questions, 11 without them |
| With the English lookup as well? | 69 of those 81 |
| Does an unrelated note come when none is needed? | 6 and 10 of 80 unseen prompts |
| How long does a prompt wait? | 1.0 second with about 100 notes, 1.8 with 930, on one busy Windows computer |

[Details and limits](docs/VALIDATION.md) for this and earlier releases.

Looking for the Explorer, the graph or the dashboard? They stay in [v2.5.1](https://github.com/Sezenu/sezenu-brain/releases/tag/v2.5.1). [Tell us](https://github.com/Sezenu/sezenu-brain/discussions) what you used them for.

## Questions

**Does it cost anything?** The software is free and needs no account or extra model. The notes it adds are part of your agent's context: a few short lines at a prompt and more at a session start. `known` shows that text.

**Does it remember everything I say?** No. It keeps no transcripts. Your agent saves decisions, corrections and handoffs as short notes, and you can read, edit or delete each file.

**What if it brings the wrong note?** Say so. The agent can correct it, or you run `forget`. A note is a hint with its source and date, not an instruction.

**Can I use my existing Obsidian vault?** Yes. See [Obsidian](docs/OBSIDIAN.md).

## Update or remove

```sh
python -I -B update.py            # preview
python -I -B update.py --apply    # back up the workspace, then update it
```

Run it in the installed workspace and open a new session. Coming from a version before 3.3, tell your agent once: "Add search words to my old notes." [More about updates](docs/UPDATE.md). To remove Sezenu, [disconnect the linked folders](docs/HOOKS.md#disconnect-or-switch) and move the workspace away. [Your notes stay ordinary Markdown](docs/SETUP.md#remove-the-tools).

## Bring a case

Recreate a situation with fictional data and share a [missed note](https://github.com/Sezenu/sezenu-brain/issues/1), a [project boundary](https://github.com/Sezenu/sezenu-brain/issues/2) or a [handoff](https://github.com/Sezenu/sezenu-brain/issues/3), or [send a pull request](CONTRIBUTING.md#your-first-case). Keep real prompts and logs local.

[Guides](docs/README.md) · [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Changes](CHANGELOG.md)
