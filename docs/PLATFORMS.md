# Windows, macOS and Linux

One [release ZIP](https://github.com/Sezenu/sezenu-brain/releases/latest/download/sezenu-brain.zip) includes the engine, skills, hooks, optional local MCP server and Explorer. [Verify the package](SETUP.md#verify-the-download) and extract the entire folder before starting. Python 3.11 or newer is required for the tools. The standalone [Explorer](../Explorer.html) only needs a desktop browser.

## Windows

Use the [official Windows Python installer](https://www.python.org/downloads/windows/) if you need Python. Open PowerShell in the extracted folder. A double-click on **Install.cmd** creates a private workspace with skills and no enabled hooks. The equivalent terminal steps are:

```powershell
py -3 --version
py -3 start.py install
py -3 start.py connect "$HOME/Sezenu Brain" --project "Newsletter"
py -3 start.py status "$HOME/Sezenu Brain" --project "Newsletter"
```

Use `python` in place of `py -3` if your Python installation provides only that command. Run only the steps you want. If you already used the launcher, skip install. Windows Claude hooks request PowerShell. Codex hooks target the default Windows command shell. Avoid percent signs and exclamation marks in Windows paths and project names.

### Restricted Windows shells

If the project opens but the agent cannot read the Python files, check the chosen parent folder. For a **new** notebook you can opt into its Windows permissions. Use a private parent accessible to the intended sandbox only. A parent that blocks the sandbox will still block it. A shared parent can expose notes to others. The option never changes permissions on an existing workspace.

~~~powershell
py -3 start.py install "$HOME/Sezenu Sandbox" --inherit-access --project "Field Notes" --client codex
~~~

Keep the private default if the sandbox does not need access. For existing data use a separate verified backup and review local permissions before transferring anything. Never grant broad access to your profile. Approve only trusted hooks and the exact local lookup in each client.

## macOS

Install a current [Python for macOS](https://www.python.org/downloads/macos/) if needed. Open Terminal in the extracted release folder. **Install.command** is a Finder shortcut for a skills-only install where your Mac permits it. If the archive tool dropped executable permissions, use Terminal. Inspect the scripts before running. Respect system and organization restrictions.

```sh
python3 --version
sh ./sezenu.sh install
sh ./sezenu.sh connect "$HOME/Sezenu Brain" --project "Newsletter"
sh ./sezenu.sh status "$HOME/Sezenu Brain" --project "Newsletter"
```

The launcher checks Python 3 interpreters on your PATH. It works without Homebrew or an architecture-specific binary. Choose a normal local folder under your home directory. For linked temporary directories, use their physical location or another folder. If the graphical client cannot see an interpreter, reconnect from a terminal using a stable Python installation and inspect the absolute command path.

## Linux

Use your distribution's Python 3.11+ package or a supported local interpreter. You do not need root access to install the workspace. From the extracted release directory:

```sh
sh ./sezenu.sh install
sh ./sezenu.sh connect "$HOME/Sezenu Brain" --project "Newsletter"
sh ./sezenu.sh status "$HOME/Sezenu Brain" --project "Newsletter"
```

On a headless machine the CLI works without a display. Keep the workspace in a private location. Avoid running concurrent writers during backups or upgrades. If Python is missing, use the [Python installation guides](https://www.python.org/downloads/) rather than changing the system interpreter used by your distribution.

## WSL and moving between systems

Install from the same OS environment that runs your assistant. For Linux clients under WSL, use the Linux steps in your Linux home folder. Windows programs and WSL resolve paths differently. Move notes through a trusted backup. Do not copy a Windows command line to a Linux or macOS hook file. Restore with the release on the destination, then reconnect so paths are generated for that system.

## Check your setup

Open the installed workspace, then run `python3 brain.py --version` and `python3 brain.py doctor` (Windows: `py -3`). For sample notes instead, run `sh ./sezenu.sh playground` or `py -3 start.py playground` in the release folder. See [what a correct result looks like](SETUP.md#try-the-playground).

See [2.5.0 verification notes](VALIDATION.md) for this version. Earlier results follow for comparison.

| Environment | Evidence for 0.3.0 |
| --- | --- |
| Windows, Python 3.12 | Workspace, CLI, hook command payloads, recovery and local MCP protocol exercised. |
| Linux x86-64, Python 3.11 | Offline container run, including the shell launcher, both generated configurations, a startup command, skills and stdio MCP. |
| macOS | Portable Python and POSIX launcher supplied. The launcher passed a shell syntax check. Native macOS execution, Apple Silicon and Intel Macs remain unverified. |
| WSL | Linux instructions supplied. No full WSL integration run. |

These checks do not establish that an installed assistant has loaded or trusted a hook. See [hook diagnostics](HOOKS.md) before relying on automatic recall.
