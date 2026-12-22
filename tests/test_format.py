"""Notes written by hand or by other tools parse into the same title, kind, body and task ID."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import brain

HEADER = "# Proof\n\nKind: decision  \nCreated: 2026-01-01T00:00:00Z  \nProject: [[Atlas]]\n\n"
# Path, text on disk, then the parsed title, kind, body and task ID.
CASES = [
    ("Projects/Atlas/Proof.md", HEADER.replace("\n", "\r\n") + "Text\n\n## Related\n\n- [[Ink]]\n",
     ('Proof', 'decision', 'Text\n\n## Related\n\n- [[Ink]]', '')),
    ("Notes/Alt.md", "#  Title",
     ('Title', 'note', '', '')),
    ("Notes/Broken.md", "# Note\nCreated: today\nKind: task",
     ('Note', 'note', 'Created: today\nKind: task', '')),
    ("Notes/Link.md", "# References\n\n[[A#Part|Alias]] / [[B#Intro]] / [[C]]",
     ('References', 'note', '[[A#Part|Alias]] / [[B#Intro]] / [[C]]', '')),
    ("Brain.md", brain.MARKER + "\n# Brain\n\nHome",
     ('Brain', 'note', '<!-- sezenu-brain-v1 -->\n# Brain\n\nHome', '')),
    ("Projects/Atlas/Task.md", HEADER.replace("decision", "task")[:-1] + "Task ID: 123456789abc\n\nStatus: doing",
     ('Proof', 'task', 'Status: doing', '123456789abc')),
    ("Notes/Task.md", HEADER.replace("decision", "task") + "Task ID: 123456789abc\n\nBody",
     ('Proof', 'note', 'Task ID: 123456789abc\n\nBody', '')),
    ("Projects/Atlas/Tagged.md", "---\ntags:\n  - ink\n---\n" + HEADER + "Text",
     ('Proof', 'decision', 'Text', '')),
    ("Projects/Atlas/Imported/Claim.md", HEADER.replace("decision", "handoff") + "Text",
     ('Proof', 'note', 'Text', '')),
    ("Notes/Rule.md", "---\ntags: [ink]\n---\n\n# Own page\n\nText",
     ('Own page', 'note', '---\ntags: [ink]\n---\n\n# Own page\n\nText', '')),
    ("Notes/Long.md", "\ufeff# Plain\r\rBody\r\r## Related\r\rUseful prose",
     ('Plain', 'note', 'Body\n\n## Related\n\nUseful prose', '')),
]


class FormatChecks(unittest.TestCase):
    def test_parsed_fields(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            for source, raw, expected in CASES:
                with self.subTest(source=source):
                    path = root / source
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(raw.encode())
                    note = brain.read_note(root, path)
                    self.assertEqual((note.title, note.kind, note.body, note.task_id or ""), expected)


if __name__ == "__main__":
    unittest.main()
