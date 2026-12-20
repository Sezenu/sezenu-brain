"""Offline tests with synthetic Markdown and an in-memory encoder double."""
import argparse
import io
import json
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

import brain
import semantic


class Vector:
    def __init__(self, topic):
        self.topic = topic

    def __matmul__(self, other):
        return float(self.topic == other.topic)


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = brain.open_vault(Path(temp.name) / "Brain", True)
        for project in ("Alpha", "Beta"):
            (self.root / "Projects" / project).mkdir()
        self.seed = self.add("Garden", "jardin fleur arrosage")
        self.add("Water", "jardin arrosage tuyau")
        self.add("Spare", "jardin arrosage tuyau", "Beta")

    def add(self, name, body, project="Alpha"):
        source = f"Projects/{project}/{name}.md"
        (self.root / source).write_text(f"# {name}\n\n{body}", encoding="utf-8")
        return source

    def test_cli_and_scope(self):
        parser = argparse.ArgumentParser()
        semantic.register(parser.add_subparsers(dest="command"))
        args = parser.parse_args(["semantic", "fleur", "--project", "Alpha", "--json"])
        out = io.StringIO()
        with redirect_stdout(out):
            semantic.run(self.root, args)
        report = json.loads(out.getvalue())
        self.assertEqual(report["mode"], "lexical")
        self.assertEqual([r["source"] for r in report["results"]], [self.seed])
        with self.assertRaises(ValueError):
            semantic.discover(self.root, "smart-links", self.seed, project="Beta")
        with self.assertRaises(ValueError):
            semantic.discover(self.root, "serendipity", "../outside.md")

    def test_existing_links_and_diversity(self):
        self.add("Back", "jardin fleur [[Projects/Alpha/Garden.md#Info|alias]]")
        self.add("Next", "jardin fleur")
        self.add("Garden", "jardin fleur arrosage\n\n## Related\n\n- [[Next]]")
        links = semantic.discover(self.root, "smart-links", self.seed, project="Alpha")
        self.assertEqual([r["title"] for r in links["results"]], ["Water"])
        surprise = semantic.discover(self.root, "serendipity", self.seed, limit=1)
        self.assertEqual(surprise["results"][0]["title"], "Spare")

    def test_duplicate_review(self):
        self.add("One", "red green blue orange yellow violet")
        self.add("Two", "red green blue orange yellow violet silver")
        rows = semantic.discover(self.root, "duplicates")["results"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["other"], "Projects/Beta/Spare.md")
        self.assertIn("overlap", rows[1]["reason"])
        scoped = semantic.discover(self.root, "duplicates", project="Alpha")
        self.assertEqual(len(scoped["results"]), 1)

    def test_local_model_contract(self):
        fake = Mock()
        def encode(texts, **kwargs):
            self.assertTrue(kwargs["normalize_embeddings"])
            self.assertFalse(any("Spare" in t for t in texts))
            return [Vector("fleur" in t or "flower" in t) for t in texts]
        fake.SentenceTransformer.return_value.encode.side_effect = encode
        with patch.dict(sys.modules, {"sentence_transformers": fake}):
            report = semantic.discover(self.root, "semantic", "flower", project="Alpha", model=self.root)
        self.assertEqual(report["mode"], "hybrid")
        self.assertEqual([r["source"] for r in report["results"]], [self.seed])
        options = fake.SentenceTransformer.call_args.kwargs
        self.assertTrue(options["local_files_only"])
        self.assertFalse(options["trust_remote_code"])
        self.assertFalse(options["token"])

    def test_missing_model_and_library(self):
        with self.assertRaisesRegex(ValueError, "directory"):
            semantic.discover(self.root, "semantic", "flower", model=self.root / "missing")
        with patch.dict(sys.modules, {"sentence_transformers": None}):
            with self.assertRaisesRegex(ValueError, "sentence-transformers"):
                semantic.discover(self.root, "semantic", "flower", model=self.root)

    def test_superseded_decision(self):
        for name, body in (("Old", "abandoned"), ("New", "Supersedes: [[Projects/Alpha/Old]]\n\nactive")):
            self.add(name, "Kind: decision  \nCreated: 2026-01-01T00:00:00Z  \n\n" + body)
        report = semantic.discover(self.root, "semantic", "abandoned")
        self.assertEqual(report["results"], [])


if __name__ == "__main__":
    unittest.main()
