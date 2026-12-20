"""Disposable fixtures for the local switch and the hook routing contract."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import automation
import brain
import clients
import continuity
import cutover
import integrations
import worklog


class SwitchTests(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(redirect_stdout(StringIO()))
        self.old, self.new, self.repo, self.other, self.settings = [
            base / n for n in ("old", "new", "repo", "other", "settings")]
        self.nested = self.repo / "inner"
        (self.nested / ".git").mkdir(parents=True)
        self.settings.mkdir()
        self.other.mkdir()
        for home in (self.old, self.new):
            home.mkdir()
            brain.open_vault(home / "Brain", True)
            (home / "integrations.py").write_bytes(Path(integrations.__file__).read_bytes())
            automation.write(automation.state(home) / "routes.json",
                             {os.path.normcase(str(self.repo)): "Atlas",
                              os.path.normcase(str(self.other)): "Other"})
            automation.write(automation.state(home) / "workspaces.json",
                             {"other": {"status": "paused"}})
        self.options = dict(source=self.old, destination=self.new, client="codex", target=self.repo,
                            config_home=self.settings, unrelated=["lint"], boundaries=[self.nested])
        self.path = self.repo / clients.CLIENTS["codex"][1]
        self.path.parent.mkdir()
        self.config = json.loads(clients.config(self.old, self.repo, "Atlas", "codex"))
        self.config["trust"] = {"keep": True}
        self.extra = {"hooks": [{"type": "command", "command": "lint"}]}
        self.config["hooks"]["Stop"].append(self.extra)
        self.original = json.dumps(self.config).encode() + b"\r\n"
        self.path.write_bytes(self.original)

    def preview(self):
        return cutover.plan(**self.options)[0]

    def test_round_trip_and_conflicts(self):
        preview = self.preview()
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(preview["boundaries"][0][1], [".git"])
        token = preview["plan"]
        self.path.write_bytes(self.original + b" ")
        with self.assertRaises(ValueError):
            cutover.apply(self.options, token)
        self.path.write_bytes(self.original)
        code = cutover.apply(self.options, token)
        changed = self.path.read_bytes()
        expected = json.loads(clients.config(self.new, self.repo, "Atlas", "codex"))
        expected["trust"] = self.config["trust"]
        expected["hooks"]["Stop"].append(self.extra)
        self.assertEqual(json.loads(changed), expected)
        self.assertNotIn("plan", self.preview())
        self.path.write_bytes(changed + b" ")
        with self.assertRaises(ValueError):
            cutover.rollback(self.new, self.repo, "codex", code)
        self.assertEqual(self.path.read_bytes(), changed + b" ")
        self.path.write_bytes(changed)
        cutover.rollback(self.new, self.repo, "codex", code)
        self.assertEqual(self.path.read_bytes(), self.original)
        self.assertEqual(self.preview(), preview)

    def test_other_client_and_changed_routes(self):
        self.options["client"] = "claude"
        path = self.repo / clients.CLIENTS["claude"][1]
        path.parent.mkdir()
        original = clients.config(self.old, self.repo, "Atlas", "claude")
        incomplete = json.loads(original)
        del incomplete["hooks"]["PostToolUseFailure"]
        path.write_bytes(json.dumps(incomplete).encode())
        self.assertNotIn("plan", self.preview())
        path.write_bytes(original)
        token = self.preview()["plan"]
        storage = automation.state(self.new) / "routes.json"
        storage.write_bytes(storage.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            cutover.apply(self.options, token)
        code = cutover.apply(self.options, self.preview()["plan"])
        self.assertEqual(path.read_bytes(), clients.config(self.new, self.repo, "Atlas", "claude"))
        self.assertEqual(self.path.read_bytes(), self.original)
        cutover.rollback(self.new, self.repo, "claude", code)
        self.assertEqual(path.read_bytes(), original)

    def test_unknown_and_duplicate(self):
        hooks = self.config["hooks"]["Stop"]
        hooks.append(hooks[0])
        self.path.write_text(json.dumps(self.config))
        self.assertNotIn("plan", self.preview())
        self.path.write_bytes(self.original)
        self.extra["hooks"][0]["command"] = "wrapper -EncodedCommand AAAA"
        (self.settings / "hooks.json").write_text(json.dumps({"hooks": {"Stop": [self.extra]}}))
        with patch("subprocess.run", side_effect=AssertionError):
            report = self.preview()
        self.assertEqual(report["global"][0][-1], "unknown")
        self.assertNotIn("plan", report)
        self.assertNotIn("AAAA", str(report))

    def test_worker_scope_and_handoff(self):
        cutover.apply(self.options, self.preview()["plan"])
        self.enterContext(patch.object(integrations, "HERE", self.new))
        self.enterContext(patch.object(worklog, "__file__", str(self.new / "worklog.py")))
        automation.write(automation.state(self.new) / ("policy-" + automation.key("Atlas") + ".json"),
                         {"agent_search": "off", "autonomy": "assisted", "save_retry": True})
        args = Namespace(project="Atlas", root=self.repo, client="codex", lexical=False,
                         global_bridge=False)

        def event(name, folder, **extra):
            with redirect_stdout(StringIO()) as output:
                integrations.worker(args, dict(cwd=str(folder), hook_event_name=name,
                                               session_id="demo", **extra))
            return output.getvalue()

        for folder in (self.other, self.nested):
            event("PostToolUse", folder, tool_name="Edit")
        self.assertFalse(continuity.report(self.new, "Atlas")["gaps"])
        event("UserPromptSubmit", self.repo, prompt="[no-memory] private")
        event("PostToolUse", self.repo, tool_name="Edit")
        self.assertFalse(continuity.report(self.new, "Atlas")["gaps"])
        event("UserPromptSubmit", self.repo, prompt="Update atlas")
        event("PostToolUse", self.repo, tool_name="Edit")
        work = worklog.session("Atlas", "codex", "demo")
        self.assertEqual(continuity.report(self.new, "Atlas")["gaps"], [work])
        self.assertIn("block", event("Stop", self.repo))
        self.assertFalse(event("Stop", self.repo))
        vault = self.new / "Brain"
        ref = brain.save_note(vault, project="Atlas", title="Result", kind="handoff", body="Blue")["source"]
        worklog.acknowledge(vault, "Atlas", work, ref)
        self.assertEqual(continuity.source(self.new, "Atlas", work), ref)
        self.assertFalse(continuity.report(self.new, "Atlas")["gaps"])
        self.assertFalse(event("Stop", self.repo))
