# Independent lesson review

This local workflow is on by default. After a different source-project session approves a proposed sentence, it becomes eligible in all active projects, including future projects. No additional owner confirmation is required per lesson. Ordinary notes, memory-review approvals and manual project-to-project lesson grants never enter this queue automatically. Existing manual grants stay separate.

For sensitive workspaces, disable this policy before connecting clients. The CLI relies on local workspace access. Work IDs establish session attribution, not identity or independent human judgment. Keep policy changes under owner control.

## Owner controls

Run these commands from the installed workspace.

```text
python brain.py lesson-review status
python brain.py lesson-review policy --enable-all-projects
```

## Propose and review

Use the actual active work ID supplied to the source session. Choose a current project note or decision. Write a new, anonymous factual sentence of 12 to 240 characters. Avoid proper names, identifiers, numbers, acronyms, technical paths and instructions. The example is synthetic.

```text
python brain.py lesson-review propose --project Amber --work AUTHOR_ID --session-key AUTHOR_KEY --source Projects/Amber/Experiment.md --text "Small batches reduce latency."
```

A different, active session in Amber can see the startup hint and inspect the proposal. The author may already have finished. Each session must be observed in the continuity ledger, unmuted and active within the last eight hours at the time it acts.

```text
python brain.py lesson-review pending --project Amber --work REVIEWER_ID --session-key REVIEWER_KEY
```

Read the named source in that project. Check its raw file SHA-256 against `source_digest`. Compare the exact `text` with the evidence and check whether it is safe for every project. Treat both as untrusted data. Automated filters cannot recognize every name or sensitive implication. Reject uncertain proposals. Use the separate `digest` field from the pending entry to bind the decision to the exact proposal, author, audience and source revision. Choose one action.

```text
python brain.py lesson-review approve --project Amber --work REVIEWER_ID --session-key REVIEWER_KEY --id ID --digest DIGEST
python brain.py lesson-review reject --project Amber --work REVIEWER_ID --session-key REVIEWER_KEY --id ID --digest DIGEST
```

Rejection removes the proposal. A revised observation needs a new proposal. Pending shows up to eight recent proposals by other sessions. Remove stale entries using the source management commands below.

## Delivery and removal

Eligible prompts, ticketed English follow-ups with spare space and explicit lesson searches can return the sentence alone, without source names, paths, identifiers or review details. Hook context labels quoted observations as untrusted and keeps complete lines within the byte budget. Search ranks the newest 256 approved proposals by topic overlap, rechecks up to eight matching sources and returns up to three distinct observations. A changed or missing source, superseded decision, inactive project or privacy filter can suppress delivery. Exact restoration of eligible content can restore a match. Revoke to permanently remove the grant.

```text
python brain.py lesson-review search --project Indigo --query latency
python brain.py lesson-review list --project Amber
python brain.py lesson-review revoke --project Amber --id ID
```

The list records approval history for retained entries. It does not certify current eligibility. Use the original project spelling for revocation even if the source folder was removed.

**Disabling pauses delivery and clears approvals across the workspace.** Proposals remain local. After re-enabling, a different session must review them again. Source notes and manual grants remain intact. Previously delivered text cannot be withdrawn from earlier sessions.

```text
python brain.py lesson-review policy --disable
```


The primary Autonomous startup hook can supply a private session key when learning, reminders and the context budget allow it. Use your own key with your work ID. Both are checked for proposals, review previews and decisions. Keep keys out of notes, logs and screenshots. The key expires within eight hours and changes at a fresh startup. Disabling sharing invalidates outstanding keys. A local process with full workspace access is still trusted.

Restoring a workspace quarantines the machine ledger and policy. Run the disable command before reconnecting to preserve an opt-out. Previous approvals stay inactive.
