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

- **Continues where you stopped.** A new session opens with the last handoff, open tasks and current decisions of its project.
- **Learns from your corrections.** Say no and pick something else, and the agent is asked to save your choice [in your own words](SECURITY.md#who-said-a-note). Its own summary never replaces them.
- **One brain for all your repositories.** [Link each folder once](docs/AUTOMATION.md#connect-many-repositories-without-adding-project-files). A session opens with that repository's notes and what you saved about yourself. A folder you did not link gets nothing.
- **Keeps projects apart until you say so.** Let related projects [share notes](docs/WORKSPACES.md#share-notes-between-projects), or make one folder a [hub](docs/WORKSPACES.md#work-on-all-projects-from-one-folder) that works on all of them. Both are off by default.
- **Finds notes the way you ask.** Long messages, missing accents and other word endings can still find the note. Your agent adds [search words](docs/LEXICAL.md#add-aliases-to-one-note) in your language, and looks again in English when the first search is weak.
- **Belongs to you.** Plain Markdown, readable in any editor or in [Obsidian](docs/OBSIDIAN.md). Optional [project sync](docs/PROJECT-SYNC.md) goes through a private GitHub repository of yours.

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

- **Leave notes out:** say "don't use my notes for this", or add `[no-memory]` to be certain.
- **Keep a note private:** mark it `private: true`. Hooks, lookups and MCP skip it. Notes that look like they hold a password are held back too, but [screening is a heuristic](SECURITY.md#credential-screening), so keep secrets out.
- **What leaves your computer:** your agent sends the notes it receives to its own provider. Sezenu contacts GitHub only to install, update or check for a release, and for project sync if you turn it on.
- **What stays:** notes are unencrypted local files. `forget` does not reach Git history, backups or provider transcripts. [Security and privacy](SECURITY.md) has the details.

<img src="assets/private.webp" width="410" alt="A note marked private: true is covered. Codex receives only the other note, and is told that one private note was left out.">

## Connect an agent

| Agent | How |
| --- | --- |
| Claude Code, Codex | [Hooks](docs/HOOKS.md) deliver automatically and ask the agent to save, with [seven skills](skills/README.md). Claude Code 2.1.139 or later. |
| Any MCP client | [Local MCP server](docs/MCP.md), read-only unless you start it with `--write`. |
| OpenCode, Hermes, Kiro, Antigravity, OpenBot, Pi | [Generated configuration](docs/CONNECTIONS.md#additional-assistants) for reading on request. |
| Anything that can run a command | [Command line](docs/GUIDE.md) |

Already have history? [Import it](docs/WORKFLOWS.md#bring-your-history) or copy [Claude's own memory](docs/BUILT-IN-MEMORY.md).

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

## Questions

**Does it cost anything?** The software is free and needs no account or extra model. The notes it adds use some of your agent's context, and `known` shows that text.

**Does it remember everything I say?** No. It keeps no transcripts. Your agent saves decisions, corrections and handoffs as short notes, and you can read, edit or delete each file.

**What if it brings the wrong note?** Say so. The agent can correct it, or you run `forget`. A note is a hint with its source and date, not an instruction.

**Can I use my existing Obsidian vault?** Yes. See [Obsidian](docs/OBSIDIAN.md).

**Where are the Explorer, the graph and the dashboard?** They stay in [v2.5.1](https://github.com/Sezenu/sezenu-brain/releases/tag/v2.5.1).

## Update or remove

```sh
python -I -B update.py            # preview
python -I -B update.py --apply    # back up the workspace, then update it
```

Run it in the installed workspace and open a new session. After an update from a version before 3.3, tell your agent once: "Add search words to my old notes." [More about updates](docs/UPDATE.md) · [Remove Sezenu and keep your notes](docs/SETUP.md#remove-the-tools)

## Bring a case

Recreate a situation with fictional data and share a [missed note](https://github.com/Sezenu/sezenu-brain/issues/1), a [project boundary](https://github.com/Sezenu/sezenu-brain/issues/2) or a [handoff](https://github.com/Sezenu/sezenu-brain/issues/3), or [send a pull request](CONTRIBUTING.md#your-first-case). Keep real prompts and logs local.

[Guides](docs/README.md) · [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Changes](CHANGELOG.md)
