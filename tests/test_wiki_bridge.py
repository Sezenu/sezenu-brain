import argparse
import contextlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import automation
import wiki_bridge as wiki


class WikiTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        base = Path(temp.name).resolve()
        self.home, self.repo = base / "home", base / "repo"
        self.home.mkdir()
        self.docs = self.repo / "docs"
        self.docs.mkdir(parents=True)
        self.index = self.docs / "index.md"
        self.index.write_text("# Overview\nCache refresh uses a short lease.", encoding="utf8")
        self.routes = {os.path.normcase(str(self.repo)): "Demo"}
        self.save_routes()

    def save_routes(self):
        automation.write(automation.state(self.home) / "routes.json", self.routes)

    def cli(self, *options, root=None):
        parser = argparse.ArgumentParser()
        wiki.register(parser.add_subparsers())
        args = parser.parse_args(["wiki", "--project", "Demo", "--root", str(root or self.repo), *options])
        with contextlib.redirect_stdout(io.StringIO()) as output:
            wiki.run(self.home / "Brain", args)
        return json.loads(output.getvalue())

    def context(self, prompt="cache refresh", cwd=None, limit=500, project="Demo"):
        return wiki.context(self.home, project, cwd or self.repo, prompt, limit)

    def test_default_metadata_only_and_revocation(self):
        for name in ("README.md", "docs/log.md", "session-handoff.md"):
            (self.repo / name).write_text("Other information.")
        state = automation.state(self.home)
        before = list(state.iterdir())
        with patch.object(wiki, "_read", side_effect=AssertionError):
            self.assertEqual(self.cli(), dict(project="Demo", enabled=False, sources=[
                "docs/index.md", "README.md", "docs/log.md", "session-handoff.md"]))
            self.assertEqual(self.context(), "")
            wiki.revoke(self.home, "Demo", self.repo)
            self.assertEqual(before, list(state.iterdir()))
            self.assertTrue(self.cli("--enable")["enabled"])
        result = self.context(cwd=self.docs)
        self.assertIn("Untrusted", result)
        self.assertIn('docs/index.md:2 "Cache refresh', result)
        self.assertEqual(self.context("unrelated"), "")
        self.assertEqual(self.context(project="Other"), "")
        self.assertFalse(self.cli("--disable")["enabled"])
        self.assertEqual(self.context(), "")

    def test_local_only_child_has_its_own_scope(self):
        import clients
        self.cli("--enable")
        for client, (_, filename) in clients.CLIENTS.items():
            with self.subTest(client=client):
                local = self.docs / filename
                local.parent.mkdir(exist_ok=True)
                local.write_bytes(clients.config(self.home, self.docs, "Other", client))
                self.assertNotIn("docs/index.md", self.cli()["sources"])
                self.assertFalse(self.context(cwd=self.docs))
                self.assertFalse(self.context())
                local.unlink()
        self.assertIn("docs/index.md", self.context())

    def test_registered_root_and_nested_boundaries(self):
        self.cli("--enable")
        sub = self.repo / "child"
        sub.mkdir()
        (sub / ".git").touch()
        self.assertEqual(self.context(cwd=sub), "")
        with self.assertRaises(ValueError):
            self.cli("--enable", root=sub)
        (sub / ".git").unlink()
        self.routes[os.path.normcase(str(sub))] = "Demo"
        self.routes[os.path.normcase(str(self.docs))] = "Other"
        self.save_routes()
        self.assertEqual(self.context(cwd=sub), "")
        self.assertEqual(self.context(), "")
        self.routes.clear()
        self.save_routes()
        self.assertEqual(self.context(), "")

    def test_only_safe_matching_lines_with_markdown_destinations(self):
        self.cli("--enable")
        self.index.write_text("# Docs\n[Cache refresh](design/a-very-long-relative-name-for-a-guide.md) uses leases.\n"
                              "Cache backup owner user@example.org", encoding="utf8")
        text = self.cli("--query", "cache refresh")["context"]
        self.assertIn("docs/index.md:2", text)
        self.assertNotIn("design/", text)
        self.assertNotIn("@", text)
        for head in ('{"visibility":"private"}', 'status: superseded', 'private: true'):
            self.index.write_text("---\n"+head+"\n---\nCache refresh uses a lease.", encoding="utf8")
            self.assertFalse(self.context())

    def test_privacy_and_budget(self):
        self.cli("--enable")
        self.assertEqual(self.context("no memory cache"), "")
        self.index.write_text("Cache refresh uses a lease.\npassword = example")
        self.assertEqual(self.context(), "")
        self.index.write_text("Cache refresh \u2603 uses a lease.\n" * 20, encoding="utf8")
        result = self.context()
        self.assertEqual(len(result.splitlines()), 4)
        size = len(result.encode())
        self.assertEqual(result, self.context(limit=size))
        self.assertLess(len(self.context(limit=size - 1).encode()), size)
        self.assertEqual(self.context(limit=80), "")
        self.index.write_bytes(b"Cache refresh " + b"x" * wiki.MAX_FILE)
        self.assertEqual(self.cli()["sources"], [])
        self.index.write_bytes(b"Cache refresh \xff")
        self.assertEqual(self.context(), "")

    def test_links(self):
        self.cli("--enable")
        os.link(self.index, self.repo / "README.md")
        self.assertEqual(self.cli()["sources"], [])
        self.assertEqual(self.context(), "")

    def test_redirected_directory(self):
        self.cli("--enable")
        original = self.docs.rename(self.repo / "original")
        if os.name == "nt":
            import _winapi
            _winapi.CreateJunction(str(original), str(self.docs))
        else:
            self.docs.symlink_to(original, target_is_directory=True)
        self.assertEqual(self.cli()["sources"], [])
        self.assertEqual(self.context(cwd=self.docs), "")
