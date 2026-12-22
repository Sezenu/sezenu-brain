"""Offline regression checks for workspace writes and dashboard adapters."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import brain
import start


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))).resolve()
        self.saved = self.base / "backup"
        self.saved.mkdir()
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.root = brain.open_vault(self.base / "Brain", True)

    def test_interrupted_publish_restores_replacements_and_removes_new_files(self):
        old = self.base / "old"
        old.write_bytes(b"before")
        new = self.base / "nested" / "new"
        publish = start._publish_new

        def interrupt(staged, path):
            if path != new:
                return publish(staged, path)
            self.assertFalse(path.exists())
            self.assertEqual(staged.read_bytes(), b"complete")
            publish(staged, path)
            raise KeyboardInterrupt

        with patch.object(start, "_publish_new", interrupt), self.assertRaises(KeyboardInterrupt):
            start._apply_update(self.base, [(old, b"before", b"after"), (new, None, b"complete")], self.saved)
        self.assertEqual(old.read_bytes(), b"before")
        self.assertFalse(new.parent.exists())

    def test_racing_creator_keeps_even_identical_bytes(self):
        path = self.base / "new"
        publish = start._publish_new

        def race(staged, target):
            target.write_bytes(b"same")
            publish(staged, target)

        with patch.object(start, "_publish_new", race), self.assertRaises(FileExistsError):
            start._apply_update(self.base, [(path, None, b"same")], self.saved)
        self.assertEqual(path.read_bytes(), b"same")

    def test_rollback_preserves_edits(self):
        path = self.base / "new"
        publish = start._publish_new

        def edit(staged, target):
            publish(staged, target)
            target.write_bytes(b"custom")
            raise OSError("interrupted")

        with patch.object(start, "_publish_new", edit), self.assertRaises(OSError):
            start._apply_update(self.base, [(path, None, b"release")], self.saved)
        self.assertEqual(path.read_bytes(), b"custom")

    def test_changed_before_rename_is_restored_and_preflight_retained(self):
        path = self.base / "runtime.py"
        path.write_bytes(b"custom")
        with self.assertRaisesRegex(ValueError, "changed during update"):
            start._apply_update(self.base, [(path, b"old", b"new")], self.saved)
        self.assertEqual(path.read_bytes(), b"custom")
        snapshot = self.saved / "runtime-recovery" / "preflight" / path.name
        self.assertEqual(snapshot.read_bytes(), b"old")

    def test_save_in_publication_gap_preserves_both_versions(self):
        path = self.base / "runtime.py"
        path.write_bytes(b"old")
        publish = start._publish_new

        def race(staged, target):
            self.assertFalse(target.exists())
            target.write_bytes(b"competing")
            publish(staged, target)

        with patch.object(start, "_publish_new", race), self.assertRaises(FileExistsError):
            start._apply_update(self.base, [(path, b"old", b"new")], self.saved)
        self.assertEqual(path.read_bytes(), b"competing")
        original = self.saved / "runtime-recovery" / "original" / path.name
        self.assertEqual(original.read_bytes(), b"old")

    def test_save_during_rollback_is_restored(self):
        path = self.base / "runtime.py"
        path.write_bytes(b"old")
        publish = start._publish_new
        rename = Path.rename

        def interrupt(staged, target):
            publish(staged, target)
            if staged.name == "0":
                raise KeyboardInterrupt

        def race(source, target):
            if source == path and target.parent.name == "rollback":
                path.write_bytes(b"late save")
            return rename(source, target)

        with patch.object(start, "_publish_new", interrupt), patch.object(Path, "rename", race),                 self.assertRaises(KeyboardInterrupt):
            start._apply_update(self.base, [(path, b"old", b"new")], self.saved)
        self.assertEqual(path.read_bytes(), b"late save")
        original = self.saved / "runtime-recovery" / "original" / path.name
        self.assertEqual(original.read_bytes(), b"old")

    def test_failed_restore_leaves_original_and_displaced_file_in_backup(self):
        path = self.base / "runtime.py"
        path.write_bytes(b"old")
        publish = start._publish_new

        def interrupt(staged, target):
            if staged.name == "0":
                publish(staged, target)
                raise KeyboardInterrupt
            raise PermissionError("restore denied")

        with patch.object(start, "_publish_new", interrupt), self.assertRaises(KeyboardInterrupt) as caught:
            start._apply_update(self.base, [(path, b"old", b"new")], self.saved)
        recovery = self.saved / "runtime-recovery"
        self.assertEqual((recovery / "original" / path.name).read_bytes(), b"old")
        self.assertEqual((recovery / "rollback" / path.name).read_bytes(), b"new")
        self.assertIn("restore denied", " ".join(caught.exception.__notes__))

    def test_task_title_cannot_inject_metadata(self):
        for title in (" ", "first\nsecond", "first\rsecond"):
            with self.assertRaises(ValueError):
                brain.task_rows(self.root, "add", project="Demo", title=title)
        self.assertFalse((self.root / "Projects" / "Demo").exists())
