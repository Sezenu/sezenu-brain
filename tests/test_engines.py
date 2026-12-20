import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import automation
import engines


class Engines(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name).resolve()
        self.repo = self.home / "repo"
        self.cwd = self.repo / "src" / "api"
        self.cwd.mkdir(parents=True)
        self.base = self.home / "Engines" / "editor"
        self.base.mkdir(parents=True)
        self.items = [
            dict(kind="skill", path="résumé.md", keywords=["résumé", "Édition"]),
            dict(kind="agent", path="review.md", cwd=["src"]),
            dict(kind="workflow", path="extra.md"),
            dict(kind="reference", path="info.md", keywords=["setup guide"]),
        ]
        self.manifest()
        for item in self.items:
            (self.base / item["path"]).write_text("Private content", encoding="utf8")
        self.parser = argparse.ArgumentParser()
        engines.register(self.parser.add_subparsers())

    def manifest(self):
        (self.base / "engine.json").write_text(json.dumps(dict(version=1, items=self.items)), encoding="utf8")

    def cli(self, *args):
        out = StringIO()
        with redirect_stdout(out):
            engines.run(self.home / "Brain", self.parser.parse_args(["engine", *args]))
        return out.getvalue()

    def install(self):
        self.cli("register", "editor", "--approve")
        self.cli("bind", "editor", "--project", "Film")

    def route(self, prompt, project="film", limit=500):
        return engines.context(self.home, project, self.cwd, prompt, limit)

    def test_selection_and_budget(self):
        self.install()
        self.assertEqual(self.route("setup guides"), "")
        self.assertEqual(self.route("RÉSUMÉ", limit=10), "")
        for prompt in ("RÉSUMÉ", "édition", "résumé"):
            result = self.route(prompt)
            self.assertIn("résumé.md", result)
            self.assertNotIn("Private", result)
            self.assertNotIn("extra.md", result)
            self.assertEqual(self.route(prompt, limit=len(result.encode()) - 1), "")
        self.assertIn("info.md", self.route("my setup guide"))
        self.assertIn("extra.md", self.route("@engine:editor"))
        self.assertEqual(self.route("@engine:missing résumé"), "")
        self.assertIn("no trigger", self.cli("explain", "--project", "film", "--prompt", "résumé"))
        self.assertIn("Private", self.cli("show", "editor", "info.md", "--project", "film"))
        with self.assertRaises(ValueError):
            self.cli("show", "editor", "../notes.md", "--project", "film")

    def test_routes_and_bindings(self):
        self.install()
        self.assertEqual(self.route(""), "")
        automation.write(automation.state(self.home) / "routes.json", {os.path.normcase(str(self.repo)): "film"})
        self.assertIn("review.md", self.route(""))
        self.cli("bind", "editor", "--project", "Second")
        self.assertEqual(self.route("résumé", "Second"), "")
        (self.cwd / ".git").mkdir()
        self.assertEqual(self.route(""), "")
        self.cli("unbind", "editor", "--project", "film")
        self.assertEqual(self.route("résumé"), "")
        self.assertIn("résumé.md", self.route("résumé", "Second"))

    def test_external_and_multiple(self):
        self.install()
        self.cli("register", "other", "--root", str(self.base), "--approve")
        self.assertNotIn("other", self.route("résumé"))
        self.cli("bind", "other", "--project", "film")
        self.assertIn("other", self.route("résumé"))
        self.assertNotIn("editor", self.route("@engine:other résumé"))
        self.cli("remove", "other")
        self.assertNotIn("other", self.cli("list"))
        self.assertTrue(self.base.exists())

    def test_changed_files(self):
        self.install()
        (self.base / "résumé.md").write_text("revision", encoding="utf8")
        self.assertEqual(self.route("résumé"), "")
        with self.assertRaises(ValueError):
            self.cli("show", "editor", "résumé.md", "--project", "Film")
        self.cli("refresh", "editor", "--approve")
        self.assertIn("résumé.md", self.route("résumé"))
        self.items[0]["path"] = "new.md"
        self.manifest()
        with patch.object(engines, "_read", wraps=engines._read) as read:
            self.assertEqual(self.route("résumé"), "")
            self.assertEqual([c.args[1] for c in read.call_args_list], ["engine.json"])

    def test_unsafe_paths_and_links(self):
        for path in ("../oops.md", ".env", "file.md:secret", "/oops.md", "x.py", "x\\y.md", "NUL.md"):
            self.items[0]["path"] = path
            self.manifest()
            with self.assertRaises(ValueError):
                self.cli("register", "editor", "--approve")
        self.items[0]["path"] = "linked.md"
        self.manifest()
        os.link(self.base / "review.md", self.base / "linked.md")
        with self.assertRaises(ValueError):
            self.cli("register", "editor", "--approve")

    def test_directory_redirect(self):
        try:
            (self.base / "alias").symlink_to(self.base, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                self.skipTest("No local symlink privilege")
            import _winapi
            _winapi.CreateJunction(str(self.base), str(self.base / "alias"))
        self.items[0]["path"] = "alias/review.md"
        self.manifest()
        with self.assertRaises(ValueError):
            self.cli("register", "editor", "--approve")


if __name__ == "__main__":
    unittest.main()
