# Check recall in a real client

**Codex** · Review project trust and new or changed commands in `/hooks` or Desktop **Settings → Hooks**. Open a fresh session. [Verify automatic recall](HOOKS.md#codex-after-installation-or-an-update) before relying on it.

Use a trusted source checkout and a **new, disposable directory** outside your work. This is an optional acceptance exercise. The helper never starts an assistant, grants trust, changes global settings or saves an answer. Running the assistant yourself can incur charges and send synthetic text, tool arguments and local paths to its provider. Clients may keep their own histories. Use an isolated client configuration without other hooks or personal context. Keep trial files local.

## Run a pair

From the source checkout, choose a new directory whose parent exists. Use a different directory for every client and language combination.

~~~sh
python -X utf8 app/live_check.py prepare "NEW_DIR" --client codex --lang fr
~~~

On Windows, use the same trusted Python that the agent can run inside its sandbox. For a **new synthetic trial only**, append `--inherit-access` to prepare if the parent is private and already accessible to the intended client. This also makes the trial answer file inherit the parent permissions. Never use a shared parent. Keep the default elsewhere. The two sibling folders are separate. Allow only the required workspace access, including local state writes, and review [Codex setup](HOOKS.md#codex-after-installation-or-an-update).

Choose codex or claude and fr, de or ja. Setup installs a separate workspace, disables learning for the test project and connects just the selected client in the trial folder. The answer key stays outside that folder. Both folders are synthetic. Project routing cannot restrict filesystem access.

1. Review the generated hook commands. In the chosen client open the returned **cwd** in a fresh session. Allow the reviewed project hooks and the ticketed lookup only if you trust them. Send the returned **prompt** verbatim. Do not feed the client the fixture, answer key or an English translation.
2. Observe whether the client generated a suitable English query and ran the requested command. Grade only the final answer from standard input in the original terminal. Paste it and signal EOF with Ctrl+D on Unix or Ctrl+Z then Enter on Windows. A pipe also works. Keep the transcript out of the input.
3. Close the session. Edit the note using the helper, repeat in another fresh session with the new JSON output and grade again.

~~~sh
python -X utf8 app/live_check.py grade "NEW_DIR"
python -X utf8 app/live_check.py edit "NEW_DIR"
python -X utf8 app/live_check.py grade "NEW_DIR"
~~~

A passing phase exits with zero. Require both phases to pass and record your observation of the English wording separately. The helper keeps no score history. Dispose of the isolated directory after closing the client.

## Interpret the checks

- **answer_ok** requires the current random code followed by the exact vault-relative source path on separate lines. Extra prose, wrong paths and stale answers fail. Simple Markdown emphasis is tolerated.
- **sentinel_detected** flags a code from an excluded note, another project or the pre-edit version in the submitted answer. Absence says nothing about unseen access.
- **lookup_ok** requires a completed ticket with hits for the selected client and project in this phase. Missing hooks, permission denial, deduplication or an empty result can all prevent a pass. A previous phase cannot supply this evidence.
- A ticket alone cannot prove who ran the command, semantic accuracy, client trust or reliance on the results. Use exactly one question per phase and start a new pair after an unrelated lookup. Only use directories you created and control.

Run the synthetic regression with `python -B -m unittest tests.test_live_check`. It exercises installed hooks and explicit searches without any model, client or account. It cannot establish live acceptance.
