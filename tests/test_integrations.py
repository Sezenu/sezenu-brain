"""Offline adapter tests using only a disposable installation and synthetic notes."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import brain


class AdapterTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.root = self.home / "Connected folder"
        self.cwd = self.root / "nested"
        self.cwd.mkdir(parents=True)
        for name in ("integrations.py", "brain.py", "recall.py", "worklog.py", "continuity.py", "automation.py", "lexical.py", "retrieval.py", "agent_lookup.py", "evidence.py", "owner.py"):
            shutil.copyfile((Path(__file__).parents[1] / "app" / name), self.home / name)
        self.cli("init")

    def cli(self, *args):
        subprocess.run([sys.executable, "-I", "-B", "brain.py", *args], cwd=self.home,
                       check=True, capture_output=True)

    def hook(self, event="SessionStart", cwd=None, raw=None, **values):
        data = json.dumps(dict(hook_event_name=event, cwd=str(cwd or self.cwd),
                               session_id="fixture", **values)).encode() if raw is None else raw
        result = subprocess.run([sys.executable, "-I", "-B", str(self.home / "integrations.py"),
                                 "--project", "Map", "--root", str(self.root)],
                                cwd=self.cwd, input=data, capture_output=True, timeout=10)
        self.assertEqual((result.returncode, result.stderr), (0, b""))
        if not result.stdout:
            return ""
        out = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(out["hookEventName"], event)
        return out["additionalContext"]

    def test_resume(self):
        self.cli("add", "Shared", "--kind", "preference", "--body", "Short answers")
        self.cli("add", "Hidden", "--body", "Personal material")
        self.cli("add", "Hidden", "--project", "Else", "--kind", "preference", "--body", "Other data")
        self.cli("add", "Recent", "--project", "Map", "--body", "Recent\x1b note\u202e")
        self.cli("handoff", "--project", "Map", "--done", "Checked colors", "--next", "Print proof")
        self.cli("add", "Unsafe", "--project", "Map", "--body", "api_key = examplevalue")
        self.cli("task", "add", "Print", "--project", "Map", "--body", "Inspect images")
        self.assertIn("Inspect images", self.hook())
        result = self.hook(cwd=self.root)
        for phrase in ("Checked colors", "Print proof", "Recent note", "brain-save"):
            self.assertIn(phrase, result)
        for phrase in ("Short answers", "Other data", "Personal material", "examplevalue", "\u202e", "\x1b"):
            self.assertNotIn(phrase, result)
        self.assertLess(len(result), 3000)

    def test_checkpoint_only_records_pointers(self):
        self.cli("handoff", "--project", "Map", "--done", "Selected blue", "--next", "Inspect print")
        self.cli("task", "add", "Print", "--project", "Map")
        for event in ("PreCompact", "SessionEnd"):
            self.assertEqual(self.hook(event, prompt="private query", transcript_path="private log"), "")
            files = list((self.home / ".sezenu-state").glob("*.json"))
            self.assertEqual(len(files), 1)
            raw = files[0].read_text(encoding="utf-8")
            state = json.loads(raw)
            self.assertEqual(state["event"], event)
            self.assertIsNone(state["handoff"])
            self.assertEqual(len(state["open_tasks"]), 1)
            for text in ("private", "Selected blue", "Inspect print"):
                self.assertNotIn(text, raw)

    def test_prompt(self):
        for title in ("Colors", "Duplicate"):
            self.cli("add", title, "--project", "Map", "--body", "Ocean palette chosen for contrast")
        self.cli("add", "Ocean palette", "--project", "Other", "--body", "Hidden")
        self.cli("add", "Ocean palette", "--kind", "preference", "--body", "Also hidden")
        def snapshot():  # Start stamps of hook runs are the one thing a prompt leaves behind.
            return {p: p.stat().st_mtime_ns for p in self.home.rglob("*")
                    if "hook-runs" not in p.parts and p.name != ".sezenu-state"
                    and p.suffix != ".quotes" and p.name != "quote.key"  # Keyed hashes, no text.
                    and not p.name.startswith(("delivered-", "screened-"))}  # Source paths and dates, keyed hashes.
        before = snapshot()
        event = "UserPromptSubmit"
        result = self.hook(event, prompt="What did we choose for the ocean palette?")
        self.assertEqual(result.count("chosen for contrast"), 1)
        self.assertNotIn("hidden", result.lower())
        for prompt in ("ok", "Show my tasks", "Describe ocean wildlife"):
            self.assertFalse(self.hook(event, prompt=prompt))
        self.assertEqual(before, snapshot())

        self.assertFalse(self.hook(event, prompt="[NO-MEMORY] ocean palette"))
        self.assertFalse(self.hook("SubagentStart", agent_type="reviewer"))
        self.assertFalse(self.hook("PreCompact"))
        self.assertTrue(all(f.stat().st_size == 0 for f in (self.home / ".sezenu-state").rglob("*")
                            if f.is_file() and f.name != "quote.key"
                            and not f.name.startswith(("delivered-", "screened-"))))

    def test_a_prompt_names_no_skipped_file(self):
        folder = self.home / "Brain/Projects/Map"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "Unreadable.md").write_bytes(b"\xc3\x28 ocean")
        payload = dict(hook_event_name="UserPromptSubmit", cwd=str(self.cwd), session_id="quiet", prompt="Which ocean palette?")
        done = subprocess.run([sys.executable, "-I", "-B", self.home / "integrations.py", "--project=Map", "--root", self.root],
                              input=json.dumps(payload).encode(), capture_output=True)
        self.assertEqual((done.returncode, done.stderr), (0, b""))

    def test_only_a_local_model_gets_its_own_process(self):
        import integrations
        policy = self.home / ".sezenu-state/policy-map.json"
        policy.parent.mkdir(exist_ok=True)
        with patch.object(integrations, "HERE", self.home):
            self.assertFalse(integrations.local_model())
            for text, expected in (('{"translator": null}', False), ('{"translator": "C:/models/small.gguf"}', True), ("{", True)):
                policy.write_text(text, encoding="utf-8")
                self.assertEqual(integrations.local_model(), expected)

    def test_fail_open(self):
        self.assertFalse(self.hook("Stop"))
        self.assertFalse(self.hook(cwd=self.home))
        self.assertFalse(self.hook(cwd="relative"))
        self.assertFalse(self.hook(raw=b"{"))
        self.assertFalse(self.hook(raw=b" " * 140000 + b"{}"))
        (self.home / "Brain" / "Brain.md").unlink()
        self.assertFalse(self.hook())


if __name__ == "__main__":
    unittest.main()
