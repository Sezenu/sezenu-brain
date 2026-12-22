"""Short, isolated daily workflow checks."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import brain
from insights import dump
from argparse import Namespace


class DailyChecks(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = brain.open_vault(self.base / "Brain", True)

    def test_dump_preview_and_commit(self):
        file = self.base / "ideas.txt"
        file.write_text("Decision: Choose local storage\nTask: Test offline\nUnknown text")
        args = Namespace(file=file, project="Map", apply=False)
        dump(self.root, args)
        self.assertFalse((self.root / "Projects/Map").exists())
        args.apply = True
        dump(self.root, args)
        self.assertCountEqual([n.kind for n in brain.notes(self.root, self.root)], ["decision", "task", "note"])
