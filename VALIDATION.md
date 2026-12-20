# What has been checked

## 0.7.0 local preview

- An upgrade from the local 0.6.0 package kept the test note and profile. Eighteen focused Linux checks passed in an offline Python 3.11 container. Windows regression fixtures covered interrupted publication and cooperating profile writers.
- The shared menu was exercised with theme changes, the project picker, keyboard selection and the entry dialog. On a 390 by 844 CSS pixel viewport the task board header measured 58 pixels and the first card started near 167 pixels. Native mobile operating systems and screen readers were not tested.

Windows checks covered cooperating profile writers, interrupted upgrades, conflicting saves, task input validation and structured dashboard results. Browser and Python parsing were compared on eight shared Markdown examples. Browser checks on sample data included the command palette, quick previews, focus mode, bookmarks, in-note search, Settings and the mobile task board. These checks do not establish compatibility with every browser shortcut or operating system.

## 0.6.0 local preview

- The staged Linux package passed 20 focused checks with networking disabled, including synthetic model routing, local connectors, optional tools, hooks and MCP. Several match the Windows checks below.
- An upgrade from the 0.5.0 local preview preserved a source and returned it through keyword discovery. A simulated startup injected an approved profile line for one project and omitted it for the other.
- A browser edit persisted in the temporary project. The browser exported a 36-note animated SVG from the fictional workspace. The only text in the downloaded SVG was the brand and count.

- A fresh temporary installation contained 20 skills per client. Browser inspection covered Brain Replay, creating a task, moving it to In progress and a lexical serendipity result. No active user profile was changed.
- Nineteen focused Windows tests passed across optional tools, local connector fixtures, setup, dashboard boundaries and clients. Inputs included a synthetic PPTX, a reviewed mobile file imported into a temporary vault, profile sharing and an isolated edit. The local encoder fixtures use synthetic vectors.
- Network extractors, OCR, Whisper, embeddings and generated answers have not been validated end to end with real external content or installed models. No public deployment, live Telegram, phone, proxy, browser extension installation, native Mac or real assistant session was used.

## 0.5.0 local preview

- The offline Python 3.11 Linux container passed 15 checks across dashboard access, dump preview, setup, client configuration, simulated hook events and MCP. The live browser view updated after another receipt without a page reload.
- Five local CLI fixtures passed on Windows with Python 3.12. Run **python evaluate.py** in a package or installed workspace. The fixture creates and discards a notebook. These are narrow correctness checks, not a model accuracy score.
- The current decision and source were returned after replacing an older value. The original remained in history. An unseen topic returned no supported match. A second project's note stayed outside the search. A deleted source disappeared from indexed search. The index file can still contain old terms until rebuilt.
- A temporary 0.4.0 installation retained a saved note during an upgrade to 0.5.0. Tested a text PDF with pypdf, a synthetic DOCX text fixture, VTT with a public example URL and a reviewed three-line dump.
- In a browser, the standalone sample opened separately. The live dashboard loaded an isolated vault, found the saved SQLite passage and displayed an additional attributed handoff without a page reload.
- The animated header is an illustration. The terminal clips show selected CLI lines. Agent labels were supplied by the fixture. Real client handoffs, native macOS, the native capture window and GitHub rendering of this unpublished preview remain unverified.

## Earlier 0.4.0 evidence

This was a local 0.4.0 preview. The app does not require a cloud account for command-line use.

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
