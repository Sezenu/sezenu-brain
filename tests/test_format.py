"""The same synthetic notes through the CLI parser and the offline viewer."""
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import unittest

import brain

HEADER = "# Proof\n\nKind: decision  \nCreated: 2026-01-01T00:00:00Z  \nProject: [[Atlas]]\n\n"
CASES = [
    ("Projects/Atlas/Proof.md", HEADER.replace("\n", "\r\n") + "Text\n\n## Related\n\n- [[Ink]]\n", "Text"),
    ("Notes/Alt.md", "#  Title", ""),
    ("Notes/Broken.md", "# Note\nCreated: today\nKind: task", "Created: today\nKind: task"),
    ("Notes/Link.md", "# References\n\n[[A#Part|Alias]] / [[B#Intro]] / [[C]]", "Alias / B / C"),
    ("Brain.md", brain.MARKER + "\n# Brain\n\nHome", "Home"),
    ("Projects/Atlas/Task.md", HEADER.replace("decision", "task")[:-1] + "Task ID: 123456789abc\n\nStatus: doing", "Status: doing"),
    ("Notes/Task.md", HEADER.replace("decision", "task") + "Task ID: 123456789abc\n\nBody", "Task ID: 123456789abc\n\nBody"),
    ("Projects/Atlas/Tagged.md", "---\ntags:\n  - ink\n---\n" + HEADER + "Text", "Text"),
    ("Projects/Atlas/Imported/Claim.md", HEADER.replace("decision", "handoff") + "Text", "Text"),
    ("Notes/Rule.md", "---\ntags: [ink]\n---\n\n# Own page\n\nText", "---\ntags: [ink]\n---\n\n# Own page\n\nText"),
    ("Notes/Long.md", "\ufeff# Plain\r\rBody\r\r## Related\r\rUseful prose", "Body\n\nRelated\n\nUseful prose"),
]


class FormatChecks(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Node is needed only for developer parity checks")
    def test_browser_and_python(self):
        assets = Path(__file__).parents[1] / "ui"
        js = (assets / "format.js").read_text(encoding="utf8")
        js += "\nconsole.log(JSON.stringify((" + json.dumps(CASES) + """).map(([path,raw])=>{
          const n=parseNote(path,raw);
          return [n.name,n.kind,n.body,n.taskId,displayBody(n)]
        })))"""
        rows = json.loads(subprocess.check_output(["node"], input=js.encode()))
        with TemporaryDirectory() as name:
            root = Path(name)
            for (source, raw, shown), row in zip(CASES, rows, strict=True):
                with self.subTest(source=source):
                    path = root / source
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw.encode())
                    note = brain.read_note(root, path)
                    self.assertEqual(row, [note.title, note.kind, note.body, note.task_id or "", shown])
