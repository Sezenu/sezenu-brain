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
import desk
import extensions
import start


class ReliabilityTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))).resolve()
        self.saved = self.base / "backup"
        self.saved.mkdir()
        self.output = self.enterContext(redirect_stdout(StringIO()))
        self.root = brain.open_vault(self.base / "Brain", True)

    def test_profile_writers_in_separate_processes(self):
        # Hold both writers at the same starting line. Slow the read to expose
        # lost updates if the lock ever moves below load_profile.
        worker = """
from argparse import Namespace
from pathlib import Path
import sys, time
import extensions
read = extensions.load_profile
def slow_read(root):
    data = read(root)
    time.sleep(.15)
    return data
extensions.load_profile = slow_read
print("ready", flush=True)
sys.stdin.readline()
extensions.profile(Path(sys.argv[1]), Namespace(action="allow", project=sys.argv[2]))
"""
        workers = []
        for project in ("Alpha", "Beta"):
            proc = self.enterContext(subprocess.Popen(
                [sys.executable, "-B", "-c", worker, str(self.root), project],
                cwd=Path(__file__).parents[1] / "app", stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                text=True))
            self.addCleanup(proc.kill)
            workers.append(proc)
        for proc in workers:
            self.assertEqual(proc.stdout.readline().strip(), "ready")
        for proc in workers:
            proc.stdin.write("go\n")
            proc.stdin.flush()
        for proc in workers:
            self.assertEqual(proc.wait(timeout=20), 0)
        self.assertCountEqual(extensions.load_profile(self.root)["projects"], ["Alpha", "Beta"])

    def test_profile_releases_lock_after_error(self):
        with self.assertRaises(ValueError):
            extensions.profile(self.root, Namespace(action="forget", id="unknown"))
        extensions.profile(self.root, Namespace(action="allow", project="Alpha"))
        self.assertEqual(extensions.load_profile(self.root)["projects"], ["Alpha"])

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

    def test_dashboard_opens_beside_an_unreadable_file(self):
        import dashboard
        notes = self.root / "Notes"
        (notes / "Wide.md").write_bytes("# Wide\n\nTide table".encode("utf-16"))
        (notes / "Broken.md").write_bytes(b"# Broken\xfd\xfe\n")
        shown = dict(json.loads(dashboard.snapshot(self.root)))
        self.assertIn("Tide table", shown["Notes/Wide.md"])
        self.assertNotIn("Notes/Broken.md", shown)

    def test_task_title_cannot_inject_metadata(self):
        for title in (" ", "first\nsecond", "first\rsecond"):
            with self.assertRaises(ValueError):
                brain.task_rows(self.root, "add", project="Demo", title=title)
        self.assertFalse((self.root / "Projects" / "Demo").exists())

    def test_dashboard_uses_structured_results_and_keeps_cli_contract(self):
        def request(action, **fields):
            return desk.request(self.root, dict(action=action, project="Demo", **fields), editable="Demo")

        before = self.output.getvalue()
        with patch.object(brain, "save", side_effect=AssertionError), \
                patch.object(brain, "task_command", side_effect=AssertionError):
            self.assertEqual(request("note", title="Hello", body="World"),
                             {"result": "Saved: Projects/Demo/Hello.md"})
            added = request("task", title="Ship")
            row, = brain.task_rows(self.root, "list", project="Demo")
            self.assertEqual(added, {"result": brain.format_task(row)})
            for column in ("doing", "waiting", "open", "done"):
                result = request(column, id=row["id"])
                self.assertIn(f"[{column}] Ship", result["result"])
        self.assertEqual(self.output.getvalue(), before)
        with redirect_stdout(StringIO()) as output:
            brain.task_command(self.root, Namespace(action="list", project="Demo", all=True, json=True))
        self.assertEqual(json.loads(output.getvalue())[0]["column"], "done")
