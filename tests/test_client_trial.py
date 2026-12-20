"""Synthetic adapter evidence cannot imply live client delivery."""
from contextlib import redirect_stdout
from io import StringIO
import json
import unittest

import client_trial


class ClientTrialTests(unittest.TestCase):
    def test_both_directions(self):
        with redirect_stdout(StringIO()) as stream:
            self.assertEqual(client_trial.main(), 0)
        report = stream.getvalue()
        for sentinel in ("HiddenCanary", "OtherProjectCanary", "Cobalt", "Vermilion", ".md", "Atlas"):
            self.assertNotIn(sentinel, report)
        rows = json.loads(report)
        self.assertEqual([(r["sender"], r["receiver"]) for r in rows],
                         [("codex", "claude"), ("claude", "codex")])
        for row in rows:
            self.assertEqual(row["delivery"], "unverified")
            self.assertIsNone(row["receiver_version"])
            for key in ("automatic_context", "explicit_resume", "manual_source_checks"):
                self.assertEqual(row[key], 2)
            for key in ("interrupted_gap", "acknowledged_recovery", "handoffs_saved"):
                self.assertEqual(row[key], 1)
            for key in ("wrong_project", "private", "stale_results", "no_memory_context", "delegated_reviews"):
                self.assertEqual(row[key], 0)
