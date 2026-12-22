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
        file = self.home / "safe_write.py"
        original = file.read_bytes()
        file.unlink()
        self.assertEqual(care.main(["update", str(self.home)]), 1)
        self.assertIn("add safe_write.py", self.output.getvalue())
        self.assertNotIn("Synthetic text", self.output.getvalue())
        self.rejected("update", str(self.home), "--app")
        self.rejected("health", str(self.home), "--apply")
        self.assertFalse(file.exists())
        self.assertFalse(list(self.root.glob("*-backup-*")))
        self.assertEqual(care.main(["update", str(self.home), "--apply"]), 0)
        self.assertEqual(file.read_bytes(), original)
        backup, = self.root.glob("*-backup-*")
        self.assertEqual((backup / "workspace" / self.note).read_bytes(), b"# Synthetic text\n")

    def test_a_stopped_update_can_be_repeated(self):
        engine = self.home / "brain.py"
        older = b'VERSION = "0.0.1"\n<!-- sezenu-brain-v1 -->\n'
        engine.write_bytes(older)
        (self.home / "safe_write.py").unlink()
        class Killed(BaseException):
            pass
        publish = start._publish_new
        def stop(staged, path):
            publish(staged, path)
            raise Killed
        with patch.object(start, "PREVIOUS_ENGINES", {start._digest_bytes(older)}):
            # A killed process runs no rollback, so take that away as well.
            with patch.object(start, "_publish_new", stop), patch.object(start, "_rollback_file"), self.assertRaises(Killed):
                start.update(self.home)
            # The version changes last. Until then the same command still sees work to do.
            self.assertEqual(engine.read_bytes(), older)
            self.assertTrue((self.home / "safe_write.py").is_file())
            start.update(self.home)
        self.assertEqual(engine.read_bytes(), start.ENGINE.read_bytes())

    def test_missing_engine_names_the_saved_copy(self):
        import update
        saved = self.root / (self.home.name + "-backup-1") / "runtime-recovery/original"
        saved.mkdir(parents=True)
        (saved / "brain.py").write_bytes(b"earlier")
        (self.home / "brain.py").unlink()
        with self.assertRaisesRegex(ValueError, "interrupted update"):
            update.upgrade(self.home, None, True)

    def test_a_cleanup_error_does_not_fail_a_finished_update(self):
        (self.home / "safe_write.py").unlink()
        def busy(path, onexc=None, onerror=None, **_):
            error = PermissionError("busy")
            if onexc:
                onexc(start.os.unlink, path, error)
            elif onerror:
                onerror(start.os.unlink, path, (PermissionError, error, None))
            else:
                raise error
        with patch("shutil.rmtree", busy):
            start.update(self.home)
        self.assertTrue((self.home / "safe_write.py").is_file())

    def test_backup_accepts_busy_state_but_not_a_changed_note(self):
        state = self.home / ".sezenu-state"
        state.mkdir(exist_ok=True)
        counter, copy = state / "counter", start.copy_item
        def busy(source, target):
            if source.name == ".sezenu-state" and counter.stat().st_size < 3:
                counter.write_bytes(counter.read_bytes() + b"x")
            copy(source, target)
        counter.write_bytes(b"x")
        with patch.object(start, "copy_item", busy):
            start.backup(self.home, self.saved)
        self.assertEqual((self.saved / "workspace/.sezenu-state/counter").read_bytes(), counter.read_bytes())
        def edited(source, target):
            if source.name == "Brain":
                (self.home / self.note).write_bytes(b"# Changed meanwhile\n")
            copy(source, target)
        failed = self.root / "Failed copy"
        with patch.object(start, "copy_item", edited), self.assertRaisesRegex(ValueError, "connected AI sessions"):
            start.backup(self.home, failed)
        self.assertFalse(failed.exists())

    def test_compiled_files_are_used_only_while_they_match(self):
        import importlib.util
        import subprocess
        import sys
        compiled = Path(importlib.util.cache_from_source(str(self.home / "lexical.py")))
        with open(self.root / "log", "wb") as log:  # A redirected stream keeps this a real process.
            subprocess.run([sys.executable, "-I", "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import clients, pathlib;"
                            "clients.compile_runtime(pathlib.Path(sys.argv[2]))", str(Path(start.__file__).parent), str(self.home)],
                           check=True, stdout=log)
            self.assertTrue(compiled.is_file())
            (self.home / "lexical.py").write_text("CHANGED = 1\n", encoding="utf8")
            result = subprocess.run([sys.executable, "-I", "-B", "-c", "import sys; sys.path.insert(0, sys.argv[1]); import lexical;"
                                     "sys.exit(0 if lexical.CHANGED else 1)", str(self.home)], stdout=log)
        self.assertEqual(result.returncode, 0)

    @unittest.skipUnless(start.os.name == "nt", "Windows path limit")
    def test_backup_of_a_long_path(self):
        folder = self.home / "Brain/Notes" / ("deep " + "x" * 90)
        folder.mkdir()
        size = 250 - len(str(folder))
        if size < 10:
            self.skipTest("The temporary folder is already too deep.")
        (folder / ("n" * (size - 4) + ".md")).write_bytes(b"# Long\n")
        start.backup(self.home, self.saved)
        self.assertTrue((self.saved / "backup-v1.json").is_file())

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
