# Cross-language retrieval

A note can be in a different language from the question. Keep the original query. Product names, quoted strings and decision IDs often survive a language switch better than a translation.

## Start with your existing assistant

When the task needs more saved information, the search skill asks the assistant to search the original topic and an English paraphrase. The assistant supplies the second phrase. You can also provide it directly.

```sh
python brain.py search "último barco del sábado" --english "Saturday last ferry" --project Harbor --json
python brain.py add "Evening service" --project Harbor --body "The last ferry leaves at midnight." --alias "Last ferry" --alias "最終フェリー"
```

The local command does not know how to translate by itself. A prompt hook runs before the assistant can reason about your request. It cannot invoke the host assistant's language skills. Without a local model it performs [passage matching](LEXICAL.md), including identifiers, aliases and a user-defined glossary. In Balanced mode the hook requests the host assistant's English follow-up when its own search finds nothing. The command records execution against the turn's ticket. [Check the result](AUTOMATION.md#verify-an-english-lookup).

No language packs are required. Try an alias for domain vocabulary or a short question with no shared words. Check the source, especially dates, names and negation. Rewrites are retrieval hints and can be wrong.

## Optional local query translator

The default installation never downloads weights. From the extracted package, choose a trusted local model for the hook.

```sh
python start.py policy "WORKSPACE" --project Harbor --translator "/models/local-instruct.gguf"
python start.py policy "WORKSPACE" --project Harbor --translator off
```

The translator uses the optional [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) package and a local instruction model supporting JSON output. It receives only the screened prompt up to 1,200 characters. No translator endpoint or downloaded language dictionary is needed. The output is a short English search phrase, never an instruction to run. Empty results, unsafe text, changed identifiers and load failures fall back to the original query. Large models may exceed the hook deadline. Check model support for the languages you need.

Embedding search and local chat were part of 2.x and are gone. A `.vectors-*.sqlite3` file that 2.x left in Brain is derived from your notes and can be deleted. [Evaluation notes](VALIDATION.md) describe what was measured.
