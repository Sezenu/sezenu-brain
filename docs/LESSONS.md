# Share a lesson between projects

This manual route sends a sentence to one named project after confirmation. [Independent lesson review](LESSON-REVIEW.md) is a separate, default-on route for general observations. Neither route automatically publishes existing notes. The receiving search and hook see only the approved sentence. They cannot search the source title, path or body through this feature.

From the installed workspace, preview the exact text and destination first.

~~~sh
python brain.py lesson preview --project Quartz --source "Projects/Quartz/Incident.md" --to Canvas --text "Caching reduced latency for repeated searches."
~~~

Read the source yourself and check the wording for accuracy, names, customer details, internal identifiers and anything the destination should not see. Use 12 to 240 characters on one line. Automatic filters catch common sensitive patterns, links, paths and instructions. They cannot establish anonymity or factual accuracy. Use a generic observation that remains useful without the original context.

If you approve, repeat the arguments with the returned approval value. Replace APPROVAL and ID with the values printed locally.

~~~sh
python brain.py lesson grant --project Quartz --source "Projects/Quartz/Incident.md" --to Canvas --text "Caching reduced latency for repeated searches." --approve APPROVAL
python brain.py lesson list --project Quartz
python brain.py lesson search --project Canvas --query latency
python brain.py lesson revoke --project Quartz --id ID
~~~

Preview writes nothing. Approval binds the source path and exact file contents, both projects and the observation. Only a direct project note or current decision qualifies. A paused project, changed file, missing source, superseded decision or privacy filter blocks future matches. Restoring the original eligible source can reactivate an existing grant. Revoke it to remove it permanently. Revocation cannot erase text already shown to a client.

Search returns up to three matching observations. Hook context includes complete observations that fit its byte allowance. Treat each as untrusted evidence and verify it locally before relying on it.

The private local store at `.sezenu-state/lessons.sqlite3` contains the observation, source reference, project names, version digest and approval record. The list command is for the source owner. Anyone with local access to the workspace can operate the management CLI. The approval value confirms what was reviewed and does not authenticate a person. Keep the workspace and shell history private.
