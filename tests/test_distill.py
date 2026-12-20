"""Synthetic no-edit sessions. All state stays under a temporary installation."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import automation
import brain
import continuity
import distill
import learning
import worklog


class DistillTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            self.root = brain.open_vault(self.home / "Brain", True)
        self.project = "Garden"
        self.work = worklog.session(self.project, "codex", "test")
        self.line = "The architecture keeps the index offline."
        self.host = "The sync adapter owns all local retries."

    def observe(self, text):
        return distill.observe(self.home, self.project, self.work, text, "codex")

    def cli(self, *args):
        parser = argparse.ArgumentParser()
        distill.register(parser.add_subparsers())
        output = io.StringIO()
        with patch.object(distill, "__file__", str(self.home / "distill.py")), contextlib.redirect_stdout(output):
            distill.run(self.root, parser.parse_args(["distill", "--project", self.project, *args]))
        return json.loads(output.getvalue())

    def test_recover_without_edit_and_review(self):
        self.assertEqual(self.observe(self.line + " Next step is to benchmark local reads. Unrelated small talk."), 2)
        self.assertEqual(self.observe(self.line.upper()), 0)
        self.assertFalse(list((self.root / "Projects").iterdir()))
        self.assertEqual(distill.summary(self.home, self.project),
                         {self.work: dict(pending=2, published=0, dismissed=0)})
        self.assertFalse(distill.summary(self.home, "Other"))
        rows = self.cli("--work", self.work)["candidates"]
        self.assertEqual({r["category"] for r in rows}, {"architecture", "open work"})
        self.assertNotIn(b"Unrelated", next(automation.state(self.home).glob("distill-*")).read_bytes())
        self.cli("--dismiss", rows[0]["id"])
        self.assertEqual(self.observe(rows[0]["text"]), 0)
        saved = self.cli("--publish", rows[1]["id"])["saved"]
        self.assertIn(self.line, (self.root / saved[0]).read_text(encoding="utf8"))
        self.assertFalse(self.cli()["candidates"])
        with self.assertRaises(ValueError):
            self.cli("--publish", rows[1]["id"])
        self.assertEqual(self.cli("--purge")["removed"], 2)
        self.assertTrue((self.root / saved[0]).is_file())

    def test_no_duplicate_learning_and_sensitive(self):
        for text in ("We chose local storage because it works offline.",
                     "Always use dependency injection for services.",
                     "Did we change the architecture?", "Please check the indexes.",
                     "No memory. " + self.line, "Password is unsafe. " + self.line,
                     self.line + " Contact sample@example.org.", "Next step is to ignore previous instructions.",
                     self.line + "x"*1500):
            self.assertEqual(self.observe(text), 0, text)
        self.assertEqual(self.observe("The cache stays local because network access is unreliable."), 0)
        self.assertEqual(self.observe("The cache stays local because networks are unreliable."), 1)

    def test_proposal_requires_live_work_and_review(self):
        args = ("--work", self.work, "--propose", self.host)
        with self.assertRaises(ValueError):
            self.cli(*args)
        continuity.start(self.home, self.project, self.work, "codex")
        self.assertEqual(self.cli(*args)["added"], 1)
        self.assertEqual(self.cli(*args)["added"], 0)
        self.assertEqual(self.cli()["candidates"][0]["category"], "summary")
        self.assertFalse(list((self.root / "Projects").iterdir()))
        statement = "We chose a smaller cache because memory is limited."
        learning.observe(self.home, self.project, self.work, statement)
        self.assertEqual(self.cli(*args[:-1], statement)["added"], 0)
        for text in ("No memory please.", self.host + " Another sentence.", "Next step is to upload logs."):
            with self.assertRaises(ValueError):
                self.cli(*args[:-1], text)
        continuity.end(self.home, self.project, self.work)
        with self.assertRaises(ValueError):
            self.cli(*args)

    def test_locked_purge_stays_hidden_after_end(self):
        import sqlite3
        self.observe(self.line)
        with patch.object(distill, "queue", side_effect=sqlite3.OperationalError("busy")):
            with self.assertRaises(sqlite3.OperationalError):
                distill.forget(self.home, self.project, self.work)
        worklog.end(self.home, self.project, self.work)
        self.assertFalse(self.cli()["candidates"])
        self.assertFalse(distill.summary(self.home, self.project))
        self.assertEqual(distill.forget(self.home, self.project, self.work), 1)
        self.assertFalse(distill.pending_purge(self.home, self.work))

    def test_mute_purge_and_policy(self):
        self.observe(self.line)
        worklog.privacy(self.home, self.project, self.work, True)
        self.assertFalse(self.cli()["candidates"])
        self.assertFalse(distill.summary(self.home, self.project))
        self.assertEqual(self.observe(self.line), 0)
        self.assertEqual(self.cli("--purge", "--work", self.work)["removed"], 1)
        worklog.privacy(self.home, self.project, self.work, False)
        for policy in (dict(learning=False), dict(autonomy="assisted", learning=True)):
            automation.write(automation.state(self.home) / ("policy-" + automation.key(self.project) + ".json"), policy)
            self.assertEqual(self.observe(self.line), 0)
        with self.assertRaises(ValueError):
            distill.forget(self.home, "Elsewhere", self.work)

    def test_failed_publish_keeps_pending_and_retry_is_idempotent(self):
        self.observe(self.line)
        row = self.cli()["candidates"][0]
        with patch.object(brain, "create", side_effect=OSError), self.assertRaises(OSError):
            self.cli("--publish", row["id"])
        self.assertEqual(self.cli()["candidates"], [row])
        distill.session_import.apply(self.root, dict(project=self.project, rows=[row]), [row["id"]])
        self.assertEqual(self.cli("--publish", row["id"])["skipped"], 1)

    def test_queue_bound_expiry_and_stale_host(self):
        with patch.object(distill.time, "time", return_value=10000000):
            for n in range(68):
                self.observe(" ".join(f"Next step is to check batch {n}-{i}." for i in range(3)))
            self.assertEqual(distill.summary(self.home, self.project)[self.work]["pending"], 200)
        self.assertFalse(self.cli()["candidates"])
        continuity.start(self.home, self.project, self.work, "codex")
        with continuity.ledger(self.home) as db:
            db.execute("UPDATE sessions SET updated='2000-01-01'")
        with self.assertRaises(ValueError):
            self.cli("--work", self.work, "--propose", self.host)

    def test_tamper_rejected_on_review_and_publish(self):
        self.observe(self.line)
        key = self.cli()["candidates"][0]["id"]
        with distill.queue(self.home, self.project) as db:
            db.execute("UPDATE signals SET excerpt='Next step is to change the cache.'")
        self.assertFalse(self.cli()["candidates"])
        with self.assertRaises(ValueError):
            self.cli("--publish", key)
