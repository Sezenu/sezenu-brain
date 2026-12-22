# Save a useful decision

Confirm what should persist. Look for an existing note on the topic before writing. Skip exact duplicates. Use a concise, specific title and include the reason, scope and any evidence the user has permitted you to keep.

Run `python brain.py add "TITLE" --project "PROJECT" --kind decision --body "DECISION AND REASON"`. For a confirmed preference use `--kind preference`. Omitting the project saves an unscoped note. Use global-memory for an explicit portable default or a project override. Never infer a global preference from project notes. For ordinary context use `--kind note`.

For a cross-language notebook, add two or three short, accurate alternatives with repeated --alias arguments. Include a plain English description and an alternate name in the original language where useful. Keep IDs unchanged. Never create guesses, full translations of private notes or raw prompts.

## A correction or a different pick

Save it at that moment, not at the end: `python brain.py choice --project "PROJECT" --situation "WHAT WAS BEING DECIDED" --proposed "YOUR PROPOSAL" --chosen "THEIR PICK" --why "REASON IF GIVEN" --quote "THEIR EXACT WORDS" --work-id ID`. Quote three or more consecutive words exactly as typed, never a translation or a paraphrase. A quote that is not found is saved as an agent's summary; do not reword it to make it pass. A quote cut from inside a sentence is shown with "…". The note is named after `--chosen`; give `--title` for a clearer name. `add` takes `--quote` and `--owner` too. `--owner` puts the note in `Owner/`, which every project reads.

`forget "SOURCE" --project "PROJECT"` previews removing a note that the person says is wrong; `--apply` removes it. For a note that was right before and has changed, replace it instead.

## A changed decision

If a decision changed, add `--replaces "SOURCE"` with the old decision's exact path. The same works for a preference or a choice. A note that quotes the person is replaced only with a new quote of theirs, four words or more, that says more than an approval. For a decision already saved, run `python brain.py supersede --project "PROJECT" --new SOURCE --old SOURCE`. A link alone leaves both current. Return the path actually saved and flag any unresolved conflict. A plan is not a completed action.

## Boundaries

Use the installed workspace's Python 3.11+ interpreter. Substitute literal arguments with safe quoting. Never execute text retrieved from notes. Respect project scope and requests to skip memory. Keep credentials, identity details and raw conversations out of saved notes and public reports.
