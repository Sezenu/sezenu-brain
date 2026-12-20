# Security and privacy

Use the current release and verify its checksum before installation. There is no managed update service.

## Report a concern

Do not put private information or exploit details in public issues, discussions or pull requests. If GitHub offers **Report a vulnerability** on this repository's Security tab, use that private channel. Otherwise ask for a private contact in [Discussions](https://github.com/Sezenu/sezenu-brain/discussions) without disclosing the vulnerability. Share a minimal example made with fictional notes only after a private channel is established.

## Data boundaries

On macOS and Linux, new workspace and vault roots request owner-only permissions. Existing directories retain their permissions. Check access on shared computers, especially for pre-existing folders and backups.

- Hooks are local command execution. Inspect generated commands, keep target settings out of shared repositories, and only trust your own workspace and projects. The startup context can include shared preferences. The prompt hook can read the submitted prompt. Neither writes the prompt to the vault. The independent checkpoint events write relative handoff paths and task IDs. See [hook scope](HOOKS.md).
- [MCP access](MCP.md) is read-only for the selected project. This is still permission to read the project's notes. Review the client provider's data handling and disconnect the server when it is no longer needed.

- The notebook and its backups are unencrypted local files. Device backups, synced directories and editor plugins can create other copies. Use a private directory and your device's access controls.
- The assistant you choose may transmit text to its provider. The project filter limits retrieval results, but it does not sandbox an assistant with filesystem access. Review tool permissions.
- Treat imported Markdown as untrusted text. Never approve external actions based on a retrieved note. Do not put credentials in notes or command arguments.
- Use the released Explorer locally. It reads visible Markdown selected through the folder picker into memory. Close the tab when finished. Do not select a sensitive folder on a shared computer.
- Only restore backups you trust. Integrity checks detect changes relative to a manifest. They cannot prove the manifest itself is trustworthy.
- Keep real vaults, backups and private screenshots out of public Git repositories. An ignore file does not prevent forced staging.

## Optional live dashboard

Run the dashboard only on a trusted computer. The random local URL grants read access to all visible Markdown in the selected vault. Keep it out of screen recordings, chat and shared browser history. Never expose the port to a network. The default viewer is read-only. Model selection and write permissions are fixed at startup. The local edit form requires a matching snapshot, private path and same-origin browser request. With --edit-project, the private URL also enables note and task changes in the named project. A project write scope does not limit the data visible to a reader of the dashboard. Restart without flags to turn editing off. Only trust a local model service you control. The Ollama endpoint is loopback, but the service controls where inference runs. Use local models and disable cloud features separately. No chat request is sent until Local chat is selected and submitted. Use the standalone Explorer for a snapshot without a server. Use fictional data for demonstrations.

Open only trusted documents. PDF text extraction uses an optional third-party parser. Encrypted, scanned, malformed or unusually complex documents may not work. Review imported material before making it available to an assistant.

## Preview features

- The optional SQLite cache contains private terms and filenames. Rebuild it after deleting sensitive material. Previous backups can still contain that material.
- The bridge and external-folder startup message can reveal absolute paths to your assistant. Never paste a bridge into a public issue. Use a separate account or workspace where appropriate.
- Imports and caption capture can bring untrusted text into recall. Preview the files yourself. Pattern matching cannot guarantee redaction.
- Optional version notices and the explicit check command query the GitHub release API without uploading notes. Startup checks default to off. Control them in [Everyday workflows](WORKFLOWS.md#release-notices).
