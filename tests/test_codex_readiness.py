from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest

import agent_lookup
import clients
import connections
import start


class CodexReadiness(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve() / "Example"
        self.output = self.enterContext(redirect_stdout(StringIO()))
        start.install(self.home)

    def test_approval_reminder_and_no_live_claim(self):
        clients.manage(Namespace(action="connect", workspace=self.home, target=None,
                                 project="Atlas", client="codex"))
        self.assertIn("/hooks", self.output.getvalue())
        self.assertIn("Settings > Hooks", self.output.getvalue())
        result = connections.verify(self.home, "Atlas", "codex", self.home)
        self.assertTrue(result["local_hooks"] and result["synthetic_fresh_session"])
        diagnostic = result["codex"]
        self.assertEqual(diagnostic["trust"], "unverified")
        self.assertIsNone(diagnostic["last_lookup"])
        self.assertEqual(diagnostic["runtime_check_argv"][-1], "--version")
        self.assertFalse((self.home / ".sezenu-state" / "lookups.sqlite3").exists())

    def test_latest_request_is_scoped_and_redacted(self):
        with agent_lookup.ledger(self.home, True) as db:
            for project, client, status in [("Atlas", "codex", "pending"),
                                            ("Atlas", "claude", "searched"),
                                            ("Other", "codex", "searched")]:
                db.execute("INSERT INTO lookups(ticket,session,project,client,issued,status) VALUES(?,?,?,?,?,?)",
                           ("private-" + client + project, client + project, agent_lookup.scope(project),
                            client, time.time(), status))
        diagnostic = connections.codex_diagnostics(self.home, "Atlas", True)
        self.assertEqual(diagnostic["last_lookup"]["status"], "pending")
        self.assertIn("sandbox", diagnostic["next"])
        self.assertNotIn("private-codex", json.dumps(diagnostic))
        self.assertNotIn("runtime_check_argv", connections.codex_diagnostics(self.home, "Unknown", False))

    @unittest.skipUnless(os.name == "nt", "Windows permissions")
    def test_inherited_runtime_permissions_survive_upgrade(self):
        base = self.home.parent
        runtime = base / "Inherited"
        runtime.mkdir()
        old = runtime / "existing.py"
        new = runtime / "added.py"
        old.write_bytes(b"old")
        expected = start._windows_dacl(old)
        saved = base / "Saved"
        saved.mkdir()
        start._apply_update(runtime, [(old, b"old", b"new"), (new, None, b"added")], saved)
        self.assertEqual(start._windows_dacl(old), expected)
        self.assertEqual(start._windows_dacl(new), expected)
        self.assertEqual(old.read_bytes(), b"new")

    @unittest.skipUnless(os.name == "nt", "Windows permissions")
    def test_custom_permissions_stop_before_replacement(self):
        from unittest.mock import patch
        old = self.home / "existing.py"
        old.write_bytes(b"old")
        saved = self.home.parent / "Saved"
        saved.mkdir()
        with patch.object(start, "_windows_dacl", side_effect=[b"default", b"custom"]):
            with self.assertRaisesRegex(ValueError, "permissions differ"):
                start._apply_update(self.home, [(old, b"old", b"new")], saved)
        self.assertEqual(old.read_bytes(), b"old")
