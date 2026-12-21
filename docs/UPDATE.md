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

If your installation lacks update.py, use the update command from a verified release
folder first, replacing the example path with your installed workspace.

~~~sh
python -I -B start.py update "/path/to/workspace"
~~~
