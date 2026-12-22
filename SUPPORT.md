# Get help

[Ask the community](https://github.com/Sezenu/sezenu-brain/discussions) · [Report a bug](https://github.com/Sezenu/sezenu-brain/issues/new?template=bug.yml) · [Suggest a feature](https://github.com/Sezenu/sezenu-brain/issues/new?template=feature.yml) · [All issue options](https://github.com/Sezenu/sezenu-brain/issues/new/choose)

Sign in to GitHub to post. If the issue picker is unavailable, try the direct bug link or open **Issues → New issue** on the project page. You can read the documentation, download the release and use the software without a GitHub account.

## What went wrong?

For platform-specific commands see [Windows, macOS and Linux](docs/PLATFORMS.md). For a missing skill or hook, run `python start.py status "WORKSPACE" --project "PROJECT"` in the release directory with the same target and client options used during setup. Check the [hook guide](docs/HOOKS.md) and [skill list](skills/README.md). For a missing MCP tool, check the selected project and the printed executable path in [MCP setup](docs/MCP.md).

| Symptom | First step |
| --- | --- |
| Python is missing or too old | Check `python --version`. Try `py -3` on Windows or `python3` on macOS and Linux. Use Python 3.11 or later. |
| Cannot find start.py | Extract the complete package. Run start.py in the release folder, and brain.py in your installed workspace. |
| The install folder is not empty | Leave it untouched. Choose another folder for a new install, or [update a recognized installation](docs/SETUP.md#update-an-existing-workspace). |
| No matching notes | Run `python brain.py projects`. Check the project name, try fewer words and remove `--exact`. |
| The assistant forgot the handoff | Open the folder containing AGENTS.md and CLAUDE.md in a fresh session. Ask the client to run the exact context command and show its output. Check its permission prompts. |
| Explorer shows Harbor instead of my notes | Open the downloaded HTML file in a desktop browser and choose **Open vault**. Select the Brain subfolder. Reopen the folder after editing. |
| The graph has disconnected notes | Add a link such as `[[Friday schedule]]`. Use the full vault-relative path if multiple notes share a name. |
| A connected session does not show a saved note | Run `python brain.py doctor --names` on a private screen. See [credential screening](SECURITY.md#credential-screening). |
| Update refuses a modified engine | Back up first. Compare your local changes with the new release manually. Do not delete the workspace. |

## Check the notebook

Run these from the private workspace.

```sh
python brain.py --version
python brain.py doctor
```

Doctor reports counts without printing note contents. It also counts notes that privacy screening withholds from hooks. `--names` lists those files and skipped entries. It skips the welcome page and unedited project hubs in the note total. The Harbor example has 28 content notes, four hubs and a welcome page. Doctor counts link occurrences. Explorer shows distinct connections between files. Multiple mentions can refer to one connection.

An exit code of 1 means doctor found a broken link, an ambiguous link or a skipped entry. Check duplicate names and links in examples or code blocks. The checker reads literal wiki links to Markdown, including examples, and cannot resolve every attachment or plugin convention. A usage or vault error returns 2.

## Before sharing a report

Use the fictional Harbor notebook. Include the release, operating system, Python version, smallest command and expected result. Remove local paths, tokens, personal data, file contents and client logs. If a report involves a security or privacy risk, read [SECURITY.md](SECURITY.md) first.
