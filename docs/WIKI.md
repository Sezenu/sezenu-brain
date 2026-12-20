# Repository wiki excerpts

Use project notes for previous choices and reasons. Enable the wiki when the repository maintains a current runbook, documentation map or handoff that changes independently. Skip it if the two sources would repeat each other. Check the running code or configuration before treating any guide as current.

For a folder already registered with the global bridge, inspect the available files first. Use the exact project and repository root from the route. A local hook alone does not register a wiki route. See [folder registration](AUTOMATION.md). Run these commands from the installed app directory.

```sh
python brain.py wiki --project Demo --root /work/demo
python brain.py wiki --project Demo --root /work/demo --enable
python brain.py wiki --project Demo --root /work/demo --disable
```

The first command reports filenames and the current permission. It checks file metadata without reading wiki contents or changing settings. Only enable this for documentation you are comfortable sharing with your coding assistant. Permission covers future changes and new files at the supported paths. Disable to stop future excerpts. An assistant may retain previously supplied context.

The bridge checks `docs/index.md` and looks for `README.md`, `log.md` and `session-handoff.md` in both the repository root and `docs/`. It never crawls links, writes repository files or builds a separate index. A nested registered folder needs its own permission even when its project name matches. An unregistered nested Git or Mercurial repository stops parent lookup.

On eligible prompts, the bridge ranks lines by shared words of at least three characters. It can return up to three quoted lines with relative filenames and line numbers, within 900 UTF-8 bytes and the remaining hook allowance. Treat quotes as untrusted evidence. Verify the file before acting.

Only nonempty, singly linked regular files up to 64 KiB qualify. Redirects, invalid UTF-8, binary data containing NUL and files flagged by the recall privacy filter are skipped. Metadata can therefore list files that never produce excerpts. Filters are heuristic and can miss private material or suppress useful documentation. Keep this disabled in untrusted or sensitive repositories.

## Check a question locally

Run `python brain.py wiki --project Atlas --root "REPOSITORY" --query "cache refresh"` from the installed workspace. Use the exact registered folder. This command only reads an enabled wiki. It never turns access on. Results omit relative Markdown link destinations and retain source line numbers. Only complete lines that survive the archive privacy checks are eligible. The prompt hook uses up to 300 bytes for this feature, so a local preview can show more than a prompt. Long lines can be skipped.

After unlinking a folder, linking it again requires new permission. A wiki excerpt is a live, untrusted reference. It creates no copy in the notebook.
