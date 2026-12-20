# Set up a working memory

**Codex** · Review project trust and new or changed commands in `/hooks` or Desktop **Settings → Hooks**. Open a fresh session. [Verify automatic recall](docs/HOOKS.md#codex-after-installation-or-an-update) before relying on it.

From a trusted, verified Sezenu Brain package, paste this into the assistant you use in the project.

> Read GET-STARTED.md in this package. Set up Sezenu Brain for this project and this client. Preserve my notes, existing hooks and other settings. Preview the local commands, use the approved project and destination, then verify the installation and show me how to confirm recall in a fresh session. Use Balanced + Autonomous. Explain local excerpt retention and the daily review limit. Do not import history, sync files or change global settings.

**Default behavior** · Once connected, [Autonomous](docs/AUTONOMOUS.md) can retain short preference and decision excerpts, use a host reviewer and request a save retry. If you prefer no automated learning, first use install without hooks, apply the Assisted settings from the agent guide, then connect the desired project.

For a guided first project, offer `python welcome.py` from the **installed workspace**. The [optional guide](docs/WELCOME.md) asks about the goal and client before suggesting commands. Discover folders only when the user supplies a directory for that purpose. For an existing installation use [health, update and recovery](docs/CARE.md).

## Instructions for the assistant

1. Use the package the user selected. If a published build is requested, locate the official [Sezenu releases](https://github.com/Sezenu/sezenu-brain/releases), download the release ZIP and its matching checksum and verify the bytes before extraction. Never install a different version to stand in for this preview. Stop on any mismatch. Use Python 3.11 or newer.
2. Identify the project name, target client and dedicated private workspace. Ask for missing choices together. Never install into a source repository or shared directory by default. A workspace can serve several project folders. The setup below adds project hooks only to the workspace itself.
3. Run the preview below. For an existing installation, close active clients before upgrading. The updater backs up managed files before replacing recognized versions. If the destination contains other files, choose a separate workspace. Do not modify other client integrations.
4. Show the destination and exact command. Only apply an approved local connection. Personalize with one optional, explicit working preference using `--preference "I prefer short weekly summaries."`. Never infer a permanent preference. For Windows sandbox access review [permission inheritance](docs/PLATFORMS.md#restricted-windows-shells) first.
5. Inspect the output. An isolated readback and matching files do not demonstrate a live hook. Ask the user to review any required client trust step. Open a new session and ask which project is connected. Save a harmless test decision only with permission. Close that session, then ask the next session for its reason and source without including the answer in the question. Check Hook Health and read the returned file.
6. If the user works in an external repository, use the exact target folder as documented in [docs/HOOKS.md](docs/HOOKS.md). If it already contains other handlers, use the reversible [merge preview](docs/CONNECTIONS.md). Never bypass a trust prompt or replace unrelated settings.

## Commands from the package

```sh
python start.py onboard "WORKSPACE" --project Atlas --client codex
python start.py onboard "WORKSPACE" --project Atlas --client codex --apply
python start.py verify-setup "WORKSPACE" --project Atlas --client codex
```

Replace WORKSPACE with a full dedicated path. Substitute `claude` for `codex` as needed. The second command installs or updates recognized managed files, creates the project hub, connects the selected client and checks a fictional fresh session. The verification command accepts `--target "PROJECT_DIRECTORY"` to inspect an external project connection. It reports exact local handlers, installed runtime parity, disposable readback, last observed hook activity and unresolved edits separately.

## Everyday commands from the installed workspace

```sh
python brain.py continuity --project Atlas
python brain.py continuity --project Atlas --resume WORK_ID
python dashboard.py --edit-project Atlas
```

Resume shows an earlier handoff even if another session saved more recently. A pending warning means the last saved handoff predates unfinished edits. In Settings, Hook Health shows observed events and Recent work lists session-specific saves. [Understand continuity, suggestions and device exchange](docs/CONTINUITY.md).
