# What has been checked

Each entry describes its own release. 3.0 removed several features that older entries measured, with their scripts and guides.

## 3.4.0

The prompt hook asks for two words of the subject, and it keeps the words of the notes between prompts.

**Questions nobody had tuned for.** An assistant that did not know the search wrote 80 questions over the English notes of one real notebook, in another language, and 200 messages that need no note: 120 in that language and 10 in each of eight others. The notes have search words that other assistants wrote earlier. Old and new code ran on the same notes once, after the rules were final. The lookup used the real command with an English phrase that the assistant wrote with each question.

| Set | 3.3.0 | 3.4.0 |
| --- | --- | --- |
| Right note, hook alone | 44 of 80 | 43 of 80 |
| Right note, hook and lookup | 74 of 80 | 74 of 80 |
| Unrelated note, same language, each message in its own project | 19 of 120 | 8 of 120 |
| Unrelated note, same language, all in the project with 950 notes | 32 of 120 | 15 of 120 |
| Unrelated note, eight other languages | 2 of 80 | 0 of 80 |
| Further notes beside or instead of the right one, both kinds of question | 125 | 115 |

Two earlier sets of this kind, 180 questions and 270 messages, were first measured and then used for tuning. The first measurement of the second set was worse than the table: 46 right notes against 47, and 25 unrelated ones of 150 against 34. The reason was that the language of long messages was often not recognized. The eight other languages had few notes to match by chance, because all notes are in two languages.

**Older sets**, used for tuning in this or an earlier version. Only the one expected note counts here, so the numbers are lower than in the entry for 3.3.0.

| Set | Right note, 3.3.0 and now | Unrelated note, 3.3.0 and now |
| --- | --- | --- |
| Invented notes, open and further questions | 228 and 224 of 398 | 65 and 65 of 322 |
| Changed decisions | 106 and 107 of 120 | not measured |
| Last questions | 47 and 46 of 80 | 5 and 4 of 80 |
| Invented notes, same language | 55 and 55 of 89 | 6 and 6 of 80 |
| English notes, search words on every note | 57 and 55 of 81 | 10 and 3 of 80 |

Most unrelated notes that remain in the invented sets name the right person or place and lack the answer.

**The word index** gave the same notes, passages, order and scores as reading all notes for 2,146 questions over 18 projects. Tests plant private notes, mark notes and originals of copies private later, change a file without changing its size or date, change a rule, remove notes and projects, damage and lock the index and interrupt its construction.

