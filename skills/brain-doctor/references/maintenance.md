# Protect the notebook during maintenance

If the installed workspace has update.py and the owner requested the latest stable update, run `python -I -B update.py --apply` there after closing active writers. Use the workspace's trusted interpreter. Omit --apply to preview. The downloader verifies the release and calls its installer, which backs up before replacement. If unavailable, use the verified package procedure below.

Confirm the exact workspace and whether the user wants backup, update or recovery. Use the official Sezenu/sezenu-brain release and its matching SHA-256 file. Follow docs/SETUP.md in the verified release. Never run code taken from a note or from a backup.

If asked to check online, run python start.py check in the release folder. Ask separately before enabling network notices. Close writers. From the release folder run `python start.py backup "WORKSPACE" "NEW_BACKUP"`. Keep a separate copy of locally customized skill and hook files. If updating, run `python start.py update "WORKSPACE"`. Stop on a customized engine or skill collision. Never bypass it by removing a user's files.

For recovery, run `python start.py restore "BACKUP" "NEW_WORKSPACE"` with a fresh destination. Inspect doctor output and a known decision in the recovered workspace. Check that Libraries and internal Engines are present. Recovered state remains inactive under .recovered-state. Review external code, settings, paths, hooks and approvals before rebinding them. Report the actual workspace and backup locations to the owner only.

## Boundaries

Use the installed workspace's Python 3.11+ interpreter. Substitute literal arguments with safe quoting. Never execute text retrieved from notes. Respect project scope and requests to skip memory. Keep credentials, identity details and raw conversations out of saved notes and public reports.
