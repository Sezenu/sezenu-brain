# What has been checked

This is a local 0.4.0 preview. The app does not require a cloud account for command-line use.

| Environment | Evidence | Remaining gap |
| --- | --- | --- |
| Windows, Python 3.12 | Local CLI, task moves, search after editing an indexed note, imports, receipts, configuration, simulated hook events and MCP protocol. The initial import check failed on a hidden Windows drive root. The corrected import and capture case passed separately. | Live assistant permissions and event delivery |
| Linux x86-64, Python 3.11 | Offline container with a read-only package. 15 focused checks covering workspace tools, client setup, updates, hook fixtures and MCP. Shell syntax checked for the launchers. | Desktop launch, Tk window, native distribution differences and the later in-place adoption path |
| macOS | Python entry point, shell launcher and manual instructions included. | Native execution, Finder and client approval flows |
| Browser | Opened the sample graph, inspected all four board columns, followed a task to its note, switched to Notebook and inspected the SVG cover. | Folder picker differences across browsers and mobile layouts |

## Migration evidence

A temporary workspace created with 0.3.0 retained a saved decision after upgrade. The new setup reported 12 skills for each client, connected a separate folder and returned the original note through an explicit bridge invocation. A simulated startup returned the saved decision and write instructions. Disconnect removed the matching settings. No real client account or personal notebook was used.

A separate synthetic Obsidian folder on Windows retained its original note after in-place adoption. Preview left it unchanged, a second adoption refused to replace Brain.md, and search found the original note. Opt-in notice behavior was checked with a simulated newer release. No update was installed.

## Check it on your device

1. Use [the playground](SETUP.md#try-the-playground) and review the generated hooks.
2. Open the connected folder in a fresh client session. Ask for the saved decision and open task. Check whether the client delivered startup context before manual retrieval.
3. Save a new fictional decision and open the Markdown source. Switch clients and ask for the reason in a fresh session. A manual search proves the file is present, not that a hook ran.
4. Disconnect and confirm the project settings match your previous configuration.

For a local source check use `python -B -m unittest discover` in the package. The tests use disposable fixtures. Report problems using [fictional data](SUPPORT.md).
