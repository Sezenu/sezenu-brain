"""Synthetic multi-client hook tests. Only a disposable installation is opened."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import agent_lookup
import automation
import brain
import continuity
import integrations
import worklog


class ContinuityTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(integrations, "HERE", self.home))
        self.enterContext(patch.object(worklog, "__file__", str(self.home / "worklog.py")))
        self.enterContext(redirect_stdout(StringIO()))
        self.root = brain.open_vault(self.home / "Brain", True)
        self.project = "Map"
        self.a = worklog.session("Map", "codex", "private-session")
        self.b = worklog.session("Map", "claude", "private-session")

    def hook(self, event, client="codex", fallback=False, **kwargs):
        args = Namespace(project="Map", root=self.home, client=client, lexical=fallback, global_bridge=False)
        payload = dict(hook_event_name=event, cwd=str(self.home), session_id="private-session", **kwargs)
        with redirect_stdout(StringIO()) as output:
            integrations.worker(args, payload)
        return json.loads(output.getvalue() or "{}")

    def save(self, work, body):
        ref = brain.save_note(self.root, project="Map", title="Handoff", kind="handoff", body=body)["source"]
        worklog.acknowledge(self.root, "Map", work, ref)
        return ref

    def report(self):
        return continuity.report(self.home, "Map")

    def test_thread_sources_and_checkpoint(self):
        self.hook("SessionStart")
        self.assertIn("Another session", str(self.hook("SessionStart", "claude")))
        ref = self.save(self.a, "Blue sail")
        self.save(self.b, "Red sail")
        self.hook("PreCompact")
        checkpoint = automation.read(automation.state(self.home) / integrations.checkpoint_name("Map"), {})
        self.assertEqual((checkpoint["work_id"], checkpoint["handoff"]), (self.a, ref))
        self.assertEqual(continuity.resume(self.root, "Map", self.a)["handoff"], "Blue sail")
        self.assertEqual(continuity.resume(self.root, "Map", self.b)["handoff"], "Red sail")
        self.hook("PostToolUse", tool_name="Edit")
        self.assertTrue(continuity.resume(self.root, "Map", self.a)["pending"])
        self.assertFalse(continuity.resume(self.root, "Map", self.b)["pending"])
        with self.assertRaises(ValueError):
            continuity.resume(self.root, "Other", self.a)
        (self.root / ref).write_text("api_key = private", encoding="utf8")
        with self.assertRaises(ValueError):
            continuity.resume(self.root, "Map", self.a)

    def test_no_match_never_inherits_project_handoff(self):
        self.save(self.b, "Red sail")
        self.hook("PostToolUse", tool_name="Edit")
        self.hook("SessionEnd")
        checkpoint = automation.read(automation.state(self.home) / integrations.checkpoint_name("Map"), {})
        self.assertIsNone(checkpoint["handoff"])
        self.assertEqual(self.report()["gaps"], [self.a])
        self.save(self.a, "Recovered")
        self.assertFalse(self.report()["gaps"])
        self.assertEqual(continuity.resume(self.root, "Map", self.a)["handoff"], "Recovered")

    def test_exit_gap_skip_and_reopen(self):
        automation.write(automation.state(self.home) / ("policy-" + automation.key("Map") + ".json"),
                         {"save_retry":False})
        self.hook("PostToolUse", tool_name="Write", is_error=True)
        self.assertFalse(self.report()["gaps"])
        self.hook("PostToolUse", tool_name="Write")
        self.assertIn("systemMessage", self.hook("Stop"))
        self.assertFalse(self.hook("Stop"))
        self.hook("SessionEnd")
        row, = self.report()["sessions"]
        self.assertEqual(row["status"], "gap")
        self.assertLessEqual(row["first_edit"], row["last_edit"])
        self.assertTrue(row["ended"])
        with self.assertRaises(ValueError):
            continuity.skip(self.home, "Map", self.b)
        self.assertEqual(self.report()["gaps"], [self.a])
        continuity.skip(self.home, "Map", self.a)
        self.assertFalse(self.report()["gaps"])
        self.hook("PostToolUse", tool_name="Edit")
        self.assertEqual(self.report()["gaps"], [self.a])
        self.save(self.a, "Ready")
        self.assertFalse(self.report()["gaps"])

    def test_one_retry_and_english_priority(self):
        automation.write(automation.state(self.home) / ("policy-" + automation.key("Map") + ".json"),
                         {"save_retry": True})
        self.hook("PostToolUse", tool_name="Edit")
        self.assertFalse(self.hook("Stop", stop_hook_active=True))
        retry = self.hook("Stop")
        self.assertEqual(retry["decision"], "block")
        self.assertFalse(self.hook("UserPromptSubmit", prompt=retry["reason"]))
        self.hook("PostToolUse", tool_name="Edit")
        self.assertNotIn("decision", self.hook("Stop"))
        ref = self.save(self.a, "Ready")
        # Right after a handoff, further edits stay pending without another request.
        self.assertFalse(self.hook("PostToolUse", tool_name="Edit"))
        self.assertFalse(self.hook("Stop"))
        self.assertEqual(self.report()["gaps"], [self.a])
        earlier = time.time() - 3600
        os.utime(self.root / ref, (earlier, earlier))
        with patch.object(agent_lookup, "stop", return_value={"decision": "block", "reason": "English"}):
            self.assertIn("English If edits need a handoff", self.hook("Stop")["reason"])
        self.assertFalse(self.hook("Stop"))

    def test_privacy_and_health(self):
        self.hook("PostToolUse", tool_name="Edit")
        self.hook("UserPromptSubmit", prompt="[no-memory] private-prompt")
        self.hook("PostToolUse", tool_name="Edit")
        self.hook("SessionEnd")
        self.assertFalse(self.report()["gaps"])
        self.hook("SubagentStart", "claude", fallback=True)
        with patch.object(brain, "open_vault", side_effect=ValueError("private-error")):
            with self.assertRaises(ValueError):
                self.hook("SessionStart")
        hooks = self.report()["hooks"]
        self.assertTrue(hooks["claude"]["last_fallback"])
        self.assertTrue(hooks["codex"]["last_success"])
        self.assertTrue(hooks["codex"]["last_error"])
        self.assertFalse(continuity.report(self.home, "Other")["hooks"])
        for path in automation.state(self.home).iterdir():
            if path.is_file():
                self.assertNotIn(b"private-", path.read_bytes())
