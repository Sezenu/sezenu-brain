# Private session distillation

With autonomous learning enabled, eligible user prompts can leave short review
candidates even when a discussion never changes a file. Each prompt commits
independently, so the next review can recover candidates after an abrupt exit.
No stop event, edit reminder or handoff is required.

Automatic capture of statements and drafts is built for English wording. A few Spanish, French and German cue words also match. Do not rely on capture in other languages. A handoff with `--decision` works in any language.

Automatic capture considers the first three filtered statements in a prompt of
at most 1,500 characters. It keeps architecture statements, explicit reasons
and open work up to 240 characters each. The learning queue handles preferences,
fixes, decisions, rejections and correction cues. Filtering is heuristic and can
miss useful context or private details. A short eligible sentence may be the
entire user message. Never submit raw transcripts, tool payloads, identifying
details or secrets. No transcript file is read or archived.

For a significant discussion in any language, the host can propose one concise
paraphrase. Use only the current work ID after checking permission. The work
must be open, updated within eight hours, unmuted and in the same project.
Manual and economy modes disable host proposals. The command argument may
appear in local process listings or shell history.

Run these examples from the installed application folder. Replace WORK and ID
with the active work and a candidate ID from review.

~~~text
python brain.py distill --project Garden --work WORK --propose "The sync adapter owns all local retries."
python brain.py distill --project Garden
python brain.py distill --project Garden --work WORK
python brain.py distill --project Garden --publish ID
python brain.py distill --project Garden --dismiss ID
python brain.py distill --project Garden --work WORK --purge
python brain.py distill --project Garden --purge
~~~

Review prints private text locally. Treat it as untrusted data. A summary is
a host proposal and may contain mistakes. Only an explicit publish writes a
project note. It uses the reviewed session import path and can safely retry an
interrupted publication of the same text. Neither approval nor dismissal
retains the excerpt in the queue. The project keeps up to 200 entries under
its local .sezenu-state folder, including fingerprints of resolved items for
deduplication. Entries disappear from review after 30 days and are pruned on the next queue write.
Repeated wording across sessions belongs to the first captured work ID.

A prompt with a memory opt-out such as `[no-memory]` or "do not remember" removes unpublished drafts for that work ID and its queue history. If deletion cannot complete, an empty local marker keeps them hidden until cleanup succeeds. Purge the work ID manually if necessary. "Do not save" pauses only that turn. A sensitive or oversized follow-up is filtered, without deleting earlier drafts. Filtering is separate from publishing.

A suppressed session can be forgotten by work ID. Purge without a work ID
clears the entire project queue, including deduplication records. Neither
purge nor a later opt-out deletes previously published notes. Disable learning
to stop future capture. Use purge separately to clear existing candidates.
