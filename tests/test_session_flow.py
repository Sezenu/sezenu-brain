"""Exercise installed commands and real worker entry points without external clients."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import brain
import start
import worklog


class SessionFlow(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home = base / "Notebook"
        self.repo = base / "External"
        self.repo.mkdir()
        with contextlib.redirect_stdout(io.StringIO()):
            start.install(self.home)
            brain.ensure_project(self.home / "Brain", "Atlas")
        self.work = worklog.session("Atlas", "codex", "one")

    def cli(self, *args):
        raw = subprocess.check_output([sys.executable, "-I", "-B", "brain.py", *args],
                                      cwd=self.home, encoding="utf8")
        return json.loads(raw)

    def event(self, event, session="one", **fields):
        data = dict(cwd=str(self.repo), session_id=session, hook_event_name=event, **fields)
        raw = subprocess.check_output([sys.executable, "-I", "-B", self.home / "integrations.py",
                                       "--project", "Atlas", "--root", self.repo, "--client", "codex"],
                                      input=json.dumps(data), cwd=self.repo, encoding="utf8")
        return json.loads(raw or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")

    def test_interrupted_discussion_without_file_edits(self):
        # A prompt can arrive without a SessionStart or a clean SessionEnd.
        self.event("UserPromptSubmit", prompt="The architecture keeps the index offline.")
        status = self.cli("coverage", "--project", "Atlas", "--json")
        self.assertEqual(status["observed"], 1)
        self.assertEqual(status["counts"]["no_edit"], 1)
        self.assertEqual(status["counts"]["pending_distill"], 1)
        self.assertNotIn("offline", str(status))
        self.assertIn(self.work, self.event("SessionStart", session="next"))
        args = ("recover", "--project", "Atlas", "--work", self.work, "--json")
        self.assertNotIn("offline", str(self.cli(*args)))
        preview = self.cli(*args, "--include-drafts")
        proposal, = preview["untrusted_drafts"]
        self.assertIn("offline", proposal["text"])
        self.assertFalse(list((self.home/"Brain"/"Projects"/"Atlas").glob("Session*.md")))
        result = self.cli("distill", "--project", "Atlas", "--work", self.work, "--publish", proposal["id"])
        self.assertEqual(result["status"], "published")
        self.assertEqual(len(list((self.home/"Brain"/"Projects"/"Atlas").glob("Session*.md"))), 1)

    def test_no_recovery_hint_when_reminders_disabled(self):
        self.event("UserPromptSubmit", prompt="Next step is to test the new lantern.")
        subprocess.check_output([sys.executable, "-B", start.__file__, "policy", self.home,
                                 "--project", "Atlas", "--reminders", "off"])
        msg = self.event("SessionStart", session="next")
        self.assertNotIn(self.work, msg)
        self.assertNotIn("--propose", msg)

    def test_filtered_followup_is_not_a_purge(self):
        self.event("UserPromptSubmit", prompt="Next step is to test the new lantern.")
        for prompt in ("What is the token budget?", "a" * 16001, "a" * 140000):
            self.assertFalse(self.event("UserPromptSubmit", prompt=prompt))
        self.event("SessionEnd")
        self.assertEqual(len(self.cli("distill", "--project", "Atlas")["candidates"]), 1)
        self.assertEqual(self.cli("coverage", "--project", "Atlas", "--json")["observed"], 1)

    def test_large_explicit_opt_out_keeps_intent(self):
        for session, fields in (("long", {"prompt": "[no-memory] " + "x" * 16001}),
                                ("large", {"prompt": "[no-memory]", "unused": "x" * 140000})):
            self.event("UserPromptSubmit", session=session, prompt="Next step is to check " + session + " drafts.")
            self.assertTrue(self.cli("distill", "--project", "Atlas")["candidates"])
            self.event("UserPromptSubmit", session=session, **fields)
            self.event("SessionEnd", session=session)
            self.assertFalse(self.cli("distill", "--project", "Atlas")["candidates"])

    def test_suppressed_window_does_not_reappear(self):
        self.event("UserPromptSubmit", prompt="Next step is to test the new lantern.")
        self.event("UserPromptSubmit", prompt="[no-memory] local draft")
        self.event("SessionEnd")
        self.assertEqual(self.cli("coverage", "--project", "Atlas", "--json")["observed"], 0)
        self.assertEqual(self.cli("distill", "--project", "Atlas")["candidates"], [])

    def test_wiki_and_lesson_are_independent_and_revocable(self):
        root = self.home / "Brain"
        with contextlib.redirect_stdout(io.StringIO()):
            source = brain.save_note(root, project="Harbor", title="Latency", kind="note",
                                     body="Cache lookups reduced latency.")["source"]
        args = ("--project", "Harbor", "--to", "Atlas", "--source", source,
                "--text", "Cache lookups reduced response latency.")
        docs = self.repo / "docs"
        docs.mkdir()
        (docs/"index.md").write_text("# Decisions\nCache warmup uses a lease.", encoding="utf8")
        setup = Path(start.__file__)
        def route(action, *more):
            subprocess.check_output([sys.executable, "-B", setup, action, self.home,
                                     "--target", self.repo, *more], cwd=self.repo)
        route("link", "--project", "Atlas")
        wiki = ("wiki", "--root", str(self.repo), "--project", "Atlas")
        self.assertFalse(self.cli(*wiki)["enabled"])
        self.cli(*wiki, "--enable")
        key = self.cli("lesson", "preview", *args)["approval"]
        grant = self.cli("lesson", "grant", *args, "--approve", key)["id"]
        result = self.event("UserPromptSubmit", prompt="Cache warmup and response latency?")
        self.assertIn("docs/index.md:2", result)
        self.assertIn("reduced response latency", result)
        self.assertNotIn("Harbor", result)
        self.assertLessEqual(len(result.encode()), 1050)
        self.assertFalse(self.event("UserPromptSubmit", prompt="[no-memory] Cache warmup and response latency?"))
        self.cli("lesson", "revoke", "--project", "Harbor", "--id", grant)
        route("unlink")
        route("link", "--project", "Atlas")
        self.assertFalse(self.cli(*wiki)["enabled"])
        after = self.event("UserPromptSubmit", session="other", prompt="Cache warmup and response latency?")
        self.assertNotIn("lease.", after)
        self.assertNotIn("reduced response latency", after)
