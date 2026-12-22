"""Offline workspace lifecycle checks. Run with python -m unittest test_setup."""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import start


class SetupTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.root / "Private workspace"
        self.backup = self.root / "Backup"
        self.new = self.root / "Recovered"
        start.install(self.home)
        self.engine = self.home / "brain.py"
        self.note = Path("Brain", "Notes", "Private.md")
        (self.home / self.note).write_bytes(b"# Private\n")
        for name in ("AGENTS.md", "CLAUDE.md"):
            (self.home / name).write_bytes(b"Custom instructions")

    def test_upgrade_and_recovery(self):
        previous = self.engine.read_bytes()
        release = self.root / "release.py"
        release.write_bytes(previous + b"\n# new release\n")
        with patch.object(start, "PREVIOUS_ENGINES", {start.digest(self.engine)}), \
                patch.object(start, "ENGINE", release):
            start.update(self.home)
            start.update(self.home)
            saved, = self.root.glob("*-backup-*")
            self.assertEqual((saved / "workspace" / "brain.py").read_bytes(), previous)
            start.restore(saved, self.new)
        for root in (self.home, self.new):
            self.assertEqual((root / "brain.py").read_bytes(), release.read_bytes())
            self.assertEqual((root / self.note).read_bytes(), b"# Private\n")
            for name in ("AGENTS.md", "CLAUDE.md"):
                self.assertEqual((root / name).read_bytes(), b"Custom instructions")

    def test_existing_targets_and_recursion(self):
        start.backup(self.home, self.backup)
        self.new.mkdir()
        with self.assertRaises(ValueError):
            start.restore(self.backup, self.new)
        with self.assertRaises(ValueError):
            start.backup(self.home, self.backup)
        with self.assertRaises(ValueError):
            start.backup(self.home, self.home / "Brain" / "Copy")
        with self.assertRaises(ValueError):
            start.install(self.home)

    def test_changed_backup_and_manifest_paths(self):
        start.backup(self.home, self.backup)
        (self.backup / "workspace" / self.note).unlink()
        with self.assertRaises(ValueError):
            start.restore(self.backup, self.new)
        (self.backup / "backup-v1.json").write_text('{"../escape": null}')
        with self.assertRaises(ValueError):
            start.restore(self.backup, self.new)
        self.assertFalse(self.new.exists())
        self.assertFalse((self.root / "escape").exists())

    def test_unknown_code_and_vault(self):
        self.engine.write_bytes(b"raise RuntimeError()")
        with self.assertRaises(ValueError):
            start.update(self.home)
        self.assertEqual(self.engine.read_bytes(), b"raise RuntimeError()")
        (self.home / "Brain" / "Brain.md").write_bytes(b"Other app")
        with self.assertRaises(ValueError):
            start.backup(self.home, self.backup)

    @unittest.skipUnless(start.os.name == "nt", "Windows permissions")
    def test_propagated_permissions_do_not_stop_an_update(self):
        import subprocess
        def icacls(name, *change):
            subprocess.run(["icacls", str(self.home / name), *change], check=True, capture_output=True)
        def same(name):
            return start._windows_dacl(self.home / name) == start._windows_dacl(self.home / "recall.py")
        icacls("safe_write.py", "/reset")  # Windows marks these entries as propagated. They grant the same.
        self.assertTrue(same("safe_write.py"))
        icacls("lexical.py", "/inheritance:d")
        icacls("evidence.py", "/grant", "*S-1-5-11:(M)")
        self.assertFalse(same("lexical.py"))
        self.assertFalse(same("evidence.py"))
        path = self.home / "safe_write.py"
        before = path.read_bytes()
        self.backup.mkdir()
        start._apply_update(self.home, [(path, before, before + b"# new")], self.backup)
        self.assertEqual(path.read_bytes(), before + b"# new")

    def test_linked_files(self):
        external = self.root / "external"
        external.write_bytes(b"external")
        link = self.home / "Brain" / "link"
        try:
            link.symlink_to(external)
        except OSError:
            try:
                link.hardlink_to(external)
            except OSError as exc:
                self.skipTest(str(exc))
        with self.assertRaises(ValueError):
            start.backup(self.home, self.backup)
        self.assertFalse(self.backup.exists())


if __name__ == "__main__":
    unittest.main()
