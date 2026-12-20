"""Disposable tests for metadata-only shell observation and small contexts."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import automation
import autonomy
import brain
import clients
import continuity
import integrations
import worklog


class ShellTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.enterContext(patch.object(integrations, "HERE", self.home))
        self.enterContext(patch.object(worklog, "__file__", str(self.home / "worklog.py")))
        self.vault = brain.open_vault(self.home / "Brain", True)
        self.root = self.home / "Example"
        self.root.mkdir()
        self.args = Namespace(project="Map", root=self.root, client="claude", lexical=False, global_bridge=False)
        self.work = worklog.session("Map", "claude", "one")

    def hook(self, event, **extra):
        payload = dict(hook_event_name=event, cwd=str(self.root), session_id="one", **extra)
        with redirect_stdout(StringIO()) as out:
            integrations.worker(self.args, payload)
        return json.loads(out.getvalue() or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")

    def shell(self, event, **extra):
        return self.hook(event, tool_name="Bash", tool_use_id="hidden-tool-id",
                         tool_input={"command": "hidden-command"}, tool_response="hidden-output", **extra)

    def test_failure_then_editor_and_receipt(self):
        self.shell("PreToolUse")
        self.assertFalse(self.shell("PostToolUse"))
        self.assertFalse(continuity.report(self.home, "Map")["gaps"])
        continuity.start(self.home, "Map", worklog.session("Map", "codex", "two"), "codex")
        self.shell("PreToolUse")
        (self.root / "hidden-name").write_text("hidden-content")
        result = self.shell("PostToolUseFailure")
        self.assertIn("failed", result)
        self.assertIn("Verify ownership", result)
        self.assertFalse(self.hook("PostToolUse", tool_name="Edit"))
        self.assertEqual(continuity.report(self.home, "Map")["gaps"], [self.work])
        ref = brain.save_note(self.vault, project="Map", title="Result", body="Verified", kind="handoff")["source"]
        worklog.acknowledge(self.vault, "Map", self.work, ref)
        self.assertFalse(continuity.report(self.home, "Map")["gaps"])
        for file in automation.state(self.home).iterdir():
            if file.is_file():
                self.assertNotIn(b"hidden-", file.read_bytes())

    def test_edit_and_privacy(self):
        self.shell("PreToolUse")
        (self.root / "example").write_text("a")
        self.assertIn(self.work, self.shell("PostToolUse"))
        self.shell("PreToolUse")
        self.hook("UserPromptSubmit", prompt="[no-memory]")
        self.shell("PreToolUse")
        self.assertFalse(list(automation.state(self.home).glob("*.shell-*")))
        (self.root / "example").write_text("updated")
        self.assertFalse(self.shell("PostToolUse", exit_code=1))
        self.assertFalse(continuity.report(self.home, "Map")["gaps"])

    def test_matchers_and_old_config(self):
        for client in clients.CLIENTS:
            hooks = json.loads(clients.config(self.home, self.root, "Map", client))["hooks"]
            for event in ("PreToolUse", "PostToolUse"):
                self.assertRegex("Bash", hooks[event][0]["matcher"])
            self.assertNotRegex("Edit", hooks["PreToolUse"][0]["matcher"])
            self.assertRegex("Edit", hooks["PostToolUse"][0]["matcher"])
            self.assertEqual("PostToolUseFailure" in hooks, client == "claude")
            old = json.loads(clients.config(self.home, self.root, "Map", client, editor_only=True))["hooks"]
            self.assertNotIn("PreToolUse", old)
            self.assertNotRegex("Bash", old["PostToolUse"][0]["matcher"])

    def test_minimum_external_parallel_with_pending_review(self):
        project = "猫" * 66 + "aa"
        self.args.project = project
        work = worklog.session(project, "claude", "one")
        continuity.start(self.home, project, worklog.session(project, "codex", "two"), "codex")
        automation.write(automation.state(self.home) / ("policy-" + automation.key(project) + ".json"),
                         {"start": 128})
        with patch.object(autonomy, "opening", return_value=["pinned " * 100]) as opening:
            result = self.hook("SessionStart")
        self.assertFalse(opening.call_args.kwargs["allow_review"])
        self.assertIn("--project=" + json.dumps(project, ensure_ascii=False), result)
        self.assertIn("--work-id " + work, result)
        self.assertIn("Another session", result)
        self.assertNotIn("Private local argv", result)
        self.assertLessEqual(len(result.encode()), 384)

    def test_small_budget_does_not_reserve_real_review(self):
        import memory_review
        author = worklog.session("Map", "codex", "author")
        continuity.start(self.home, "Map", author, "codex")
        source = brain.save_note(self.vault, project="Map", title="Dock", kind="decision",
                                 body="Use a violet beacon.")["source"]
        self.assertTrue(memory_review.enqueue(self.vault, "Map", author, source))
        policy = automation.state(self.home) / ("policy-" + automation.key("Map") + ".json")
        automation.write(policy, {"start": 128})
        self.assertNotIn("--grant=", self.hook("SessionStart"))
        automation.write(policy, {"start": 1200})
        with patch("maintenance.due", side_effect=OSError):
            self.assertIn("--grant=", self.hook("SessionStart"))

    def test_whole_multilingual_blocks(self):
        line = "source " + "路径/" * 60 + "Résumé.md"
        size = len(line.encode())
        self.assertEqual(integrations.pack([line], size - 1), "")
        self.assertEqual(integrations.pack([line], size), line)
        grant = "--grant=" + "a" * 32
        self.assertEqual(integrations.pack([line, grant], size + len(grant)), line)
        self.assertEqual(integrations.pack([line, grant], size + len(grant) + 1), line + "\n" + grant)
