"""Short, isolated daily workflow and live-dashboard checks."""
from contextlib import redirect_stdout
from http.client import HTTPConnection
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.parse import urlsplit

import brain
from dashboard import server_for
from insights import dump
from argparse import Namespace


class DailyChecks(unittest.TestCase):
    def setUp(self):
        self.enterContext(redirect_stdout(StringIO()))
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.root = brain.open_vault(self.base / "Brain", True)

    def test_private_read_only_view(self):
        with server_for(self.root) as server:
            url = urlsplit(server.url)
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                def get(route, **headers):
                    conn = HTTPConnection(url.hostname, url.port, timeout=4)
                    try:
                        conn.request("GET", route, headers=headers)
                        response = conn.getresponse()
                        return response.status, response.getheader("ETag"), response.read()
                    finally:
                        conn.close()

                self.assertEqual(get("/notes")[0], 404)
                self.assertEqual(get(url.path, Host="example.org")[0], 404)
                self.assertEqual(get(url.path, Origin="https://example.org")[0], 404)
                page = get(url.path)[2]
                self.assertIn(b'&quot;live&quot;: true', page)
                self.assertIn(b"connect-src 'self'", page)
                offline = (Path(__file__).parents[1] / "Explorer.html").read_bytes()
                self.assertIn(b'<meta name="sezenu-config" content="{}">', offline)
                self.assertIn(b"connect-src 'none'", offline)
                route = url.path + "notes"
                status, tag, first = get(route)
                self.assertEqual(status, 200)
                self.assertEqual(get(route, **{"If-None-Match": tag})[0], 304)
                (self.root / "New.md").write_text("Example")
                (self.root / ".Hidden.md").write_text("Hidden")
                result = get(route, **{"If-None-Match": tag})
                self.assertEqual(result[0], 200)
                self.assertIn(["New.md", "Example"], json.loads(result[2]))
                self.assertNotIn(b"Hidden", result[2])
            finally:
                server.shutdown()
                thread.join(timeout=3)

    def test_dump_preview_and_commit(self):
        file = self.base / "ideas.txt"
        file.write_text("Decision: Choose local storage\nTask: Test offline\nUnknown text")
        args = Namespace(file=file, project="Map", apply=False)
        dump(self.root, args)
        self.assertFalse((self.root / "Projects/Map").exists())
        args.apply = True
        dump(self.root, args)
        self.assertCountEqual([n.kind for n in brain.notes(self.root, self.root)], ["decision", "task", "note"])
