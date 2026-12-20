"""Exercise the installed server as a subprocess against disposable notes."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


class ServerTest(unittest.TestCase):
    def test_stdio(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp).resolve()
            for file in ("brain.py", "memory_server.py", "retrieval.py", "lexical.py", "recall.py", "evidence.py"):
                shutil.copyfile((Path(__file__).parents[1] / "app" / file), base / file)
            vault = base / "Brain"
            project = vault / "Projects" / "Demo"
            project.mkdir(parents=True)
            (vault / "Brain.md").write_text("<!-- sezenu-brain-v1 -->", encoding="utf-8")
            for sub in ("Notes", "Projects/Other"):
                folder = vault / sub
                folder.mkdir()
                (folder / "outside.md").write_text("needle PRIVATE", encoding="utf-8")
            try:
                os.link(folder / "outside.md", project / "alias.md")
            except OSError:
                pass
            try:
                (project / "redirect").symlink_to(folder, target_is_directory=True)
            except OSError:
                pass
            (project / "one.md").write_text("# Caf\xe9\nneedle " + "abc " * 1998 + "xxxxxxxx", encoding="utf-8")
            (project / "optout.md").write_text("needle [no-memory] PRIVATE", encoding="utf-8")
            (project / "sensitive.md").write_text("needle PRIVATE " + "x" * 8000, encoding="utf-8")
            for title, kind, digit in (("todo", "task", "1"), ("old", "task", "2"),
                                       ("receipt", "completion", "2")):
                (project / (title + ".md")).write_text(
                    f"# {title}\n\nKind: {kind}\nCreated: 2025-01-01T00:00:00Z\n"
                    f"Task ID: {digit * 12}\n\nExample", encoding="utf-8")
            cli = [sys.executable, "-I", "-B", str(base / "memory_server.py"), "--project"]
            for bad in ("..", "missing", "../Other"):
                self.assertNotEqual(subprocess.run(cli + [bad, "--print-config"],
                                                   capture_output=True).returncode, 0)
            config = json.loads(subprocess.check_output(cli + ["Demo", "--print-config"]))
            server = config["mcpServers"]["brain"]
            source = "Projects/Demo/one.md"
            frames = []

            def send(method, params, ident=None):
                message = dict(jsonrpc="2.0", method=method, params=params)
                if ident is not None:
                    message["id"] = ident
                frames.append(json.dumps(message))

            def call(ident, name, **args):
                send("tools/call", dict(name="memory_" + name, arguments=args), ident)

            send("tools/list", {}, 0)
            send("initialize", dict(protocolVersion="2025-06-18", capabilities={},
                                    clientInfo=dict(name="test", version="1")), 1)
            send("notifications/initialized", {})
            send("ping", {}, 2)
            send("tools/list", {}, 3)
            call(4, "search", query="needle")
            call(5, "recent")
            call(6, "open_tasks")
            call(7, "read", source=source)
            call(8, "read", source=source, offset=8000)
            call(9, "read", source="Projects/Other/outside.md")
            call(10, "read", source="Projects/Demo/../Other/outside.md")
            call(11, "recent", project="Other")
            call(12, "recent", limit=True)
            call(13, "recent", limit=21)
            call(14, "save")
            frames.extend(["{", "x" * 70000])
            send("ping", {}, 15)
            before = {p: p.read_bytes() for p in vault.rglob("*") if p.is_file()}
            run = subprocess.run([server["command"], *server["args"]], timeout=15,
                                 input=("\n".join(frames) + "\n").encode(),
                                 capture_output=True, check=True)
            self.assertEqual(before, {p: p.read_bytes() for p in vault.rglob("*") if p.is_file()})
            self.assertNotIn(b"PRIVATE", run.stdout)
            replies = [json.loads(line) for line in run.stdout.splitlines()]
            self.assertEqual([r["id"] for r in replies], [*range(15), None, None, 15])

            def data(i):
                return json.loads(replies[i]["result"]["content"][0]["text"])

            self.assertIn("error", replies[0])
            self.assertEqual(replies[1]["result"]["protocolVersion"], "2025-06-18")
            self.assertEqual(replies[2]["result"], {})
            self.assertEqual(len(replies[3]["result"]["tools"]), 4)
            self.assertEqual([n["source"] for n in data(4)], [source])
            self.assertEqual(len(data(5)), 4)
            self.assertEqual([n["title"] for n in data(6)], ["todo"])
            self.assertEqual(data(7)["next_offset"], 8000)
            self.assertEqual(data(8)["text"], "xxxxxxx")
            for i in (9, 10):
                self.assertTrue(replies[i]["result"]["isError"])
            for i in range(11, 17):
                self.assertIn("error", replies[i])
            self.assertEqual(replies[-1]["result"], {})


if __name__ == "__main__":
    unittest.main()
