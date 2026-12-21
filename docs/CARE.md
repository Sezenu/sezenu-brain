# Check, update or recover a workspace

From version 2.4 onward, a workspace includes a [one-command updater](UPDATE.md). Use `python -I -B update.py --apply` in the installed folder to get the latest stable release. For earlier installations use the verified package below.

**Codex** · Review project trust and new or changed commands in `/hooks` or Desktop **Settings → Hooks**. Open a fresh session. [Verify automatic recall](HOOKS.md#codex-after-installation-or-an-update) before relying on it.

Give your assistant the verified package folder and the exact private workspace. Try this prompt.

> Check my entire Sezenu Brain workspace at "WORKSPACE" using the verified release at "PACKAGE". Report note and link counts, list managed changes and explain anything blocking an update. Preview only. Keep my paths and notes private.

Use a trusted official release. [Verify the ZIP before extraction](SETUP.md#verify-the-download). Run these commands from that extracted folder with Python 3.11 or newer. Never run a script from a backup. The tool works offline and compares against this package only. It cannot authenticate its own download or tell you which release is newest.

On Windows, the updater checks replacement permissions before publishing managed files. If a file has custom permissions that differ from normal folder inheritance, the update stops. Keep the original and the backup. Review the file and folder permissions with the owner. Do not reset permissions recursively. A new workspace with verified access is a safer recovery option than widening permissions on the original.

## Check and preview

```sh
python app/care.py health "WORKSPACE"
python app/care.py update "WORKSPACE"
```

Both commands inspect the entire notebook, including projects. Use them only with permission for that scope. They report counts and managed filenames. A missing runtime file can be added. A customized runtime can block the plan. Compare that file privately and keep your edits. Never delete it to get past the check. Link warnings need separate review and do not block an authorized update. A clean check does not prove hooks ran or recall found the right decision.

## Apply an update

> Update "WORKSPACE" from the verified "PACKAGE" after checking for local changes. Keep the backup and tell me where it is. Leave my client settings alone.

Close editors, clients and other writers first. Keep a separate copy of custom skills and hooks. Make room beside the workspace for a private backup.

```sh
python app/care.py update "WORKSPACE" --apply
```

The installer recalculates the plan, backs up before replacement and reports the backup location. No changes means no new backup. The tool checks the installed files again and repeats the notebook scan. If interrupted, keep the original, backup and any runtime-recovery folder together. Inspect conflicts before trying again.

## Recover a trusted backup

> Check "BACKUP" and recover it into a new folder "NEW_WORKSPACE" using the verified "PACKAGE". Leave my original workspace untouched and keep integrations inactive.

```sh
python app/care.py recover "BACKUP" "NEW_WORKSPACE"
python app/care.py recover "BACKUP" "NEW_WORKSPACE" --apply
```

Choose a fresh folder under an existing private parent outside other notebooks. The preview checks the backup inventory. A matching inventory detects accidental changes but cannot establish trust. Apply checks it again, uses the release runtime and compares recovered notebook data against the backup. Machine state stays under `.recovered-state` when present. Review recovered instructions, libraries, engines and paths before opening a client. Confirm a known decision before switching. Reconnect hooks separately with approval. If recovery stops, keep the partial copy for inspection and choose another fresh destination.

Exit 0 means the requested check or operation completed without flagged issues. Exit 1 means a pending update in preview or notebook issues, including after a successful write. Exit 2 means invalid input or a blocked or failed operation. Read the output before retrying. Paths and errors belong in private local output only.
