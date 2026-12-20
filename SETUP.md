# Install Sezenu Brain

**Choose one route.** Open the bundled [Explorer.html](Explorer.html) for a read-only demo, or install the Python tools to save and resume work. Obsidian and Git are optional.

See [Windows, macOS, Linux and WSL](PLATFORMS.md) for launchers, the correct Python command and common platform surprises.

## Installation instructions for people and assistants

**Local preview.** Verify your 0.7.0 ZIP against its matching checksum using the actual filenames, then skip step 1. Stop on any mismatch. Never mix preview and public files.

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

Expect **Free After Five** and **Confirm the last ferry**. Playground creates a separate sample workspace with twenty skills per client, the Harbor files, an open task and local hook configurations pointing at Weekend Letter. It does not edit your personal installation. Review the commands before trusting the workspace. Choose `--client codex` or `--client claude` when creating it to limit the hooks. For no hooks use `demo` instead.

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
  memory_server.py Read-only project tools for MCP clients
  .agents/skills/  Codex skills
  .claude/skills/  Claude Code skills
  AGENTS.md      Local instructions for Codex
  CLAUDE.md      Local instructions for Claude Code
  .gitignore     Keeps this workspace out of ordinary Git staging
  Brain/
    Brain.md     Welcome page and vault marker
    Notes/       Shared notes and preferences
    Projects/    A separate folder for each project
```

Keep the release directory for maintenance and optional connectors. The Chrome extension and phone tools stay under connectors in the extracted package. They are not copied to your private workspace. A normal install has skills and no active hooks. To prepare a connected workspace, explicitly choose its project and client. See [hook setup and removal](HOOKS.md), [skill discovery](skills/README.md) and [other assistants through MCP](MCP.md). No global client profile changes.

## Update an existing workspace

Close applications writing to the workspace. Make a separate private backup first. Run maintenance commands **from the new, verified release**. Replace the quoted names below with paths on your computer. Use existing parent directories and new destination names.

```sh
python start.py backup "PATH_TO_WORKSPACE" "PATH_TO_NEW_BACKUP"
python start.py update "PATH_TO_WORKSPACE"
```

The updater recognizes stock engines from 0.1.0 through the local 0.6.0 preview. It can replace recognized 0.3.0 through 0.6.0 skills and runners. Before replacing an older engine it makes a dated backup beside the workspace. It also installs missing bundled skills and runners, including when the engine is already current. Notes and edited client instructions stay in place. Customized local integration files or unrecognized engine versions stop the upgrade. Keep both copies and compare them manually. Connect the desired [hooks](HOOKS.md) explicitly after upgrading.

If an upgrade stops, keep its dated backup and close other writers. Inspect the reported runtime-recovery folder for the original managed files and any displaced changes. Restore the notebook into a new workspace before comparing files. The recovery folder is outside the restore manifest. An abrupt termination can leave an incomplete upgrade. On POSIX, publication requires a filesystem supporting hard links.

## Recover into a new folder

```sh
python start.py restore "PATH_TO_BACKUP" "PATH_TO_NEW_WORKSPACE"
```

Use a trusted backup folder containing `backup-v1.json` and `workspace/`. Restore checks the manifest, copies the notes and local client instructions, and installs the engine from the release you are running. It leaves the current installation alone. Open the recovered folder and check `python brain.py doctor` before using it. For the previous engine, use its trusted release for recovery.

Backups include the entire Brain directory, attachments and settings, the installed engine, client instructions and workspace ignore file. They exclude other root files, skills, hooks, MCP settings and checkpoints. Preserve any local customizations separately. Restore installs fresh skills and runners from the trusted release. Reconnect hooks explicitly. Backups are plain files. Store them privately, with a copy on a separate device. A manifest cannot establish who made a backup.

## Remove the tools

First [disconnect](HOOKS.md#disconnect-or-switch) every linked folder and remove any MCP entry you added. Preserve **Brain** and your private backups. Move the dedicated workspace out of use. No system service needs removal. Your notes remain ordinary Markdown.
