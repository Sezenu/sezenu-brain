# Continuity and review

## Follow one session

A connected, eligible edit opens a work record. Use the work ID supplied by the hook for that session when saving a handoff or receipt. A later edit opens a new window. A project can have multiple open windows. The parallel-session notice needs activity in the last 30 minutes. It is a hint, not proof that another agent is still running.

```sh
python brain.py continuity --project Atlas --json
python brain.py continuity --project Atlas --resume WORK_ID
python brain.py continuity --project Atlas --skip WORK_ID
```

Resume reads the corresponding handoff and reports whether it predates outstanding edits. Skip acknowledges that a save is unnecessary. It creates no knowledge note. An edit without a matching save remains pending or becomes a gap after SessionEnd. On startup the latest project summary is still the default. After compaction or resume, the session's own last handoff comes first as "This session", then the newest one as "Another session". If screening withholds the newest handoff, the previous one shows as "Not the latest". A targeted search can surface older handoffs with a historical label. Verify dates and superseding decisions before acting.

From the extracted package you can disable the default save continuation:

```sh
python start.py policy "WORKSPACE" --project Atlas --save-retry off
```

The off setting keeps reminders advisory. If an English lookup already needs a retry the reminder shares that continuation. Clients control actual execution. Changes made without an edit tool are compared [once per turn](HOOKS.md#changes-without-an-edit-tool). Ignored files, missing trust, crashes or disabled hooks can escape detection. A work ID is a correlation token, not an authentication mechanism.

In the editable dashboard, Settings → Hook Health shows last observed events, failures, lexical fallback and unresolved edits. An empty row means the local ledger has no observation. Errors before routing, a killed process or inaccessible storage may never appear there. A successful event does not establish that a client displayed context or used a source. Run [verify-setup](../GET-STARTED.md) and test a fresh live session.

## Learning Inbox

On by default for fresh Autonomous projects. Read [how independent review works](AUTONOMOUS.md) before connecting. To stop new suggestions for one project, run this from the package.

```sh
python start.py policy "WORKSPACE" --project Atlas --learning off
```

On eligible prompts this stores possible corrections or preference excerpts in a local, unencrypted queue. A single-sentence excerpt can contain the whole message. No-memory requests, recognized sensitive content, subagents, manual and economy mode are excluded. Filtering and conflict hints are heuristic. Keep this off if any prompt storage would be inappropriate. Up to 200 entries per project are retained. Entries expire during queue access after 30 days. Turning capture off stops new suggestions. Review existing candidates separately.

```sh
python brain.py learning --project Atlas
python brain.py learning --project Atlas --approve ID
python brain.py learning --project Atlas --dismiss ID
```

Eligible automatic drafts go to a separate reviewer. Approving an inbox entry writes the corresponding preference, decision or note. Dismissal or approval removes the queued text and retains a temporary duplicate marker. Possible opposing statements and decisions over 90 days old are review prompts. They do not change or delete notes. Use the regular project health report for link and duplicate checks.

## Exchange one project between devices

Point two installations at the same existing, private folder managed by your own sync service. Let it finish syncing and pause concurrent editors before each exchange. The tool makes no network request. Your provider can see ordinary Markdown and any recovery files in that folder. Phones can open the resulting Markdown through a compatible local app.

```sh
python brain.py devices --project Atlas --folder "PRIVATE_SYNC_FOLDER"
python brain.py devices --project Atlas --folder "PRIVATE_SYNC_FOLDER" --apply PREVIEW_ID
```

1. Preview on the first computer and review the file list. The exchange subfolder is named Sezenu-Atlas. Apply only with that preview ID.
2. Wait for the shared folder to sync. On the next computer preview the same project and folder, inspect incoming files and apply its own ID. Treat remote files as untrusted. A trusted folder and local backup are essential.
3. Repeat to exchange new or changed notes. A per-device baseline distinguishes one-sided edits from conflicts. A missing file after initial exchange or independent edits on both sides block the plan. Resolve by comparing both versions manually. No deletion is propagated.

Only flat project Markdown is supported, up to 1,000 files and 32 MiB combined. No credentials, hooks, profile databases, session histories or model caches are intentionally copied. Heuristics can miss private content. Inspect all selected notes first. Do not use an untrusted or publicly shared directory. The tool rejects linked files and requires hard-link support for replacements. Prior versions are kept in local device backup folders and the actual displaced file remains at the printed recovery path. These copies can contain private information and are not automatically purged. A batch can be interrupted after individual files have been written. Preview again and compare both copies rather than forcing an overwrite.
