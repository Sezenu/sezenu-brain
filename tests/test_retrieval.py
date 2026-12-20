"""Language-agnostic retrieval contract on isolated fixtures."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

import brain
import recall
import retrieval
import semantic
import vector_index

try:
    import numpy as np
except ImportError:
    np = None


class RetrievalContracts(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = brain.open_vault(self.home / "Brain", True)
        self.folder = self.root / "Projects" / "Study"
        self.folder.mkdir()
        self.model = self.home / "encoder"
        self.model.mkdir()

    def save(self, name, body):
        (self.folder / (name + ".md")).write_text("# " + name + "\n\n" + body, encoding="utf8")

    def cli(self, *args):
        return subprocess.check_output([sys.executable, "-B", str((Path(__file__).parents[1] / "app" / "brain.py")),
                                        "--vault", self.root, *args], cwd=self.home, encoding="utf8")

    def test_alternative_query_and_no_topic(self):
        self.save("Travel", "The final tram leaves after sunset.")
        self.assertEqual(json.loads(self.cli("search", "the", "--json")), [])
        self.assertIn("Travel", self.cli("search", "終電はいつ？", "--english", "final tram"))
        self.cli("add", "Record", "--body", "A short log", "--alias", "Fahrplan", "--project", "Study")
        self.assertIn("Record", self.cli("search", "Fahrplan"))

    def test_local_translation_privacy(self):
        self.save("Notes", "The clinic opens on Monday.")
        path = self.home / "model.gguf"
        path.touch()
        module = Mock()
        module.Llama.return_value.create_chat_completion.return_value = {
            "choices": [{"message": {"content": '{"query":"clinic opening hours"}'}}]}
        with patch.dict(sys.modules, {"llama_cpp": module}):
            def query(text):
                return recall.build(brain, "Study", "UserPromptSubmit", {"prompt": text},
                                    translator=path, workspace=self.home)
            self.assertFalse(query("[no-memory] unlisted project"))
            self.assertFalse(query("my password is confidential"))
            module.Llama.assert_not_called()
            self.assertIn("Monday", query("いつ開きますか？"))
            raw = str(module.Llama.return_value.create_chat_completion.call_args)
            self.assertNotIn("Monday", raw)
            module.Llama.return_value.create_chat_completion.return_value = {"choices":[]}
            self.assertIn("Monday", query("clinic opens"))

    @unittest.skipUnless(np is not None, "Vector cache tests need optional NumPy")
    def test_cache_invalidation_and_late_passage(self):
        def encode(model, texts):
            return np.array([[1, 0] if "orchid" in t or "蘭" in t else [0, 1] for t in texts], dtype="<f4")
        self.save("Garden", "Rainfall patterns. " * 300 + "\n\nThe orchid needs indirect light.")
        self.save("Other", "Field work")
        self.save("Private", "password: do not index")
        with patch.object(semantic, "_encode", side_effect=encode):
            def build():
                return vector_index.build(self.root, "Study", self.model)
            def ask():
                return recall.build(brain, "Study", "UserPromptSubmit", {"prompt": "蘭の世話"},
                                    workspace=self.home, model=self.model)
            self.assertEqual(build()["notes"], 2)
            self.assertEqual(build()["encoded"], 0)
            self.assertIn("indirect light", ask())
            self.save("Garden", "The orchid needs shade.")
            self.assertIn("needs shade", ask())
            self.assertNotIn("indirect light", ask())
            self.assertEqual(build()["encoded"], 1)
            (self.model / "config.json").write_text("{}")
            self.assertIn("needs shade", ask())
            self.assertGreater(build()["encoded"], 0)
            (self.folder / "Garden.md").unlink()
            self.assertFalse(ask())
            self.assertGreater(build()["removed"], 0)

    def test_parallel_language_aliases(self):
        # The same file format supports either direction without a bundled translation table.
        for title, native, english in [
            ("Sun", "Panneaux solaires", "solar panels"),
            ("Moon", "Calendrier lunaire", "lunar calendar"),
            ("Rail", "駅の時刻表", "station timetable"),
            ("Paper", "Cuaderno de viajes", "travel notebook"),
        ]:
            self.cli("add", title, "--project", "Study", "--body", native, "--alias", english)
            for query in (english, native):
                result = self.cli("search", query, "--project", "Study", "--json")
                self.assertEqual(json.loads(result)[0]["title"], title)

    def test_late_reference_and_isolation(self):
        self.save("Old", "Migration details. " * 420 + "The heliotrope greenhouse is near gate four.")
        for i in range(36):
            self.save(f"New {i}", "A different project summary.")
        brain.save_note(self.root, project="Other", kind="note", title="Excluded", body="heliotrope greenhouse")
        result = recall.build(brain, "Study", "UserPromptSubmit", {"prompt": "heliotrope greenhouse"},
                              workspace=self.home)
        self.assertIn("gate four", result)
        self.assertNotIn("Excluded", result)
