# Security and privacy

Use the current release and verify its checksum before installation. There is no managed update service.

## Report a concern

Do not put private information or exploit details in public issues, discussions or pull requests. If GitHub offers **Report a vulnerability** on this repository's Security tab, use that private channel. Otherwise ask for a private contact in [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) without disclosing the vulnerability. Share a minimal example made with fictional notes only after a private channel is established.

## Data boundaries

On macOS and Linux, new workspace and vault roots request owner-only permissions. Existing directories retain their permissions. Check access on shared computers, especially for pre-existing folders and backups.

- Hooks are local command execution. Inspect generated commands, keep target settings out of shared repositories, and only trust your own workspace and projects. The startup context can include confirmed global defaults and project overrides. The prompt hook can read the submitted prompt. The independent checkpoint events write relative handoff paths and task IDs. See [hook scope](docs/HOOKS.md).
- [MCP access](docs/MCP.md) is read-only unless the server starts with `--write`. Reading is still permission to read the selected project's notes and the notes in `Owner/`. With `--write` a client can add agent notes to the projects you listed. Review the client provider's data handling and disconnect the server when it is no longer needed.

- The notebook and its backups are unencrypted local files. Device backups, synced directories and editor plugins can create other copies. Use a private directory and your device's access controls.
- Projects read their own notes only, unless you [group them or share titles](docs/WORKSPACES.md#share-notes-between-projects). A group shares screened notes. Shared titles put note paths into other projects' sessions, not text. An assistant can then open such a note by naming its project, as it can without them.
- The assistant you choose may transmit text to its provider. The project filter limits retrieval results, but it does not sandbox an assistant with filesystem access. Review tool permissions.
- Treat imported Markdown as untrusted text. Never approve external actions based on a retrieved note. Do not put credentials in notes or command arguments.
- Only restore backups you trust. Integrity checks detect changes relative to a manifest. They cannot prove the manifest itself is trustworthy.
- Keep real vaults, backups and private screenshots out of public Git repositories. An ignore file does not prevent forced staging.

## Optional project replication

[Project sync](docs/PROJECT-SYNC.md) gives every reader of the selected private GitHub repository access to shared revisions. Its branch is not an access boundary. This includes previous versions, even after retirement. Do not make a connected repository public. Never put secrets or private material in a shared project. The built-in filters cannot recognize arbitrary private prose. Trust the repository's writers as you would someone able to edit your local project files. Replication preserves labels and checks the local journal prefix, but cannot authenticate a claimed author on a new machine. A disabled connection keeps its cache. Treat it like the notebook.

## Who said a note

`quotes the owner` is a label for the reader, not proof. Sezenu sets it when a `--quote` is one run of words in a prompt typed in the same session, and marks with "…" a quote cut from inside a sentence. A full stop or a line break before a lowercase letter does not end a sentence. Case, accents and punctuation are not compared, so a question can be quoted as a statement. Text written without spaces between words, such as Chinese or Japanese, cannot be checked as a quote. Only the quote is checked. The agent writes the text around it and chooses which words to quote, so read the quote itself. Label-like text is removed from what an agent saves, and from an agent's note where its title or passage is delivered. `read` prints the note text as it is. Text you paste without a marked block counts as typed. A Markdown file in `Brain/Owner/` with a `Said: owner` line counts too, because you may edit your own files. Any local process that can write that folder, or the state folder, can do the same. An agent with a shell is such a process: the label protects against mistaken and injected notes saved through Sezenu, not against a program that writes files.

Keyed hashes of three-word prompt runs are kept in `.sezenu-state` until the session ends. After 48 hours they are no longer used, and a later session start or prompt removes them. The key is in the same folder, so someone who can read it can test guesses against the hashes. A workspace backup made meanwhile holds both. `screened-*.json` holds keyed hashes of whole notes that passed screening, so that a prompt does not check every note again. A changed note or a changed rule is checked anew. `words.sqlite3` holds titles, aliases and single words of the notes that passed, without sentences, and only the path, kind and date of a withheld note, with a keyed hash of the note it replaces. It is not encrypted: protect it like the notes. A note is read from its file and screened again before it is shown. See [the word index](docs/LEXICAL.md#the-word-index). `Brain/Owner/` is read by every connected project. Keep in it only what all of them may see.

With `--builtin-memory import`, off by default, Sezenu reads Claude's auto memory files of one project and copies two types into notes. See [built-in memory](docs/BUILT-IN-MEMORY.md). Without it, built-in memory is not read.

`forget` removes a note with its index and ledger entries. Git history, synced copies, backups, provider transcripts and client memory files are not reached.

During a no-memory turn the hooks are silent and the session's work ID is refused. A save that you ask for without a work ID, and MCP `save_handoff` on a server started with `--write`, still write.

## Optional query translator

The optional query translator loads a local GGUF file in the hook process. It has no HTTP fallback. Obtain model files and dependencies from trusted sources. Input filters are heuristics across languages. Use [no-memory] before sensitive work, or disconnect the integration. The assistant can still share your prompts and selected context with its own provider.

## Credential screening

Prompts and the text that import and capture write are screened for secret keywords, known credential prefixes and long runs of 32 or more path or base64 characters. This is a heuristic and not a secret scanner. Never put secrets in prompts or notes.

Saved notes follow a narrower rule. This is deliberate, so that ordinary sentences about tokens or passwords are recalled. Hooks, `recall-detail` and MCP leave a note out for these.

- A value after a secret word: anything after a colon or an equals sign, a word of six or more characters with a digit, or a single word after `is` or `was` that ends the sentence, is quoted or has a digit.
- The same with a short remark or a number after the word, as in `Password (guest): …` or `Password 2: …`, after a shared label such as `user/pass:`, or with the sign or the space written as a code, such as `%3D`, `\u003d` or `&nbsp;`.
- A setting such as `clientSecret`, `PGPASSWORD`, `SECRET_KEY` or `DB_PASS` with a value, or a table with such a column. Also PHP `define`, SQL `IDENTIFIED BY`, an XML element with CDATA and the `sig=` of a signed storage link.
- A key or token shape, a private key block, a URL with a password or a long unexplained run. A labeled commit or checksum passes.
- A password on a command line. The program must start a line or follow a shell separator, a prompt sign, a label ending in a colon, a quote, a backtick, a path, `sudo`, `env`, an assignment or `exec` with a container name. Port mappings are not read as passwords. The recognized forms are `sshpass -p`, the attached `-p` of MySQL and MariaDB clients, `-p` of `docker`, `podman`, `az` and `mongosh` logins and tools, `redis-cli -a`, `curl -u name:value`, `-P` of `sqlcmd`, `bcp` and `zip`, `ldapsearch -w`, `7z -p`, `openssl ... pass:` and the npm setting `_auth=`. A variable, a mask or a stand-in such as `<password>` or `your-password` passes.
- A wallet recovery phrase: a label such as "recovery phrase" or "seed words", in several languages, followed by 12 plain words of 3 to 8 letters, or of 1 to 8 characters in Chinese, Japanese and Korean. Also a numbered list of exactly 12, 15, 18, 21 or 24 single lowercase words of 3 to 8 letters, with or without a label.
- A table row whose first cell names a secret and whose next cell looks like its value: a digit, mixed case or a symbol inside, or a plain word in Latin letters as the only other cell. After a word that also means a word or a code, the value needs a digit and six characters.
- One word alone on the line below a label or heading such as `## Password` or `Wi-Fi password:`. Below a word such as "token" or "API key" it needs a digit, mixed case or a symbol.
- A PIN with four to eight digits or a single value. A version or a commit after "pin" passes.
- A title that names secrets, for example "Passwords", or a heading such as "Credentials".
- A memory opt-out phrase or one of your private terms. "No memory" counts as a request of its own, not inside "no memory cliff".

Pictures and drawings embedded as base64 text are removed before a note is screened or delivered, so their letters neither hide the note nor reach an assistant.

A sentence such as "the token is rotated weekly" passes. So does a label with a mask such as `[REDACTED]` or `****`, a variable whose name says what it holds, such as `${DB_PASS}`, or a stand-in such as `<your-password>`, if nothing else follows on that line, the next line is a field, a heading or the end, and the next three lines hold no word that mixes letters and digits. A number of tokens with separators or a unit passes too. A remark such as `password: required` is still withheld, because a real password can look like that. These are not recognized: bank account and card numbers, a bare "password swordfish" without a digit or colon, "use swordfish as the password", "the password is set to swordfish", "the password was changed to swordfish" and a table row without a header. To restore the stricter behavior, add a word such as "token" to `SEZENU_PRIVATE_TERMS`. That also hides matching notes from `context`, `search` and `recent`. Saving a note prints why hooks will leave it out. `python brain.py doctor` counts such notes and `doctor --names` lists them. An installation that carried filters over from 2.0.1 keeps the stricter rule.

Prompts get the command line, recovery phrase and table rules too. These are not recognized: other programs and flags, a command in the middle of a sentence when its value is not a mix of six or more letters and digits, a command whose flags come from a script or an alias, a list without numbers or a label above it, a phrase from a word list with words shorter than 3 or longer than 8 letters in an alphabet, and a phrase with other text on its line and no colon or "is" after the label. A numbered list of exactly 12 single short words is left out as well, and so is a row such as a glossary entry that pairs a secret word with one plain word.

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

Open only trusted documents. PDF text extraction uses an optional third-party parser. Encrypted, scanned, malformed or unusually complex documents may not work. Review imported material before making it available to an assistant.

## Preview features

- The optional SQLite cache contains private terms and filenames. Rebuild it after deleting sensitive material. Previous backups can still contain that material.
- The bridge and external-folder startup message can reveal absolute paths to your assistant. Never paste a bridge into a public issue. Use a separate account or workspace where appropriate.
- Imports and caption capture can bring untrusted text into recall. Preview the files yourself. Pattern matching cannot guarantee redaction.
- Optional version notices and the explicit check command query the GitHub release API without uploading notes. Startup checks default to off. Control them in [Everyday workflows](docs/WORKFLOWS.md#release-notices).

## Recall metadata

Ticket metadata in the lookup ledger includes salted constraint fingerprints during lookup, output counters and passage fingerprints for deduplication. Treat all of this state as private. Explicit detail commands can expose note contents to the assistant. Respect opt-outs even if a local command is available.

## Session history

[Session Import](docs/SESSION-IMPORT.md) requires explicit local source folders. Use a private screen. Treat every candidate as untrusted. Scans may expose excerpts to the local terminal. A selected excerpt becomes a regular note accessible to subsequent assistant sessions.

Continuity records contain opaque work IDs, client labels, event times, statuses and saved source paths. They survive client exit. Ended sessions that never edited or saved are forgotten after 30 days. Recovery directories for configuration changes retain original files and can contain sensitive settings. Store them privately. A synchronized parent can replicate a hidden recovery directory. The automatic filters cannot guarantee removal of sensitive content. Backups of the Brain directory alone do not preserve machine-local state.

A workspace updated from 2.x can still hold review queues, discussion drafts, reviewed lessons and a personal profile: `.sezenu-state/auto-*.sqlite3`, `.sezenu-state/learning-*.sqlite3`, `.sezenu-state/review-*.sqlite3`, `.sezenu-state/lesson-review.sqlite3` and `Brain/.personal.json`. Nothing reads them now. The update does not delete your data. Remove them yourself when you no longer need them, with all clients closed.

## Local exclusions

Use `[no-memory]` for an explicit, language-independent opt-out. Never put secrets in a prompt. Language heuristics are incomplete and some natural-language filters changed in 2.1. The updater carries forward the two screening expressions from an official 2.0.1 installation as local data in .privacy-compat.json. Keep that file private. New workspace backups include it. Older backups made before the upgrade do not. Fresh installs use the current filters. Put any additional exclusions you depend on in a private JSON file outside your repositories. Set `SEZENU_PRIVATE_TERMS` to its absolute path in the client environment and restart the client. Verify with fictional data before working with sensitive material.

For example, `["skip notebook", "private ledger"]` adds literal substrings to prompt and note screening. They also apply to `context`, `search` and `recent`. Case and common accents are folded. Each process reads the file once. Use 1–128 phrases of 2–80 characters in at most 8 KiB. An invalid configured file blocks matching through these filters. An unset variable adds no exclusions. These checks do not control your assistant's own file access or provider.
