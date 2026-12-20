# Sezenu Brain

![Sezenu Brain. Switch assistants. Keep your context. A shared Markdown notebook for Claude Code, Codex and Obsidian.](cover.svg)

**Tell Claude Code why you picked SQLite. Ask Codex next week. Get the reason, the original note and the next task.**

[Visual setup guide](Start%20Here.html) · [Get started](#get-started) · [First five minutes](#your-first-five-minutes) · [Explore](#see-your-work) · [Guides](#guides) · [Get help](SUPPORT.md)

**Local preview 0.4.0** · Windows, macOS and Linux · Python 3.11+ · [MIT](LICENSE)

## What can I do with it?

| You want to… | Try this |
| --- | --- |
| Pick up work in another assistant | [Connect a project](HOOKS.md) to the same notebook. |
| Stop explaining your preferences | [Bring over a reviewed summary](WORKFLOWS.md#bring-your-history) or start a short interview. |
| Remember why a decision changed | Save a [result linked to its sources](WORKFLOWS.md#save-a-result). |
| Keep a video for later | [Save its URL or local captions](WORKFLOWS.md#collect-a-source) in your project inbox. |
| See what is waiting on you | Open the [task board](#see-your-work) and select a card. |

## Get started

1. **Open the extracted Sezenu Brain package** in an assistant with terminal access. For this preview, use the local package. [Public releases](https://github.com/Sezenu/sezenu-brain/releases/latest) may be older.
2. **Paste this message.**

```text
Read SETUP.md in this folder. Check Python and show me where my notes
will live. Install this local copy in a new private workspace. Preserve
existing notes. Ask which project and client to connect before enabling
hooks. Help me save one real decision and verify it in a fresh session.
```

3. **Open the installed workspace** in a new session. Review any requested hook permissions first. You can also use the notebook entirely from a terminal.

<details>
<summary>Install it myself</summary>

From the extracted package run `python start.py install`. On Windows you can use `py -3` or double-click `Install.cmd`. On macOS and Linux use `python3`. A standard install creates **Sezenu Brain** in your home folder. Hooks start off. [Setup, checksums and recovery](SETUP.md) · [Platform guide](PLATFORMS.md)

</details>

## Your first five minutes

| Step | Say this to your assistant |
| --- | --- |
| Introduce yourself | “Use brain-welcome. Ask about my project and show me what you would save.” |
| Decide | “For Field Notes, remember we chose SQLite because the app must work offline.” |
| Plan | “Add a task to check that search works in airplane mode.” |
| Switch assistants | In the same workspace, start a fresh session. “Why did Field Notes choose SQLite? Show the original file and my open task.” |

Look for **offline use**, a Markdown path and the **airplane mode** task. Open the file to check the answer. Prefer fictional data? [Try the playground](SETUP.md#try-the-playground).

## See your work

![Explorer themes with the same note in Dark Monochrome, Light, Sezenu and Paper](themes.svg)

**Dark Monochrome** is the default. Switch to Light, Sezenu or Paper from the theme menu.

Open the bundled [Explorer.html](Explorer.html) in a browser. Select **Task board → Print a map proof** to jump from a task to its source. **Notebook** groups decisions, handoffs and inbox entries. **Open vault** displays your own folder locally. [Open the same notes in Obsidian](OBSIDIAN.md).

<details>
<summary>How does a decision get back into my next session?</summary>

```mermaid
flowchart LR
  A["Save a decision"] --> B["Local Markdown"]
  B --> C["Project search"]
  C --> D["Next session + source"]
  D --> E["Review and save a result"]
  E --> B
```

Hooks retrieve saved information. A checkpoint cannot recreate an unsaved conversation. The optional SQLite index can be rebuilt from the notes.

</details>

## Which tools work?

| Tool | Connection |
| --- | --- |
| Claude Code and Codex | [12 workspace skills](skills/README.md) and [optional project hooks](HOOKS.md) |
| Other local assistants | [Read-only MCP](MCP.md) or a [terminal brief](WORKFLOWS.md#connect-another-assistant) |
| ChatGPT, Claude and Gemini on the web | Manual transfer of selected, reviewed summaries |
| Obsidian | Open the **Brain** folder as a vault. No plugin required. |

[Verification status](VALIDATION.md) covers native platforms and live-client limits.

## Common questions

<details>
<summary>Do my notes leave my computer?</summary>

The notebook and viewer work locally. Your assistant may send retrieved text and paths to its provider. Optional release checks contact GitHub. [Privacy guide](SECURITY.md)

</details>

<details>
<summary>Can I use an existing vault or another computer?</summary>

[Preview and copy selected Markdown](WORKFLOWS.md#bring-your-history). Originals stay in place. Or [use a vault in place](OBSIDIAN.md#use-an-existing-obsidian-vault-in-place) with the CLI. [Move a private backup](WORKFLOWS.md#move-to-another-computer) to change computers.

</details>

<details>
<summary>How do I update or fix my setup?</summary>

Ask for `brain-doctor` or `brain-update`. From the package, run `python start.py check` for the latest public version. [Upgrade and recovery](SETUP.md#update-an-existing-workspace)

</details>

## Guides

[CLI](GUIDE.md) · [Everyday workflows](WORKFLOWS.md) · [Changes](CHANGELOG.md) · [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Contribute](CONTRIBUTING.md)
