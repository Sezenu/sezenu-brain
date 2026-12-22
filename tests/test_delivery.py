"""How memory reaches a session: hook definitions, updates, unfinished runs, privacy and order. Fictional data."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import automation
import clients
import connections
import integrations
import start
import vault_library
import worklog


OTHER = {"matcher": "^Bash$", "hooks": [{"type": "command", "command": "other-guard --strict", "timeout": 7}]}


class Workspace(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home, self.target = self.base / "Private workspace", self.base / "Harbor"
        self.target.mkdir()
        self.enterContext(redirect_stdout(StringIO()))
        start.install(self.home)
        self.vault = self.home / "Brain"
        self.users = self.base / "user settings"
        self.enterContext(patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(self.users / "claude"),
                                                  "CODEX_HOME": str(self.users / "codex")}))

    def cli(self, *args, code=0):
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(self.home / "brain.py"),
                                 "--vault", str(self.vault), *args], capture_output=True, encoding="utf-8",
                                timeout=60, cwd=self.home)
        self.assertEqual(result.returncode, code, result.stderr)
        return result

    def hook(self, event="SessionStart", session="one", client="claude", **fields):
        payload = dict(hook_event_name=event, session_id=session, cwd=str(self.target), **fields)
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(self.home / "integrations.py"),
                                 "--project=Harbor", "--root=" + str(self.target), "--client=" + client],
                                input=json.dumps(payload).encode(), capture_output=True, timeout=60)
        return result.stdout.decode("utf8")

    def settings(self, path, hooks, **more):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(dict(hooks=hooks, **more), indent=2), encoding="utf-8")

    def old(self, target, project, client="claude"):
        return json.loads(clients.config(self.home, target, project, client, shell_events=True))["hooks"]

    def new(self, target, project, client="claude"):
        return json.loads(clients.config(self.home, target, project, client))["hooks"]


class Definitions(Workspace):
    def test_claude_starts_python_without_a_shell(self):
        for target in (None, self.target):
            hooks = self.new(target, "Harbor")
            self.assertEqual(list(hooks), list(clients.EVENTS))
            for event, (group,) in hooks.items():
                handler, = group["hooks"]
                self.assertEqual(handler["command"], sys.executable)
                self.assertEqual(handler["args"][:5], ["-I", "-B", "-X", "utf8", str(self.home / "integrations.py")])
                self.assertNotIn("shell", handler)
                self.assertEqual(handler["timeout"], {"SessionEnd": 3, "PostToolUse": 10}.get(event, 20))
        codex = self.new(self.target, "Harbor", "codex")["SessionStart"][0]["hooks"][0]
        self.assertNotIn("args", codex)
        self.assertIn("integrations.py", codex["command"])

    def test_the_new_definition_runs(self):
        self.cli("handoff", "--project", "Harbor", "--done", "Painted the north pier", "--next", "Varnish it")
        handler = self.new(self.target, "Harbor")["SessionStart"][0]["hooks"][0]
        payload = dict(hook_event_name="SessionStart", session_id="exec", cwd=str(self.target))
        out = subprocess.check_output([handler["command"], *handler["args"]], input=json.dumps(payload).encode(),
                                      timeout=60)
        self.assertIn(b"north pier", out)

    def test_update_moves_user_and_project_definitions(self):
        user = self.users / "claude" / "settings.json"
        linked = self.base / "Atlas"
        local = linked / ".claude" / "settings.local.json"
        codex = linked / ".codex" / "hooks.json"
        automation.write(automation.state(self.home) / "routes.json", {os.path.normcase(str(linked)): "Atlas"})
        for path, hooks in ((user, self.old(None, None)), (local, self.old(linked, "Atlas"))):
            hooks["PreToolUse"] = [OTHER, *hooks["PreToolUse"]]
            hooks["Notification"] = [OTHER]
            self.settings(path, hooks, model="kept", permissions={"allow": ["Read"]})
        self.settings(codex, self.old(linked, "Atlas", "codex"))
        start.update(self.home)
        for path, target, project in ((user, None, None), (local, linked, "Atlas")):
            with self.subTest(path=path.name):
                doc = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual((doc["model"], doc["permissions"]), ("kept", {"allow": ["Read"]}))
                hooks = doc["hooks"]
                self.assertEqual(hooks.pop("PreToolUse"), [OTHER])
                self.assertEqual(hooks.pop("Notification"), [OTHER])
                self.assertEqual(hooks, self.new(target, project))
        self.assertEqual(codex.read_bytes(), clients.config(self.home, linked, "Atlas", "codex"))
        before = user.read_bytes()
        start.update(self.home)
        self.assertEqual(user.read_bytes(), before)

    def test_an_edited_group_is_reported_and_left(self):
        user = self.users / "claude" / "settings.json"
        hooks = self.old(None, None)
        hooks["Stop"][0]["hooks"][0]["timeout"] = 45
        edited = hooks["Stop"][0]
        self.settings(user, hooks)
        with redirect_stdout(StringIO()) as out:
            start.update(self.home)
        self.assertIn("Edited Sezenu hook left as it is", out.getvalue())
        self.assertIn("Stop", out.getvalue())
        found = json.loads(user.read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(found["Stop"], [edited])
        self.assertEqual(found["SessionStart"], self.new(None, None)["SessionStart"])
        self.assertNotIn("PreToolUse", found)
        automation.write(automation.state(self.home) / "routes.json", {os.path.normcase(str(self.target)): "Harbor"})
        plan = connections.merge(self.home, None, "Harbor", "claude", user.parent)
        self.assertEqual((plan["edited_left_unchanged"], plan["changed"]), (["Stop"], []))

    def test_connect_replaces_an_earlier_whole_file_and_keeps_others(self):
        local = self.target / ".claude" / "settings.local.json"
        hooks = self.old(self.target, "Harbor")
        hooks["Stop"].append(OTHER)
        self.settings(local, hooks)
        args = dict(action="connect", workspace=self.home, project="Harbor", client="claude", target=self.target)
        clients.manage(Namespace(**args))
        found = json.loads(local.read_text(encoding="utf-8"))["hooks"]
        self.assertEqual(found["Stop"], [*self.new(self.target, "Harbor")["Stop"], OTHER])
        self.assertNotIn("PreToolUse", found)

    def test_a_global_and_a_project_hook_do_not_both_act(self):
        automation.write(automation.state(self.home) / "routes.json", {os.path.normcase(str(self.target)): "Harbor"})
        self.cli("handoff", "--project", "Harbor", "--done", "Painted the north pier", "--next", "Varnish it")
        self.settings(self.target / ".claude" / "settings.local.json", self.new(self.target, "Harbor"))
        payload = dict(hook_event_name="SessionStart", session_id="both", cwd=str(self.target))
        command = [sys.executable, "-I", "-B", str(self.home / "integrations.py"), "--global-bridge", "--client=claude"]
        self.assertEqual(subprocess.check_output(command, input=json.dumps(payload).encode(), timeout=60), b"")
        self.assertIn("north pier", self.hook(session="both"))


class Unfinished(Workspace):
    def stamp(self, event, age, done=False):
        folder = self.home / ".sezenu-state" / "hook-runs"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{time.time_ns() - int(age * 1e9):020d}-1-{event}{'.done' if done else ''}").touch()

    def test_doctor_and_the_next_start_show_them(self):
        self.hook()
        self.assertFalse(integrations.unfinished(self.home))
        self.assertIn("Unfinished among the last 20 hooks: none", self.cli("doctor").stdout)
        self.stamp("Stop", 90)
        self.stamp("Stop", 80)
        self.stamp("PostToolUse", 1)  # Still running.
        self.assertNotIn("did not finish", self.hook(session="two"))
        self.stamp("SessionStart", 70)
        self.assertIn("Stop 2", self.cli("doctor").stdout)
        self.assertIn("3 of the last 20 memory hooks did not finish", self.hook(session="three"))
        for index in range(20):
            self.stamp("Stop", 40 + index, done=True)
        self.assertNotIn("did not finish", self.hook(session="four"))


class Private(Workspace):
    def test_a_private_note_reaches_no_automatic_path(self):
        folder = self.vault / "Projects" / "Harbor"
        folder.mkdir(parents=True)
        note = folder / "Lantern.md"
        note.write_text("---\nvisibility: private\n---\n# Lantern\n\nKind: decision  \nCreated: 2026-01-02T00:00:00+00:00  \n\n"
                        "The harbor lantern stays violet.\n", encoding="utf-8")
        (folder / "Lantern by hand.md").write_text("---\nprivate: true\n---\n\nThe harbor lantern code is heron.\n", encoding="utf-8")
        self.cli("add", "Tide table", "--project", "Harbor", "--kind", "decision", "--body", "Read the tide table daily.")
        source = "Projects/Harbor/Lantern.md"
        start_text = self.hook()
        self.assertIn("tide table", start_text)
        prompt = self.hook("UserPromptSubmit", prompt="What did we decide about the harbor lantern?")
        ticket = re.search(r'--ticket\W+([0-9a-f]{24})', prompt)[1]
        found = self.cli("agent-search", "--project=Harbor", "--ticket", ticket, "--english", "harbor lantern colour").stdout
        self.cli("recall-detail", "--project", "Harbor", "--source", source, code=2)
        server = [sys.executable, "-I", "-B", str(self.home / "memory_server.py"), "--project=Harbor"]
        frames = [dict(id=1, method="initialize", params=dict(protocolVersion="2025-06-18")),
                  dict(method="notifications/initialized"),
                  dict(id=2, method="tools/call", params=dict(name="memory_search", arguments=dict(query="harbor lantern"))),
                  dict(id=3, method="tools/call", params=dict(name="memory_recent", arguments=dict(limit=20))),
                  dict(id=4, method="tools/call", params=dict(name="memory_read", arguments=dict(source=source)))]
        mcp = subprocess.check_output(server, input="".join(json.dumps(dict(jsonrpc="2.0", **f)) + "\n" for f in frames),
                                      encoding="utf-8", timeout=60)
        for text in (start_text, prompt, found, mcp):
            self.assertNotIn("violet", text)
            self.assertNotIn("heron", text)
        self.assertIn("violet", self.cli("read", source, "--project", "Harbor").stdout)
        self.assertIn('the property "visibility"', self.cli("doctor", "--names", code=0).stdout)


class Saved(Workspace):
    def test_a_locked_ledger_does_not_fail_a_written_handoff(self):
        self.hook()
        work = worklog.session("Harbor", "claude", "one")
        path = self.home / ".sezenu-state" / "continuity.sqlite3"
        lock = sqlite3.connect(path, isolation_level=None)
        try:
            lock.execute("BEGIN EXCLUSIVE")
            result = self.cli("handoff", "--project", "Harbor", "--done", "Painted the north pier",
                              "--next", "Varnish it", "--work-id", work)
        finally:
            lock.close()
        self.assertIn("Saved: Projects/Harbor/Handoff", result.stdout)
        self.assertIn("Warning: saved", result.stderr)
        self.assertEqual(len(list((self.vault / "Projects" / "Harbor").glob("Handoff*"))), 1)


class LiveFirst(Workspace):
    def setUp(self):
        super().setUp()
        source = self.base / "old notes"
        source.mkdir()
        (source / "lantern.md").write_text("# Harbor lantern colour\n\nThe harbor lantern colour was amber long ago.\n", encoding="utf-8")
        (source / "crane.md").write_text("# South crane grease\n\nThe south crane takes lithium grease.\n", encoding="utf-8")
        preview = vault_library.inventory(self.home, "attic", source)
        vault_library.inventory(self.home, "attic", source, preview["preview"])
        self.cli("add", "Harbor lantern colour", "--project", "Harbor", "--kind", "decision",
                 "--body", "The harbor lantern colour is violet.")
        self.cli("workspace", "mount", "--project", "Harbor", "--library", "attic", "--path", ".", "--approve")

    def test_live_notes_come_first(self):
        question = "What is the harbor lantern colour?"
        rows = json.loads(self.cli("search", question, "--project", "Harbor", "--json").stdout)
        self.assertEqual([r["source"].split("/")[0] for r in rows], ["Projects", "Library"])
        prompt = self.hook("UserPromptSubmit", prompt=question)
        self.assertIn("violet", prompt)
        if "amber" in prompt:
            self.assertLess(prompt.index("violet"), prompt.index("amber"))

    def test_an_archive_only_answer_is_found_and_still_asks_for_a_lookup(self):
        prompt = self.hook("UserPromptSubmit", prompt="What grease did we choose for the south crane?")
        self.assertIn("lithium", prompt)
        self.assertIn("agent-search", prompt)
        ticket = re.search(r'--ticket\W+([0-9a-f]{24})', prompt)[1]
        found = self.cli("agent-search", "--project=Harbor", "--ticket", ticket, "--english", "south crane grease").stdout
        self.assertIn('"results"', found)
        rows = json.loads(self.cli("search", "south crane grease", "--project", "Harbor", "--json").stdout)
        self.assertTrue(rows[0]["source"].startswith("Library/"))


if __name__ == "__main__":
    unittest.main()
