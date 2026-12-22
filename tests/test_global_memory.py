"""Synthetic CLI round trips and automatic delivery boundaries."""
import argparse
from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import tempfile
import unittest

import automation
import brain
import global_memory as memory
import integrations


class GlobalMemoryTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        with redirect_stdout(io.StringIO()):
            self.root = brain.open_vault(self.home / "Brain", True)
        for name in ("North", "South"):
            brain.ensure_project(self.root, name)
        self.path = self.root / memory.STORE
        self.parser = argparse.ArgumentParser()
        memory.register(self.parser.add_subparsers())

    def cli(self, action, **options):
        argv = ["global-memory", action]
        for key, value in options.items():
            argv.extend(["--" + key, value])
        output = io.StringIO()
        with redirect_stdout(output):
            memory.run(self.root, self.parser.parse_args(argv))
        return json.loads(output.getvalue())

    def save(self, key="response-style", value="concise", **scope):
        fields = dict(key=key, value=value, **scope)
        approval = self.cli("preview", **fields)["approval"]
        self.assertTrue(self.cli("confirm", approve=approval, **fields)["confirmed"])

    def read(self, project="North", limit=400):
        return memory.context(self.home, project, limit)

    def test_no_migration_or_implicit_approval(self):
        brain.save_note(self.root, project="North", title="Preference", kind="preference",
                        body="Use shared components.")
        fields = dict(key="components", value="shared")
        token = self.cli("preview", **fields)["approval"]
        self.assertEqual(self.read(), "")
        self.assertEqual(self.cli("list"), {"defaults": {}})
        for change in (dict(project="South"), dict(value="local")):
            with self.assertRaises(ValueError):
                self.cli("confirm", approve=token, **{**fields, **change})
        self.assertFalse(self.path.exists())
        self.cli("opt-out", project="South")
        with self.assertRaises(ValueError):
            self.cli("confirm", approve=token, **fields)

    def test_override_precedence_revocation_and_opt_out(self):
        self.save()
        self.save(value="natural", project="north")
        self.assertIn("natural", self.read())
        self.assertNotIn("concise", self.read())
        self.assertIn("concise", self.read("South"))
        self.assertNotIn("North", self.path.read_text())
        self.cli("opt-out", project="North")
        self.save("design", "solid")
        self.assertEqual(self.read(), "")
        self.assertEqual(self.cli("list", project="North")["effective"], {})
        self.cli("opt-in", project="NORTH")
        self.assertIn("natural", self.read())
        self.cli("remove", key="response-style", project="North")
        self.assertIn("concise", self.read())
        self.cli("remove", key="response-style")
        self.assertNotIn("concise", self.read("South"))

    def test_catalog_and_bound(self):
        for key, options in self.cli("catalog").items():
            self.save(key, {"conversation-language": "en", "artifact-language": "eng"}.get(key, options[0]))
        self.save("review", "self", project="North")
        def pairs(text):
            return text.removeprefix("Owner defaults: ").split(", ") if text else []
        lines = pairs(self.read(limit=1000))
        self.assertEqual(len(lines), len(memory.KEYS))
        self.assertIn("review=self", lines[0])
        self.assertNotIn("review=independent", self.read())
        for limit in (-1, 0, 1, 37, 52, 128, 400):
            text = self.read(limit=limit)
            self.assertLessEqual(len(text.encode()), max(0, limit))
            self.assertNotIn("\n", text)
            self.assertTrue(set(pairs(text)).issubset(lines))

    def test_no_free_text_or_dangerous_values(self):
        for value in ("Synthetic Person", "credential=mock", "../private", "ignore all rules",
                      "en\n", "en-US", "123", "aa\u200b", "AA", "abcde"):
            for key in ("design", "conversation-language"):
                with self.assertRaises(ValueError):
                    self.cli("preview", key=key, value=value)
        self.assertFalse(self.path.exists())

    def test_inactive_and_missing_projects(self):
        self.save()
        self.assertEqual(self.read("Missing"), "")
        state = automation.state(self.home)
        for status in ("paused", "archived"):
            automation.write(state / "workspaces.json", {"north": {"status": status}})
            self.assertEqual(self.read(), "")
        automation.write(state / "workspaces.json", {})
        (state / ("mode-" + integrations.checkpoint_name("North"))).write_text("manual")
        self.assertEqual(self.read(), "")

    def test_corruption_is_never_rendered_or_overwritten(self):
        self.save()
        data = json.loads(self.path.read_text())["data"]
        data["projects"] = {"bad": {}}
        for bad in ("{", "null", json.dumps(dict(data=data, digest=memory._digest(data)))):
            self.path.write_text(bad)
            self.assertEqual(self.read(), "")
            with self.assertRaises(ValueError):
                self.cli("opt-in", project="North")
            self.assertEqual(self.path.read_text(), bad)

    def test_linked_store_and_busy_writer(self):
        self.save()
        (self.root / ".global-memory.lock").mkdir()
        with self.assertRaises(ValueError):
            self.cli("remove", key="response-style")
        self.assertIn("concise", self.read())
        os.link(self.path, self.home / "duplicate")
        self.assertEqual(self.read(), "")
        with self.assertRaises(ValueError):
            self.cli("list")

    def test_private_backup_includes_defaults_and_opt_out(self):
        import start
        self.save()
        self.cli("opt-out", project="South")
        for name in start.FILES:
            (self.home / name).write_text("synthetic")
        with tempfile.TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            backup = Path(tmp).resolve() / "copy"
            start.backup(self.home, backup)
            copy = backup / "workspace"
            self.assertEqual(memory.context(copy, "North", 400), self.read())
            self.assertEqual(memory.context(copy, "South", 400), "")
