# Security and privacy

Use the current release and verify its checksum before installation. There is no managed update service.

## Report a concern

Do not put private information or exploit details in public issues, discussions or pull requests. If GitHub offers **Report a vulnerability** on this repository's Security tab, use that private channel. Otherwise ask for a private contact in [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) without disclosing the vulnerability. Share a minimal example made with fictional notes only after a private channel is established.

## Data boundaries

On macOS and Linux, new workspace and vault roots request owner-only permissions. Existing directories retain their permissions. Check access on shared computers, especially for pre-existing folders and backups.

- Hooks are local command execution. Inspect generated commands, keep target settings out of shared repositories, and only trust your own workspace and projects. The startup context can include confirmed global defaults and project overrides. The prompt hook can read the submitted prompt. Eligible short excerpts can be retained in private queues when learning is enabled. The independent checkpoint events write relative handoff paths and task IDs. See [hook scope](docs/HOOKS.md).
- [MCP access](docs/MCP.md) is read-only for the selected project. This is still permission to read the project's notes. Review the client provider's data handling and disconnect the server when it is no longer needed.

- The notebook and its backups are unencrypted local files. Device backups, synced directories and editor plugins can create other copies. Use a private directory and your device's access controls.
- The assistant you choose may transmit text to its provider. The project filter limits retrieval results, but it does not sandbox an assistant with filesystem access. Review tool permissions.
- Treat imported Markdown as untrusted text. Never approve external actions based on a retrieved note. Do not put credentials in notes or command arguments.
- Use the released Explorer locally. It reads visible Markdown selected through the folder picker into memory. Close the tab when finished. Do not select a sensitive folder on a shared computer.
- Only restore backups you trust. Integrity checks detect changes relative to a manifest. They cannot prove the manifest itself is trustworthy.
- Keep real vaults, backups and private screenshots out of public Git repositories. An ignore file does not prevent forced staging.

## Optional retrieval data

Treat a vector cache as private notebook data. It can encode information about deleted notes until rebuilt. Hidden caches, backups and the optional glossary may contain personal information. Never distribute your workspace. A running warm encoder has a short-lived local key in .sezenu-state. Only start it on a trusted machine.

The optional query translator loads a local GGUF file in the hook process. It has no HTTP fallback. Obtain model files and dependencies from trusted sources. Input filters are heuristics across languages. Use [no-memory] before sensitive work, or disconnect the integration. The assistant can still share your prompts and selected context with its own provider.

## Credential screening

Prompts and the text that import, capture, collect and the dashboard write are screened for secret keywords, known credential prefixes and long runs of 32 or more path or base64 characters. This is a heuristic and not a secret scanner. Never put secrets in prompts or notes.

Saved notes follow a narrower rule. This is deliberate, so that ordinary sentences about tokens or passwords are recalled. Hooks, `recall-detail` and MCP leave a note out for these.

- A value after a secret word: anything after a colon or an equals sign, a word of six or more characters with a digit, or a single word after `is` or `was` that ends the sentence, is quoted or has a digit.
- A setting such as `clientSecret`, `PGPASSWORD` or `SECRET_KEY` with a value, or a table with such a column.
- A key or token shape, a private key block, a URL with a password or a long unexplained run. A labeled commit or checksum passes.
- A title that names secrets, for example "Passwords", or a heading such as "Credentials".
- A memory opt-out phrase or one of your private terms.

A sentence such as "the token is rotated weekly" passes. These are not recognized: a bare "password swordfish" without a digit or colon, "use swordfish as the password", "the password is set to swordfish", "the password was changed to swordfish" and a table row without a header. To restore the stricter behavior, add a word such as "token" to `SEZENU_PRIVATE_TERMS`. That also hides matching notes from `context`, `search` and `recent`. Saving a note prints why hooks will leave it out. `python brain.py doctor` counts such notes and `doctor --names` lists them. An installation that carried filters over from 2.0.1 keeps the stricter rule.

For long runs and other languages these limits apply.

