"""Private front matter must not become a passage, even when it helps ranking."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import lexical
import vault_library as lib


class ArchiveAliases(unittest.TestCase):
    def test_alias_only_routes_to_prose(self):
        with tempfile.TemporaryDirectory() as directory:
            stage = Path(directory)
            body = "A spare cell powers the harbor lantern."
            pin = lib.write_index(stage, [["decision.md", "Lighting", body, 1]],
                                  {"decision.md": ["lumière secours", "secret=hidden", "do not remember"]})
            mount = {"name": "atlas", "section": "", "index": pin}
            with patch.object(lib, "mounts", return_value=[mount]), patch.object(lib.engines, "_root", return_value=stage):
                rows = lib.records(stage / "Brain", "Atlas", "lumière secours")
                self.assertEqual(len(rows), 1)
                self.assertEqual(rows[0].search_aliases, ("lumière secours",))
                result = lexical.rank(rows, "lumière secours", strict=True)
                self.assertIn("harbor lantern", result[0][2])
                self.assertNotIn("secours", rows[0].body + rows[0].title)
                with patch("recall._PRIVATE_TERMS", ("secours",)):
                    self.assertFalse(lexical.rank(lib.records(stage / "Brain", "Atlas", "secours"), "secours"))

    def test_compact_metadata(self):
        for marker in ({"visibility":"private"}, {"private":True}, {"status":"superseded"}, {"exclude":1},
                       {"status":"secret"}, {"status":" SECRET "}, {"status":["private"]}):
            raw = ("---\n" + json.dumps({"title":"Report", **marker}) + "\n---\nA prior decision was recorded.").encode()
            self.assertIsNone(lib.project_text(raw, "x.md", 0))
        fields, _, _ = lib._frontmatter('---\n{"aliases":["red fox","[no-memory]","a@b.example"]}\n---\n# Colors')
        self.assertEqual(lib._aliases(fields), ["red fox"])

    def test_unsupported_or_hidden_metadata(self):
        for header in ('# comment\n{"exclude":true}', '{"exclude":true,"extra":"' + "x" * 33000 + '"}',
                       '{"private":true,"PRIVATE":false}', '{"visibility":', '["bad"]'):
            raw = ("---\n" + header + "\n---\nConfidential text.").encode()
            self.assertIsNone(lib.project_text(raw, "item.md", 0))
        raw = b'---  \n{"aliases":["other label"]}\n---  \nA visible decision.'
        labels = []
        result = lib.project_text(raw, "item.md", 0, labels=labels)
        self.assertEqual(labels, ["other label"])
        self.assertEqual(result[1], "A visible decision.")
