"""Synthetic checks. No model downloads, browser profile or external services."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import brain
import collect
import desk
import extensions
import start
from connectors import staging


class Optional(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home = self.tmp / "Notebook"
        with redirect_stdout(StringIO()):
            start.install(self.home)
        self.root = self.home / "Brain"

    def cli(self, *args):
        return subprocess.check_output([sys.executable, "-I", "-B", "brain.py", *args], cwd=self.home, encoding="utf8")

    def test_capture_review(self):
        inbox = self.tmp / "Incoming"
        staging.stage(inbox, "mobile", "Violet gardens")
        item, = inbox.iterdir()
        self.assertIn("1 eligible", self.cli("import", str(item), "--project", "Test"))
        self.cli("import", str(item), "--project", "Test", "--apply")
        self.assertIn("Violet gardens", self.cli("search", "gardens", "--project", "Test"))
        slide = self.tmp / "test.pptx"
        with ZipFile(slide, "w") as z:
            z.writestr("ppt/slides/slide1.xml", "<slide><t>Olive trees</t></slide>")
        self.assertIn("Olive trees", self.cli("collect", "slides", str(slide), "--project", "Test"))
        self.assertNotIn("Olive trees", self.cli("search", "Olive"))
        with self.assertRaises(ValueError):
            collect.fetch("https://127.0.0.1/", "text/html")

    def test_optional_adapters(self):
        folder = self.tmp / "work"
        folder.mkdir()
        path = self.tmp / "sound.wav"
        path.touch()
        model = self.tmp / "model.pt"
        model.touch()
        args = Namespace(type="audio", source=str(path), checkpoint=model, language=None)
        with patch.object(collect, "tool") as command:
            (folder / "sound.vtt").write_text("Example words")
            self.assertIn("words", collect.extract(args, folder))
            self.assertEqual(command.call_args.args[0], "whisper")
        with patch.object(collect, "fetch", return_value="<script>bad</script><p>Good</p>"):
            args = Namespace(type="article", source="https://example.org/", language=None, online=True)
            self.assertEqual("Good", collect.extract(args, folder))
        with patch.object(collect, "tool", return_value="Recognized"):
            image = self.tmp / "screen.png"
            image.touch()
            args = Namespace(type="image", source=str(image), language="eng")
            self.assertEqual("Recognized", collect.extract(args, folder))

    def test_profile(self):
        self.cli("profile", "add", "--text", "Prefer examples")
        self.cli("profile", "add", "--section", "People", "--text", "Synthetic name")
        self.assertFalse(extensions.shared(self.root, "Alpha"))
        self.cli("profile", "allow", "--project", "Alpha")
        self.assertEqual([e["text"] for e in extensions.shared(self.root, "Alpha")], ["Prefer examples"])
        self.assertFalse(extensions.shared(self.root, "Beta"))
        self.cli("profile", "deny", "--project", "Alpha")
        self.assertFalse(extensions.shared(self.root, "Alpha"))
        self.assertNotIn("Prefer examples", self.cli("search", "examples"))

    def test_scope(self):
        add = dict(action="note", title="Storage", body="SQLite offline", project="Alpha")
        for other in (None, "Beta"):
            with self.assertRaises(ValueError):
                desk.request(self.root, add, other)
        desk.request(self.root, add, "Alpha")
        ref = "Projects/Alpha/Storage.md"
        desk.request(self.root, dict(add, action="edit", body="New plan", source=ref), "Alpha")
        self.assertIn("New plan", (self.root / ref).read_text())
        for source in ("../brain.py", "Projects/Beta/Storage.md", "Projects/Alpha/Alpha.md"):
            with self.assertRaises(ValueError):
                desk.request(self.root, dict(add, action="edit", source=source), "Alpha")
        self.assertIn("New plan", self.cli("semantic", "plan", "--project", "Alpha"))
        with patch.object(extensions.http.client, "HTTPConnection") as service:
            res = service.return_value.getresponse.return_value
            res.status = 200
            res.read.return_value = json.dumps({"message":{"content":"Example [1]"}}).encode()
            self.assertEqual(extensions.answer(self.root, "Alpha", "plan", "example")["sources"][0]["source"], ref)
            service.assert_called_once_with("127.0.0.1", 11434, timeout=90)
