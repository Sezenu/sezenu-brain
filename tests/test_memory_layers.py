"""Use only disposable installations and simulated client events."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import brain
import start


class MemoryLayers(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve() / "Notebook"
        with redirect_stdout(StringIO()):
            start.install(self.home)
            for project in ("Amber", "Indigo"):
                brain.ensure_project(self.home / "Brain", project)

    def cli(self, *args):
        result = subprocess.check_output([sys.executable, "-I", "-B", "brain.py", *args],
                                         cwd=self.home, encoding="utf8")
        return json.loads(result)

    def event(self, project, session, prompt=None, **fields):
        event = "SessionStart" if prompt is None else "UserPromptSubmit"
        payload = dict(hook_event_name=event, cwd=str(self.home), session_id=session, **fields)
        if prompt is not None:
            payload["prompt"] = prompt
        result = subprocess.check_output(
            [sys.executable, "-I", "-B", "integrations.py", "--root", self.home,
             "--project", project, "--client", "codex"],
            cwd=self.home, input=json.dumps(payload), encoding="utf8")
        return json.loads(result or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")

    def test_preferences_are_explicit_and_overridable(self):
        brain.save_note(self.home / "Brain", title="Old", body="hidden legacy style",
                        kind="preference", project=None)
        brain.save_note(self.home / "Brain", title="Tone", body="Use concrete examples",
                        kind="preference", project="Amber")
        for value, options in [("concise", []), ("detailed", ["--project", "Amber"])]:
            args = ["--key", "response-style", "--value", value, *options]
            preview = self.cli("global-memory", "preview", *args)
            self.cli("global-memory", "confirm", *args, "--approve", preview["approval"])
        a = self.event("Amber", "author")
        b = self.event("Indigo", "reader")
        self.assertIn("response-style=detailed", a)
        self.assertNotIn("response-style=concise", a)
        self.assertIn("response-style=concise", b)
        self.assertIn("Use concrete examples", a)
        self.assertNotIn("concrete examples", b)
        self.assertNotIn("hidden legacy", a+b)
        self.assertNotIn("response-style", self.event("Amber", "child", agent_id="child"))
        self.cli("global-memory", "opt-out", "--project", "Indigo")
        self.assertNotIn("response-style", self.event("Indigo", "later"))

    def test_reviewed_lesson_from_another_session(self):
        path = self.home / "Brain/Projects/Amber/Experiment.md"
        path.write_text("# Experiment\n\nThe sample used smaller batches to reduce latency.")
        text = "Small batches reduce latency."
        self.assertTrue(self.cli("lesson-review", "status")["all_active_projects"])
        first = self.event("Amber", "a")
        author = re.search(r"--work-id ([0-9a-f]+)", first)[1]
        key = re.search(r"--session-key ([0-9a-f]+)", first)[1]
        self.cli("lesson-review", "propose", "--project", "Amber", "--work", author, "--session-key", key,
                 "--source", "Projects/Amber/Experiment.md", "--text", text)
        self.assertNotIn(text, self.event("Indigo", "before", "How can we reduce latency?"))
        startup = self.event("Amber", "b")
        self.assertIn("lesson-review pending", startup)
        reviewer = re.search(r"--work-id ([0-9a-f]+)", startup)[1]
        scope = ["--project", "Amber", "--work", reviewer, "--session-key",
                 re.search(r"--session-key ([0-9a-f]+)", startup)[1]]
        item, = self.cli("lesson-review", "pending", *scope)["proposals"]
        self.cli("lesson-review", "approve", *scope, "--id", item["id"], "--digest", item["digest"])
        result = self.event("Indigo", "reader", "How can we reduce latency?")
        self.assertIn(text, result)
        self.assertLessEqual(len(result.encode()), 1050)
        self.assertNotIn("Experiment.md", result)
        self.assertNotIn("The sample used", result)
        self.assertNotIn("Amber", result)
        self.assertNotIn(text, self.event("Indigo", "child", "latency", agent_id="child"))
        self.assertFalse(self.event("Indigo", "quiet", "[no-memory] latency"))
        lookup = self.event("Indigo", "other", "Wie verkürzen wir die Wartezeit?")
        ticket = re.search(r'"--ticket", "([0-9a-f]{24})"', lookup)[1]
        follow = self.cli("agent-search", "--project", "Indigo", "--ticket", ticket,
                          "--english", "reduce latency")
        self.assertIn(text, follow["shared_observations"])
        path.write_text("# Experiment\n\nThe result has changed.")
        self.assertNotIn(text, self.event("Indigo", "updated", "How can we reduce latency?"))
