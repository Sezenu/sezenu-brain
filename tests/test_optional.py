"""Synthetic checks. No model downloads, browser profile or external services."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import brain
import start


class Optional(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home = self.tmp / "Notebook"
        with redirect_stdout(StringIO()):
            start.install(self.home)
        self.root = self.home / "Brain"

    def cli(self, *args):
        return subprocess.check_output([sys.executable, "-I", "-B", "brain.py", *args], cwd=self.home, encoding="utf8")

    def test_capture_review(self):
        item = self.tmp / "gardens.md"
        item.write_text("Violet gardens", encoding="utf8")
        self.assertIn("1 eligible", self.cli("import", str(item), "--project", "Test"))
        self.cli("import", str(item), "--project", "Test", "--apply")
        self.assertIn("Violet gardens", self.cli("search", "gardens", "--project", "Test"))


if __name__ == "__main__":
    unittest.main()
