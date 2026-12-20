# Sezenu Brain

**Resume a saved handoff, check open tasks and find past decisions in Claude Code or Codex.** Keep the original notes in a local Markdown folder you can read, search and open in Obsidian.

[Download](https://github.com/Sezenu/sezenu-brain/releases/latest) · [Windows / macOS / Linux](PLATFORMS.md) · [Skills](skills/README.md) · [Hooks](HOOKS.md) · [MCP](MCP.md) · [Obsidian](OBSIDIAN.md) · [Help](SUPPORT.md)

![Playground example showing a saved headline, its Markdown source and the open ferry task in a later session](continuity.png)

## Try a project with a past

[Download the ZIP](https://github.com/Sezenu/sezenu-brain/releases/latest/download/sezenu-brain.zip), [verify and extract it](SETUP.md#verify-the-download), then open a terminal in the extracted folder. Use Python 3.11 or newer. On Windows try `py -3`, or use `python3` on macOS and Linux.

```sh
python start.py playground
```

Open **Sezenu Playground** in your assistant. Review the local hook commands, approve them if you trust the folder, then start a fresh session. Ask:

> Which headline did we choose for Weekend Letter, and what is still open?

Look for **Free After Five** and a task to confirm the last ferry. Ask for the source, change assistants and try the same question in that folder. All the content is fictional. You can [check the answer from the terminal](SETUP.md#try-the-playground) without an AI account.

## Explore the notebook

[![Sezenu Brain Explorer showing why a map uses blue ink, with five links to related decisions](explorer.png)](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html)

[Open the offline viewer](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html) by downloading the HTML file and opening it in a desktop browser. Select **Neighbors** on the Blue ink decision. Follow **Map first** to find out why three ferry stops changed the guide. **Open vault** reads your own Markdown folder locally.

## Use it for your work

In a coding assistant with terminal access, paste this prompt:

```text
Read https://raw.githubusercontent.com/Sezenu/sezenu-brain/main/SETUP.md
and install the verified release in a fresh workspace. Keep my existing
notes untouched. Show me the installed skills. Ask which project and
client to connect before enabling hooks. Show me how to undo the setup.
```

Prefer to install it yourself? From the release folder, run:

```sh
python start.py install
```

This creates **Sezenu Brain** in your home directory with [eight workspace skills](skills/README.md) for each client. Hooks stay off until you connect a project. Even without hooks, local instructions ask the assistant to check context and save meaningful handoffs unless you decline. For manual use only, follow the [CLI guide](GUIDE.md).

For other tools, [generate a local MCP configuration](MCP.md) for one project. A compatible client can search, read a source and list open tasks without receiving a write tool.

| When you want to… | Use |
| --- | --- |
| Pick up a project or find the reason for a decision | [brain](skills/brain/SKILL.md) · [brain-recall](skills/brain-recall/SKILL.md) |
| Save a preference, decision or handoff | [brain-save](skills/brain-save/SKILL.md) · [brain-handoff](skills/brain-handoff/SKILL.md) |
| Track an open task or check an old claim | [brain-tasks](skills/brain-tasks/SKILL.md) · [brain-audit](skills/brain-audit/SKILL.md) |
| Diagnose a notebook or upgrade safely | [brain-doctor](skills/brain-doctor/SKILL.md) · [brain-update](skills/brain-update/SKILL.md) |

### What runs automatically?

[Project hooks](HOOKS.md) can load saved work at startup, find notes related to a prompt and record pointers to saved work before compaction or on exit. The assistant or you still need to **write the handoff**. A checkpoint cannot reconstruct an unsaved conversation.

The Python tools use the standard library. There is no background recorder, required plugin or network service. Your AI client may send retrieved text to its provider. Keep secrets out of the notebook.

**Platform status.** Windows and Linux were exercised locally. The [macOS launcher and guide](PLATFORMS.md#macos) are included. Native Mac execution and live AI client behavior remain unverified.

[CLI guide](GUIDE.md) · [Backups and upgrades](SETUP.md#update-an-existing-workspace) · [Release notes](CHANGELOG.md) · [Ask a question](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Contribute](CONTRIBUTING.md) · [MIT](LICENSE)
