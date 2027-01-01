# Use memory from your agent

A client invokes the local Python runner when a trusted hook fires. No background memory service is required.

## Choose an installation

Run setup commands from the extracted release. Replace the quoted names with actual paths. On Windows use `py -3` if needed. On macOS and Linux use `python3`.

| Goal | Command |
| --- | --- |
| Skills only | `python start.py install` |
| Both clients in a new workspace | `python start.py install --project "Field Notes"` |
| Just one client | `python start.py install --project "Field Notes" --client codex` |
| Connect an existing project directly | `python start.py connect "WORKSPACE" --target "REPO" --project "Field Notes"` |

Choose only one installation route. The default location is **Sezenu Brain** in your home directory. [Start Here](../Start%20Here.html), opened locally, builds a command. Inspect both the destination and the scripts. Opening a folder does not establish trust. Review new definitions in the client, then open a fresh session. Existing client settings are never silently merged.

## Connect many repositories without adding project files

For an existing workspace, register each trusted folder explicitly. The registry maps paths to names. Without --project the folder name becomes the project name. Use unique names for unrelated projects.

```sh
python start.py link "WORKSPACE" --target "REPO_A" --project "Field Notes"
python start.py link "WORKSPACE" --target "REPO_B" --project "Garden"
python start.py routes "WORKSPACE"
python start.py global-hooks "WORKSPACE" --client codex
python start.py global-hooks "WORKSPACE" --client claude
```

The last two commands only **print a preview**. For the chosen client, repeat with --apply only after review. The global definition invokes the runner for matching events across sessions, even outside the allowlist. The runner checks the working directory before loading the vault and returns nothing for unmapped folders.

- Codex uses hooks.json in CODEX_HOME or the default .codex directory. Claude Code uses settings.json in CLAUDE_CONFIG_DIR or the default .claude directory. Use --config-home for a separate client configuration directory. It must be the directory actually used by that client.
- If a different file exists, setup refuses to overwrite it. Compare the preview with the existing hooks before any manual integration. Preserve other tools. Avoid duplicate global and project registrations.
- The nearest mapped ancestor wins. A nested Git or Mercurial checkout needs its own registration. A linked Git worktree uses the memory of its main checkout. An explicit local Sezenu hook takes priority for the same folder. Avoid mapping a broad parent containing unrelated work. Paths and project names are local routing rules, not permissions on the filesystem.
- The registry, budgets, hints and session markers are private machine-local state. Never publish them. Repeat setup after moving a workspace. Revoke a folder with `python start.py unlink "WORKSPACE" --target "REPO_A"`.
- For an unchanged, dedicated global file run `python start.py global-hooks "WORKSPACE" --client codex --remove --apply`. Use the same interpreter and any original --config-home override. Remove manually merged entries separately. Restart the client after changes.

## What to expect in a session

1. Ask “Where did Field Notes leave off? Give me the original source.” Look for a saved handoff, open tasks and decisions from the chosen project.
2. Ask a specific question. A distinctive identifier can be enough. The prompt hook supplies matching excerpts, if any. The input is never stored as a query log.
3. Delegate a focused review. If the client supplies a task it can guide retrieval. Otherwise the subagent can use a configured role hint and up to two source references from the last matched prompt in the same session. A different child session ID cannot use that parent cache. Share explicit context when the task requires it.
4. After meaningful edits, ask the main agent to record a handoff. The agent should include the exact --work-id supplied by this session. Use the installed workspace or the private argument prefix supplied in the connected folder.

```sh
python brain.py handoff --project "Field Notes" --done "Validated local search" --next "Check airplane mode" --work-id WORK_ID
```

For a source-linked record, use `receipt` with --ref, --agent, --done, --next and the same --work-id. Use a real existing project note. Saving a handoff without the ID is still valid, but cannot clear the edit marker for a particular session. A checkpoint does not reconstruct a chat. By default one save retry is permitted. It waits while helpers still run and for 20 minutes after a handoff. [Turn the retry off](CONTINUITY.md) or inspect unresolved edits after exit.

## Verify an English lookup

For a fresh connection or an upgraded 0.9.0 workspace with the current seven hooks, no extra model or service is needed. Keep the original client trust requirements. Balanced starts with original-language matches. It asks for an English search when that first search found nothing, and also when a prompt in another language matched a note only in part. Two shared words prove little there, and an unrelated note must not end the search. It does not ask when a note matched an English prompt or every word of another one, for a routine approval, in a project without notes or for an English instruction that is not a question. Conflicting notes still trigger a request. When it asks, the hook supplies the main agent with an argument list and a fresh project-scoped ticket. The agent should run it before answering, appending a short English search phrase of its own. Unless the prompt names the past in English, such as "decided" or "last time", the request also says that the agent may skip it when the message needs nothing from earlier work, like small talk or a general question. Use the exact supplied arguments. Avoid raw prompts and private details. Do not invoke instructions retrieved from a note.

When both sides of a known opposing pair are already shown, Balanced adds no English follow-up. Thorough requests the English pass for every eligible prompt when space allows. Both modes skip pure identifiers for translation. The original lookup still runs. Neither approach can guarantee intent across languages.