- A long run passes when its parts read as words or names, short numbers or at most two short hex hashes. Ordinary long file paths, UUIDs and tool-call IDs starting with `call_` now pass.
- A UUID or a `call_` ID used as a key is not caught without a nearby keyword. Neither is a passphrase made of words, or a key typed with spaces between its groups.
- Some random strings pass, for example a share of keys made of a few blocks of letters in one case.
- Secret words in the languages added in 2.4.1 count only when a value follows: a colon or equals sign, or a word of six or more characters with a digit. A value without a digit and without a colon is not caught.
- Some of those words also mean a word, a code or a motto. For them the value always needs a digit: six or more characters after a colon or equals sign, eight or more after a space.
- A word between the secret word and its value is not covered, as in the equivalent of “password is …” in one of those languages.
- Very long hex values and task IDs can still be screened although they are not secrets.

## Lookup verification

The local .sezenu-state/lookups.sqlite3 ledger contains opaque ticket and scope IDs, the client name, timestamps, state, word count and number of hits. While a request is outstanding, a per-ticket fingerprint detects a verbatim copy. It is cleared on completion or retirement. At most 500 requests are kept across projects, with records older than seven days pruned when a new ticket is issued. A local administrator can inspect or change the record. Keep the directory private.

Balanced also keeps up to 1,024 local fingerprint entries across sessions for up to ten minutes of reuse. They cover source passages and successful prompt and project-content combinations. Expired entries are ignored, then pruned at the next cache write. A pending request can retain its reuse fingerprint until retirement. Fingerprints may reveal equality or allow guessing predictable content. Protect them like other local history.

The ledger does not store prompt text, English phrases, passage text or source paths. The assistant, its provider and operating system may retain tool arguments. Never put secrets into a query. Do not share a ticket or private hook output. Stop all clients before removing the ledger to clear local lookup history.

## Agent automation

Global registration is opt-in and receives events outside the allowlist to determine scope. The local runner returns early for unknown directories. Do not register a broad home or projects folder. The private registry contains absolute paths. Session files include hashed identifiers and empty status markers. They are not encrypted. A missing prompt, missing identifier or invalid client event cannot establish an opt-out. Use manual mode or disconnect before sensitive work. The setup does not replace unrelated settings. Review [automation limits](docs/AUTOMATION.md) and client hooks independently.

## Optional live dashboard

Run the dashboard only on a trusted computer. The random local URL grants read access to all visible Markdown in the selected vault. Keep it out of screen recordings, chat and shared browser history. Never expose the port to a network. The default viewer is read-only. Model selection and write permissions are fixed at startup. The local edit form requires a matching snapshot, private path and same-origin browser request. With --edit-project, the private URL also enables note and task changes in the named project. A project write scope does not limit the data visible to a reader of the dashboard. Restart without flags to turn editing off. Only trust a local model service you control. The Ollama endpoint is loopback, but the service controls where inference runs. Use local models and disable cloud features separately. No chat request is sent until Local chat is selected and submitted. Use the standalone Explorer for a snapshot without a server. Use fictional data for demonstrations.

Open only trusted documents. PDF text extraction uses an optional third-party parser. Encrypted, scanned, malformed or unusually complex documents may not work. Review imported material before making it available to an assistant.

## Preview features