A separate read-only review tried to break the index with invented notes. It found no withheld text in any output and 12 faults. Among them: words of a copy stayed in the file after its original was marked private, as did those of a project whose name changed only in case, a warning of two opposite decisions was lost, some damage never healed, and building it for 2,000 notes took longer than a prompt may. All were fixed or, in two cases, described in [the guide](LEXICAL.md#the-word-index), and the review's own scripts were run again. Of 400 randomly damaged files every one was usable again within three prompts.

**Times** on one Windows computer with Python 3.14, versions in turn, eight prompts and four starts each:

| | 3.3.0 | 3.4.0 |
| --- | --- | --- |
| Prompt, project with 950 notes | 1.34 s | 0.73 s |
| Prompt, hub with 15 projects and 1,200 notes | 1.83 s | 0.82 s |
| Session start, same project | 1.39 s | 0.88 s |
| Session start, hub | 1.24 s | 1.09 s |

About 0.1 seconds of each is starting Python. Making the index for all 1,200 notes took 9 seconds. Without an index and without earlier screening the first prompt took 7.4 seconds in the large project, before 6.1, and the second 0.75. An invented project of 2,000 long notes shows the cost of starting from nothing. In both versions the first two prompts ran out of time and brought no note. Then eight prompts took about 5 seconds each while the index grew, before 2.5, and every later one 0.7 to 0.8.

The complete suite ran with a real process for every command: 423 tests, 2 of them skipped on Windows. The package was installed in an empty folder, backed up and restored, and it updated a 3.3.0 workspace with unchanged notes. Both hooks then brought the right note and no private one.

The further word lists were not reviewed by native speakers. No live client session, native Linux or macOS run is claimed for this version.

## 3.3.0

The prompt hook got a new way to choose notes. It was designed on the public set of invented notes from the 3.2.0 entry and its further question sets, all in one language that is not English, and then checked on questions written afterwards.

**Questions nobody had tuned for.** An assistant that did not know the search wrote 89 questions over invented notes that no earlier question had used, 81 over the English notes of one real notebook, asked in another language, and 80 messages that need no note. Other assistants wrote search words for the notes without seeing the questions, first for 353 of about 1,170 notes, the 81 among them, then for all. The rules were not tuned on these questions. A review afterwards led to fixes, and all numbers here come from a repeat with the fixed code. It changed one answer in these sets.

| Set | Right note, hook alone | Hook and lookup | Unrelated note when none is needed |
| --- | --- | --- | --- |
| Invented notes, same language | 55 of 89 | not measured | 6 of 80 |
| English notes, no search words | 11 of 81 | 66 of 81 | 2 of 80 |
| English notes, search words on 353 notes | 62 of 81 | 74 of 81 | 8 of 80 |
| English notes, search words on every note | 55 of 81 | 69 of 81 | 10 of 80 |

The last row is what to expect after old notes got their words. With words on every note the neighbours of a note compete for the same question, so fewer come first. A second reader corrected 61 of the 1,171 lists, mostly one wrong phrase each. Assistants that write many at once make such mistakes, so let another one read them.

Without search words the new choice brings fewer right notes there than an earlier state of this version, 11 against 19, because one or two shared names no longer suffice. The lookup found the others. The assistant wrote both questions and search words, so a person may use other words than either.

**Older sets.** The first two and the changed decisions were used for tuning. The last set was measured with several states of this version and not used to choose between them.

| Set | Right note, hook alone, before in 3.2.0 | Unrelated note, before in 3.2.0 |
| --- | --- | --- |
| Open questions | 92 of 149, before 78 | 25 of 108, before 77 |
| Further questions | 102 of 160, before 97 | 20 of 160, before 74 |
| Last questions | 51 of 80, before 56 | 5 of 80, before 32 |
| Changed decisions | 106 of 120, before 66 | not measured |

Hook and lookup together found 129 of the 149 open questions, before 126. Of the 120 questions about a changed decision 8 brought only the old one.

Times on one Windows computer: the prompt hook took a median of 1.76 seconds in a project with about 930 notes, before 2.92, and 0.98 in a small project, before 0.99. Versions ran in turn, eight times each, while other programs were busy. A hub that reads 14 projects with about 1,200 notes took 2.15.

Old and new screening were compared on 1,196 real files. Four notes that had been withheld without need became readable and none became hidden. A separate read-only review with invented notes then found 14 faults in the new rules, among them passphrases of plain words, a PIN column and copies in project sync that would have been let through. The privacy faults were fixed and have tests. One difference in ranking was accepted and is described above. Each new expression was timed on long runs of one repeated character or word.

A second read-only review, of the hub, the search words, file reading and ranking, used invented notes and found no note that reached a project it should not. It found 12 faults. Among them: search words renewed the date of an undated note, a newer decision was left out for lack of room in scripts of two bytes per letter, and ranking could take 25 seconds in an extreme notebook, now 3.6. They were fixed and the main ones have tests.

The developer suite ran with real processes on Windows with Python 3.12: 393 tests, 2 skipped, none failed.

One brain for several repositories was set up once from start to finish in a disposable client folder, for Claude Code and Codex. The Claude Code start hook was then run by hand in each folder. Each of two linked repositories got its own note and the shared preference, an unlinked folder got nothing, and no file was added to any of them. 1,171 notes got their search words in 35 seconds and kept their dates.

The package was tried on one Windows computer in a disposable folder: a fresh install, an update from 3.2.0 that left the notes unchanged, a repeated update that changed nothing, and a backup restored into a new folder.

The word lists in other languages were not reviewed by native speakers. No live client session, native Linux or macOS run is claimed for this version.

## 3.2.0

A public set of 700 invented notes and 400 spoken-style questions, in one language that is not English, comes with an open and a closed part. The search was tuned on the 257 open questions and on the older questions below. The 143 closed ones were used once, at the end. There the prompt hook delivered the right note for 43 of 89 questions, against 32 with 3.1.0. An unrelated note came with 40 of 54 prompts that need none, against 41, which is still high. One rule for short prompts was corrected after that run. On the older questions over the notes of one real notebook, the hook and the lookup together reached 91 of 112 notes, against 83, and prompts that need no note brought one 11 times out of 62, against 23. These older questions had been used for tuning before. Notes and questions there are in different languages, so the hook alone finds few of them. Hook times with 700 notes did not change.

Old and new screening withheld the same notes among 659 real and 700 invented ones. Invented values were used for the new spellings. The marks in other languages were not reviewed by native speakers.

Project sync: two fictional vaults exchanged notes and task state through a disposable Git repository on Windows. Tests with an in-memory journal covered competing writers, a lost acknowledgement, an interrupted file replacement, private records, scope, provenance, retirement and conflict resolution. Separate Cloud checks confirmed retrieval and a return handoff in a private integration. These checks do not establish automatic hook delivery by a Cloud host or guarantee delivery after a workspace is discarded.

The developer suite ran with real processes on Windows with Python 3.12: 352 tests, 2 skipped, none failed. The release package installed a fresh workspace, updated one built from the 3.1.0 tag and updated a copy of a real one with 3,229 files. Every note stayed identical. In the first two the installed hooks found a decision from a long prompt and kept a note with a private tag in another language and a note with a password out.

No live client session, native Linux or macOS run is claimed for this version. Screening is a heuristic, checked only on the examples in the tests.

## 3.1.0

Private notes of one real notebook, about 440 files, served as the test material on one Windows computer. Questions in the owner's language, which is not English, were written by an assistant that did not know the search. It also wrote the English phrases, so no live translation is measured. Two sets were used for tuning. On a third set, used once after the rule was fixed, the right note reached the assistant for 27 of 38 questions, against 16 in 3.0.0. The hook alone delivered it for 10, against 11: the gain comes from asking for the lookup, which costs a tool call. Corrections after a review brought the same set to 28, which is no longer an independent result.

Sixteen live Claude Code 2.1.354 turns with this change ran seven lookups for eight questions about past work and none for eight ordinary requests, such as small talk, a translation or a general programming question. The eighth question carried no request, which was corrected afterwards. One person's notes and one model took part.

Old and new code delivered the same text for 230 prompts and helper starts before the lookup rule changed, with withheld notes planted beside the right ones. On 2,985 real files the new screening withheld one more, which carried `remote_allowed: false`. Median processor time per prompt fell from 1.9 to 0.95 seconds with 331 project notes and from 0.9 to 0.55 in a small project, eight prompts each.

Sharing between projects was tried on a copy of the same notebook, with the titles of every project shared. For 16 questions whose answer lay in another project, written by the assistant that designed the feature, a lookup named the right note for 14. For 14 questions without an answer in any project it named none. Of 289 English phrases that real lookups had used before, 8 got a pointer, each on the subject. A rule that let a single matching word count was dropped after the first run. Reading the other projects took about half a second per lookup. With neither setting in use, 119 prompts, session starts and helper starts gave the same text as before the feature. No live client session used a group or a shared title yet.

The developer suite ran with real processes on Windows with Python 3.12: 335 tests, 2 skipped, none failed. The release package updated a fresh 3.0.0 workspace and a copy of the real one. Every note stayed identical and the installed hooks answered.

No live Codex session, native Linux or macOS run is claimed for this version. Screening is a heuristic, checked only on the examples in the tests.

## 3.0.0

Windows checks with Python 3.12 ran the developer suite twice, the second time with real processes: each run had 304 tests, 2 skipped, none failed. The release package installed a fresh disposable workspace and updated one built from the 2.5.1 tag. In both, local hook events and commands saved a quoted choice about the owner, marked as cut from inside its sentence, showed it at the next start as a note that quotes the owner, listed it with `known` and removed it with `forget`.

Five live Claude Code 2.1.354 sessions on one Windows computer used an updated copy of a real workspace. One session saved a correction with the exact words for every project. Later sessions in other projects answered from notes about the owner and named their source, and one previewed and removed the correction on request. One person and one model took part, so this shows that the parts work together, not how often an assistant remembers to save.

The other checks are synthetic events with fictional notes. No live Codex session, native Linux or macOS run is claimed for this version. That Codex sends hooks as documented and MCP clients of either protocol era were not checked against the real programs. Screening, the quote check and pasted-text removal are heuristics, checked only on the examples in the tests.

## 2.5.1

One change in the updater, checked on Windows with Python 3.14. The release package updated disposable 2.4.1 and 2.5.0 workspaces, one of them with propagated folder permissions. The developer suite ran once with real processes. The results for 2.5.0 below apply to this version.

## 2.5.0

Windows checks with Python 3.14 ran the developer suite, once with real processes. The release package updated a disposable 2.4.1 workspace and installed a fresh one. An update was stopped at several points and repeated.

A fictional set of 43 answerable and 16 unanswerable questions in five languages ran against 187 notes. The note that answers a question reached the assistant in 40 cases, against 29 in 2.4.1. An unrelated note appeared in 3 of the 16 other cases, against 2. The English phrases were supplied by the author of the questions, so read these as direction and not as a benchmark. Session starts were timed on one computer: with 20 notes the median fell from 1.2 to 0.7 seconds. With 1,000 notes a start took 2.3 seconds and delivered notes in 4 of 4 runs. The earlier version reached its time limit and delivered none.

These are local synthetic events. No live assistant client, native Linux or macOS run is claimed for this version. Screening is a heuristic, checked only on the examples in the tests.

## 2.4.1

Windows checks with Python 3.14 ran the developer suite, generated credentials for each tested shape, fictional requests in several languages and local hook events. A disposable 2.4.0 workspace was updated with the release package and a fresh one was installed. Both ran their installed hooks.

These are local synthetic events. No live assistant client, native Linux or macOS run is claimed for this version. The language and screening rules are heuristics, checked only on the examples in the tests.

## 2.4.0

Disposable Windows workspaces exercised startup preferences, local overrides, opt-out, project-only context and a reviewed lesson delivered to another project. The check submitted local hook events with different work IDs, verified a pending lesson did not reach a reader, then checked both direct matching and a supplied English follow-up after review. Editing the source suppressed the observation. The graph check exercised returning to All projects.

These are synthetic events and explicit review commands. The checks do not prove that a live assistant will propose or evaluate every lesson, that identities are independent people, or that every phrase is anonymous. No native Linux or macOS validation for this version.

## 2.3.0

Windows checks use a disposable installation, fictional project folders and local hook payloads. The session exercise submits a discussion without a file edit or clean end event, starts another session, recovers the draft by work ID and explicitly publishes it. A second case checks opt-out through session end. A two-project case verifies that wiki and lesson excerpts arrive within the prompt budget and disappear after unlinking or revoking access.

These are local worker and CLI checks. They cannot establish client delivery, the quality of every summary, accurate recall in every language or complete detection of sensitive content. Earlier live results below apply to their stated versions.

## 2.2.0

On Windows, fresh Claude Code sessions used a fictional non-English question with an English decision. Both the initial and edited trials returned the current random code and exact path, and recorded a completed lookup with hits. Synthetic startup checks kept the target out of the initial context. The trial used scoped client settings and a restricted command tool. The live prompt was a separate translation of the fixture. An earlier trial included the answer at startup and is excluded from this result. No real notebook content was sent.

Codex CLI 0.179.0 on Windows completed a separate live pair. A non-English question triggered a ticketed English search, returning the expected code and source. After editing the note and updating the runtime, a fresh process returned the new code and source without the stale or unrelated markers. Project trust and approval of the eight exact generated definitions were scoped to the test processes. The test used a standalone CLI, a sandbox-accessible Python 3.14 interpreter, inherited access in a disposable folder and workspace-write access to the test workspace. No permanent approval was added. The ledger and answer establish execution and correctness, not exclusive reliance on the lookup.

Earlier trials failed with an untrusted project, unavailable nested Windows sandbox provisioning, an inaccessible interpreter and restrictive replacement file permissions. The updater now stages blank Windows files with destination inheritance and stops on different custom permissions. A configured connection alone does not guarantee that commands can run. Codex Desktop, other clients, Linux and macOS still need separate checks. Reproduce the trial.

## 2.1.0

The Windows synthetic replay used 39 questions with supplied English phrases. The expected note ranked first in 30 of 32 positive cases. Four unrelated cases produced zero false injections. Three ambiguous cases had no single target. One rewrite was rejected and no response exceeded the output budget. The question set changed, so earlier scores are not directly comparable.

The client trial simulated both handoff directions, including a changed source and an interrupted edit. Both directions returned current context and an explicit resume on both passes. No stale, private or wrong-project sentinel appeared. These checks do not verify live client delivery, delegation, trust settings or translation quality. Native macOS and Linux execution for this release remains unverified.

## 2.0.1

Synthetic checks cover single-line summaries, Markdown credential labels, continuation lines, private metadata, protected records and retrieval past the first 65,536 characters. These checks establish behavior on fixtures. Partial projections do not guarantee semantic completeness or reliable detection of every secret.

## 2.0.0

Windows fixture checks covered legacy upgrade, seven installed skills and twenty guides for each client, nested routes, rule changes, engine selection, changed documents, archive opt-outs, exact search, MCP scope and restore. The offline viewer loaded a synthetic 2,242-note graph in Chromium. It showed 500 nodes at once. A 1.5.0 upgrade retained existing project notes and client hook files. A second update was a no-op.

Archive checks measure file integrity and source retrieval. They do not establish that every historical decision is still true. The derived library index withholds some documents and limits extracted text. The hook selects references. Actual agent use of a suggested skill, multi-client trust, large mixed-language production archives and native macOS behavior require separate checks.

## 1.5.0

The Linux Python 3.11 container ran 51 targeted tests with networking disabled. Windows checks covered private drafts, opt-outs during cache errors, scoped review claims, interrupted approval, per-session attribution, budget behavior, missed searches and maintenance. Tests used disposable projects.

In a Windows trial a synthetic writer event staged a short preference, then closed. A separate live Claude Code session was asked to review outstanding work and given corroboration of the preference. It used a startup grant, claimed the draft, approved the statement and produced one Markdown note. The daily allowance dropped from three claims to two. No dashboard action was performed. This exercises the independent session path. It does not demonstrate spontaneous delegation in every client or confer tamper-proof reviewer identity.

Live Codex delegation and macOS are unverified for this build. The maintenance cycle was exercised directly, not by waiting overnight. No service was installed. Context units are an estimate of emitted memory output. Performance counters depend on actual feedback and are not a general answer-quality benchmark.

## 1.0 development snapshot

A fresh Claude Code session in a disposable Windows workspace received a non-English question about the first thirty seconds of a video. An earlier storyboard handoff held a random decision code. A newer unrelated invoice handoff competed for context. The initial attempt failed on a negative purpose clause. After adjusting the guard, the assistant searched in English, returned the earlier code and identified the instruction to shorten the introduction. CLI settings restricted the trial to the local project and Bash lookup. No live Codex acceptance is claimed for that build.

A 40-case local replay with 18 synthetic English notes requested English follow-ups on 24 cases, down from 31 in 0.11. With fixed English phrases on the first 20, all ten single-language and ten mixed cases returned their expected note first. This does not measure translation quality. On the separate 39-case multilingual set, 30 of 32 labeled examples ranked first. A ceramics paraphrase missed and a French rewrite omitted a written quantity. Zero of four unrelated cases injected a result. No two-record or byte limit overflow occurred.

Windows and an isolated Linux Python 3.11 environment exercised hooks, work IDs, conflicts, adapter processes, device exchange and review behavior with synthetic projects. The five generated MCP commands completed a protocol handshake. The Pi command invoked the local search engine. Chromium displayed a gap, a recorded hook and a candidate that could be approved. No live acceptance in the six additional clients, on macOS, with a real device sync provider or under sustained concurrent load. These environments still need separate verification.

## 0.11.0 local preview

On Windows, live Claude Code and Codex CLI runs used a fictional flight question and English notes. Both produced an English lookup and returned SQLite with the seeded decision code. Claude Code used restricted Bash. Codex used a temporary trusted project with a reviewed hook trust override for that run. The inherited-access install only worked under a parent accessible to the sandbox. A private temporary parent still denied access. These trials do not confirm default client permissions, authentication or generalized translation accuracy.

A local Chromium review loaded a synthetic source, hid an opted-out message and saved just one of two candidates. Targeted tests covered immutable SQLite, JSONL fallback, worker exclusions, directory changes, current IDs, repeated imports, conflicts and command quoting. A disposable 0.10.0 workspace upgraded and reconnected its legacy Windows Codex hooks. Live macOS and Linux behavior remains unverified.

## 0.10.0 local preview

The original isolated Balanced replay covered 39 synthetic questions across 14 language labels and eight English notes. Supplied English phrases are fixed. Of 32 labeled matches, 31 placed the target first. A ceramics paraphrase missed the pottery note. None of four unrelated queries returned notes. Three ambiguous prompts were exercised without a single expected answer. No response exceeded the two-record or 1,050-byte limit. These fixtures measure retrieval with supplied rewrites, not live translation quality.

On Windows the project dashboard rendered a synthetic search in headless Chromium and accepted a mode change. Both generated client commands completed an isolated lookup after upgrading a temporary 0.9.2 workspace with an existing ledger. Focused checks included identifier drift, conflict priority, graph scope, diversity, detail reads, retry limits and suppression. Live Claude Code and Codex delivery, macOS and Linux remain unverified for this preview.

## 0.9.2 local preview

On Windows, 15 isolated lookup and automation tests passed. A temporary 0.9.1 installation with an existing ledger upgraded successfully. Both generated client commands completed a synthetic ticketed lookup using a supplied English phrase.

A five-message replay used one routine test command, one English storage question, one non-English question and repeats of both questions. The 0.9.1 preview requested five English calls (4,302 UTF-8 bytes), Balanced one (836), Economy zero (0) and Thorough five (3,837). Counts include prompt context and trimmed search output only. Paths affect lengths. This small repetition-heavy fixture measures neither model tokens nor cost. No live assistant, macOS or Linux acceptance was performed.

## 0.9.1 local preview

The Windows exercise upgraded an isolated 0.9.0 workspace and executed the generated Codex and Claude Code command hooks with synthetic events. A non-English question triggered a ticket with no extra model installed in the workspace. A claim of completion triggered a retry. Running the returned argument vector with an English phrase found the correct Markdown source. The next Stop returned no continuation. The ledger showed one completed search per client.

Separate checks covered zero hits, wrong scope, verbatim copies, placeholder text, duplicate and superseded tickets, suppression and the one-retry limit. These checks establish local process behavior. They do not show that a live assistant generated an accurate translation or that a client trusted the installed hook.

## 0.9.0 local preview

The offline Linux check ran 39 scoped tests with 38 passes and one optional NumPy case skipped. The vector invalidation case passed separately on Windows. Tests use synthetic files, optional fake encoders for deterministic contract checks and a separate real-model exercise below.

The language fixture contains eight fictional English notes, twenty positive paraphrases across ten languages, four unrelated controls and three ambiguous requests. It also supplies separate English search phrases from an independent assistant without access to the notes. The fixture replays those phrases. It does not evaluate a live translation model.

On this small set, first-source hits were 1/20 with strict lexical recall, 19/20 after adding a supplied English phrase, 17/20 with indexed multilingual E5 and 20/20 with both. Unrelated requests that still returned a note were 0/4, 0/4, 1/4 and 2/4 respectively. Combined retrieval also returned results on all three ambiguous requests. Examine the source and ask a follow-up before making a decision. These examples do not establish universal accuracy.

Model check: multilingual-e5-small, quantized ONNX, local CPU. A synthetic 37-note project demonstrated a fresh 39-window cache, reuse without further document encoding, and a warm prompt hook retrieving evidence beyond the opening of an older note. A changed passage no longer returned the previous answer. Cold loading can exceed the hook timeout. No live assistant session, GGUF model or personal vault was used.

## 0.8.0 local preview

The isolated Linux package passed 21 focused checks with networking disabled. Windows setup verified a desktop shortcut pointing to the separate installed dashboard. A disposable 0.7.0 upgrade preserved a note and supported disconnecting and reconnecting the old client definitions. No existing client-wide configuration was activated.

The generated Windows commands for both clients returned a known decision for synthetic SessionStart and SubagentStart events under PowerShell and cmd.exe. Tests used disposable workspaces, not live AI sessions. They covered folder boundaries, session markers, work ID acknowledgements, no-memory behavior, role hints, approximate context budgets and mocked semantic ranking. The model was not downloaded. A successful configuration check cannot establish live trust or hook delivery.

## 0.7.0 local preview

- An upgrade from the local 0.6.0 package kept the test note and profile. Eighteen focused Linux checks passed in an offline Python 3.11 container. Windows regression fixtures covered interrupted publication and cooperating profile writers.
- The shared menu was exercised with theme changes, the project picker, keyboard selection and the entry dialog. On a 390 by 844 CSS pixel viewport the task board header measured 58 pixels and the first card started near 167 pixels. Native mobile operating systems and screen readers were not tested.

Windows checks covered cooperating profile writers, interrupted upgrades, conflicting saves, task input validation and structured dashboard results. Browser and Python parsing were compared on eight shared Markdown examples. Browser checks on sample data included the command palette, quick previews, focus mode, bookmarks, in-note search, Settings and the mobile task board. These checks do not establish compatibility with every browser shortcut or operating system.

## 0.6.0 local preview

- The staged Linux package passed 20 focused checks with networking disabled, including synthetic model routing, local connectors, optional tools, hooks and MCP. Several match the Windows checks below.
- An upgrade from the 0.5.0 local preview preserved a source and returned it through keyword discovery. A simulated startup injected an approved profile line for one project and omitted it for the other.
- A browser edit persisted in the temporary project. The browser exported a 36-note animated SVG from the fictional workspace. The only text in the downloaded SVG was the brand and count.

- A fresh temporary installation contained 20 skills per client. Browser inspection covered Brain Replay, creating a task, moving it to In progress and a lexical serendipity result. No active user profile was changed.
- Nineteen focused Windows tests passed across optional tools, local connector fixtures, setup, dashboard boundaries and clients. Inputs included a synthetic PPTX, a reviewed mobile file imported into a temporary vault, profile sharing and an isolated edit. The local encoder fixtures use synthetic vectors.
- Network extractors, OCR, Whisper, embeddings and generated answers have not been validated end to end with real external content or installed models. No public deployment, live Telegram, phone, proxy, browser extension installation, native Mac or real assistant session was used.

## 0.5.0 local preview

- The offline Python 3.11 Linux container passed 15 checks across dashboard access, dump preview, setup, client configuration, simulated hook events and MCP. The live browser view updated after another receipt without a page reload.
- Five local CLI fixtures passed on Windows with Python 3.12, from a script that is no longer shipped.
- The current decision and source were returned after replacing an older value. The original remained in history. An unseen topic returned no supported match. A second project's note stayed outside the search. A deleted source disappeared from indexed search. The index file can still contain old terms until rebuilt.
- A temporary 0.4.0 installation retained a saved note during an upgrade to 0.5.0. Tested a text PDF with pypdf, a synthetic DOCX text fixture, VTT with a public example URL and a reviewed three-line dump.
- In a browser, the standalone sample opened separately. The live dashboard loaded an isolated vault, found the saved SQLite passage and displayed an additional attributed handoff without a page reload.
- The animated header is an illustration. The terminal clips show selected CLI lines. Agent labels were supplied by the fixture. Real client handoffs, native macOS, the native capture window and GitHub rendering of this unpublished preview remain unverified.

## Earlier 0.4.0 evidence

This was a local 0.4.0 preview. The app does not require a cloud account for command-line use.

| Environment | Evidence | Remaining gap |
| --- | --- | --- |
| Windows, Python 3.12 | Local CLI, task moves, search after editing an indexed note, imports, receipts, configuration, simulated hook events and MCP protocol. The initial import check failed on a hidden Windows drive root. The corrected import and capture case passed separately. | Live assistant permissions and event delivery |
| Linux x86-64, Python 3.11 | Offline container with a read-only package. 15 focused checks covering workspace tools, client setup, updates, hook fixtures and MCP. Shell syntax checked for the launchers. | Desktop launch, Tk window, native distribution differences and the later in-place adoption path |
| macOS | Python entry point, shell launcher and manual instructions included. | Native execution, Finder and client approval flows |
| Browser | Opened the sample graph, inspected all four board columns, followed a task to its note, switched to Notebook and inspected the SVG cover. | Folder picker differences across browsers and mobile layouts |

## Migration evidence

A temporary workspace created with 0.3.0 retained a saved decision after upgrade. The new setup reported 12 skills for each client, connected a separate folder and returned the original note through an explicit bridge invocation. A simulated startup returned the saved decision and write instructions. Disconnect removed the matching settings. No real client account or personal notebook was used.

A separate synthetic Obsidian folder on Windows retained its original note after in-place adoption. Preview left it unchanged, a second adoption refused to replace Brain.md, and search found the original note. Opt-in notice behavior was checked with a simulated newer release. No update was installed.

## Check it on your device

1. Use the playground and review the generated hooks.
2. Open the connected folder in a fresh client session. Ask for the saved decision and open task. Check whether the client delivered startup context before manual retrieval.
3. Save a new fictional decision and open the Markdown source. Switch clients and ask for the reason in a fresh session. A manual search proves the file is present, not that a hook ran.
4. Disconnect and confirm the project settings match your previous configuration.

For a local source check use `python -B -m unittest discover` in the package. The tests use disposable fixtures. Report problems using [fictional data](../SUPPORT.md).
