# Sezenu Brain

![A decision becomes a network of notes. Claude Code saves why SQLite was chosen. Codex finds the reason and the unfinished task in a fresh session.](cover.svg)

**Your AI changes. Your memory stays.** Keep decisions, sources and unfinished work in ordinary Markdown. Reopen the same notebook in another assistant, a browser or Obsidian.

[Try the demo](#try-it-without-an-account) · [Install](#install) · [Daily workflows](DAILY.md) · [Skills](skills/README.md) · [Help](SUPPORT.md)

Local preview 0.7.0 · Windows / macOS / Linux · Python 3.11+ · [MIT](LICENSE)

## Try it without an account

Open the bundled **[Explorer.html](Explorer.html#demo)** in your browser. Choose **Try demo** if the sample is not already open. In **Ask**, enter *Why did we choose blue ink?* Select the result to read the note behind the answer. Follow **Contrast check** to see what the printer still needs to verify.

**Open vault** lets you explore your own folder instead. The sample never enters your notebook.

Press **Ctrl K** for commands or **/** to find a note. Open [Shortcuts](DESK.md#navigate) for more.

## Explore more

Open [**Brain Replay**](Explorer.html#replay) to watch recorded notes join the graph. Export an animated SVG without the note text. [View a sample export](replay.svg). Select **Source details** on a note to inspect its source, dates and relationships.

| Choose | What you get |
| --- | --- |
| [Core](DESK.md) | Projects, inbox, people, ideas, task editing by explicit opt-in and a private profile |
| [Local AI](AI.md) | Optional multilingual retrieval, hybrid ranking and local chat |
| [Capture](CAPTURE.md) | Articles, repositories, presentations, transcripts and screenshot text |
| [Connectors](CONNECTORS.md) | Chrome, a mobile share target, iOS Shortcuts instructions and Telegram intake |

No model is downloaded during setup. Use the core on its own or enable one capability at a time.

## Install

1. Open the extracted package in an assistant with terminal access. [Check the package](SETUP.md#verify-the-download) first. This preview is local. The [public release](https://github.com/Sezenu/sezenu-brain/releases/latest) may be older.
2. Paste this message.

```text
Read SETUP.md here. Check Python and install this local package in
a new private workspace. Keep my existing notes untouched. Ask which
project and client to connect before enabling hooks. Help me save
a decision and find it in a new session.
```

3. Open the **installed workspace** in a fresh session. Review any hook permissions first.

<details>
<summary>Use a terminal instead</summary>

Run `python start.py install` from the package. Use `py -3` on Windows or `python3` on macOS and Linux as needed. The default workspace is **Sezenu Brain** in your home folder. Hooks start off. [Visual guide](Start%20Here.html) · [Platforms](PLATFORMS.md) · [Existing Obsidian vault](OBSIDIAN.md#use-an-existing-obsidian-vault-in-place)

</details>

## Your first five minutes

| Step | Ask your assistant |
| --- | --- |
| Decide | “For Field Notes, save a decision titled Storage. We chose SQLite because the app must work offline.” |
| Plan | “Add a task to test search in airplane mode.” |
| Switch | In a new session, ask “Why SQLite? What’s still open? Show me the source.” |

Check the original Markdown file. The header illustrates the workflow. The following clips replay shortened output from the local CLI on fictional notes.

## See your work

**Find the current answer and trace what changed.**

![Terminal replay showing a current decision, its previous value and a question without supporting evidence](recall.gif)

**Pick up work across sessions.**

![Terminal replay of a morning brief, an attributed handoff and an open task](workday.gif)

Run `python dashboard.py` from your installed workspace for a read-only live view. Open **Review** for a morning brief, weekly summary, decision timeline, agent activity or memory health. **Ask** returns matching passages with file paths. [See limits and examples](DAILY.md).

![Dark Monochrome, Light, Sezenu and Paper](themes.svg)

## What connects?

| Tool | Connection |
| --- | --- |
| Claude Code and Codex | [20 workspace skills](skills/README.md) and [optional hooks](HOOKS.md) |
| Other local assistants | [Read-only MCP](MCP.md) or a [terminal brief](WORKFLOWS.md#connect-another-assistant) |
| Web assistants | [Reviewed exports](WORKFLOWS.md#bring-your-history) |
| Obsidian | Open **Brain** as a vault. No plugin required. |

## Can I check what it remembers?

Run `python evaluate.py` for five reproducible checks in a temporary notebook. [Results and boundaries](VALIDATION.md) include decision history, missing evidence, project separation and deleted notes. Hooks cannot recreate unsaved conversations.

<details>
<summary>What leaves my computer?</summary>

The dashboard binds to localhost. Your assistant may send retrieved text and paths to its provider. Optional version checks contact GitHub. [Privacy](SECURITY.md)

</details>

<details>
<summary>How do I update or move my notes?</summary>

Use [backup and recovery](SETUP.md#update-an-existing-workspace) or [transfer a notebook](WORKFLOWS.md#move-to-another-computer). Ask for `brain-doctor` if something is missing.

</details>

[CLI](GUIDE.md) · [Changes](CHANGELOG.md) · [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Contribute](CONTRIBUTING.md)
