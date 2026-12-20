# Local release checks

Run from the source directory with Python 3.11 or later. No network, account, model, API key or installed client is needed.

```sh
python -B app/client_trial.py
python -B app/benchmark.py
# Source checkout only
python -B -m unittest -v tests.test_client_trial tests.test_benchmark
```

## Two-client continuity

Each direction gets a fresh temporary workspace. The runner calls the local hook worker with Codex and Claude event shapes in lexical mode. It interrupts a simulated edit with SessionEnd, checks for an outstanding gap, then saves and acknowledges one fictional harbor handoff for that work ID. In a fresh receiving session it checks startup context, explicitly resumes the writer's work ID, compares the returned text with the source and tries a no-memory prompt. It edits the source in place and repeats. A second project and a sensitive note contain distinct canaries.

Expect two current startup contexts, two explicit resumes, two source checks, one gap and one acknowledged recovery per direction. Expect zero stale results, private or wrong-project hits and no-memory context. The script performs the source checks locally as the fallback for a reviewer without delegation. No human or delegated review runs. The tests assert these counts.

**Live delivery stays unverified.** The runner injects events directly. It cannot establish installation, trust, actual event dispatch, assistant consumption or model behavior. Version fields stay null. For an optional live replication, use two already authorized, isolated test clients in a disposable project. Repeat the same sequence in both directions. Before asking for a lookup, check whether a fresh receiver can name the current beacon color and cite its source unaided. Then request an explicit resume and compare with the edited file. Record each action independently, including a skipped or unavailable reviewer. Keep unknown results unverified. Share only the platform, release, observed client versions, direction, aggregate counts and reproduction steps after review. Never share transcripts or workspace identifiers.

## Private recall

With no arguments the runner uses synthetic prompts covering short queries, written quantities, negation, similar route IDs, an older handoff, an unrelated question and an opt-out. For your own local replay, keep labels outside the repository and vault. Use a JSON array like this with exact vault-relative source strings from your project.

```json
[
  {"query":"Dernier tram à sept heures ?", "translation":"last tram at seven", "expected":"Projects/Atlas/Tram.md"},
  {"query":"Lunar geology?", "expected":null},
  {"query":"Beacon color?"}
]
```

```sh
python -B app/benchmark.py --workspace /local/workspace --project Atlas --cases /local/cases.json
```

The workspace must contain an initialized Brain directory. Only use trusted local inputs. The project and local glossary are read in place. Linked libraries are excluded. Lookup tickets and session state live in a separate temporary directory. This replay uses default Balanced lexical retrieval with a fresh session per case. Local path length can affect the space left for results.

- **original** measures the first response with follow-up requests left unanswered by design.
- **translation** replays only cases with a supplied English translation when the planner requests a lookup.
- **host_rewrite** uses the optional string field of that name. Supply only a rewrite actually observed locally. Provenance is self-reported. The runner never invokes a host or infers a rewrite from a translation. Both replay lanes keep initial results and append accepted lookup results. Compare matching cohorts only.
- **top1** and **top2** count hits among positive labels. Divide by positive for recall. A miss means the source was absent from the first two. False injections count negative labels with results. Unnecessary requests count requests on negatives or after the expected source was already present. Missed requests count positive initial misses without a request. Unanswered requests include rejected rewrites. These are label-based proxies.
- Omit expected for neutral counts. Use null for no match. Suppressed prompts never run a lookup and count toward negatives only when labeled null. Byte totals cover context and compact lookup output. The default budget is 350 units of three UTF-8 bytes per case, adjustable with --budget.

Review the printed counters locally. To write a fresh aggregate file, repeat the same command with `--reviewed --export /local/summary.json`. Existing files are refused. No upload occurs. Small cohorts can still reveal behavior. Review before sharing and keep case files, errors, prompts, hashes, note identifiers, paths and raw results private.
