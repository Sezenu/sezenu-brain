"""Focused checks in private temporary folders."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import start


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.base / "Private notes"
        with redirect_stdout(StringIO()):
            start.install(self.home)

    def cli(self, *args, ok=True):
        obj = subprocess.run([sys.executable, "-I", "-B", str(self.home / "brain.py"),
                              "--vault", str(self.home / "Brain"), *args],
                             cwd=self.base, capture_output=True, encoding="utf8")
        self.assertEqual(obj.returncode == 0, ok, obj.stderr)
        return obj.stdout

    def test_workday(self):
        project = ("--project", "Station")
        self.cli("add", "Plan", "--body", "Amber signage", *project)
        self.cli("index")
        self.assertIn("Plan", self.cli("search", "amber", *project))
        self.cli("add", "Visit 2026-12-03", "--body", "Teal lamps", *project)
        self.cli("index")
        self.assertIn("Visit", self.cli("search", "3 December", *project))
        path = self.home / "Brain/Projects/Station/Plan.md"
        path.write_text("# Plan\n\nCerulean platform", encoding="utf8")
        self.assertIn("Plan", self.cli("search", "cerulean", *project))
        self.assertNotIn("Plan", self.cli("search", "amber", *project))
        self.cli("receipt", "--done", "Proof printed", "--next", "Hang signs",
                 "--ref", "Projects/Station/Plan.md", *project)
        self.assertIn("Hang signs", self.cli("context", *project))
        self.cli("receipt", "--done", "X", "--next", "Y", "--ref", "Projects/Else/X.md",
                 *project, ok=False)
        task = json.loads(self.cli("task", "add", "Inspect signs", "--json", *project))
        self.cli("task", "move", task["id"], "doing", *project)
        self.assertIn("[doing]", self.cli("task", "list", *project))
        self.cli("task", "done", task["id"], *project)
        self.assertIn("[done]", self.cli("task", "list", "--all", *project))
        self.cli("task", "move", task["id"], "open", *project, ok=False)

    def test_import_and_capture(self):
        project = ("--project", "Station")
        folder = self.base / "Source"
        folder.mkdir()
        (folder / "Idea.md").write_text("Transit diagrams")
        (folder / ".private.md").write_text("Hidden answer")
        (folder / "Private.md").write_text("password: example")
        self.assertIn("1 eligible", self.cli("import", str(folder), *project))
        self.assertFalse((self.home / "Brain/Projects/Station").exists())
        self.cli("import", str(folder), "--apply", *project)
        self.assertIn("Already present", self.cli("import", str(folder), "--apply", *project))
        self.assertIn("Idea.md", self.cli("search", "Transit", *project))
        self.cli("capture", "https://example.org/map", "--title", "Routes", *project)
        self.assertIn("example.org", self.cli("search", "Routes", *project))
        self.cli("capture", "https://example.org/?token=abc", *project, ok=False)
        self.cli("mode", "manual", *project)
        payload = json.dumps(dict(hook_event_name="SessionStart", cwd=str(self.home)))
        out = subprocess.run([sys.executable, "-I", str(self.home / "integrations.py"),
                              "--project", "Station", "--root", str(self.home)],
                             input=payload, text=True, capture_output=True, check=True)
        self.assertFalse(out.stdout)

    def test_adoption_preserves_originals(self):
        vault = self.base / "Existing"
        (vault / ".obsidian").mkdir(parents=True)
        original = vault / "Original.md"
        original.write_bytes(b"# Original")
        with redirect_stdout(StringIO()):
            start.adopt(vault, False)
            self.assertFalse((vault / "Brain.md").exists())
            start.adopt(vault, True)
            with self.assertRaises(ValueError):
                start.adopt(vault, True)
        self.assertEqual(original.read_bytes(), b"# Original")

    def test_notice_is_opt_in(self):
        from unittest.mock import patch
        import release_info
        with patch.object(release_info, "latest", return_value=("0.5.0", True)) as query:
            self.assertFalse(release_info.notice(self.home))
            release_info.setting(self.home, True)
            self.assertIn("0.5.0", release_info.notice(self.home))
            self.assertFalse(release_info.notice(self.home))
            release_info.setting(self.home, False)
            self.assertEqual(query.call_count, 1)
