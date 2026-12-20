# Choose a first project

From the folder containing Brain, run the optional guide.

```sh
python welcome.py
```

Choose what you want to remember, how you work and a short project label. Press Enter at the folder prompt to skip discovery. No Git repository is required. The guide prints a plan and exits. It never runs the plan, saves your answers, registers projects or changes client settings.

| Goal | First thing to save | How to check it |
| --- | --- | --- |
| decisions | A choice and why it mattered | Search for the title |
| resume | What you finished and the next step | Open the project context |
| tasks | One action | List open tasks |

For a preview without prompts, use any flag. Omitted choices default to decisions, terminal and Atlas. Change Atlas to a short label for your own project.

```sh
python welcome.py --goal resume --client agent --project "Paper Atlas"
python welcome.py --goal tasks --client files --project Atlas
```

## Optional repository suggestions

Only enter a local parent folder if you want candidate names printed in the terminal. You can also opt in with `--discover FOLDER`. Shell history or an assistant may retain arguments and output. Avoid sensitive names and network mounts.

The guide looks at up to 200 immediate entries and lists up to 12 eligible folders with a .git file or directory. It skips hidden dot names, links, junctions, inaccessible candidates and names unsuitable for the command preview. It reads directory metadata only. A marker is a hint and does not verify a repository. Type a suggestion or choose a different label. Flags never select a discovery result automatically.

For portable command previews, use up to 64 ASCII letters, digits, spaces, dots, underscores or hyphens, starting with a letter or digit. Choose a simple alias if your folder name uses other characters.

## Try your plan

Follow [setup](SETUP.md) to choose a private workspace. Review each command, replace the sample text and skip initialization if your notebook is already set up. Keep sensitive text out of shell history. After saving, try the final lookup in a fresh session and open the note to verify the result. See [workspaces](WORKSPACES.md) for optional repository connections and [connections](CONNECTIONS.md) for client access.
