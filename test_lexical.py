"""Synthetic passage and dictionary checks. No workspace or model is required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import unittest
from unittest.mock import patch

import lexical


def note(title, body, task_id=None):
    return SimpleNamespace(title=title, body=body, task_id=task_id)


class RetrievalTests(unittest.TestCase):
    def test_topicless(self):
        for text in (" ", "Ok, thanks!", "show my tasks", "yes, go ahead please", "👍"):
            self.assertTrue(lexical.topicless(text), text)
        for text in ("星図", "маршрут", "الخريطة", "café", "AB-9"):
            self.assertFalse(lexical.topicless(text), text)

    def test_identity(self):
        a = note("Issue", "Find gx-204 in the queue.")
        b = note("Issue", "GX-20")
        c = note("Archive", "shelf", "123456789abc")
        self.assertEqual(lexical.identifiers("GX‑20's mid-ep-07"), {"gx-20", "mid-ep-07"})
        self.assertEqual(lexical.rank([a, b], "GX-20 queue", strict=True)[0][1], b)
        self.assertFalse(lexical.rank([a, b], "GX-2 queue"))
        self.assertIs(lexical.rank([c], "123456789ABC", strict=True)[0][1], c)
        self.assertIs(lexical.rank([a], "gx-", strict=True)[0][1], a)

    def test_distinctive(self):
        pool = [note("Ledger", "anorthosite rock"), note("Rock", "basalt rock")]
        self.assertIs(lexical.rank(pool, "anorthosite", strict=True)[0][1], pool[0])
        self.assertFalse(lexical.rank(pool, "rock", strict=True))
        self.assertFalse(lexical.rank(pool, "describe rock climbing", strict=True))
        self.assertFalse(lexical.rank(pool, "unrelated words in this rock fragment", strict=True))

    def test_variants(self):
        for word, query in (("dépôt", "depot"), ("экран", "экранами"),
                            ("prism", "prisms"), ("metadatos", "metdaatos"),
                            ("планета", "планеты"), ("landmark", "landmakr"),
                            ("catalogue", "catalouge"), ("landmark", "lamdmark"), ("archivos", "archivós")):
            target = note("Guide", word + " orbit")
            self.assertTrue(lexical.rank([target], query + " orbit", strict=True), query)
            self.assertTrue(lexical.rank([target], query), query)

    def test_best_passage(self):
        target = note("News", "Introductory text. " * 90 + "Glasswork cobalt schedule.")
        pool = [note("Intro", "News general schedule glasswork"), target]
        query = " ".join("unseen" + str(i) for i in range(190)) + " glasswork cobalt " + " ".join("extra" + str(i) for i in range(180))
        result = lexical.rank(pool, query, strict=True)
        self.assertEqual(len(result), 1)
        score, original, passage = result[0]
        self.assertIs(original, target)
        self.assertIn("Glasswork cobalt", passage)
        self.assertGreater(score, 0)
        self.assertLessEqual(len(passage), 205)

    def test_distant_hits_do_not_combine(self):
        target = note("Comment", "short " + "padding " * 60 + "field")
        self.assertFalse(lexical.rank([target], "short field", strict=True))

    def test_alias_metadata(self):
        for intro in ("Aliases: windmill | water wheel\n",
                      "---\naliases: [windmill, water wheel]\n---\n",
                      "---\naliases:\n  - windmill\n  - water wheel\n---\n"):
            target = note("Map", intro + "Near the bend.")
            self.assertEqual(lexical.rank([target], "windmill", strict=True)[0][2], "Near the bend.")

    def test_glossary(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "glossary.json"
            target = note("Map", "the polar star is visible")
            self.assertFalse(lexical.rank([target], "北極星", root=root))
            path.write_text(json.dumps({"groups": [["polar star", "北極星", "Polaris"]]}), encoding="utf-8")
            self.assertEqual(lexical.aliases("POLAR STAR", root=root), ["北極星", "Polaris"])
            self.assertTrue(lexical.rank([target], "北極星", root=root, strict=True))
            self.assertFalse(lexical.rank([target], "polar bear", root=root))
            copy = root / "other.json"
            os.link(path, copy)
            self.assertFalse(lexical.aliases("Polaris", root=root))
            copy.unlink()
            path.write_text("[]", encoding="utf-8")
            self.assertFalse(lexical.aliases("Polaris", root=root))
            path.write_text("{" * 100000, encoding="utf-8")
            self.assertFalse(lexical.aliases("Polaris", root=root))

    def test_redirected_ancestor(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "glossary.json").write_text('{"groups":[["one","two"]]}', encoding="utf-8")
            self.assertEqual(lexical.aliases("one", root=root), ["two"])
            original = Path.lstat

            def redirected(path):
                if path == root:
                    return SimpleNamespace(st_mode=0, st_file_attributes=0x400)
                return original(path)

            with patch.object(Path, "lstat", redirected), patch.object(Path, "open", side_effect=AssertionError):
                self.assertFalse(lexical.aliases("one", root=root))


if __name__ == "__main__":
    unittest.main()
