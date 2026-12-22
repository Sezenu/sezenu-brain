# Install Sezenu Brain

**Codex** · Review project trust and new or changed commands in `/hooks` or Desktop **Settings → Hooks**. Open a fresh session. [Verify automatic recall](HOOKS.md#codex-after-installation-or-an-update) before relying on it.

**Choose one route.** Open the bundled [Explorer.html](../Explorer.html) for a read-only demo, or install the Python tools to save and resume work. Obsidian and Git are optional.

See [Windows, macOS, Linux and WSL](PLATFORMS.md) for launchers, the correct Python command and common platform surprises.

## Installation instructions for people and assistants

**Before installation.** [Read the Autonomous defaults](AUTONOMOUS.md) before connecting. The default allows local excerpts, offered reviews and save continuations. Existing explicit settings are retained. See [guided setup](../GET-STARTED.md) for a one-prompt installation and a separate fresh-session check. Use the named release assets below and stop on a checksum mismatch.

1. For published versions, get `sezenu-brain.zip` and `sezenu-brain.zip.sha256` from the **same** [official release](https://github.com/Sezenu/sezenu-brain/releases/latest). Use the named package, not the automatic GitHub source archive. Check the digest below. If it differs or cannot be verified, stop before running downloaded code. A checksum detects a changed download. Only use releases from the intended source.
2. Extract into an empty folder. Inspect the Python files. Open a terminal in the directory containing `start.py`. Check Python 3.11 or newer. Use `python`, `py -3` or `python3` as appropriate. No package install or admin access is needed.
3. Run `python start.py install`. You can specify a different new destination with `python start.py install "My private workspace"`. The default is **Sezenu Brain** in your home folder. Existing nonempty destinations are refused. If the user already has an installation, preserve it and use the update procedure only when requested.
4. For a separate example, run `python start.py demo` from the release directory. Then run `python brain.py --vault "Sezenu Demo" search "Why did we choose blue ink?" --limit 1`. The first source should be `Projects/Print Studio/Blue ink.md`. Leave the demo out of the private workspace.
5. Give the user the actual paths. Open a **fresh session** in the installed workspace, where the two local instruction files live. Use the [first decision exercise](GUIDE.md#save-a-decision) with the user's consent. The optional Obsidian vault is the **Brain** subfolder. Read only the project the user selects.

### Verify the download

Run these in the folder containing both downloads. Compare the 64 hexadecimal digits, ignoring upper or lower case.

**Windows PowerShell**

```powershell
Get-FileHash -Algorithm SHA256 .\sezenu-brain.zip
Get-Content .\sezenu-brain.zip.sha256
```

**macOS**

```sh
shasum -a 256 -c sezenu-brain.zip.sha256
```

**Linux**

```sh
sha256sum -c sezenu-brain.zip.sha256
```

If you are reviewing a source checkout, you can run the same Python commands directly from it. The release checksum applies only to its matching ZIP.

## Try the playground

In the extracted release folder, run the following with a supported Python interpreter.

```sh
python start.py playground
python start.py status "Sezenu Playground" --project "Weekend Letter"
cd "Sezenu Playground"
python brain.py context "Which headline did we choose?" --project "Weekend Letter" --limit 1
python brain.py task list --project "Weekend Letter"
```

Expect **Free After Five** and **Confirm the last ferry**. Playground creates a separate sample workspace with seven skills per client, the Harbor files, an open task and local hook configurations pointing at Weekend Letter. It does not edit your personal installation. Review the commands before trusting the workspace. Choose `--client codex` or `--client claude` when creating it to limit the hooks. For no hooks use `demo` instead.

## Choose the integration

For Windows sandbox access, see [new workspace permissions](PLATFORMS.md#restricted-windows-shells). Upgrades keep existing permissions and hook files. If status reports legacy Codex hooks after updating, use the same project and target as the original connection. From the new package run these commands, including the original --target when applicable.

~~~sh
python start.py status "WORKSPACE" --project Atlas --client codex
python start.py disconnect "WORKSPACE" --project Atlas --client codex
python start.py connect "WORKSPACE" --project Atlas --client codex
~~~

Review the new definitions in a fresh client session. For a global connection, preview the global-hooks command with --remove before applying removal and registering again. Edited files require manual review.

The default install leaves hooks off. Once connected, Balanced requests an English lookup from your existing assistant when nothing matched. This can cost an extra tool call and one continuation if missed. See [lookup verification](AUTOMATION.md#verify-an-english-lookup). Add --project "Field Notes" for local automation, --client claude or --client codex to select one client, and --shortcut for a desktop launcher. The multiproject bridge is a separate preview-first step. See [Agent automation](AUTOMATION.md). Never connect the same project to two independent memory systems without reviewing both.

## What gets installed

```text
Sezenu Brain/
  brain.py          Memory commands
  dashboard.py      Optional live local dashboard
  desk.py           Session-scoped dashboard actions
  semantic.py       Keyword and optional local vector discovery
  extensions.py     Profile, synthesis and local model bridge
  collect.py        Review-first source adapters
  insights.py       Brief, history, review and capture commands
  evaluate.py       Disposable recall fixtures
  workspace_tools.py  Import, inbox, modes, bridge and receipts
  index_store.py    Optional local SQLite index
  capture.py        Optional desktop inbox
  release_info.py   Opt-in release notices
  Explorer.html     Offline dashboard
  integrations.py  Local hook runner
  agent_lookup.py  Per-turn English search and local verification
  recall.py        Budgeted project and subagent recall
  lexical.py       Passage evidence, IDs and glossary
  retrieval.py     Original and English query fusion
  vector_index.py  Opt-in local passage cache
  warm_encoder.py  Optional loopback query encoder
  worklog.py       Opaque session markers
  automation.py    Routing and per-project policy
  sezenu.ico       Windows shortcut icon
  memory_server.py Read-only project tools for MCP clients
  .agents/skills/  Codex skills
  .claude/skills/  Claude Code skills
  AGENTS.md      Local instructions for Codex
  CLAUDE.md      Local instructions for Claude Code
  .gitignore     Keeps this workspace out of ordinary Git staging
  Brain/
    Brain.md     Welcome page and vault marker
    Notes/       Unscoped notes and preferences
    Projects/    A separate folder for each project
```

Keep the release directory for maintenance and optional connectors. The Chrome extension and phone tools stay under connectors in the extracted package. They are not copied to your private workspace. A normal install has skills and no active hooks. To prepare a connected workspace, explicitly choose its project and client. See [hook setup and removal](HOOKS.md), [skill discovery](../skills/README.md) and [other assistants through MCP](MCP.md). No global client profile changes.

## Update an existing workspace

Close applications writing to the workspace. Make a separate private backup first. Run maintenance commands **from the new, verified release**. Replace the quoted names below with paths on your computer. Use existing parent directories and new destination names.

```sh
python start.py backup "PATH_TO_WORKSPACE" "PATH_TO_NEW_BACKUP"
python start.py update "PATH_TO_WORKSPACE"
```

The updater recognizes earlier managed versions including 1.5.0. Upgrading a stock 1.5 installation creates seven skill entry points and twenty references per client. The backup retains the previous skill files. Only recognized retired files move out of the active skill directories. Locally edited retired skills are reported and kept. Customized active files that collide with new files stop the upgrade. Stock workspace instructions are migrated when recognized. Review customized instructions for references to old names. Existing hooks and notes remain in place. See the [routing equivalents](../skills/README.md#previous-commands).

## Recover into a new folder

```sh
python start.py restore "PATH_TO_BACKUP" "PATH_TO_NEW_WORKSPACE"
```

Use a trusted backup folder containing `backup-v1.json` and `workspace/`. Restore checks the manifest, copies the notes and local client instructions, and installs the engine from the release you are running. It leaves the current installation alone. Open the recovered folder and check `python brain.py doctor` before using it. For the previous engine, use its trusted release for recovery.

Backups include Brain, internal Engines, Libraries, local state, previously recovered state, the installed engine, client instructions and workspace ignore file. All are private. Recovered state remains inactive under .recovered-state. Recheck policy, external paths, routes, mounts and engine approvals before reconnecting. External repositories, other root files, custom skills and hook files require separate backups. Preserve any local customizations separately. Restore installs fresh skills and runners from the trusted release. Reconnect hooks explicitly. Backups are plain files. Store them privately, with a copy on a separate device. A manifest cannot establish who made a backup.

## Remove the tools

First [disconnect](HOOKS.md#disconnect-or-switch) every linked folder and remove any MCP entry you added. Preserve **Brain** and your private backups. Move the dedicated workspace out of use. No system service needs removal. Your notes remain ordinary Markdown.

## Before upgrading to 2.4

Review [global defaults](GLOBAL.md) and [project scope](PROJECT-MEMORY.md). Old preferences remain in Notes until you choose how to use them. [General lessons](LESSON-REVIEW.md) become available to active projects after a second session approves the sentence. To prevent this, run `python brain.py lesson-review policy --disable` from the updated workspace before opening your assistant.
