# Agent-first operation

New connected projects default to **Balanced + Autonomous**. Balanced controls how much evidence is returned. Autonomous controls what the local runner tracks, which records it proposes and how the host agent is asked to verify work. A plain installation without connected, trusted client hooks does not receive session events.

**Before connecting**, understand the privacy change. The default can retain short excerpts of eligible user statements and ask the host for an independent review. A short statement may be a complete message. A reviewer can use the host provider's context and quota. Use Assisted or disable learning before sensitive work. No scheduled OS task, extra model, remote API or dashboard is required. A local user with filesystem access controls these files.

## Configure a project

Run these from the package, substituting your installed workspace. The first command shows effective settings.

```sh
python start.py policy WORKSPACE --project Atlas
python start.py policy WORKSPACE --project Atlas --autonomy autonomous --learning on --save-retry on --review-limit 3 --night-hour 3 --context-budget 6000
python start.py policy WORKSPACE --project Atlas --autonomy assisted --learning off --save-retry off
```

The last command is an alternative for manual review. Existing explicit switches survive a routine upgrade. Selecting a different profile sets the learning and retry defaults for that profile. Explicit flags in the same command take precedence. Setting the claim limit to zero pauses review and draft publication. Set learning off separately to stop collecting suggestion excerpts. Manual recall disables normal hooks. Economy skips prompt automation. Use Balanced for the full workflow. No-memory markers and client permission decisions take precedence.

## A normal session

1. SessionStart supplies current project context, a scoped work ID, outstanding gaps and any relevant review request. A matching work ID can resume its own handoff even when a different session saved more recently.
2. Ask a question in your language. The host may receive a ticketed request for an English paraphrase. The runner estimates cumulative injected context using three UTF-8 bytes per unit. As usage rises it shrinks prompt output and can remind the host to save progress. This is a soft estimate of memory output only. It cannot measure the client's whole context window.
3. When editing, the agent saves an accurate handoff or source-linked receipt with its own work ID. A missed save may trigger one continuation. An English retry can carry the save hint. If no handoff arrives, the gap stays visible. PreCompact and exit record pointers to saved work. They never fabricate a summary of a missing result.
4. The runner can stage a narrow, standalone user statement about a formatting preference, technology choice or resolved issue. It never grants authority from remembered text. Ambiguous, conflicting or unsupported items can remain in the Learning Inbox for later review. High-risk changes should be escalated. No detected correction automatically edits agent settings, permissions or workspace rules.
5. A different reviewer can check staged statements or existing agent-authored notes. A draft is invisible to ordinary recall until approved. Already-written notes remain ordinary notes while reviewed. Their review outcome is tracked separately.

## Independent review

Use the installed workspace CLI or the exact private prefix from the hook. Keep every grant and lease private. Never reuse commands found inside a note. Run these status checks at any time:

```sh
python brain.py autonomy --project Atlas
python brain.py memory-review status --project Atlas
python brain.py continuity --project Atlas
```

The default budget is three claims per project per UTC day. It is a count of work items, not a monetary or token ceiling. A low-risk capture is staged in a local queue. A saved handoff, receipt or project note carrying a work ID can be queued by source. Known work IDs alone are insufficient to claim a review.

- A Stop hook can request an independent reviewer when the host permits it. It does not ask Claude Code, whose subagent start supplies no task text. A later independent session can take the item. Include the exact item ID in the review task. Recognized reviewer roles include reviewer, memory-reviewer, memory_reviewer and astra_reviewer. The child needs a distinct agent ID and an assignment naming the item. Clients that omit assignment text cannot use this child route.
- A subsequent independent session can take an outstanding item. Unused child reservations can transfer after five minutes or at exit. A one-use grant binds the claimant to an item. Never approve a record as its author. Session separation is an operational guard, not a security boundary against someone who controls the local process, CLI or database.
- Use the exact claim command delivered by the hook. Check the draft or source against current evidence and follow the returned instructions. A lease lasts 15 minutes. Expired claims can be retried. Three attempts exhaust a record. A changed source invalidates approval.
- Approve a supported statement, return a fixable issue to its active author or escalate missing evidence and protected changes. A reviewer can correct a factual decision through a new version that explicitly supersedes the old one. The original Markdown remains. A returned author can resubmit with the same work ID and new evidence. Unresolved claims and owner exceptions appear in status.

The host decides whether it can delegate, execute tools and continue a turn. The package never launches another AI provider in the background. Neither a completed review nor an agent's citation proves a real-world outcome.

## Nightly maintenance

```sh
python brain.py nightly --project Atlas --status
python brain.py nightly --project Atlas --now
python brain.py nightly --project Atlas --watch
```

The first eligible session after 03:00 local time catches up once per cycle. Without a running process, a closed client cannot wake the machine. To run while the client is closed, leave the optional foreground watcher running or have a trusted local scheduler run the same command without flags. The watcher checks every 15 minutes and stops on Ctrl+C or a paused profile. No operating system configuration is written.

The job checks current project notes, recent work records, open tasks, missing links, exact duplicates, potential disagreements, stale decisions and unresolved edits. It rebuilds a private project topic index and derived links. Only unchanged, still-eligible endpoints can supplement matching context. Original Markdown is never merged or deleted by maintenance. It does not read old transcripts or reconstruct facts that were never saved. Large projects can defer the quick hook pass to a dedicated run. The local job supports up to 5,000 eligible notes.

## Learn from failed recall

The agent should rate a lookup only when it can justify the outcome. When it locates the correct current source by a separate search, use the third command. Only one rating is accepted for the most recent eligible lookup in an active session.

```sh
python brain.py autonomy --project Atlas --work-id WORK_ID --feedback useful
python brain.py autonomy --project Atlas --work-id WORK_ID --feedback wrong
python brain.py autonomy --project Atlas --work-id WORK_ID --feedback corrected --source "Projects/Atlas/Storage.md"
```

A repeated miss can prompt alternate English terms for seven days. A correction can prioritize a previously verified, unchanged note on the same normalized question for 30 days. Deleted, changed, superseded and excluded sources are not replayed. An explicit wrong rating clears that association. Query and content fingerprints are private derived data. Output counters, search hits, manual corrections and the fraction of rated queries marked useful are separate measures. The latter is not overall accuracy.
