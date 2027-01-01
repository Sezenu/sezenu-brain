# Optional project sync

New in 3.2.0 and off by default. Local use needs none of this. A private GitHub repository can carry one project's screened notes between machines without a running server. Use a dedicated private repository or one whose readers may see this project's entire shared history. Every branch has the repository's readers. Keep it private. Git and an authenticated GitHub CLI are required on each machine.

## Connect a project

Start with a trusted workspace, an initialized project on both sides and a backup. Check the exact repository identity with `gh api repos/example/studio --jq '[.id,.full_name,.visibility]'`. Substitute the numeric ID and exact case returned by GitHub. Use the same project spelling everywhere.

```sh
python brain.py sync --project Studio --repository example/studio --repository-id 123
python brain.py sync --project Studio --repository example/studio --repository-id 123 --apply --enable
```

The first command checks access and prepares a local Git cache. It writes no notes and publishes nothing. The second reconciles and enables sync for this vault path and project. Use only `--apply` for one pass. Use `--apply --disable` to stop automatic runs without deleting files. Never import sync settings from another machine. A bound replica refuses a different destination.

A connected parent session fetches before startup recall. CLI saves and task changes reconcile after writing locally. If disconnected, keep working. Retry with one pass or reconnect on a later start or save. A timer can run one pass to catch direct Markdown edits while clients are closed. A failed transfer does not cancel a saved note. Retry sync alone. Check warnings and counts. A conflict or newly missing file returns exit code 3, a failed transfer returns 2.

## Cloud workspaces

Use a separate empty vault in a writable, private directory outside the checkout. Initialize only this project with the engine's `ensure_project`. A fresh task must fetch before reading and sync after each save, including a handoff before it finishes. Where client hooks are unavailable, include these steps in the repository instructions and wrap the save commands. Startup then depends on the agent following the instructions. Verify access from a fresh task. A Cloud workspace discarded before its first successful push can lose pending notes. Never put a credential in the repository, vault, arguments or logs.

The source helper `python tools/project_sync.py bundle --tag v3.4.0` builds a runtime archive from a reviewed local tag plus the two sync modules. Pin its reported digest in a private adapter before extracting. It never packages the user's notebook. An adapter may use `trusted_source=True` only on a replica that trusts the original author's provenance. Default imports quarantine new owner claims and edits to owner-quoted notes. Cloud summaries must stay agent-authored unless the normal quote checks ran.

## What travels

Only ordinary generated Markdown files immediately inside the exact project folder qualify. The project hub, other folders, owner defaults, imports, libraries, evidence, prompt hashes, hook state, work IDs and search indexes are outside the transport. The same note screening runs on incoming and outgoing bytes, with additional exclusions for conversation formats, personal paths and cross-project links. Hand-written or unusually formatted notes may stay local. Treat screening as a heuristic. Keep secrets, raw prompts, transcripts and personal data out of notes. A synced file remains untrusted text.

Each project has an independent branch under `codex/brain-v1-` derived from its name. Its single inert JSON file is an ordered journal. Each row contains the project, file name, parent revision hashes and Markdown or a retirement marker. Identical revisions count once. Each update extends the last fetched commit. Concurrent pushes retry against the new tip. Each replica checks the journal prefix it last saw. A fresh machine has no prior anchor. The repository's writers are trusted with the journal. Never merge the branch into the project.

## Recovery

A locally removed or newly withheld file that was previously shared retires the remote record on the next successful sync. It is left out of fresh replicas. Existing copies are never removed automatically. Review them when a conflict appears. Retirement does not purge Git history or other computers. For accidental credential disclosure, revoke the credential immediately.

Look under the workspace's `.sezenu-state/sync-*/`. Match `binding.json` to the project. Check `replica.json` for conflict names and revision hashes. Inspect the corresponding revisions in the private journal as data. Multiple tips remain there even if one machine disappears. A fresh replica skips ambiguous files. Keep or merge the reviewed text in the local project file, then run one pass with `--resolve "Example.md"`. The heads must still match the last recorded conflict. The new revision names all of them as parents. No force push is used.

An interrupted file installation has an `install.json` receipt and may leave a `previous-*` recovery file. Retry first. Preserve any racing edit and review both copies before manual recovery. Never reset a divergent history, discard the base or remove a recovery file just to silence an error. Limits are 256 KiB per note, 20,000 journal rows and 32 MiB per journal. Stop and plan a reviewed migration before reaching them.
