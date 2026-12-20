"""Synthetic, offline checks for release-side maintenance."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import care
import start


class CareTests(unittest.TestCase):
    def setUp(self):
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.enterContext(redirect_stderr(StringIO()))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.root / "Sample workspace"
        self.saved = self.root / "Private copy"
        self.new = self.root / "Recovered"
        start.install(self.home)
        self.note = Path("Brain/Notes/Sample.md")
        (self.home / self.note).write_bytes(b"# Synthetic text\n")

    def rejected(self, *args):
        with self.assertRaises(SystemExit) as error:
            care.main(list(args))
        self.assertEqual(error.exception.code, 2)

    def test_health_and_update(self):
        self.assertEqual(care.main(["health", str(self.home)]), 0)
        file = self.home / "desk.py"
        original = file.read_bytes()
        file.unlink()
        self.assertEqual(care.main(["update", str(self.home)]), 1)
        self.assertIn("add desk.py", self.output.getvalue())
        self.assertNotIn("Synthetic text", self.output.getvalue())
        self.rejected("update", str(self.home), "--app")
        self.rejected("health", str(self.home), "--apply")
        self.assertFalse(file.exists())
        self.assertFalse(list(self.root.glob("*-backup-*")))
        self.assertEqual(care.main(["update", str(self.home), "--apply"]), 0)
        self.assertEqual(file.read_bytes(), original)
        backup, = self.root.glob("*-backup-*")
        self.assertEqual((backup / "workspace" / self.note).read_bytes(), b"# Synthetic text\n")

    def test_custom_runtime_stops_before_backup(self):
        runtime = self.home / "brain.py"
        runtime.write_bytes(b"raise RuntimeError()")
        self.rejected("update", str(self.home), "--apply")
        self.assertEqual(runtime.read_bytes(), b"raise RuntimeError()")
        self.assertFalse(list(self.root.glob("*-backup-*")))

    def test_recover_and_protect_existing_workspace(self):
        state = self.home / ".sezenu-state"
        state.mkdir(exist_ok=True)
        (state / "example").write_bytes(b"inactive")
        start.backup(self.home, self.saved)
        args = ["recover", str(self.saved), str(self.new)]
        self.assertEqual(care.main(args), 0)
        self.assertFalse(self.new.exists())
        for path in (self.home, self.saved / "nested", self.home / "Brain" / "nested"):
            self.rejected("recover", str(self.saved), str(path), "--apply")
        self.assertEqual(care.main([*args, "--apply"]), 0)
        self.assertEqual((self.new / self.note).read_bytes(), b"# Synthetic text\n")
        self.assertFalse((self.new / ".sezenu-state").exists())
        self.assertEqual((self.new / ".recovered-state/example").read_bytes(), b"inactive")
        self.rejected(*args, "--apply")

    def test_changed_backup_and_failed_copy(self):
        start.backup(self.home, self.saved)
        args = ["recover", str(self.saved), str(self.new), "--apply"]
        restore = start.restore

        def damaged(source, target):
            restore(source, target)
            (target / self.note).unlink()

        with patch.object(start, "restore", damaged):
            self.rejected(*args)
        (self.saved / "workspace" / self.note).unlink()
        self.rejected("recover", str(self.saved), str(self.root / "Other"), "--apply")
        self.assertFalse((self.root / "Other").exists())
