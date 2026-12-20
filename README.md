# Sezenu Brain

**Local Markdown memory for any AI agent that can read files or run commands.** Save a decision in one session. In the next, ask a different assistant why you made it and open the note behind the answer.

![A decision becomes a network of notes. Claude Code saves why SQLite was chosen. Codex finds the reason and the unfinished task in a fresh session.](cover.svg)

[Try the demo](#try-it-without-an-account) · [Install](#install) · [Connect an agent](#connect-an-agent) · [Contribute a case](#contribute-a-case) · [Help](SUPPORT.md)

v2.1.0 · Windows / macOS / Linux · Python 3.11+ · [MIT](LICENSE)

## Try it without an account

Download [Explorer.html](https://github.com/Sezenu/sezenu-brain/releases/download/v2.1.0/Explorer.html) and open it in your browser. Choose **Try demo**, open **Ask** and enter *Why did we choose blue ink?* Open the result, then follow **Contrast check** to see what the printer still needs to verify. The sample stays separate from your notebook.

## Install

1. Download [sezenu-brain.zip](https://github.com/Sezenu/sezenu-brain/releases/download/v2.1.0/sezenu-brain.zip) and its [SHA-256 checksum](https://github.com/Sezenu/sezenu-brain/releases/download/v2.1.0/sezenu-brain.zip.sha256). [Verify the package](SETUP.md#verify-the-download) and extract it.
2. Open the extracted folder in an assistant with terminal access. Paste the prompt below or follow [manual setup](SETUP.md).
3. Review [local exclusions](SECURITY.md#local-exclusions) and any requested permissions. In a fresh session, ask for the decision and its source.

> Read GET-STARTED.md here. Install in a new private workspace. Preserve existing notes and hooks. Ask me which project and client to connect. Preview the commands before changing settings. Help me save a decision and check it from a new session.

[Update an existing installation](SETUP.md#update-an-existing-workspace) · [Move a local connection](CUTOVER.md) · [Import past conversations](SESSION-IMPORT.md)

## Connect an agent

| Your agent can… | Start here |
| --- | --- |
| Read local files | Open the project’s Markdown notes in **Brain**. [Obsidian](OBSIDIAN.md) works too. |
| Run commands | Request a [terminal brief](WORKFLOWS.md#connect-another-assistant) or use the [CLI](GUIDE.md). |
| Call MCP tools | Connect the [read-only server](MCP.md) or use an [adapter](CONNECTIONS.md). |
| Run Claude Code or Codex hooks | Enable [automatic context](HOOKS.md) and [seven workspace skills](skills/README.md). |
| Accept pasted text only | Share a [reviewed export](WORKFLOWS.md#bring-your-history). |

Automatic startup and handoff behavior depends on the client and its permissions. Your assistant may send retrieved notes and paths to its provider. [Privacy and local exclusions](SECURITY.md) · [Tested configurations](VALIDATION.md)

## Work across projects

- [Link repositories](WORKSPACES.md) without moving your code. Bind a [local engine](ENGINES.md) to a project to surface selected guides.
- [Resume unfinished work](CONTINUITY.md) and check the source behind a handoff. Connected projects default to [Balanced + Autonomous](AUTONOMOUS.md). Review the learning settings and choose Assisted if you prefer manual review.
- Ask in another language. When a match is weak, Balanced can request an English search from your assistant. [Check whether it ran](AUTOMATION.md#verify-an-english-lookup). No additional model is required.
- Open the [optional dashboard](DESK.md) to browse notes or inspect what reached a session. Explore [capture](CAPTURE.md), [connectors](CONNECTORS.md) and [local AI](AI.md).

![Dark Monochrome, Light, Sezenu and Paper](themes.svg)

## Contribute a case

What did your agent forget? Recreate the situation with fictional notes. For example, give **Atlas** and **Harbor** a note called **Launch**. Ask for Atlas’s date. A useful result cites Atlas and leaves Harbor out.

[Share a case](https://github.com/Sezenu/sezenu-brain/issues/new?template=case.yml) or [send a pull request](CONTRIBUTING.md#your-first-case) with a small fixture, test or fix. You can also [measure recall locally](BENCHMARK.md). Keep real prompts, paths, logs and notes on your machine.

[Discussions](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Daily workflows](DAILY.md) · [Changes](CHANGELOG.md)
