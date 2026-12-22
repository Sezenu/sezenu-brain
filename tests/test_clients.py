"""Exercise managed integrations in disposable directories, without a live AI account."""

from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import clients
import start


class ClientTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = root / "Private notes"
        self.other = root / "External example"
        self.other.mkdir()
        start.install(self.home)

    def manage(self, action, target=None, project="City guide", client="both"):
        clients.manage(Namespace(action=action, workspace=self.home, project=project,
                                 client=client, target=target))

    def test_install_is_passive_until_connected(self):
        for folder, settings in clients.CLIENTS.values():
            self.assertFalse((self.home / settings).exists())
            for key in clients.SKILLS:
                text = (self.home / folder / "skills" / key / "SKILL.md").read_text(encoding="utf-8")
                self.assertIn(f"name: {key}\n", text)
        self.manage("connect")
        self.manage("connect")
        for client, (_, name) in clients.CLIENTS.items():
            events = json.loads((self.home / name).read_bytes())["hooks"]
            self.assertEqual(set(events), set(clients.events_for(client)))
            self.assertIn("City guide", events["SessionStart"][0]["hooks"][0]["command"])
        self.manage("disconnect")
        self.manage("disconnect")
        self.assertTrue((self.home / "Brain" / "Brain.md").is_file())

    def test_existing_settings_are_preserved(self):
        codex = self.other / ".codex" / "hooks.json"
        codex.parent.mkdir()
        codex.write_bytes(b"{}")
        with self.assertRaises(ValueError):
            self.manage("connect", self.other)
        self.assertFalse((self.other / ".claude").exists())
        self.manage("connect", self.other, client="claude")
        claude = self.other / ".claude" / "settings.local.json"
        self.assertTrue(claude.is_file())
        with self.assertRaises(ValueError):
            self.manage("disconnect", self.other, project="Other", client="claude")
        self.manage("disconnect", self.other, client="claude")
        self.assertFalse(claude.exists())
        self.assertEqual(codex.read_bytes(), b"{}")

    def test_typographic_quotes_stay_inside_their_argument(self):
        project = "Mira\u2019s garden \u2018x\u201b"
        with patch.object(clients.os, "name", "nt"):
            line = clients.command(Path("C:/Notes"), Path("C:/Work"), project, "claude")
        # PowerShell reads each of these characters as a quote, so each is doubled.
        self.assertIn("--project=Mira\u2019\u2019s garden \u2018\u2018x\u201b\u201b'", line)

    def test_refuse_vault_and_overwrite(self):
        with self.assertRaises(ValueError):
            self.manage("connect", self.home / "Brain")
        path = self.home / ".agents/skills/brain/SKILL.md"
        path.write_bytes(b"custom")
        with self.assertRaises(ValueError):
            start.update(self.home)
        self.assertEqual(path.read_bytes(), b"custom")


if __name__ == "__main__":
    unittest.main()
