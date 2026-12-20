"""Small, fictional examples for first-time contributors."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import brain
import recall


class CommunityCases(unittest.TestCase):
    def test_same_title_in_two_projects(self):
        with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
            home = Path(folder).resolve()
            root = brain.open_vault(home / "Brain", True)
            for project, day in (("Atlas", "Monday"), ("Harbor", "Friday")):
                brain.save_note(root, project=project, title="Launch", kind="decision",
                                body="Launch date confirmed for " + day)
            result = recall.build(brain, "Atlas", "UserPromptSubmit",
                                  {"prompt": "When is the launch date?"}, workspace=home)
            self.assertIn("Monday", result)
            self.assertNotIn("Friday", result)
