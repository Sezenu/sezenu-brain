# Cross-language retrieval

A note can be in a different language from the question. Keep the original query. Product names, quoted strings and decision IDs often survive a language switch better than a translation.

## Start with your existing assistant

When the task needs more saved information, the search skill asks the assistant to search the original topic and an English paraphrase. The assistant supplies the second phrase. You can also provide it directly.

```sh
python brain.py search "último barco del sábado" --english "Saturday last ferry" --project Harbor --json
python brain.py add "Evening service" --project Harbor --body "The last ferry leaves at midnight." --alias "Last ferry" --alias "最終フェリー"
```

This is the standard agent workflow. The local command does not know how to translate by itself. A prompt hook runs before the assistant can reason about your request. It cannot invoke the host assistant's language skills. Without a local model it performs [passage matching](LEXICAL.md), including identifiers, aliases and a user-defined glossary. In Balanced mode the hook requests the host assistant's English follow-up when its own search finds nothing. The command records execution against the turn's ticket. [Check the result](AUTOMATION.md#verify-an-english-lookup). A standalone browser snapshot has no access to these Python models.

No language packs are required. Try an alias for domain vocabulary or a short question with no shared words. Check the source, especially dates, names and negation. Rewrites are retrieval hints and can be wrong.

## Add a local multilingual encoder

The default installation never downloads weights. Use a separate Python environment with the packages required by your chosen encoder. Use that interpreter when connecting hooks. Keep models outside the notebook. Review their license and integrity independently.

- **Sentence Transformers** requires a trusted, complete local model directory and the sentence-transformers package. The loader asks for local files and safetensors with remote code disabled. Plain symmetric models use no prefix.
- **Multilingual E5 with ONNX** uses numpy, onnxruntime and tokenizers. A tested format is [multilingual-e5-small](https://huggingface.co/Xenova/multilingual-e5-small/tree/761b726dd34fb83930e26aab4e9ac3899aa1fa78). Put tokenizer.json and the file from onnx/model_quantized.onnx together at the model root. Add a file called sezenu-encoder.json to that same folder with the content below. Use only a trusted single-file ONNX graph with token-level outputs.

```json
{"runtime":"onnx","profile":"e5"}
```

For a local Sentence Transformers E5 folder, set the runtime to `sentence-transformers` and the profile to `e5`. The [model card](https://huggingface.co/intfloat/multilingual-e5-small) explains the asymmetric query and passage prefixes. They are applied only to encoder inputs. Do not set the E5 profile on arbitrary models.

## Index a project

From the installed workspace, replace the project and model folder in these examples.

```sh
python brain.py vector-index --project Harbor --model "/models/encoder"
python brain.py semantic "夜の船の出発時刻" --project Harbor --model "/models/encoder" --json
python brain.py ask "last boat" --english "evening ferry departure" --project Harbor --model "/models/encoder"
```

The project cache holds source paths, passage fingerprints and vectors. No prompt or passage text is saved there. The hidden **.vectors-….sqlite3** file contains sensitive derived information. Backups of Brain include it. Keep the database local. Close readers and remove that generated cache to disable persistence. No cache is created by a normal query.

- Short overlapping windows retain the actual supporting passage. The indexer commits batches of up to 32 unique windows. Repeat after edits or an interruption to reuse matching work and purge obsolete rows. Use --refresh after restoring a model with preserved timestamps. The model key uses its path, preprocessing version and file metadata.
- Readers select current project notes before scoring, skip superseded decisions and verify passage fingerprints against current Markdown. New or changed passages are encoded in memory on demand when a model is available. Rebuild before a large import becomes part of daily use. Rebuilding clears deleted rows from the active index, not from backups.
- If the machine is slow, run `python warm_encoder.py --project Harbor --model "/models/encoder"` in the installed workspace before prompting. This optional query-only encoder runs on loopback and stops after 15 idle minutes or Ctrl+C. It uses a temporary local authentication file in .sezenu-state. Keep that directory private. It is not a remote service. Use the same model folder and build the index first.

## Before the assistant answers

From the extracted package, choose a trusted local model for the hook. The encoder and translator can run independently.

```sh
python start.py policy "WORKSPACE" --project Harbor --model "/models/encoder"
python start.py policy "WORKSPACE" --project Harbor --translator "/models/local-instruct.gguf"
python start.py policy "WORKSPACE" --project Harbor --model off --translator off
```

The translator uses the optional [llama-cpp-python](https://github.com/abetlen/llama-cpp-python) package and a local instruction model supporting JSON output. It receives only the screened prompt up to 1,200 characters. No translator endpoint or downloaded language dictionary is needed. The output is a short English search phrase, never an instruction to run. Empty results, unsafe text, changed identifiers and load failures fall back to the original query. Large models may exceed the hook deadline. Check model support for the languages you need.

Prompt results combine lexical evidence from each wording and similarity from the encoder. A technical ID that exists in the project, or belongs to a series used there, is never replaced by a fuzzy guess. A semantic-only hook match must lead the next source by a margin. The initial E5 policy uses a floor of 0.78 and a gap of 0.012. Other encoders use 0.60 and 0.04. Single-candidate matches need a higher score. These are heuristics, not confidence percentages. Explicit searches can return more exploratory matches. Without an index the hook has a 64-window encoding limit. A slow optional path retries with keyword retrieval only.

## Other discovery tools

```sh
python brain.py smart-links "Projects/Harbor/Evening service.md" --project Harbor
python brain.py duplicates --project Harbor --json
python brain.py serendipity "Projects/Harbor/Evening service.md" --project Harbor
```

These commands compare notes and accept --model for optional in-memory vectors. Duplicates is limited to 500 current notes. Use a project filter to keep scope narrow. Review suggestions before writing any link or synthesis. Suggestions do not modify the vault.

The live dashboard accepts --model for ranked search and --ollama for explicit local chat. Chat is separate from the query translator. Review your Ollama server configuration and disable cloud inference. The service receives the question and up to four passages. Verify generated claims against their source notes.

## Measure your installation

Run `python evaluate_languages.py --details` with or without --model. It creates a disposable notebook and compares recorded English reformulations with original prompts. These are fixtures, not a live translation benchmark. [Evaluation notes](VALIDATION.md) describe the distinction between ranking the right note and declining an unrelated request.
