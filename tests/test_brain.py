"""Exercise the standalone CLI against disposable local vaults only."""

from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import brain


class BrainTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Book"
        self.cli("init")

    def cli(self, *args, status=0):
        out, err = StringIO(), StringIO()
        argv = ["brain.py", "--vault", str(self.root), *args]
        with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
            try:
                brain.main()
                code = 0
            except SystemExit as exc:
                code = exc.code
        self.assertEqual(code, status, err.getvalue())
        self.errors = err.getvalue()
        return out.getvalue()

    def rows(self, *args):
        return json.loads(self.cli(*args, "--json"))

    def test_version_and_empty(self):
        self.assertEqual(self.cli("--version").strip(), "2.4.1")
        self.assertEqual(self.rows("recent"), [])
        self.assertIn("No projects", self.cli("projects"))
        self.cli("recent", "--limit", "0", status=2)
        self.cli("context", "--exact", status=2)

    def test_phrase_keeps_stopwords_and_kind(self):
        self.cli("add", "First", "--body", "gray " * 80 + "Blue in the café.", "--kind", "decision")
        self.cli("add", "Second", "--body", "blue cafe")
        row, = self.rows("search", "blue in the cafe", "--exact")
        self.assertEqual(row["source"], "Notes/First.md")
        self.assertIn("Blue in the café", row["text"])
        self.assertFalse(row["pinned"])
        self.assertEqual(self.rows("search", "blue", "--kind", "decision"), [row])
        self.assertEqual(self.rows("search", "blue cafes", "--exact"), [])
        self.assertEqual(self.rows("search", "in the", "--exact")[0]["title"], "First")

    def test_project_scope_and_handoff(self):
        self.cli("add", "Style", "--kind", "preference", "--body", "Shared")
        self.cli("add", "Hidden", "--kind", "preference", "--project", "Other", "--body", "Private")
        self.cli("handoff", "--project", "Map", "--done", "Selected", "--next", "Send proof")
        self.assertEqual(self.rows("context", "--project", "Missing"), [])
        rows = self.rows("context", "--project", "map")
        self.assertEqual([r["kind"] for r in rows], ["handoff"])
        self.assertNotIn("Shared", str(rows))
        self.assertTrue(all(r["pinned"] for r in rows))
        self.assertIn("Send proof", rows[0]["text"])
        self.assertEqual(self.rows("context", "--project", "Map", "--kind", "decision"), [])
        self.assertEqual(self.rows("search", "chosen", "--project", "Map")[0]["kind"], "handoff")
        self.assertIn("Map | Notes: 1", self.cli("projects"))
        self.cli("context", "--project", "../Other", status=2)

    def test_durable_tasks_and_completion(self):
        project = ("--project", "Map")
        task = self.rows("task", "add", "Check proof", *project, "--body", "First")
        self.assertEqual(task["status"], "open")
        self.assertEqual(self.rows("task", "list", "--project", "map"), [task])
        self.cli("task", "done", task["id"], "--project", "Other", status=2)
        original = self.root / task["source"]
        edited = original.read_bytes() + b"Edited by hand.\n"
        original.write_bytes(edited)
        done = self.rows("task", "done", task["id"], *project)
        self.assertEqual(done["status"], "done")
        self.assertIn("Edited by hand.", done["text"])
        self.assertEqual(self.rows("task", "done", task["id"], *project), done)
        self.assertEqual(original.read_bytes(), edited)
        self.assertEqual(self.rows("task", "list", *project), [])
        self.assertEqual(self.rows("task", "list", *project, "--all"), [done])
        self.assertFalse(any(r["pinned"] for r in self.rows("context", *project)))
        self.assertIn("Broken links: 0", self.cli("doctor"))

    def test_task_pins_and_project_boundaries(self):
        project = ("--project", "Map")
        self.cli("handoff", *project, "--done", "Looked", "--next", "Plan")
        self.cli("task", "add", "Private", "--project", "Other")
        for i in range(5):
            self.cli("task", "add", "Draft", *project)
        tasks = self.rows("task", "list", *project)
        self.assertEqual(len({t["id"] for t in tasks}), 5)
        rows = self.rows("context", "unmatched", *project, "--limit", "1")
        self.assertEqual(rows[0]["kind"], "handoff")
        self.assertTrue(all(r["pinned"] for r in rows))
        self.assertEqual([r["id"] for r in rows[1:]], [t["id"] for t in tasks[:3]])
        self.assertEqual(self.rows("context", *project, "--kind", "decision"), [])
        self.cli("task", "add", "Bad", "--project", "../Other", status=2)
        self.cli("task", "list", status=2)

    def test_completion_preserves_unrecognized_files(self):
        project = ("--project", "Map")
        task = self.rows("task", "add", "Test", *project)
        path = self.root / "Projects/Map" / f"Done {task['id']}.md"
        path.write_bytes(b"Personal note")
        self.cli("task", "done", task["id"], *project, status=2)
        self.assertEqual(path.read_bytes(), b"Personal note")
        self.assertEqual(self.rows("task", "list", *project), [task])

    def test_read_single_note(self):
        body = "Long note. " * 300 + "End"
        self.cli("add", "Plan", "--project", "Map", "--body", body)
        source = "Projects/Map/Plan.md"
        row = self.rows("read", source, "--project", "map")
        self.assertEqual(row["source"], source)
        self.assertEqual(row["text"], body)
        self.assertIn(body, self.cli("read", source))
        self.cli("read", source, "--project", "Other", status=2)
        (self.root / ".hidden.md").write_bytes(b"Hidden")
        for unsafe in ("../outside.md", str(self.root / source), ".hidden.md",
                       "Projects/Map/../../Brain.md", "Notes/data.txt", "C:private.md",
                       r"Projects\Map\..\..\Brain.md"):
            self.cli("read", unsafe, status=2)

    def test_bounds(self):
        for i in range(28):
            self.cli("add", str(i), "--body", "a" * 3000, "--kind", "preference")
        rows = self.rows("context", "--limit", "100")
        self.assertEqual(len(rows), 25)
        self.assertEqual(sum(r["pinned"] for r in rows), 5)
        self.assertLessEqual(max(len(r["text"]) for r in rows), 2000)

    def test_recent_and_no_overwrite(self):
        self.cli("add", "Copy", "--body", "original")
        self.cli("add", "Copy", "--body", "new")
        first = self.root / "Notes/Copy.md"
        self.assertIn("original", first.read_text(encoding="utf-8"))
        self.assertTrue((self.root / "Notes/Copy (2).md").is_file())
        first.write_text("# Copy\n\nKind: note\nCreated: 2000-01-01T00:00:00Z\n\noriginal", encoding="utf-8")
        row, = self.rows("recent", "--limit", "1")
        self.assertEqual(row["text"], "new")
        self.assertTrue(row["created"].endswith("+00:00"))

    def test_doctor_checks_paths_aliases_and_hubs_without_disclosure(self):
        self.cli("add", "Secret", "--project", "Alpha", "--body", "[[Brain]]")
        self.cli("add", "Secret", "--project", "Beta", "--body", "[[Projects/Alpha/Secret.md#A|Alias]]")
        result = self.cli("doctor")
        self.assertIn("Notes: 2", result)
        self.assertIn("Projects: 2", result)
        self.cli("add", "Third", "--body", "[[Secret]] [[Missing]]")
        result = self.cli("doctor", status=1)
        self.assertIn("Ambiguous links: 1", result)
        self.assertIn("Broken links: 1", result)
        for private in ("Secret", "Alpha", "Missing", str(self.root)):
            self.assertNotIn(private, result + self.errors)

    def test_skips_malformed_files(self):
        folder = self.root / "Notes"
        (folder / "bad.md").write_bytes(b"\xff")
        (folder / "binary.md").write_bytes(b"unsafe\x00")
        (folder / "large.md").write_bytes(b"x" * (brain.MAX_BYTES + 1))
        (folder / "good.md").write_text("# Good\n\nKind: note\nCreated: nonsense\n\nsafe", encoding="utf-8")
        self.assertIn("Skipped entries: 3", self.cli("doctor", status=1))
        self.assertEqual(self.rows("recent")[0]["text"], "safe")

    def test_hardlinks_are_skipped(self):
        source = self.root.parent / "outside.md"
        source.write_text("Private", encoding="utf-8")
        try:
            os.link(source, self.root / "Notes/linked.md")
        except OSError:
            self.skipTest("Hard links unavailable on this filesystem")
        self.cli("read", "Notes/linked.md", status=2)
        self.assertEqual(self.rows("recent"), [])
        self.assertIn("Skipped entries: 1", self.cli("doctor", status=1))


if __name__ == "__main__":
    unittest.main()
