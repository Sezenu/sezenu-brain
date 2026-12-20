# See the connections in Obsidian

Everything works in a normal text editor. Obsidian adds a way to explore the relationships already present in your files. No community plugins are needed.

## Preview without installing anything

Open [Explorer.html](https://github.com/Sezenu/sezenu-brain/releases/latest/download/Explorer.html) locally in a current desktop browser. The fictional Harbor example opens on **Blue ink**. Select **Map first**, then follow the link to **Ferry stops**. Press `/` to search, use **Neighbors** to isolate a note's links, drag the map to pan, and choose **Fit** to reset it.

Choose **Open vault** and select your own trusted local Markdown folder to replace the demo in the tab. Your browser may call this an upload. The standalone file reads the selected files locally and has no server component. The picker needs browser support for folder selection. It reads up to 650 visible Markdown files, 4 MiB per file and 20 MiB in total. It shows Markdown as text and connects unambiguous wiki links. Use full paths for duplicate names. Reopen the folder to see changes. The Python CLI has its own ranked search and does not depend on the viewer.

The demo shows **33 files and 83 distinct connections**. The CLI diagnostic counts 28 content notes, excludes the four project hubs and welcome note from that number, and counts repeated link mentions individually. Obsidian can lay these same notes out differently.

## A first graph in a few minutes

1. In the downloaded source folder, run `python start.py demo`. This creates **Sezenu Demo** with 33 fictional Markdown files. If you already have the demo, use that copy.
2. In [Obsidian](https://obsidian.md/), open the vault switcher, choose **Open folder as vault**, then select **Sezenu Demo** itself. For a private installation use the **Brain** subfolder instead. Opening the code folder would add unrelated documentation to the graph.
3. Open the command palette and run **Graph view: Open graph view**. If that command is missing, enable **Graph view** under **Settings → Core plugins**.
4. Zoom in on **Free After Five**. Click it, then follow the link to **Museum hours**. Try **Open local graph** on the headline and expand the depth to see the next circle of related decisions.

## Give each project a color

Open the graph settings and add these filters under **Groups**. Set each group color by hand. The graph layout moves as the simulation settles.

| Filter | Suggested color |
| --- | --- |
| `path:"Projects/Field Guide"` | Turquoise |
| `path:"Projects/Print Studio"` | Amber |
| `path:"Projects/Sound Walk"` | Violet |
| `path:"Projects/Weekend Letter"` | Coral |

Keep arrows off for a quiet overview, then turn them on if you want to show which note points to the other. Try selecting the **Blue ink** decision, follow its link to **Map first**, and find the ferry stops that motivated the map. A small local graph is often easier to explain on camera than the full vault.

## How your own graph grows

Each project note links to its project hub. The project hub links to Brain. Add relationships between decisions by using `--link "Note title"` with the add command or by typing a wiki link such as `[[Map first]]`. A link to an existing note creates a visible edge. Make names unique or use a full path like `[[Projects/Print Studio/Blue ink|Blue ink]]`.

The graph reflects explicit links. Similar wording alone will not connect two notes. A fresh vault starts small. Search works before you add any links.

## Recording a walkthrough

Use the fictional demo vault. Show the question, select the matching decision, follow a link to the reason, then return to the result. Hide private vault names, device paths, notifications and account details before recording. No part of the private workspace is needed for this demonstration.

Official help: [Open an existing folder](https://help.obsidian.md/vault) · [Graph view and filters](https://help.obsidian.md/plugins/graph)