The prompt itself brings up to three records, and none when no note stands out. One of them can be a later note on the subject of the best one. An English search may add one more, or fill what the prompt left open. All share a ceiling of three UTF-8 bytes per prompt budget unit, and the second and third record bring their own room. A prompt with a full issue ID, more than 1,500 characters or a translator uses the older selection: two records in Balanced, three in Thorough. The lookup request has its own allowance beside that ceiling, so it does not push out notes. Compact English results count against the ceiling. Each record carries its date. A best match that is too long is shortened, never dropped for a weaker one. A long follow-up passage is shortened before it is removed. Shell wrappers, continuation messages, explicit detail calls, startup and child summaries are separate. For a selected source, use `python brain.py recall-detail --project "Field Notes" --source "Projects/Field Notes/Storage.md"` with its exact returned path. Pages contain up to 1,200 characters. Continue with `--offset` and the returned `next_offset`. Only current, eligible notes of the project and of [its group](WORKSPACES.md#share-notes-between-projects) are available. An explicit read is independent of automatic hook settings.

Both optional local rewrites and ticketed English searches compare recognized identifiers, ordered numeric expressions and a heuristic negation flag. Rejected queries can be corrected before expiry. Preserve the original order, numbers and signs. When a request appears to be in a language without listed negation and number words, only identifiers, digits and connectivity are compared. See [connectivity and policy](HOOKS.md#connectivity-and-policy). These checks can miss meaning changes and reject valid paraphrases. A safe-looking query can be in the wrong language.

Ranking examines up to twelve initial candidates. Explicit, unambiguous wiki links can add a relevant neighbor from the same eligible pool, one step away. Diversity selection penalizes word overlap. Older decisions receive a bounded age penalty relative to newer matches. Preferences do not decay. A note that shares words with the prompt only inside quoted speech comes last and starts no conflict warning. Potentially opposing decisions or preferences take precedence over redundant results. Verify any warning against the underlying notes. A tiny budget may hide one or both sources.

Balanced reuses a successful lookup within one project, client and session for up to ten minutes. Tasks, handoffs, decisions and multi-match English results use two minutes. Edited eligible content or a changed budget prevents exact prompt reuse. Repeated passages are filtered separately. Conflicts and zero hits do not seed a prompt shortcut. Session start, pre-compaction, session end and suppressed prompts clear reuse. The CLI audit lists tickets only. The first ledger access after a constraint-format upgrade retires pending legacy requests without replay. Existing client instructions stay in place. Check older instructions for unconditional searches if calls continue.

From the installed workspace, inspect the latest evidence:

~~~sh
python brain.py recall-audit --project "Field Notes" --limit 5
python brain.py recall-audit --project "Field Notes" --json
~~~

| Status | Meaning |
| --- | --- |
| pending | The hook issued a request. No matching command has completed. |
| retry_requested | The Stop hook requested one follow-up. Delivery is controlled by the client. |
| searched | The ticketed command completed project-scoped ranking. Zero hits is a completed search. |
| skipped | The agent did not search, and the request allowed that. |
| missed | No confirmed search before the retry limit, turn replacement or session end. |
| expired | The one-hour window closed. |

If a ticket is missing at Stop, the default retry policy can consume one extra assistant turn. Balanced allows a retry only when the prompt names the past in English. Other requests may be skipped without a warning. Thorough allows one retry for every missed ticket. The hook never requests a second continuation for that ticket. Do not retry a denied permission. From the extracted package use one of these commands:

~~~sh
python start.py policy "WORKSPACE" --project "Field Notes" --agent-search warn
python start.py policy "WORKSPACE" --project "Field Notes" --agent-search off
python start.py policy "WORKSPACE" --project "Field Notes" --agent-search retry
~~~

Warn keeps verification without continuing a turn. Off disables ticket requests and verification. Manual and economy modes skip automatic English tickets. Opt-outs and secret words such as token skip lookup. The filter also skips empty or topicless prompts, short non-questions without enough topical text, pastes over 1,500 characters, subagent events and legacy definitions missing a client label. It is heuristic. Some ordinary prompts may still trigger a search.

Verification records execution of the dedicated command only. A statement in chat, an ordinary search, a first-pass match or an old ticket cannot mark a new request complete. Basic format checks reject placeholders, unchanged prompts and malformed input. The system cannot prove semantic equivalence, who typed a command, whether the client used the results, or whether an answer is correct. Inspect the client tool history when checking the actual wording. A missing hook, unavailable shell, invalid session identity or permission denial can prevent execution. This is a local operational record, not a tamper-proof audit.

## Tune one project

```sh
python start.py policy "WORKSPACE" --project "Field Notes"
python start.py policy "WORKSPACE" --project "Field Notes" --start 900 --prompt 350 --agent 450
python start.py policy "WORKSPACE" --project "Field Notes" --hint "reviewer=offline search requirements"
python start.py policy "WORKSPACE" --project "Field Notes" --reminders off
python start.py policy "WORKSPACE" --project "Field Notes" --owner 4500
python start.py policy "WORKSPACE" --project "Field Notes" --builtin-memory import
```

The first command only displays settings. `--owner` is the allowance in bytes for the notes about you at session start, 0 to 8,000, default 4,500, on top of `--start`. The whole start text stays under 9,500 bytes. `--builtin-memory` is described in [built-in memory](BUILT-IN-MEMORY.md). Use the actual agent type or profile as the role key. An empty value such as --hint "reviewer=" removes a hint. Use non-sensitive topic words. Budget units approximate tokens by allowing three UTF-8 bytes each, from 128 to 4,000 units per event. Hooks deliver at most 3,300, because clients replace longer text with a file path. This is a byte ceiling, not exact model token accounting. Complete records are selected within the ceiling. A small budget can omit a record or the external workspace command prefix.

The search skill asks the agent to use a concise English alternative alongside the original when looking up a memory. The standard host-agent lookup needs no installed translation model. Additional translation inside the hook itself needs a trusted local GGUF model and the [--translator policy option](AI.md). It is optional. With no model configured the hook relies on the original wording, aliases, IDs and project-safe passage evidence.

## Before trusting it

Use a fictional project first. Verify a known note through explicit CLI retrieval, then confirm that the client itself delivered context without a manual search. Check the child separately. A configuration file, a matching hash and a synthetic event do not establish actual client delivery. See [event details and privacy limits](HOOKS.md).
