# Sezenu Brain

**Start a new session without starting over.** Keep decisions, evidence and unfinished work in local Markdown. Any agent that can read files or run commands can use it.

![One assistant saves the reason for a decision. A second assistant retrieves the note and the next action.](assets/cover.svg)

[Install](#install-with-one-prompt) · [First five minutes](#your-first-five-minutes) · [Connect an agent](#connect-an-agent) · [Contribute](#bring-a-case) · [Help](SUPPORT.md)

Windows / macOS / Linux · Python 3.11+ · [MIT](LICENSE) · [Latest release](https://github.com/Sezenu/sezenu-brain/releases/latest)

## Install with one prompt

Paste this into an assistant that can download files and run commands.

> Follow https://raw.githubusercontent.com/Sezenu/sezenu-brain/main/INSTALL.md to install the latest stable Sezenu Brain. Verify the package. Ask which project and client I use. Preview changes and wait for approval before running downloaded code or changing settings. Preserve existing notes and hooks. Check recall in a fresh session.

**Using Codex?** Open the connected folder and review project trust. Check `/hooks` in the CLI or **Settings → Hooks** in Desktop. Review new or changed Sezenu commands after setup or an update. Start a fresh session. [Check automatic recall](docs/HOOKS.md#codex-after-installation-or-an-update).

Prefer to look around first? [Download the standalone Explorer](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html), open it and choose **Try demo**. In **Ask**, try *Why did we choose blue ink?* Follow **Contrast check** from the result.

[Manual setup](docs/SETUP.md) · [Already installed?](docs/CARE.md) · [Switch a local connection](docs/CUTOVER.md)

## Your first five minutes

Connect a disposable project called **Atlas** during setup, or replace Atlas below with the connected project. Try these requests in order.

| Step | What to ask |
| --- | --- |
| Personalize | “Ask how I work. Suggest a setup without changing anything.” |
| Remember | “Save that Atlas uses SQLite because trains lose signal.” |
| Plan | “Add an Atlas task to test a tunnel crossing.” |
| Start a new session | “Why did Atlas choose SQLite? Show me the source.” |
| Check the handoff | “What still needs testing? Which project owns it?” |

![A search reveals the note behind a decision.](assets/recall.gif)

## Recover a conversation

A design discussion can change the plan before anyone edits a file. With Autonomous learning enabled, short eligible statements enter a [private review queue](docs/DISTILL.md). Automatic capture is built for English wording. A handoff with `--decision` works in any language. Review a draft before publishing it. Full transcripts stay out of this workflow.

From the installed workspace, find the work ID and inspect [what survived](docs/COVERAGE.md).

```sh
python brain.py coverage --project Atlas
python brain.py recover --project Atlas --work WORK_ID
```

## One notebook, many projects

[Link a folder](docs/WORKSPACES.md) where you already work. [Bind a guide](docs/ENGINES.md) to that project. A design question can surface a style guide while a release question points to a checklist. Check the cited file before acting.

| Memory | What travels |
| --- | --- |
| [Global](docs/GLOBAL.md) | Set concise replies once. Override that choice for a project that needs detail. |
| [Project](docs/PROJECT-MEMORY.md) | Decisions and handoffs stay with their project. [Wiki excerpts](docs/WIKI.md) require permission. |
| [Reviewed lessons](docs/LESSON-REVIEW.md) | A separate session checks a proposed sentence. Relevant lessons reach all active projects by default. |

To pause broad sharing, run `python brain.py lesson-review policy --disable`. [Single-project grants](docs/LESSONS.md) are independent.

![Two projects use separate guides. One agent hands off work and another checks the source before approval.](assets/handoff.svg)

## What happens automatically?

| When connected | Default |
| --- | --- |
| A session starts | Project context and open work, subject to the client and its permissions |
| A search finds nothing | Balanced may ask your assistant for an English lookup. No extra model required. |
| A candidate enters review | Autonomous can offer it to a later session. A reviewer still needs to act. |
| History import, local models and sync | Optional |

Try *Que se passe-t-il quand le réseau tombe ?* against the English note. [Inspect the lookup](docs/AUTOMATION.md#verify-an-english-lookup) to see whether the agent actually searched. [Check your client](docs/LIVE.md) · [See measured limits](docs/VALIDATION.md)

## Connect an agent

- **Claude Code and Codex** have [project hooks](docs/HOOKS.md) and [seven skills](skills/README.md). Try `brain-recall` for a decision or `brain-doctor` for a connection check.
- **Other harnesses** can use [read-only MCP](docs/MCP.md), [client adapters](docs/CONNECTIONS.md), the [CLI](docs/GUIDE.md) or [reviewed exports](docs/WORKFLOWS.md#bring-your-history). Automatic delivery varies by client.
- **You** can open [Obsidian](docs/OBSIDIAN.md) or the [dashboard](docs/DESK.md). Both are optional.

![A workday moves from an open task to a recorded handoff.](assets/workday.gif)

Your assistant may send retrieved notes and paths to its provider. Review [local exclusions](SECURITY.md#local-exclusions) and [learning settings](docs/AUTONOMOUS.md) before connecting.

## Bring a case

Recreate a situation with fictional data. Share a [missed note](https://github.com/Sezenu/sezenu-brain/issues/1), a [project boundary](https://github.com/Sezenu/sezenu-brain/issues/2) or a [handoff](https://github.com/Sezenu/sezenu-brain/issues/3). [Send a pull request](CONTRIBUTING.md#your-first-case) or [measure recall privately](docs/BENCHMARK.md). Keep real prompts and logs local.

[Guides](docs/README.md) · [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Changes](CHANGELOG.md)
