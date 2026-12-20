# Sezenu Brain

**Remember why you made a decision, even after you switch AI assistants.**

Keep your project notes, preferences and next steps in local Markdown. Open the same workspace in Claude Code or Codex, ask where you left off, and check the answer against the original file.

[Download the latest release](https://github.com/Sezenu/sezenu-brain/releases/latest) · [Setup guide](SETUP.md) · [Obsidian](OBSIDIAN.md) · [Ask a question](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml)

[![Sezenu Brain Explorer showing a design decision, its source file and five linked notes](explorer.png)](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html)

*Explorer, running locally with the fictional Harbor notebook. Select a note to read the decision and follow its connections.*

## Try it in your browser

[Download Explorer.html](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html) and open it in a modern desktop browser. The example is built in. No account, Python or server is needed to explore it.

1. Search for **Blue ink**. The note explains why the gray route disappeared in low light.
2. Select **Neighbors**, then **Map first** to see why the map mattered.
3. Choose **Open vault** to explore a local Markdown folder. The viewer is read-only. It makes no network requests. Open the folder again to refresh it.

## Set up memory in one prompt

For a working notebook, use Python 3.11 or newer. The tools use the standard library. Paste this into a coding assistant that can download files and run commands.

```text
Read https://raw.githubusercontent.com/Sezenu/sezenu-brain/main/SETUP.md
and follow the installation instructions for Sezenu Brain. Verify the
release checksum. Keep my existing notes intact and show me the folder
to open in a fresh session. Use the fictional demo for the first search.
```

Prefer the terminal? Download and extract [sezenu-brain.zip](https://github.com/Sezenu/sezenu-brain/releases/latest/download/sezenu-brain.zip). In the extracted directory, run the following. Use `py -3` on Windows or `python3` on macOS and Linux if needed.

```sh
python start.py demo
python brain.py --vault "Sezenu Demo" search "Why did we choose blue ink?" --limit 1
python start.py install
```

The last command creates **Sezenu Brain** in your home folder. Open that new workspace in your assistant. The demo stays separate.

## A decision today, a handoff tomorrow

In the new workspace, tell your assistant:

> Remember this decision for Newsletter. We send on Friday because the museum publishes its weekend hours on Thursday. We finished the introduction. Save a handoff to confirm the opening hours next.

Start a fresh session in the same workspace, optionally in the other assistant:

> Where did we leave off on Newsletter? Why Friday? Show me the source.

You can also [save and retrieve the same information yourself](GUIDE.md#save-a-decision).

| What you need | Where to start |
| --- | --- |
| Find a phrase, filter decisions or get JSON | [Search and retrieval](GUIDE.md#search-in-english) |
| See a graph of linked notes | [Explorer and Obsidian](OBSIDIAN.md) |
| Check a vault for broken links | [Diagnostics](SUPPORT.md) |
| Keep your notes across releases | [Update, backup and recovery](SETUP.md#update-an-existing-workspace) |

## What stays local

The tools read files when you run them. The installer writes workspace instructions for compatible clients. Automatic recall and handoffs depend on the client following those instructions. There is no background recorder, cloud account or mandatory plugin. Your assistant may send retrieved text to its provider. Keep sensitive data outside the vault.

[What changed](CHANGELOG.md) · [Suggest a feature](https://github.com/Sezenu/sezenu-brain/issues/new?template=feature.yml) · [Contribute](CONTRIBUTING.md) · [MIT license](LICENSE)
