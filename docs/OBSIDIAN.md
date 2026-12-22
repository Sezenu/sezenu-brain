# See the connections in Obsidian

Everything works in a normal text editor. Obsidian adds a way to explore the relationships already present in your files. No community plugins are needed.

## Use an existing Obsidian vault in place

Back up the vault outside its folder. Close Obsidian and other writers. Use a dedicated vault with a standard .obsidian directory. From the extracted package:

    python start.py adopt "PATH_TO_VAULT"
    python start.py adopt "PATH_TO_VAULT" --apply
    python brain.py --vault "PATH_TO_VAULT" search "map"

The first command previews changes. Only the second writes. It adds Brain.md and creates Notes and Projects if missing. Existing folders are reused. An existing Brain.md stops adoption. No plugin, executable or hook is installed in your vault. Unscoped search includes all visible Markdown, including older notes. Use the vault's usual backup process. To undo, remove only the generated marker and newly created empty folders after checking your changes. For project hooks and workspace skills use a [reviewed copy](WORKFLOWS.md#bring-your-history) in a dedicated workspace.

## A first graph in a few minutes

1. Save a few decisions with links between them, as in [using your memory](GUIDE.md#save-a-decision).
2. In [Obsidian](https://obsidian.md/), open the vault switcher, choose **Open folder as vault**, then select the **Brain** subfolder of your workspace. Opening the code folder would add unrelated documentation to the graph.
3. Open the command palette and run **Graph view: Open graph view**. If that command is missing, enable **Graph view** under **Settings → Core plugins**.
4. Click a note and follow its links. Try **Open local graph** and expand the depth to see the next circle of related decisions.

## Give each project a color

Open the graph settings and add one filter per project under **Groups**, for example `path:"Projects/Harbor"`, then choose its color.

## How your own graph grows

Each project note links to its project hub. The project hub links to Brain. Add relationships between decisions by using `--link "Note title"` with the add command or by typing a wiki link such as `[[Map first]]`. A link to an existing note creates a visible edge. Make names unique or use a full path like `[[Projects/Print Studio/Blue ink|Blue ink]]`.

The graph reflects explicit links. Similar wording alone will not connect two notes. A fresh vault starts small. Search works before you add any links.

Official help: [Open an existing folder](https://help.obsidian.md/vault) · [Graph view and filters](https://help.obsidian.md/plugins/graph)
