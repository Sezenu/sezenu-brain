# Set up a working memory

**Codex** · Review project trust and new or changed commands in `/hooks` or Desktop **Settings → Hooks**. Open a fresh session. [Verify automatic recall](docs/HOOKS.md#codex-after-installation-or-an-update) before relying on it.

From a trusted, verified Sezenu Brain package, paste this into the assistant you use in the project.

> Read GET-STARTED.md in this package. Set up Sezenu Brain for this project and this client. Preserve my notes, existing hooks and other settings. Preview the local commands, use the approved project and destination, then verify the installation and show me how to confirm recall in a fresh session. Use Balanced + Autonomous. Explain local excerpt retention and the daily review limit. Do not import history, sync files or change global settings.

**Default behavior** · Once connected, [Autonomous](docs/AUTONOMOUS.md) can retain short preference and decision excerpts, offer a later session a review and request a save retry. If you prefer no automated learning, first use install without hooks, apply the Assisted settings from the agent guide, then connect the desired project.

For a guided first project, offer `python welcome.py` from the **installed workspace**. The [optional guide](docs/WELCOME.md) asks about the goal and client before suggesting commands. Discover folders only when the user supplies a directory for that purpose. For an existing installation use [health, update and recovery](docs/CARE.md).

## Instructions for the assistant

1. Use the package the user selected. If a published build is requested, locate the official [Sezenu releases](https://github.com/Sezenu/sezenu-brain/releases), download the release ZIP and its matching checksum and verify the bytes before extraction. Never install a different version to stand in for this preview. Stop on any mismatch. Use Python 3.11 or newer.
2. Identify the project name, target client, dedicated private workspace and the project folder where the user works. Ask for missing choices together. Never install the workspace into a source repository or shared directory by default. A workspace can serve several project folders. The setup below adds hooks to the workspace and to the project folder you name.
3. Run the preview below. For an existing installation, close active clients before upgrading. The updater backs up managed files before replacing recognized versions. If the destination contains other files, choose a separate workspace. Do not modify other client integrations.
4. Show the destination, the project folder settings file and the exact commands. Only apply an approved local connection. Personalize with one optional, explicit working preference using `--preference "I prefer short weekly summaries."`. Never infer a permanent preference. For Windows sandbox access review [permission inheritance](docs/PLATFORMS.md#restricted-windows-shells) first.
5. Inspect the output. An isolated readback and matching files do not demonstrate a live hook. Ask the user to review any required client trust step. Open a new session in the project folder and ask which project is connected. Save a harmless test decision only with permission. Close that session, then ask the next session for its reason and source without including the answer in the question. Check Hook Health and read the returned file.
6. Pass the exact project folder with `--target` as shown below. The command keeps other handlers and settings and saves a recovery copy of a file it changes. It stops on a conflicting connection. For another project folder later, run the preview and apply commands again with that folder. Never bypass a trust prompt or replace unrelated settings.

## Commands from the package

```sh
python start.py onboard "WORKSPACE" --project Atlas --client codex --target "PROJECT_FOLDER"
python start.py onboard "WORKSPACE" --project Atlas --client codex --target "PROJECT_FOLDER" --apply
```

Replace WORKSPACE with a full dedicated path and PROJECT_FOLDER with the full path of the existing project. Substitute `claude` for `codex` as needed. The second command installs or updates recognized managed files, creates the project hub, connects the selected client in both folders and checks a fictional fresh session. Then open the project folder in a new session. Leave out `--target` to connect only the workspace.

To repeat the checks, run this command.

```sh
python start.py verify-setup "WORKSPACE" --project Atlas --client codex --target "PROJECT_FOLDER"
```

It reports exact local handlers, installed runtime parity, disposable readback, last observed hook activity and unresolved edits separately.

## Everyday commands from the installed workspace

```sh
python brain.py continuity --project Atlas
python brain.py continuity --project Atlas --resume WORK_ID
python dashboard.py --edit-project Atlas
```

Resume shows an earlier handoff even if another session saved more recently. A pending warning means the last saved handoff predates unfinished edits. In Settings, Hook Health shows observed events and Recent work lists session-specific saves. [Understand continuity, suggestions and device exchange](docs/CONTINUITY.md).
