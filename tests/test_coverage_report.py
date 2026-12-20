"""Synthetic local continuity and distillation fixtures."""
import argparse
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
import brain
import continuity
import coverage_report as coverage
import worklog


class CoverageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "Brain"
        with contextlib.redirect_stdout(io.StringIO()):
            brain.open_vault(self.root, True)
        self.project = "Sample"
        self.queue = {}
        adapter = Mock()
        adapter.summary.return_value = self.queue
        modules = patch.dict(sys.modules, {"distill": adapter})
        modules.start()
        self.addCleanup(modules.stop)

    def session(self, name, edit=False):
        work = worklog.session(self.project, "codex", name)
        fn = continuity.edit if edit else continuity.start
        fn(self.home, self.project, work, "codex")
        return work

    def test_windows_and_pending_material(self):
        quiet = self.session("quiet")
        continuity.end(self.home, self.project, quiet)
        pending = self.session("live", True)
        gap = self.session("gap", True)
        continuity.end(self.home, self.project, gap)
        skipped = self.session("skip", True)
        continuity.skip(self.home, self.project, skipped)
        muted = self.session("private", True)
        worklog.privacy(self.home, self.project, muted, True)
        orphan = worklog.session(self.project, "codex", "orphan")
        for work in (skipped, muted, orphan):
            self.queue[work] = dict(pending=2)
        data = coverage.report(self.home, "SAMPLE")
        self.assertEqual(data["observed"], 4)
        self.assertEqual(data["counts"]["pending_distill"], 2)
        self.assertEqual({r["work_id"]: r["status"] for r in data["sessions"]},
                         {quiet: "no_edit", pending: "pending", gap: "gap",
                          skipped: "skipped", orphan: "untracked"})
        for work in (skipped, muted, worklog.session("Elsewhere", "codex", "x")):
            with self.assertRaises(ValueError):
                coverage.recover(self.home, self.project, work)
        self.assertIn("distill --project", str(coverage.recover(self.home, self.project, orphan)))
        self.assertEqual(coverage.hint(self.home, self.project, muted, 500), "")

    def test_interrupted_preview_and_hint(self):
        with patch.object(continuity, "now", return_value="2020-01-01T00:00:00+00:00"):
            work = self.session("interrupted", True)
        live = self.session("live", True)
        preview = coverage.recover(self.home, self.project, work)
        self.assertEqual(preview["closure"], "unclean")
        self.assertIn("--skip " + work, str(preview))
        self.assertIn("--work-id " + work, str(preview))
        self.assertIsNone(preview["source"])
        message = coverage.hint(self.home, self.project, live, 256)
        self.assertIn(work, message)
        self.assertEqual(coverage.hint(self.home, self.project, live, len(message.encode()) - 1), "")
        self.assertEqual(coverage.hint(self.home, self.project, work, 256), "")
        self.assertIn(work, continuity.report(self.home, self.project)["gaps"])

    def test_only_safe_source_and_cli(self):
        work = self.session("first", True)
        source = brain.save_note(self.root, project=self.project, title="Result",
                                 kind="handoff", body="Internal body")["source"]
        continuity.save(self.home, self.project, work, source)
        saved = coverage.recover(self.home, self.project, work)
        self.assertEqual(saved["status"], "saved")
        self.assertEqual(saved["source"], source)
        self.assertNotIn("Internal body", str(saved))
        continuity.edit(self.home, self.project, work, "codex")
        parser = argparse.ArgumentParser()
        coverage.register(parser.add_subparsers(dest="command"))
        for command in (["coverage"], ["recover", "--work", work]):
            args = parser.parse_args(command + ["--project", self.project, "--json"])
            with patch.object(coverage, "__file__", str(self.home / "coverage_report.py")):
                with contextlib.redirect_stdout(io.StringIO()) as out:
                    coverage.run(self.root, args)
            result = json.loads(out.getvalue())
            self.assertNotIn("Internal body", out.getvalue())
            if args.command == "recover":
                self.assertIn("predates", str(result["next_steps"]))
            else:
                self.assertNotIn(source, out.getvalue())
        with (self.root / source).open("a", encoding="utf8") as stream:
            stream.write("password = example")
        self.assertIsNone(coverage.recover(self.home, self.project, work)["source"])


if __name__ == "__main__":
    unittest.main()
