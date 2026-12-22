# Continuity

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

`python brain.py continuity --project Atlas` also shows last observed events, failures, lexical fallback and unresolved edits per client. No row means the local ledger has no observation. Errors before routing, a killed process or inaccessible storage may never appear there. A successful event does not establish that a client displayed context or used a source. Run [verify-setup](../GET-STARTED.md) and test a fresh live session.

## Another device

Use one writer at a time. Move the workspace with a [backup and restore](SETUP.md#update-an-existing-workspace), or keep project Markdown in a private folder your own tools synchronize and compare conflicting notes by hand.
