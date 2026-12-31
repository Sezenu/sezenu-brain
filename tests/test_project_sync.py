"""Synthetic replicas only. Network protocols disabled."""
import copy
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import brain
import project_sync as ps
from sync_git import Git


class Journal:
    def __init__(self):
        self.rows = []

    def fetch(self):
        return len(self.rows), copy.deepcopy(self.rows)

    def publish(self, old, rows):
        if old != len(self.rows):
            raise RuntimeError("race")
        self.rows = copy.deepcopy(rows)


class Replicas(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a, self.b = [self.new(n) for n in ("one", "two")]
        self.tx = Journal()
        self.enterContext(patch.dict(os.environ, GIT_CONFIG_COUNT="0", GIT_ALLOW_PROTOCOL="file", GIT_CONFIG_GLOBAL=os.devnull,
                                     GIT_CONFIG_NOSYSTEM="1"))
        self.enterContext(patch("project_sync.time.sleep"))

    def new(self, name):
        root = brain.open_vault(self.root / name / "Brain", True)
        brain.ensure_project(root, "Studio")
        return root

    def add(self, vault, title="Proof", body="First proof", **kw):
        return vault / brain.save_note(vault, project="Studio", title=title, body=body,
                                       kind=kw.pop("kind", "decision"), **kw)["source"]

    def sync(self, vault, **opts):
        opts.setdefault("factory", lambda *a: self.tx)
        return ps.sync(vault, "Studio", "example/studio", 14, **opts)

    def test_both_directions_and_repeat(self):
        self.add(self.a)
        self.assertEqual(self.sync(self.a, preview=True)["sent"], 1)
        self.assertFalse(self.tx.rows)
        self.sync(self.a)
        self.assertEqual(self.sync(self.b)["received"], 1)
        self.add(self.b, "Continue", "Review proof on Friday", kind="handoff")
        self.assertEqual(self.sync(self.b)["sent"], 1)
        self.assertEqual(self.sync(self.a)["received"], 1)
        self.assertIn("Review proof", ps.recall.build(brain, "Studio", "SessionStart", {}, workspace=self.a.parent))
        self.assertEqual(self.sync(self.a)["sent"], 0)
        self.assertEqual(len(self.tx.rows), 2)

    def test_task_lifecycle(self):
        def action(vault, cmd, **kw):
            return brain.task_rows(vault, cmd, project="Studio", **kw)
        ident = action(self.a, "add", title="Review print")[0]["id"]
        self.sync(self.a)
        self.sync(self.b)
        action(self.b, "move", selected_id=ident, status="doing")
        self.sync(self.b)
        self.sync(self.a)
        self.assertEqual(action(self.a, "list")[0]["column"], "doing")
        action(self.a, "done", selected_id=ident)
        self.sync(self.a)
        self.sync(self.b)
        self.assertEqual(action(self.b, "list"), [])

    def test_privacy_scope_both_directions(self):
        self.add(self.a, "Ordinary", "Blue paper")
        for i, value in enumerate(("password: example1234", "visibility: private", "PrivateEvidence/item",
                                   "User: x\nAssistant: y", "[[Projects/River/Plans]]", "[no-memory]",
                                   "raw transcript", "test@example.com", "restricted phrase")):
            self.add(self.a, f"Hidden {i}", value)
        brain.save_note(self.a, project="River", title="Elsewhere", body="Not here", kind="choice")
        p = self.a / "Projects/Studio"
        (p / "Imported").mkdir()
        (p / "Imported/copy.md").write_bytes((p / "Ordinary.md").read_bytes())
        (p / "bad.md").write_text("manual note")
        os.link(p / "bad.md", p / "linked.md")
        self.sync(self.a, exclude=lambda v: "restricted phrase" in v)
        self.assertEqual([r[1] for r in self.tx.rows], ["Ordinary.md"])
        self.tx.rows[0][3] += "\npassword: example1234"
        self.assertEqual(self.sync(self.b)["withheld"], 1)
        self.assertFalse((self.b / "Projects/Studio/Ordinary.md").exists())

    def test_an_unmarked_copy_of_a_private_note_stays_here(self):
        path = self.add(self.a, "Trip", "We leave on Monday morning.")
        path.with_name("Trip - Copy.md").write_bytes(path.read_bytes())
        path.write_text("---\nprivate: true\n---\n" + path.read_text(encoding="utf-8"), encoding="utf-8")
        self.assertEqual(self.sync(self.a)["sent"], 0)
        self.assertFalse(self.tx.rows)

    def test_conflict_durable_and_reviewed_merge(self):
        p = self.add(self.a)
        self.sync(self.a)
        self.sync(self.b)
        q = self.b / p.relative_to(self.a)
        p.write_bytes(p.read_bytes() + b"green")
        q.write_bytes(q.read_bytes() + b"blue")
        self.sync(self.a)
        self.assertEqual(self.sync(self.b)["conflicts"], 1)
        self.assertEqual(self.sync(self.a)["conflicts"], 1)
        self.assertEqual(len(self.tx.rows), 3)
        fresh = self.new("fresh")
        self.assertEqual(self.sync(fresh)["conflicts"], 1)
        self.assertFalse((fresh / p.relative_to(self.a)).exists())
        self.assertEqual(self.sync(self.b, resolve=q.name)["conflicts"], 0)
        self.sync(self.a)
        self.assertEqual(p.read_bytes(), q.read_bytes())
        self.assertEqual(len(self.tx.rows[-1][2]), 2)

    def test_stale_publisher_and_lost_ack(self):
        self.add(self.a)
        self.add(self.b, "Second")
        real = self.tx.publish
        def collide(old, rows):
            self.tx.publish = real
            self.sync(self.b)
            real(old, rows)
        self.tx.publish = collide
        self.assertEqual(self.sync(self.a)["received"], 1)
        self.add(self.a, "Third")
        def lost(old, rows):
            real(old, rows)
            raise RuntimeError("no acknowledgement")
        self.tx.publish = lost
        self.assertEqual(self.sync(self.a)["sent"], 0)
        self.assertEqual(len(self.tx.rows), 3)
        self.tx.rows.pop()
        with self.assertRaises(ValueError):
            self.sync(self.a)

    def test_offline_and_interrupted_replace(self):
        p = self.add(self.a)
        with patch.object(self.tx, "fetch", side_effect=RuntimeError), self.assertRaises(RuntimeError):
            self.sync(self.a)
        self.sync(self.a)
        self.sync(self.b)
        p.write_bytes(p.read_bytes() + b"edit")
        self.sync(self.a)
        with patch.object(os, "link", side_effect=OSError), self.assertRaises(OSError):
            self.sync(self.b)
        self.sync(self.b)
        self.assertEqual((self.b / p.relative_to(self.a)).read_bytes(), p.read_bytes())

    def test_forgotten_or_newly_private(self):
        p = self.add(self.a)
        self.sync(self.a)
        p.write_text("private: true\nhidden")
        self.sync(self.a)
        self.assertIsNone(self.tx.rows[-1][-1])
        self.assertNotIn("hidden", repr(self.tx.rows))
        self.assertEqual(self.sync(self.b)["received"], 0)
        p.unlink()
        self.sync(self.a)
        self.assertFalse(p.exists())

    def test_provenance_and_rebinding(self):
        self.add(self.a, said="owner", kind="preference")
        self.sync(self.a)
        self.assertEqual(self.sync(self.b)["conflicts"], 1)
        self.assertEqual(self.sync(self.b, trusted_source=True)["received"], 1)
        with self.assertRaises(ValueError):
            ps.sync(self.a, "Studio", "example/other", 13, factory=lambda *a: self.tx)

    def test_reject_malformed_and_ambiguous_history(self):
        for rows in ([["Studio", "../a.md", [], "x"]], [["Other", "a.md", [], "x"]],
                     [["Studio", "a.md", ["unknown"], "x"]]):
            self.tx.rows = rows
            with self.assertRaises(ValueError):
                self.sync(self.a)

    def test_real_git(self):
        remote = self.root / "remote.git"
        subprocess.run(["git", "init", "--bare", "-q", remote], check=True)
        class Fixture(Git):
            def verify(inner):
                inner.url = str(remote)
        self.add(self.a)
        self.sync(self.a, factory=Fixture)
        self.assertEqual(self.sync(self.b, factory=Fixture)["received"], 1)
        self.add(self.b, "Second")
        self.sync(self.b, factory=Fixture)
        self.assertEqual(self.sync(self.a, factory=Fixture)["received"], 1)
        self.assertEqual(self.sync(self.b, factory=Fixture)["sent"], 0)

    def test_git_fails_closed(self):
        git = Git(self.root / "test.git", "example/studio", 14, "Studio")
        for data in (b'{"full_name":"example/studio","private":false}', b'{}', b'404'):
            with patch.object(git, "run", return_value=data), self.assertRaises((ValueError, KeyError, TypeError)):
                git.verify()

    def test_auto_opt_in_is_project_and_vault_specific(self):
        from argparse import Namespace
        args = Namespace(project="Studio", repository="example/studio", repository_id=14,
                         apply=True, enable=True, disable=False, resolve=None)
        with patch.object(ps, "sync", return_value=dict(conflicts=0, missing=0, withheld=0)) as run:
            (self.a.parent / ".sezenu-state").mkdir(exist_ok=True)
            ps.run(self.a, args)
            run.reset_mock()
            ps.automatic(self.a, "River")
            ps.automatic(self.b, "Studio")
            run.assert_not_called()
            ps.automatic(self.a, "Studio")
            run.assert_called_once()
            args.disable, args.enable = True, False
            ps.run(self.a, args)
            with patch("subprocess.run") as child:
                ps.automatic(self.a, "Studio", startup=True)
                child.assert_not_called()
