# Sezenu Brain

**Pick up a project in a new AI session without telling the whole story again.**

Save a decision once. Ask about it in plain English, open the Markdown source, then hand the next step to Claude Code or Codex. Your files live in a local folder you control. Obsidian is optional.

![A map of the fictional Harbor workspace with projects connected by shared decisions](harbor.svg)

*The Harbor demo connects 33 notes across four projects. This illustration follows the links in the example. [Explore the graph in Obsidian](OBSIDIAN.md).*

## Start in one prompt

Open a coding assistant with access to a terminal and paste this prompt. Review the files and any requests for permission before continuing.

```text
Set up Sezenu Brain from https://github.com/Sezenu/sezenu-brain.
Read SETUP.md first. Use a fresh workspace, keep my existing files
untouched and show me the exact folder to open in a new session.
Create the fictional Harbor demo separately. Show me how to find
the decision about blue ink and which folder to open in Obsidian.
```

Prefer to do it yourself? [Download the ZIP](https://github.com/Sezenu/sezenu-brain/archive/refs/heads/main.zip), extract it, and open a terminal **in the extracted folder**. Use Python 3.11 or newer. On Windows you can replace `python` with `py -3`. On macOS and Linux use `python3` if needed.

```sh
python start.py demo
python brain.py --vault "Sezenu Demo" search "Why did we choose blue ink?" --limit 1
```

You should find **Blue ink** in `Projects/Print Studio/Blue ink.md`. The gray route disappeared in low light. The source is a normal file you can read and change.

Now try a different kind of question.

```sh
python brain.py --vault "Sezenu Demo" context "Which headline did we choose?" --project "Weekend Letter"
```

The handoff names **Free After Five** and the next action, checking the last ferry time. Follow the links from the headline to the museum hours. Every note in this example is fictional.

## Create your private workspace

```sh
python start.py install
```

Open the new **Sezenu Brain** folder in your home directory in Claude Code or Codex. Start a fresh session there. Open **Brain**, the folder inside it, as an Obsidian vault if you want the graph.

The installer only writes to a new or empty destination. It places a standalone Python file, an empty notebook and two local client instruction files there. It makes no global configuration changes. The demo stays separate.

## Remember a decision and resume tomorrow

From inside your new workspace, try these commands or ask your assistant to do the equivalent.

```sh
python brain.py add "Writing style" --kind preference --body "Use short paragraphs and spell out dates."
python brain.py add "Friday schedule" --project "Newsletter" --kind decision --body "We chose Friday because the museum publishes its weekend hours on Thursday."
python brain.py handoff --project "Newsletter" --done "Drafted the introduction." --decision "Send on Friday." --next "Confirm the museum hours before sending."
```

In a fresh session in the same directory, ask:

> Where did we leave off on Newsletter? Why Friday? Show me the source.

Or retrieve the context yourself.

```sh
python brain.py context "Why did we choose Friday?" --project "Newsletter"
```

The local instruction files ask compatible assistants to retrieve context and record meaningful handoffs. Their behavior depends on client permissions and instruction loading. The CLI runs only when invoked. It never monitors your screen or silently reads chat histories.

## How search works

- English queries are case-insensitive. Accents, common plurals and selected related forms such as *choose*, *chose* and *chosen* share a match.
- Title hits, uncommon words and matching phrases raise a result. Each hit includes its source path and an excerpt. This is keyword search. If a synonym misses, use words from the note.
- `search` reads the current Markdown files. `context` also includes the latest handoff and relevant preferences. `--limit` controls the extra ranked results.
- Add `--project "Name"` to stay in a project. Project context also includes shared preferences. Without a project the search spans the vault, so use separate vaults when information must stay separate.

## Keep control of your notes

Use `--link "Friday schedule"` on a new note or write `[[Friday schedule]]` directly in Markdown. For identical titles in different folders, use the full vault-relative link in the body. Search reads your changes on the next command. There is no database to rebuild.

The Python tools have no network client, server, package dependencies or API key requirement. An AI client can send retrieved text to its provider. Keep secrets out, check the scope before sharing, and back up your own workspace separately. See [setup, storage and removal](SETUP.md) and the [graph guide](OBSIDIAN.md).

[MIT license](LICENSE) · [Report a problem using fictional data](https://github.com/Sezenu/sezenu-brain/issues)
