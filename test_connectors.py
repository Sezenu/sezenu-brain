"""Offline fixtures only. HTTP traffic stays on the loopback interface."""
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from connectors import receive, staging, telegram


class Connectors(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.inbox = self.base / "incoming"

    def test_quarantine(self):
        self.assertTrue(staging.stage(self.inbox, "mobile", "# Example\n![](http://invalid)"))
        item, = self.inbox.iterdir()
        self.assertIn("    ![]", item.read_text())
        item.write_text("edited locally")
        self.assertFalse(staging.stage(self.inbox, "mobile", "# Example\n![](http://invalid)"))
        self.assertEqual(item.read_text(), "edited locally")
        for invalid in ("\x00", " ", "ü" * 8193):
            with self.assertRaises(ValueError):
                staging.stage(self.inbox, "mobile", invalid)
        (self.base / "Brain.md").touch()
        with self.assertRaises(ValueError):
            staging.private_folder(self.inbox)

    def test_telegram(self):
        msg = {"text": "sample", "from": {"is_bot": False, "id": 7},
               "chat": {"id": 7, "type": "private"}}
        updates = [{"message": dict(msg, **change)} for change in [
            {"chat": {"id": 7, "type": "group"}}, {"from": {"id": 8, "is_bot": False}},
            {"chat": {"id": 8, "type": "private"}}, {"forward_origin": {}},
            {"from": {"id": 7, "is_bot": True}}, {"text": "/start"}]]
        self.assertEqual(telegram.collect(updates, 7, self.inbox), 0)
        self.assertEqual(telegram.collect([{"message": msg}] * 2, 7, self.inbox), 1)
        with patch.object(telegram, "HTTPSConnection") as client:
            response = client.return_value.getresponse.return_value
            response.status = 302
            with self.assertRaises(ValueError):
                telegram.fetch("123:" + "x" * 32)
            self.assertEqual(client.return_value.request.call_count, 1)

    def test_http(self):
        with receive.Local(("127.0.0.1", 0), receive.Handler) as server:
            server.mode = "capture"
            server.key = "fixture"
            server.deadline = time.monotonic() + 30
            seen = []
            server.action = lambda value: seen.append(value) or "Received for review."
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()

            def request(path="/capture", body=b"sample", **headers):
                client = HTTPConnection(*server.server_address, timeout=3)
                try:
                    client.request("POST", path, body, {"Authorization": "Bearer fixture",
                                                       "Content-Type": "text/plain", **headers})
                    response = client.getresponse()
                    response.read()
                    return response.status
                finally:
                    client.close()
            try:
                self.assertEqual(request(), 200)
                self.assertEqual(request("/ask"), 403)
                self.assertEqual(request("/capture?key=fixture"), 403)
                self.assertEqual(request(Authorization="Bearer other"), 403)
                self.assertEqual(request(Host="unexpected.invalid"), 403)
                self.assertEqual(request(body=b"x" * 16385), 413)
                self.assertEqual(request(body=b"\xff"), 400)
                self.assertEqual(request(**{"Content-Type": "application/json"}), 415)
                server.deadline = 0
                self.assertEqual(request(), 403)
                self.assertEqual(seen, ["sample"])
            finally:
                server.shutdown()
                thread.join()

    def test_read_scope(self):
        import brain
        root = self.base / "sample"
        root.mkdir()
        (root / "Brain.md").write_text(brain.MARKER, encoding="utf8")
        for project in ("Alpha", "Beta"):
            folder = root / "Projects" / project
            folder.mkdir(parents=True)
            (folder / "Orchard.md").write_text("# Orchard\n\nFruit in " + project, encoding="utf8")
        answer = receive.reader(root, "Alpha")
        result = answer("Orchard")
        self.assertIn("Alpha", result)
        self.assertNotIn("Beta", result)
        for invalid in ("x" * 241, "x\ny"):
            with self.assertRaises(ValueError):
                answer(invalid)
        with self.assertRaises(ValueError):
            receive.reader(root, "../Beta")

    def test_assets(self):
        folder = Path(receive.__file__).parent
        manifest = json.loads((folder / "chrome/manifest.json").read_text(encoding="utf-8-sig"))
        self.assertEqual(set(manifest["permissions"]), {"contextMenus", "downloads"})
        self.assertNotIn("host_permissions", manifest)
        for asset, _ in receive.ASSETS.values():
            self.assertTrue((folder / "mobile" / asset).is_file())
        target = json.loads((folder / "mobile/manifest.webmanifest").read_text(encoding="utf-8-sig"))
        self.assertEqual(target["share_target"]["method"], "POST")


if __name__ == "__main__":
    unittest.main()
