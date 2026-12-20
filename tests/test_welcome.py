"""Synthetic checks for the optional onboarding preview."""

import contextlib
import io
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import welcome


class WelcomeTest(unittest.TestCase):
    def test_interactive_skip(self):
        output = io.StringIO()
        with patch("builtins.input", side_effect=["resume", "agent", "", "Atlas"]), \
                patch.object(welcome, "discover") as discover, contextlib.redirect_stdout(output):
            self.assertEqual(welcome.main([]), 0)
        discover.assert_not_called()
        self.assertIn('handoff --done', output.getvalue())
        self.assertIn("CONNECTIONS.md", output.getvalue())

    def test_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "Atlas" / ".git").mkdir(parents=True)
            (root / "Leaf").mkdir()
            (root / "Leaf" / ".git").write_text("ignored")
            (root / ".hidden" / ".git").mkdir(parents=True)
            (root / "Nested" / "child" / ".git").mkdir(parents=True)
            before = set(root.rglob("*"))
            self.assertEqual(welcome.discover(root), (["Atlas", "Leaf"], False))
            with patch.object(welcome, "ENTRY_LIMIT", 1):
                names, capped = welcome.discover(root)
                self.assertTrue(capped)
                self.assertLessEqual(len(names), 1)
            with patch.object(welcome, "RESULT_LIMIT", 1):
                names, capped = welcome.discover(root)
                self.assertTrue(capped)
                self.assertEqual(len(names), 1)
            self.assertEqual(set(root.rglob("*")), before)

    def test_reparse_point(self):
        with patch.object(Path, "lstat") as metadata:
            metadata.return_value.st_file_attributes = welcome.stat.FILE_ATTRIBUTE_REPARSE_POINT
            metadata.return_value.st_mode = welcome.stat.S_IFDIR
            self.assertEqual(welcome.plain_mode(Path("Junction")), 0)

    def test_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root / "Atlas" / ".git").mkdir(parents=True)
            try:
                (root / "Alias").symlink_to(root / "Atlas", target_is_directory=True)
            except OSError:
                self.skipTest("Directory symlinks unavailable")
            self.assertEqual(welcome.discover(root)[0], ["Atlas"])
            with self.assertRaises(ValueError):
                welcome.discover(root / "Alias")

    def test_labels(self):
        for name in ("", "CON", "../other", "-flag", "x$HOME", "x%PATH%", 'x" & echo', "x\ny"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                welcome.plan("decisions", "terminal", name)

    def test_command_previews_work_in_isolation(self):
        for goal in welcome.GOALS:
            with self.subTest(goal=goal), tempfile.TemporaryDirectory() as tmp:
                preview = welcome.plan(goal, "files", "Test Project")
                commands = [line for line in preview.splitlines() if line.startswith("python ")]
                self.assertEqual(len(commands), 3)
                for command in commands:
                    result = subprocess.run(
                        [sys.executable, "-B", str(Path(welcome.__file__).with_name("brain.py")),
                         *shlex.split(command)[2:]], cwd=tmp, capture_output=True, text=True)
                    self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("Brain/Projects", preview)
                self.assertTrue((Path(tmp) / "Brain" / "Projects" / "Test Project").is_dir())


if __name__ == "__main__":
    unittest.main()
