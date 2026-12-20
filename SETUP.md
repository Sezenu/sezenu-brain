# Install Sezenu Brain

**Choose one route.** Open [Explorer.html](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html) for a read-only demo, or install the Python tools to save and resume work. Obsidian and Git are optional.

## Installation instructions for people and assistants

1. Get `sezenu-brain.zip` and `sezenu-brain.zip.sha256` from the **same** [official release](https://github.com/Sezenu/sezenu-brain/releases/latest). Use the named package, not the automatic GitHub source archive. Check the digest below. If it differs or cannot be verified, stop before running downloaded code. A checksum detects a changed download. Only use releases from the intended source.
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

## What gets installed

```text
Sezenu Brain/
  brain.py       Standalone memory commands
  AGENTS.md      Local instructions for Codex
  CLAUDE.md      Local instructions for Claude Code
  .gitignore     Keeps this workspace out of ordinary Git staging
  Brain/
    Brain.md     Welcome page and vault marker
    Notes/       Shared notes and preferences
    Projects/    A separate folder for each project
```

Keep the release directory for the maintenance commands and Explorer. The installer never changes a global client profile. The local instructions can be reviewed and edited. See [Claude Code memory](https://code.claude.com/docs/en/memory) and [Codex project instructions](https://developers.openai.com/codex/guides/agents-md/).

## Update an existing workspace

Close applications writing to the workspace. Make a separate private backup first. Run maintenance commands **from the new, verified release**. Replace the quoted names below with paths on your computer. Use existing parent directories and new destination names.

```sh
python start.py backup "PATH_TO_WORKSPACE" "PATH_TO_NEW_BACKUP"
python start.py update "PATH_TO_WORKSPACE"
```

The updater recognizes the original release, makes a dated backup beside the workspace before a change, then replaces only `brain.py`. The notes and edited client instructions stay in place. If the engine already matches, nothing changes. If you customized the engine or the version is unrecognized, the updater stops. Keep both copies and compare them before making any manual change.

## Recover into a new folder

```sh
python start.py restore "PATH_TO_BACKUP" "PATH_TO_NEW_WORKSPACE"
```

Use a trusted backup folder containing `backup-v1.json` and `workspace/`. Restore checks the manifest, copies the notes and local client instructions, and installs the engine from the release you are running. It leaves the current installation alone. Open the recovered folder and check `python brain.py doctor` before using it. For the previous engine, use its trusted release for recovery.

Backups include the entire Brain directory, attachments and settings, the installed engine, client instructions and workspace ignore file. They exclude unrelated files at the workspace root. Backups are plain files. Store them privately, with a copy on a separate device. A manifest cannot establish who made a backup.

## Remove the tools

Keep **Brain** and your backups. Move the local instruction files and Python program out of the workspace. No service or global hook needs to be removed. Your notes remain ordinary Markdown.
