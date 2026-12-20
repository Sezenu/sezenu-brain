# Set up Sezenu Brain

## For an assistant helping a user

1. Download the public Sezenu/sezenu-brain source into a fresh folder, or use an existing copy after checking its origin. Read the Python files before executing them. No package install, browser permission, API key, shell profile change or global hook is required.
2. Check for Python 3.11+. Work from the downloaded source directory. Use the available Python 3 interpreter in place of `python` below.
3. Run `python start.py install`. It creates a **Sezenu Brain** workspace in the user's home directory. To choose a different new folder, supply a quoted path after `install`. If the destination already contains files, stop and leave them intact. Never delete a notebook to make installation work.
4. Run `python start.py demo` in the source directory if the user wants the example. It creates a separate **Sezenu Demo** vault. For a second copy, give `demo` a new destination. Run `python brain.py --vault "Sezenu Demo" search "Why did we choose blue ink?" --limit 1` and show the matching source.
5. Give the user the actual absolute paths printed by the commands. Open a new AI session in the **workspace** to load its local instructions. The **Brain** subfolder is the private Obsidian vault. The **Sezenu Demo** folder is a separate public-safe example. Never mix the two.

## Files you own

```text
Sezenu Brain/
  brain.py          Standalone command line tool
  AGENTS.md         Local instructions for Codex
  CLAUDE.md         Local instructions for Claude Code
  .gitignore        Keeps this workspace out of ordinary Git staging
  Brain/
    Brain.md        Welcome page and vault marker
    Notes/          Shared notes and preferences
    Projects/       One folder per project with its own linked hub
```

Keep the first line of Brain.md. A normal editor can open the files. Duplicate note titles receive numbered filenames. Handoffs have UTC timestamps. If you edit a generated note, keep the heading and the Kind and Created lines in place to preserve its type and ordering. Imported plain Markdown is searchable as ordinary notes.

## Use just the CLI

From a folder containing brain.py, initialize a fresh folder. Put `--vault` before the action.

```sh
python brain.py --vault "My notes" init
python brain.py --vault "My notes" add "Print date" --project "Atlas" --body "Proofs are due on Thursday."
python brain.py --vault "My notes" add "Print checklist" --project "Atlas" --link "Print date" --body "Check the fold before ordering."
python brain.py --vault "My notes" search "When are proofs due?" --project "Atlas"
python brain.py --vault "My notes" context --project "Atlas"
```

To import notes, copy selected Markdown files into the initialized vault. Hidden folders and linked files are skipped. Do not point the installer at a live vault or an existing repository. Choose ordinary visible folder names. On Windows, avoid folder names reserved by the system.

## Privacy and recovery

The files are plain text. Use a private location, review the source notes before sharing and keep your own backup. A folder synchronized by another app follows that app's rules. Passing sensitive text directly on a command line may leave it in your shell history. Never include secrets in a saved decision or a bug report.

If the assistant does not pick up your context, open the folder containing the two client instructions in a fresh session. Check your client's current trusted-workspace settings and ask it to show the command and source. You can always run `python brain.py context --project "Your project"` directly. See the official [Claude Code project memory](https://code.claude.com/docs/en/memory) and [Codex project instructions](https://developers.openai.com/codex/guides/agents-md/) documentation.

For an update, back up the workspace and compare the new brain.py with your installed copy. Replace only the program file if you choose to upgrade. Review differences in generated instructions separately. For removal, preserve **Brain** and move the program and local instruction files out of the workspace. No daemon or background service needs to be stopped.
