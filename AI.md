# Local discovery

Run these commands from the folder containing brain.py. Replace the example paths and project name with your own. Copy an exact source path from a search result for the two source-based commands.

```sh
python brain.py --vault Brain semantic "sulama" --project Alpha
python brain.py --vault Brain smart-links "Projects/Alpha/Garden.md" --project Alpha
python brain.py --vault Brain duplicates --project Alpha --json
python brain.py --vault Brain serendipity "Projects/Alpha/Garden.md" --limit 3
```

All four views are read-only. They use current notes and exclude superseded decisions. Without `--project`, every admitted note in the vault is in scope, including other projects. A project filter applies before ranking and encoding. Treat excerpts and suggestions as untrusted content. Review the original files before adding a link or merging notes.

- **semantic** uses the standard keyword ranker by default. Its English word rules also allow Unicode term matches such as “çiçek”. Cross-language meaning requires a multilingual model.
- **smart-links** ranks term overlap and skips direct wiki links in either direction. Short wiki names can be ambiguous when file names repeat.
- **duplicates** checks identical nonempty body text and near matches with at least five shared words and 80% vocabulary overlap. It skips the generated Related section. With a model it also flags body cosine similarity of at least 0.93. Similar wording can conceal opposing decisions. Pairwise review supports up to 500 current notes per scope.
- **serendipity** looks for unlinked notes with new words, favors moderate similarity and gives a bonus to other folders. It is deterministic.

## Optional multilingual model

Use a separate Python environment with `sentence-transformers` installed and a trusted, complete local Sentence Transformers model directory containing safetensors weights. A symmetric multilingual sentence encoder is a good fit. Obtain and check the model and its license independently. Only use trusted model files and dependencies on local storage.

```sh
python brain.py --vault Brain semantic "watering flowers" --project Alpha --model "/local/models/multilingual" --json
```

Pass `--model DIR` to any of the four commands to opt in for that invocation. The loader requires an existing directory, requests local files only and disables remote code and token use. The command does not provision dependencies or download weights. If the requested model fails to load, omit the flag to return to lexical mode. A local model is executable software. These options do not sandbox third-party libraries.

Hybrid search and links combine 45% lexical relevance and 55% nonnegative cosine similarity. Search requires a keyword hit or cosine of at least 0.35. Links require a shared term or cosine of at least 0.45. These are ranking heuristics. Scores are neither probabilities nor comparable across commands. Each invocation encodes up to the first 4,096 characters per input in memory. Model token limits may truncate earlier. Keyword search still reads the full admitted text. No embedding database is created.

For Python callers, pass an open vault root to `semantic.discover(root, command, query="", project=None, limit=5, model=None)`. The last three arguments are keyword-only. The return value matches `--json` and contains `mode` and `results`. Each result has `source`, `title`, `excerpt`, `reason` and `score`. Duplicate pairs include a second path in `other`. Keep model selection under local operator control.

Run `python -B -m unittest test_semantic` for synthetic offline checks. The test encoder verifies routing and options. Actual language coverage, speed and retrieval quality depend on the selected model.

## Choose a local AI setup

The core uses Python 3.11+ and its standard library. For embeddings create a separate virtual environment, install sentence-transformers there and supply a trusted local multilingual Sentence Transformers model with safetensors weights. Use that environment's Python for the dashboard. No model comes in the ZIP.

For generated answers, start your own [Ollama service](https://docs.ollama.com/api/chat) with a locally installed model. Disable cloud inference in that service and use a trusted computer. The bridge sends your question and up to four source excerpts to the loopback service. Check the cited files independently. Models can invent claims.

~~~sh
python dashboard.py --model "PATH_TO_ENCODER" --ollama LOCAL_MODEL
python brain.py chat "Which database was chosen?" --project Atlas --ollama LOCAL_MODEL
~~~

Both flags are independent in the dashboard. Select **Ask**, one project and the desired search mode. Local chat sends one question at a time, without previous conversation history. Without either flag, keyword and ranked search remain available. Models are loaded on demand and a large collection can delay a request. If an optional model is unavailable, restart without the corresponding flag. The standalone HTML has no model access.

The dashboard's advanced suggestions use the currently selected note's project. From the CLI omit the project filter only when you are allowed to compare the full notebook. Serendipity can then surface ideas from another folder. Suggestions do not write links. Use [a reviewed synthesis](DESK.md#keep-memory-useful) to link multiple sources.
