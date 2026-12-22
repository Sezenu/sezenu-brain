"""Disposable tests for the once-per-turn change check and small contexts."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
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

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.root), "-c", "user.name=a", "-c", "user.email=a@example.invalid", *args],
                       check=True, capture_output=True)

    def said(self, event="Stop", **extra):
        payload = dict(hook_event_name=event, cwd=str(self.root), session_id="one", **extra)
        with redirect_stdout(StringIO()) as out:
            integrations.worker(self.args, payload)
        return json.loads(out.getvalue() or "{}")

    def test_shell_change_in_a_checkout_is_reminded_once(self):
        self.git("init", "-q")
        (self.root / "tracked.txt").write_text("one")
        self.git("add", "tracked.txt")
        self.git("commit", "-qm", "start")
        self.said("SessionStart")
        self.assertEqual(self.said(), {})
        (self.root / "hidden-name").write_text("hidden-content")
        reason = self.said()["reason"]
        self.assertIn("Verify ownership", reason)
        self.assertIn(self.work, reason)
        self.assertEqual(self.said(), {})
        self.assertEqual(continuity.report(self.home, "Map")["gaps"], [self.work])
        for file in automation.state(self.home).rglob("*"):
            if file.is_file():
                self.assertNotIn(b"hidden-", file.read_bytes())

    def test_a_commit_and_a_further_edit_of_a_listed_file_change_the_stamp(self):
        self.git("init", "-q")
        first = worklog.project_stamp(self.home, self.root)
        (self.root / "a.txt").write_text("one")
        listed = worklog.project_stamp(self.home, self.root)
        (self.root / "a.txt").write_text("longer")
        edited = worklog.project_stamp(self.home, self.root)
        self.git("add", "a.txt")
        self.git("commit", "-qm", "add")
        seen = [first, listed, edited, worklog.project_stamp(self.home, self.root)]
        self.assertEqual(len(set(seen)), 4)
        self.assertNotIn(None, seen)

    def test_the_workspace_does_not_count_its_own_state(self):
        self.git("init", "-q")
        workspace = self.root / "Notes"
        (workspace / "Brain").mkdir(parents=True)
        first = worklog.project_stamp(workspace, self.root)
        (workspace / "Brain" / "note.md").write_text("saved")
        (workspace / ".sezenu-state").mkdir()
        (workspace / ".sezenu-state" / "ledger").write_text("busy")
        self.assertEqual(worklog.project_stamp(workspace, self.root), first)

    def test_unknown_stamp_never_reminds(self):
        self.said("SessionStart")
        (self.root / "example").write_text("a")
        with patch.object(worklog, "project_stamp", return_value=None):
            self.assertEqual(self.said(), {})

    def test_changes_without_a_checkout_privacy_and_helpers(self):
        self.said("SessionStart")
        (self.root / "example").write_text("a")
        self.assertEqual(self.said(agent_id="helper"), {})
        self.assertEqual(self.said(waiting=True), {})
        self.said("UserPromptSubmit", prompt="[no-memory]")
        self.assertEqual(self.said(), {})
        self.said("UserPromptSubmit", prompt="Carry on with the map")
        self.assertEqual(self.said(), {})
        (self.root / "example").write_text("updated")
        self.assertIn("block", json.dumps(self.said()))

    def test_saved_changes_are_not_brought_up_again(self):
        self.said("SessionStart")
        (self.root / "example").write_text("a")
        ref = brain.save_note(self.vault, project="Map", title="Result", body="Verified", kind="handoff")["source"]
        worklog.acknowledge(self.vault, "Map", self.work, ref)
        self.assertEqual(self.said(), {})
        self.assertFalse(continuity.report(self.home, "Map")["gaps"])

    def test_no_hooks_around_shell_commands(self):
        for client in clients.CLIENTS:
            hooks = json.loads(clients.config(self.home, self.root, "Map", client))["hooks"]
            self.assertFalse({"PreToolUse", "PostToolUseFailure"} & set(hooks))
            self.assertNotRegex("Bash", hooks["PostToolUse"][0]["matcher"])
            self.assertRegex("Edit", hooks["PostToolUse"][0]["matcher"])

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
