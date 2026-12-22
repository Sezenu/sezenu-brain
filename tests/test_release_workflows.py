"""Release workflows exercised only in disposable projects."""
import argparse
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import agent_lookup
import automation
import brain
import connections
import continuity
import devices
import evidence
import learning
import recall
import safe_write
import start
import worklog


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.tmp / "Notebook"
        self.root = self.home / "Brain"
        self.enterContext(redirect_stdout(io.StringIO()))
        start.install(self.home)
        self.folder, _ = brain.ensure_project(self.root, "Atlas")

    def test_learning_is_opt_in(self):
        text = "I prefer compact monochrome dashboards."
        config = automation.state(self.home) / ("policy-" + automation.key("Atlas") + ".json")
        for value in (False, "off", "false"):
            automation.write(config, {"learning": value})
            learning.observe(self.home, "Atlas", "demo", text)
            self.assertFalse(learning.review(self.root, "Atlas")["proposals"])
        automation.write(config, {"learning": True, "autonomy": "assisted"})
        for q in [text, text, "I prefer password: red", "[no-memory] I prefer red"]:
            learning.observe(self.home, "Atlas", "demo", q)
        row, = learning.review(self.root, "Atlas")["proposals"]
        self.assertEqual(row["count"], 2)
        self.assertFalse(list(brain.notes(self.root, self.folder)))
        learning.decide(self.root, "Atlas", row["id"], "approve")
        self.assertEqual(next(brain.notes(self.root, self.folder)).kind, "preference")
        with self.assertRaises(ValueError):
            learning.decide(self.root, "Atlas", row["id"], "approve")
        sibling = brain.open_vault(self.home/"Sibling", True)
        with self.assertRaises(ValueError):
            learning.run(sibling, argparse.Namespace(project="Atlas", approve=None, dismiss=None))

    def test_exchange_and_conflict(self):
        shared = self.tmp/"Shared"
        shared.mkdir()
        path = self.folder/"item.md"
        path.write_text("First")
        def exchange(token=None):
            return devices.exchange(self.root, "Atlas", shared, token)
        preview = exchange()
        self.assertFalse(list(shared.iterdir()))
        exchange(preview["preview"])
        remote = shared/"Sezenu-Atlas"/"item.md"
        self.assertEqual(remote.read_text(), "First")
        remote.write_text("Second")
        exchange(exchange()["preview"])
        self.assertEqual(path.read_text(), "Second")
        path.write_text("Three")
        plan = exchange()
        remote.write_text("Four")
        with self.assertRaises(ValueError):
            exchange(plan["preview"])
        self.assertEqual(exchange()["changes"][0]["action"], "conflict")
        with self.assertRaises(ValueError):
            exchange(exchange()["preview"])
        self.assertEqual(remote.read_text(), "Four")
        remote.unlink()
        self.assertEqual(exchange()["changes"][0]["action"], "missing")
        path.write_text("[no-memory] private")
        with self.assertRaises(ValueError):
            exchange()

    def test_racing_edit_preserved(self):
        path = self.tmp / "prior"
        path.write_bytes(b"prior")
        rename = safe_write.os.rename
        def race(source, dest):
            path.write_bytes(b"external change")
            rename(source, dest)
        with patch.object(safe_write.os, "rename", race), self.assertRaises(ValueError):
            safe_write.replace(path, b"prior", b"new")
        self.assertEqual(path.read_bytes(), b"external change")

    @unittest.skipIf(sys.platform == "win32", "POSIX open-file semantics")
    def test_open_handle_survives_exchange(self):
        path = self.tmp / "open"
        path.write_bytes(b"before")
        with path.open("r+b") as editor:
            saved = safe_write.replace(path, b"before", b"after")
            editor.write(b"late save")
        self.assertEqual(saved.read_bytes(), b"late save")
        self.assertEqual(path.read_bytes(), b"after")

    def test_hooks_merge(self):
        directory = self.tmp/"client"
        directory.mkdir()
        path = directory/"hooks.json"
        other = {"hooks":{"Stop":[{"hooks":[{"type":"command","command":"other"}]}]},"other":True}
        path.write_text(json.dumps(other))
        automation.write(automation.state(self.home)/"routes.json", {str(self.tmp):"Atlas"})
        def plan(token=None, remove=False):
            return connections.merge(self.home, None, "Atlas", "codex", directory, remove, token)
        first = plan()
        self.assertEqual(json.loads(path.read_text()), other)
        plan(first["preview"])
        self.assertFalse(plan()["changed"])
        with self.assertRaises(ValueError):
            automation.write(automation.state(self.tmp)/"routes.json", {str(self.tmp):"Atlas"})
            connections.merge(self.tmp, None, "Atlas", "codex", directory)
        plan(plan(remove=True)["preview"], True)
        self.assertEqual(json.loads(path.read_text()), other)
        import clients
        previous = json.loads(clients.config(self.home, None, "Atlas", "codex", shell_events=True))
        previous["hooks"]["Stop"].extend(other["hooks"]["Stop"])
        path.write_text(json.dumps(previous))
        plan(plan()["preview"])
        updated = json.loads(path.read_bytes())["hooks"]
        self.assertNotIn("PreToolUse", updated)
        self.assertEqual(len(updated["PostToolUse"]), 1)
        self.assertNotIn("Bash", updated["PostToolUse"][0]["matcher"])
        self.assertIn(other["hooks"]["Stop"][0], updated["Stop"])

    def test_case_and_history(self):
        work = worklog.session("Atlas", "codex", "a")
        continuity.edit(self.home, "Atlas", work, "codex")
        source = brain.save_note(self.root, project="atlas", title="A", kind="handoff", body="Olive storyboard framing")["source"]
        continuity.save(self.home, "atlas", work, source)
        self.assertFalse(continuity.report(self.home, "Atlas")["gaps"])
        brain.save_note(self.root, project="Atlas", title="B", kind="handoff", body="Cobalt invoice print")
        brain.save_note(self.root, project="Atlas", title="C", kind="handoff", body="[no-memory] Olive storyboard private")
        result = recall.build(brain, "Atlas", "UserPromptSubmit", {"prompt":"Olive storyboard framing"}, workspace=self.home)
        self.assertIn("Historical", result)
        self.assertIn("Olive storyboard framing", result)
        self.assertNotIn("private", result)

    def test_quantities(self):
        self.assertTrue(evidence.compatible("Los primeros treinta segundos", "first 30 seconds"))
        self.assertTrue(evidence.compatible("Les vingt-trois premières secondes", "first 23 seconds"))
        self.assertFalse(evidence.compatible("Los primeros treinta segundos", "first 31 seconds"))
        self.assertTrue(evidence.compatible("on Windows", "Windows"))
        self.assertTrue(agent_lookup.routine("Sí, continúa."))
        self.assertFalse(agent_lookup.routine("Sí, ¿cuánto dura la copia?"))

    def test_adapter_commands(self):
        for client in connections.PLATFORMS:
            config = connections.adapter(self.home, "Atlas", client)
            if client == "pi":
                self.assertIn("registerCommand", config)
                argv = json.loads(config.split("const [exe, ...args] = ")[1].split(";")[0])
                reply = subprocess.check_output([*argv, "database"], cwd=self.tmp, timeout=8)
                self.assertIsInstance(json.loads(reply), list)
                continue
            doc = json.loads(config)
            if client == "opencode":
                cmd = doc["mcp"]["servers"]["sezenu"]["command"]
            else:
                server = doc.get("tools", doc)["mcp_servers" if client=="hermes" else "mcpServers"]["sezenu"]
                cmd = [server["command"], *server["args"]]
            reply = subprocess.run(cmd, input='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","clientInfo":{"name":"sample","version":"1"},"capabilities":{}}}\n',
                                   text=True, capture_output=True, timeout=8, check=True)
            self.assertIn("serverInfo", json.loads(reply.stdout)["result"])
