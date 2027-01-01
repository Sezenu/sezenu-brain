# Update an installed Sezenu Brain workspace

From the private folder containing the installed brain.py, update.py and bootstrap.py,
close any writers and run this command when you trust the official release and want to upgrade.

~~~sh
python -I -B update.py --apply
~~~

For a preview, run `python -I -B update.py` instead. Both commands contact GitHub for
the latest stable Sezenu/sezenu-brain release, its ZIP and its SHA-256 checksum.
The requests contain no notebook text. Preview prints the installed version, release tag
and archive digest. It runs no downloaded code and removes the temporary package.
Applying fetches the latest release again, so the version may change between runs.

The updater trusts your installed scripts and the official GitHub release account.
The checksums detect corruption but share the same source as the code. Use a private,
writable parent folder with room for the download and a full sibling backup.
Only a newer stable version with a matching package inventory and engine version can run.
The released start.py checks managed files for local edits and backs up the workspace
before replacing files. If it reports a customization, compare your edits with the release
before retrying. Keep backups private and verify a familiar decision after upgrading.

brain.py is replaced last, so you can repeat an interrupted update with the same command. If brain.py
itself is missing, the updater names the saved copy to put back. A failed backup removes its own
incomplete copy. Local state written by another open session does not stop a backup. A changed note
or setting still does.

Notes from before version 3.3 have no search words. The update prints how many, and your assistant can [add them](LEXICAL.md#add-aliases-to-one-note).

The update also moves hook entries of earlier releases to the current form. See [connections from earlier releases](HOOKS.md#connections-from-earlier-releases).

The update also reads your notes once for the [word index](LEXICAL.md#the-word-index), so that the first
prompt is not slow. With a thousand notes this takes about ten seconds.

If you use the optional index, run `python brain.py index` once after the update. Existing Libraries
collections keep their old search terms until you import them again.

If your installation lacks update.py, use the update command from a verified release
folder first, replacing the example path with your installed workspace.

~~~sh
python -I -B start.py update "/path/to/workspace"
~~~
