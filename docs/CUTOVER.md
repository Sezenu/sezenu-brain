# Move one local connection

Run this from a trusted release with the same Python interpreter that generated
the hooks. Close the clients and editors first. This tool switches one local
hook file between two trusted, current Sezenu installations. Keep the old
installation available for rollback. It leaves notes, permissions in the
client, global hooks, route tables and other projects alone.

1. Check the destination installation and link the selected folder under the
   same project name. Use ordinary local directories with private access.
   Review the destination runtime, client policy and project permissions yourself.
2. Preview each client separately. Supply the actual global configuration
   directory for that client and repeat `--boundary` for nested repositories.
   This example uses fictional directories.

   ```sh
   python -B app/cutover.py --source old --destination new --target repos/atlas --client codex --config-home settings-a --boundary repos/atlas/inner
   python -B app/cutover.py --source old --destination new --target repos/atlas --client claude --config-home settings-b --boundary repos/atlas/inner
   ```

3. Keep the output private. It lists paths and project names. Each handler row
   shows event, group index and owner. Boundary rows show the folder, observed
   repository markers and mappings in source and destination order. Mapped
   descendants are listed automatically. Only explicitly supplied boundaries
   are checked on disk. No command is executed. A generated global bridge yields
   to the local connection. Unknown groups, encoded wrappers, duplicate
   generated handlers and inactive selected routes block the switch. If a
   separate bare command such as `lint` is known to be unrelated, review
   the executable yourself and repeat the preview with `--unrelated lint`.
   This declaration covers that exact simple command in both files. Never
   declare a wrapper or a memory provider unrelated.
4. Repeat the reviewed command with `--apply PLAN` using its plan digest.
   Save the rollback receipt privately. The destination's private
   `.sezenu-state/cutover-RECEIPT` holds the original bytes and may contain
   sensitive settings. Applying reformats local JSON. Review the result in
   the client before trusting it. Start a fresh session and confirm one edit
   produces one outstanding handoff in the intended project. Save it with the
   supplied work ID and check the source before moving another client.
5. To undo, repeat the same command with `--rollback RECEIPT` in place of
   `--apply PLAN`. A changed backup or changed local file stops restoration.
   Review intervening edits manually. An interrupted apply may leave a private
   backup, whose filename contains the receipt.

The inventory covers the two specified hook files and route registries.
Check inherited, managed and plugin hooks separately. Third-party definitions
cannot be migrated automatically. The tool neither scans the repository tree
nor establishes live client trust or execution. It compares bytes immediately
before atomic replacement. A concurrent writer can still race that final
operation. Keep exclusive access during the switch. File ACLs and metadata
are outside the byte restoration guarantee.

Run `python -B -m unittest tests.test_cutover` for the disposable two-project checks.
The tests exercise both client file formats and local worker behavior without
launching a client or reading personal settings.
