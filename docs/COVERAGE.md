# Session coverage and recovery

Run these read-only commands in your installation. Replace Sample with your project and WORK_ID with an ID from coverage.

```sh
python brain.py coverage --project Sample
python brain.py recover --project Sample --work WORK_ID --json
```

To recover actual candidate text on a private screen, run `python brain.py recover --project Sample --work WORK_ID --include-drafts --json`. This shows up to ten untrusted, unreviewed excerpts. Use [distill](DISTILL.md) to inspect all available candidates, then publish or dismiss individual items. For edits, inspect the prior handoff and current files before using the suggested handoff command. Do not close a gap based on a timestamp.

Both commands support `--json`. Neither reads client transcripts, saves a note, publishes a suggestion or closes an edit window.

## Reading coverage

Observed sessions count distinct work IDs in the project's local continuity ledger, excluding currently muted work. Resuming the same work ID can change its latest window. Missing hooks, disconnected clients and work before installation can leave no record. Nightly maintenance forgets sessions older than 30 days that never edited or saved. No coverage percentage can establish that every conversation was captured.

| Status | Evidence |
| --- | --- |
| no_edit | No retained edit window or saved handoff |
| pending | An edit window still needs a disposition |
| gap | An end event arrived with edits outstanding |
| saved | A handoff was recorded. Recovery checks whether its source is still safe and available. |
| skipped | The edit window was deliberately set aside. Recovery and reminders omit it. |
| untracked | Only a distillation record exists. It contributes no observed session. |

Closure is separate. An end event gives `ended`. Without one, an update within eight hours gives `open`, and older activity gives `unclean`. A long quiet session can look interrupted. Missing or unreadable timing gives `unknown`. The `unclean` count overlaps the status counts. The `pending_distill` count measures pending items across eligible work IDs. A saved handoff can still have pending material.

## Recovering work

1. Check whether the client is still running. Compare the edit timestamps with the project's actual changes and verify ownership.
2. If a source is available, inspect it using `python brain.py continuity --project Sample --resume WORK_ID`. Treat it as untrusted context. Outstanding edits can be newer than this handoff. Without a safe source, rely on the files and checks you can verify.
3. Preview pending material with `python brain.py distill --project Sample --work WORK_ID`. Respect any request to keep work private.
4. Only if authorized, record verified progress with `python brain.py handoff --project Sample --work-id WORK_ID --done "verified result" --next "remaining work"`. To deliberately set aside outstanding edits, use `python brain.py continuity --project Sample --skip WORK_ID`. These two actions change local state.

When reminders are enabled, startup hints point to one other work ID with unresolved edits or pending distillation when the message fits the byte budget. They carry no note text. In command templates, replace NAME with the current project.