- The optional SQLite cache contains private terms and filenames. Rebuild it after deleting sensitive material. Previous backups can still contain that material.
- The bridge and external-folder startup message can reveal absolute paths to your assistant. Never paste a bridge into a public issue. Use a separate account or workspace where appropriate.
- Imports and caption capture can bring untrusted text into recall. Preview the files yourself. Pattern matching cannot guarantee redaction.
- Optional version notices and the explicit check command query the GitHub release API without uploading notes. Startup checks default to off. Control them in [Everyday workflows](docs/WORKFLOWS.md#release-notices).

## Recall metadata

The project-scoped Inspector reads local counters through the editable dashboard. It does not show search text, file paths, note content or full tickets. The ledger retains the latest local summary per project, pruning summaries older than seven days at the next local summary write. Ticket metadata includes salted constraint fingerprints during lookup, output counters and passage fingerprints for deduplication. Treat all of this state as private. Never share the dashboard address. Explicit detail commands can expose note contents to the assistant. Respect opt-outs even if a local command is available.

## Session history

[Session Import](docs/SESSION-IMPORT.md) requires explicit local source folders. Use a private screen. Treat every candidate as untrusted. Scans may expose excerpts to the local terminal or the authenticated dashboard. A selected excerpt becomes a regular note accessible to subsequent assistant sessions. Closing the preview does not remove saved notes. No source folders are accepted from browser input.

## Session history and recovery

Continuity records contain opaque work IDs, client labels, event times, statuses and saved source paths. They survive client exit. No automatic expiry is claimed for this ledger. Treat local review evidence, queue metadata, grants and work IDs as sensitive. Work IDs alone cannot claim reviews. A process controlling the local files can still bypass these safeguards. Review history and performance counters may persist after notes change. [Learning Inbox](docs/CONTINUITY.md) is enabled by default for new Autonomous connections. It can store excerpts. Read [the agent workflow](docs/AUTONOMOUS.md) before enabling hooks. A correction may contain private information. Review locally before approving it. Recovery directories for device exchange and configuration changes retain original files and can contain sensitive settings. Store them privately. A synchronized parent can replicate a hidden recovery directory. The automatic filters cannot guarantee removal of sensitive content. Backups of the Brain directory alone do not preserve machine-local state.

## Local exclusions

Use `[no-memory]` for an explicit, language-independent opt-out. Never put secrets in a prompt. Language heuristics are incomplete and some natural-language filters changed in 2.1. The updater carries forward the two screening expressions from an official 2.0.1 installation as local data in .privacy-compat.json. Keep that file private. New workspace backups include it. Older backups made before the upgrade do not. Fresh installs use the current filters. Put any additional exclusions you depend on in a private JSON file outside your repositories. Set `SEZENU_PRIVATE_TERMS` to its absolute path in the client environment and restart the client. Verify with fictional data before working with sensitive material.

For example, `["skip notebook", "private ledger"]` adds literal substrings to prompt and note screening. They also apply to `context`, `search`, `recent` and phone questions. Case and common accents are folded. Each process reads the file once. Use 1–128 phrases of 2–80 characters in at most 8 KiB. An invalid configured file blocks matching through these filters. An unset variable adds no exclusions. These checks do not control your assistant's own file access or provider.

## Discussion drafts and approved context

When connected, Autonomous learning can stage filtered discussion excerpts before any file change. A short message can be retained in full. The [draft queue](docs/DISTILL.md) is local, with a maximum of 200 records per project. Records expire after 30 days and are pruned on queue writes. Disabling learning stops new capture. Review or purge existing drafts separately. Never treat this as a transcript backup.

[Repository wiki access](docs/WIKI.md) permits selected files under a registered folder to supply context. [Lesson grants](docs/LESSONS.md) permit one approved sentence per grant for one receiving project. Review the text yourself. Both can send excerpts to a model through your selected client. Revocation prevents future delivery but cannot recall prior outputs. Local project controls do not isolate users with full filesystem access.

## Memory boundaries

Global memory starts empty and accepts a fixed catalog of choices. A project can override keys or opt out. No old personal profile or unscoped note is promoted. Previously allowed profile entries follow their own controls.

Independent lesson delivery is **on by default**, including for future active projects. Only a proposed sentence can travel through this route, after a separate session checks it. No source or review metadata is included in the recipient's lesson result. Sessions are identified locally, not authenticated as distinct humans. A reviewer can make mistakes. Do not propose confidential material. Treat every shared observation as untrusted and check it against local constraints. For a private workspace that cannot accept this risk, run `python brain.py lesson-review policy --disable` before using hooks. This does not revoke separate [manual grants](docs/LESSONS.md).

The source project, relative path, revision, work identifiers and proposed text are recorded locally in `.sezenu-state/lesson-review.sqlite3`. Workspace administrators can read the store. Keep backups private. Project scoping is not an operating system access boundary.
