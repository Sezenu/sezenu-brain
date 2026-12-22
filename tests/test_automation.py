"""Isolated v0.8 fixtures. Never reads the user's settings, projects or models."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import automation
import clients
import start


class AutomationTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home = self.tmp / "Sample Brain"
        self.repo = self.tmp / "Atlas"
        self.nested = self.repo / "app"
        self.nested.mkdir(parents=True)
        start.install(self.home)

    def cli(self, *args):
        return subprocess.check_output([sys.executable, "-I", "-B", "brain.py", *args],
                                       cwd=self.home, encoding="utf8")

    def setup(self, action, *args, ok=True):
        proc = subprocess.run([sys.executable, "-B", str((Path(__file__).parents[1] / "app" / "start.py").resolve()),
                               action, str(self.home), *map(str, args)], cwd=self.tmp,
                              capture_output=True, encoding="utf8")
        self.assertEqual(proc.returncode == 0, ok, proc.stderr)
        return proc.stdout

    def hook(self, event, cwd=None, session="one", client="codex", **more):
        payload = dict(hook_event_name=event, cwd=str(cwd or self.nested), session_id=session, **more)
        cmd = [sys.executable, "-I", "-B", self.home / "integrations.py", "--global-bridge", "--client", client]
        proc = subprocess.run(cmd, input=json.dumps(payload), capture_output=True, encoding="utf8",
                              cwd=self.tmp, timeout=18)
        self.assertEqual((proc.returncode, proc.stderr), (0, ""))
        if not proc.stdout:
            return ""
        out = json.loads(proc.stdout)
        self.assertNotIn("decision", out)
        return out.get("systemMessage") or out["hookSpecificOutput"]["additionalContext"]

    def test_bridge_boundaries_and_budgets(self):
        self.cli("add", "Palette", "--body", "Ocean typography contrast", "--project", "Atlas")
        self.cli("add", "Private", "--body", "Never visible in child", "--kind", "preference")
        self.assertFalse(self.hook("SessionStart"))
        self.setup("link", "--target", self.repo)
        self.setup("policy", "--project", "Atlas", "--hint", "reviewer=ocean typography", "--agent", 180)
        self.assertIn("Palette", self.hook("SessionStart"))
        child = self.hook("SubagentStart", client="claude", agent_type="reviewer")
        self.assertIn("Palette", child)
        self.assertNotIn("Never visible", child)
        self.assertLessEqual(len(child.encode()), 540)
        self.assertFalse(self.hook("SessionStart", self.tmp))
        (self.nested / ".git").mkdir()
        self.assertFalse(self.hook("SessionStart"))
        self.setup("unlink", "--target", self.repo)
        self.assertFalse(self.hook("SessionStart", self.repo))

    def test_settings_from_an_earlier_release_are_ignored(self):
        automation.write(automation.state(self.home) / ("policy-" + automation.key("Atlas") + ".json"),
                         {"autonomy": "assisted", "review_limit": 99, "context_budget": 0, "model": "x", "start": 500})
        settings = automation.preferences(self.home, "Atlas")
        self.assertEqual((settings["start"], settings["save_retry"]), (500, True))
        self.setup("policy", "--project", "Atlas")

    def test_missing_receipts_isolated_per_session(self):
        self.setup("link", "--target", self.repo)
        self.setup("policy", "--project", "Atlas", "--save-retry", "off")
        self.assertFalse(self.hook("Stop"))
        self.assertFalse(self.hook("PostToolUse", tool_name="Read"))
        hint = self.hook("PostToolUse", tool_name="apply_patch", tool_input={"command":"private edit"})
        work = re.search(r"--work-id ([0-9a-f]{24})", hint)[1]
        self.assertFalse(self.hook("Stop", session="two"))
        self.assertFalse(self.hook("Stop", stop_hook_active=True))
        self.assertIn("without a matching", self.hook("Stop"))
        self.assertFalse(self.hook("Stop"))
        self.hook("PostToolUse", tool_name="Write")
        self.cli("handoff", "--project", "Atlas", "--done", "Fixed map", "--next", "Review", "--work-id", work)
        self.assertFalse(self.hook("Stop"))
        self.hook("PostToolUse", tool_name="Edit")
        self.cli("receipt", "--project", "Atlas", "--done", "Review", "--next", "Send",
                 "--work-id", work, "--ref", "Projects/Atlas/Atlas.md")
        self.assertFalse(self.hook("Stop"))
        self.assertFalse(self.hook("UserPromptSubmit", prompt="[no-memory] private question"))
        self.assertFalse(self.hook("PostToolUse", tool_name="Write"))
        self.assertFalse(self.hook("SubagentStart", agent_type="reviewer"))
        self.assertFalse(self.hook("Stop"))
        self.assertFalse(self.hook("SessionEnd"))
        for item in (self.home / ".sezenu-state").glob("*"):
            if item.is_file():
                self.assertNotIn(b"private question", item.read_bytes())
                self.assertNotIn(b"private edit", item.read_bytes())

    def test_child_binding_suppresses_local_parent_and_missing_session(self):
        self.setup("link", "--target", self.nested, "--project", "Child")
        self.cli("add", "Parent", "--body", "Parent only", "--project", "Atlas")
        cmd = [sys.executable, "-I", "-B", self.home / "integrations.py", "--client", "claude",
               "--root", self.repo, "--project", "Atlas"]
        out = subprocess.run(cmd, input=json.dumps(dict(hook_event_name="SessionStart", cwd=str(self.nested),
                             session_id="x")), capture_output=True, text=True, cwd=self.tmp, check=True)
        self.assertFalse(out.stdout)
        self.assertFalse(self.hook("SessionStart", session=""))
        self.assertFalse(self.hook("UserPromptSubmit", prompt="[no-memory]"+"x"*140000))
        self.assertFalse(self.hook("PostToolUse", tool_name="Edit"))
        self.assertFalse(self.hook("Stop"))

    def test_local_child_overrides_global_parent(self):
        self.setup("link", "--target", self.repo)
        self.setup("connect", "--target", self.nested, "--project", "Child", "--client", "codex")
        self.cli("add", "Parent", "--body", "Parent only", "--project", "Atlas")
        self.assertFalse(self.hook("SessionStart"))
        self.assertIn("Parent only", self.hook("SessionStart", client="claude"))
        self.assertIn("Parent only", self.hook("SessionStart", cwd=self.repo))
        self.hook("UserPromptSubmit", client="claude", prompt="[no-memory]")
        self.hook("UserPromptSubmit", client="claude")
        self.assertFalse(self.hook("SessionStart", client="claude"))

    def test_child_carries_safe_source_only(self):
        self.setup("link", "--target", self.repo)
        self.cli("add", "Palette", "--body", "Ocean typography contrast", "--project", "Atlas")
        self.assertIn("Palette", self.hook("UserPromptSubmit", prompt="Explain ocean typography"))
        self.assertIn("Palette", self.hook("SubagentStart", agent_type="builder"))
        entry, = (self.home / ".sezenu-state").glob("*.focus")
        self.assertNotIn("Palette", entry.read_text())
        self.assertNotIn("ocean", entry.read_text())
        self.hook("UserPromptSubmit", prompt="[no-memory] new topic")
        self.assertFalse(entry.exists())
        self.assertFalse(self.hook("SubagentStart", agent_type="builder"))

    def test_legacy_parent_yields_to_local_child(self):
        self.setup("connect", "--target", self.nested, "--project", "Child", "--client", "codex")
        event = json.dumps(dict(hook_event_name="SessionStart", cwd=str(self.nested), session_id="one"))
        output = subprocess.check_output([sys.executable, "-I", "-B", self.home / "integrations.py",
                                          "--root", self.repo, "--project", "Parent"],
                                         input=event, text=True, cwd=self.tmp)
        self.assertFalse(output)

    def test_global_preview_and_conflict(self):
        self.setup("link", "--target", self.repo)
        for client, file in [("claude", "settings.json"), ("codex", "hooks.json")]:
            base = self.tmp / client
            opts = ("--client", client, "--config-home", base)
            self.assertIn("--global-bridge", self.setup("global-hooks", *opts))
            self.assertFalse(base.exists())
            self.setup("global-hooks", *opts, "--apply")
            hooks = json.loads((base / file).read_text(encoding="utf8"))["hooks"]
            self.assertEqual(set(hooks), set(clients.EVENTS))
            self.setup("global-hooks", *opts, "--remove", "--apply")
            self.assertFalse((base / file).exists())
            (base / file).write_text("{}")
            self.setup("global-hooks", *opts, "--apply", ok=False)
            self.assertEqual((base / file).read_text(), "{}")

    def test_legacy_disconnect(self):
        target = self.repo / ".codex" / "hooks.json"
        target.parent.mkdir()
        target.write_bytes(clients.config(self.home, self.repo, "Atlas", "codex", legacy=True))
        opts = ("--client", "codex", "--target", self.repo, "--project", "Atlas")
        self.assertIn("legacy hooks", self.setup("status", *opts))
        self.setup("disconnect", *opts)
        self.assertFalse(target.exists())
