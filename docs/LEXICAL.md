# Local lexical retrieval

Search uses the notes the caller has already selected. It contacts no service and does not change the notes. Only prompts use an [index](#the-word-index). Results contain a score relative to this query and pool, the original note and its highest-scoring passage. Equal scores preserve input order.

The matcher folds Unicode case, accents and dash variants, and reads ı, ł, ø and đ as i, l, o and d. It splits compounds at punctuation and keeps issue IDs such as `OPS-72` and 12-character hexadecimal task IDs intact. A full ID requires an exact match in the title, aliases, task ID or body when that ID or its series exists in the project. Otherwise it does not block other matches, so UTF-8 or SHA-256 can appear in a question. Numbers of three or more digits are search terms. A shorter number is none, but beside the same word it decides between notes: "lab 4" ranks Lab 4 up and Lab 5 down. A date in words, such as "3 December" or "3 de diciembre", or written as 3.12.2026, is read as 2026-12-03 when a note has that day. Without a year the latest one counts. Month names are known in about 25 languages. Several IDs request any of them. A family prefix such as `OPS-` can also find `OPS-72`.

## The notes that a prompt brings

Nobody asked for these, so they must be unlikely to match by chance.

- Two words are one when their common beginning has at least four letters and covers half of the longer one. "Printers" finds "printer", in any language that changes the end of a word. A typing slip is repaired only when nothing else matched.
- A note is scored in passages of 900 characters. A word counts by how few notes hold it, and three times in a title or an alias.
- A note needs two words of the subject. One is enough when the note holds at least half of the words of the prompt, or when that word is a name with a number, such as `build-1228`, or a product's own spelling that only this note has.
- Words that belong to any request, such as "short", "first", "explain" or "list", are no subject, in 28 languages. Neither is an ending of up to four letters behind an apostrophe, as in "Atlas'taki". They still count for the order.
- Everyday words of 28 languages count little. In a prompt of more than eight different words, so do words of software such as "build" or "component", because they usually describe the code on the screen.
- The best note must reach about two words that hardly any other note holds, and more for a long prompt. Otherwise nothing is shown.
- Up to three notes are shown. One of them can be a newer note on the same subject.

Languages that change the beginning or the inside of a word gain nothing from the first rule. The English lookup helps there.

## The word index

Reading every note at every prompt takes time. The prompt hook therefore keeps the words of the notes in `.sezenu-state/words.sqlite3` and reads only files whose size or date changed. Your Markdown files stay the source: the index only says which notes to open.

- It holds titles, aliases, single words with their counts, days and small numbers of the notes that passed screening. It holds no sentences, but someone who can read it can tell what a note is about. It is as private as the notes.
- A withheld note leaves its path, kind and date there, a keyed hash of the note it replaces, and no title or word. It is checked again when its file, the note it is a copy of or a rule changes.
- A note that is shown is read from its file at that moment and screened again. When that fails, the next best note takes its place and its words leave the index.
- It is made again when a rule, the glossary or the program changed. An update does this at once. Otherwise the next prompts do: with more than 256 new notes a prompt answers from the files as before and then spends a few seconds on the index. To make it in one go, run `python -I -B word_index.py` in the workspace. A session start reads the notes itself as long as more than 64 are new.
- Two clients with different `SEZENU_PRIVATE_TERMS` cannot share it. The one that came later keeps it for a day, and the other reads the files.
- When it is damaged, locked or missing, the hook reads the notes as before. You can delete the file at any time.
- `forget` removes a note from it. The words of a file you delete by hand go at the next prompt in its project. Backups leave it out.

Lookups, `search`, MCP, prompts with an issue ID and prompts of more than 1,500 characters read the notes without it. Without it a prompt also searches only the first four million characters of a project. The [optional index](WORKFLOWS.md) of `brain.py index` is a separate file.

## Search you ask for

Short conversational requests in the default query language are filtered. In 27 more languages the everyday words of a prompt, such as articles, question words, "please" and small numbers, are no search terms. The list is chosen by the language that most of these words belong to, so "die" stays a topic in English. Other scripts can be searched directly. When spellings differ, the matcher can use a shared stem or a single edit, including a transposition. These are heuristics. They can confuse related words and cannot translate text. Japanese and Chinese text is indexed as character pairs, and Latin words inside it are found. Thai is not segmented.

Strict mode favors nearby evidence. A rare standalone term can qualify. A match that covers every term of the prompt qualifies. Otherwise it needs a minimum weight, which grows with the length of the prompt, because a long one shares more words by chance. Rare words weigh more. Words in one passage or its heading count fully, words spread over the rest of the note count half, and less in a long note. A prompt is reduced to at most 24 matched terms, the rarest first. Pasted text needs four of them in one passage. Repeating a term in one note cannot increase its frequency score.

## Add aliases to one note

Aliases are the words you would ask with later. They decide most: a note in one language and a question in another share few words, and the title rarely holds them all. Your assistant is asked to give two to four with every note, choice and handoff it saves, through `--alias`. A note saved without them is kept, and the output names the command that adds them:

~~~sh
python brain.py alias --project "Field Notes" --source "Projects/Field Notes/Storage.md" --alias "where are the old photos"
~~~

Only that line of the file changes, and the note keeps its date. For a note in `Owner/` or `Notes/` leave `--project` out. Short and specific phrases work best. A phrase that fits many notes helps none. By hand, place a line in the Markdown body.

    Aliases: night beacon | North Star | 北極星

Notes from before version 3.3, and Markdown you brought along, have none. Tell your assistant "Add search words to my old notes." It lists them with `--missing`, writes the phrases and adds them with `--from`. `python brain.py doctor` shows how many are left.

~~~sh
python brain.py alias --project "Field Notes" --missing
python brain.py alias --project "Field Notes" --from words.json
~~~

The file holds `{"Projects/Field Notes/Storage.md": ["where are the old photos", "photo backup"]}`. A note that cannot be changed is named and the rest are still done.

The matcher also recognizes a simple leading frontmatter block with an inline list or dash list under `aliases`. It treats those words as title text and excludes the metadata from quoted passages. It does not parse general YAML.

## Add an optional vault glossary

Create a UTF-8 file at `Brain/glossary.json`. Each row lists equivalent spellings, words or phrases. Any language is welcome.

~~~json
{
  "groups": [
    ["lighthouse", "phare", "灯台"],
    ["polar star", "Polaris", "北極星"]
  ]
}
~~~

Use a distinct first term per group and avoid overlapping groups. The longest phrase wins. The first row wins if a spelling occurs twice. An alias can contain up to 24 tokens and 80 printable characters. Each row takes 2 to 24 entries. IDs are excluded. Only the first 256 rows are considered. Invalid rows are ignored. A malformed file, file over 64 KiB, linked path or multiply linked file disables glossary expansion.

The Python helper `aliases(text, root=vault_path)` returns up to 12 alternatives in glossary order, excluding terms already present. It reads only the vault glossary. Changes take effect on the next call.

## Search limits

Ranking considers the first 16,000 query characters, up to 5,000 notes in input order and the first 65,536 body characters per note. It stops adding notes once the total reaches four million characters. Exact terms anywhere in the query window qualify. Approximate matching focuses on the first and last 80 distinct terms. Passage windows overlap and contain at most 205 characters of whitespace-normalized prose. For a note without prose the title is used. Only the supplied pool is searched. The caller remains responsible for privacy, eligibility and output budgets.
