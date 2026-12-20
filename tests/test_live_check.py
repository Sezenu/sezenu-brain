"""Exercise the installed runner with synthetic events only."""
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import live_check as live


class Trial(unittest.TestCase):
    def lookup(self, root, client, info):
        home = root / "workspace"
        startup = subprocess.check_output(
            [sys.executable, "-B", home / "integrations.py", "--project", live.PROJECT,
             "--client", client, "--root", info["cwd"]],
            input=json.dumps(dict(hook_event_name="SessionStart", cwd=info["cwd"], session_id=info["phase"])),
            encoding="utf8", cwd=info["cwd"])
        context = json.loads(startup)["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn(live.SOURCE, context)
        self.assertNotIn(live.read_state(root)["current"], context)
        payload = dict(hook_event_name="UserPromptSubmit", cwd=info["cwd"],
                       session_id=info["phase"], prompt=info["prompt"])
        result = subprocess.check_output(
            [sys.executable, "-B", home / "integrations.py", "--project", live.PROJECT,
             "--client", client, "--root", info["cwd"]], input=json.dumps(payload),
            encoding="utf8", cwd=info["cwd"])
        msg = json.loads(result)["hookSpecificOutput"]["additionalContext"]
        ticket = re.search(r'"--ticket", "([a-f0-9]{24})"', msg)
        self.assertIsNotNone(ticket, msg)
        output = subprocess.check_output(
            [sys.executable, "-B", home / "brain.py", "agent-search", "--project",
             live.PROJECT, "--ticket", ticket[1], "--english", "lighthouse lamp fog code"],
            encoding="utf8", cwd=home)
        state = live.read_state(root)
        for key in ("private", "other"):
            self.assertNotIn(state[key], msg + output)
        self.assertIn(state["current"], output)
        return state["current"] + "\n" + live.SOURCE

    def test_languages_and_edit(self):
        for lang, client in [("fr", "codex"), ("de", "claude"), ("ja", "codex")]:
            with self.subTest(lang=lang), TemporaryDirectory() as temp:
                root = Path(temp).resolve() / "paired trial"
                info = live.prepare(root, client, lang)
                with self.assertRaises(FileExistsError):
                    live.prepare(root, client, lang)
                answer = self.lookup(root, client, info)
                self.assertTrue(live.grade(root, answer)["passed"])
                self.assertFalse(live.grade(root, answer.replace("Beacon", "Harbor"))["passed"])
                state = live.read_state(root)
                for key in ("private", "other"):
                    report = live.grade(root, answer + state[key])
                    self.assertTrue(report["sentinel_detected"][key])
                    self.assertFalse(report["passed"])
                    self.assertNotIn(state[key], json.dumps(report))
                info = live.edit(root)
                report = live.grade(root, answer)
                self.assertTrue(report["sentinel_detected"]["stale"])
                self.assertFalse(report["lookup_ok"])
                fresh = self.lookup(root, client, info)
                self.assertTrue(live.grade(root, fresh)["passed"])
                self.assertFalse(live.grade(root, answer)["passed"])


if __name__ == "__main__":
    unittest.main()
