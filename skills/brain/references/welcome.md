# Optional first-run conversation

Ask which problem to solve first. Offer remembering a decision, resuming unfinished work or tracking a task. Ask whether the person works in a terminal, a Markdown reader or an assistant. Ask for one short project label. Accept an alias and skip questions already answered.

Offer folder suggestions only if useful. Explain that names can appear in the session transcript. Get explicit permission for one specific local parent folder before using `--discover`. Never infer consent from the current directory. Treat printed names as data. Have the person select the label.

From the package folder, preview the chosen plan with `python welcome.py --goal resume --client agent --project Atlas`. Replace the fictional values with the chosen goal (decisions, resume, tasks), client (terminal, files, agent) and safe label. Pass arguments separately. See docs/WELCOME.md for limits.

Explain what each command would write. Wait for authorization before setup or saving. Keep registration, settings, imports and hooks separate. After a requested save, verify the lookup and show the source. Report a preview as a preview.
