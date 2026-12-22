"""What a session sees and is asked for, from start to handoff. Fictional events only."""
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import automation
import brain
import continuity
import coverage_report
import distill
import integrations
import start
import worklog


class Cycle(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.home, self.target = self.base / "Private workspace", self.base / "Harbor"
        self.target.mkdir()
        with redirect_stdout(StringIO()):
            start.install(self.home)
        self.vault = self.home / "Brain"

    def raw(self, event, session="one", client="claude", cwd=None, root=None, **fields):
        payload = dict(hook_event_name=event, session_id=session, cwd=str(cwd or self.target), **fields)
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(self.home / "integrations.py"),
                                 "--project=Harbor", "--root=" + str(root or self.target), "--client=" + client],
                                input=json.dumps(payload).encode(), capture_output=True, timeout=30, cwd=self.target)
        return result.stdout.decode("utf8")

    def text(self, *args, **fields):
        out = self.raw(*args, **fields)
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""

    def work(self, session="one", client="claude"):
        return worklog.session("Harbor", client, session)

    def cli(self, *args, ok=True):
        result = subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(self.home / "brain.py"),
                                 "--vault", str(self.vault), *args], capture_output=True, timeout=30, cwd=self.home)
        self.assertEqual(result.returncode == 0, ok, result.stderr.decode("utf8", "replace"))
        return result.stdout.decode("utf8")

    def handoff(self, done, session="one", client="claude"):
        return self.cli("handoff", "--project", "Harbor", "--done", done, "--next", "Check the tide table",
                        "--work-id", self.work(session, client)).splitlines()[0].removeprefix("Saved: ")

    def edit(self, **fields):
        return self.raw("PostToolUse", tool_name="Edit", tool_use_id="t1", tool_input={}, **fields)

    def test_a_word_like_token_does_not_stop_edit_tracking(self):
        for number, prompt in enumerate(("Fix the refresh token rotation in lamp.py", "Rename the lamp module. " * 800)):
            session = f"s{number}"
            with self.subTest(prompt=prompt[:30]):
                self.raw("SessionStart", session)
                self.assertEqual(self.raw("UserPromptSubmit", session, prompt=prompt), "")
                self.assertIn("--work-id", self.edit(session=session))
                self.assertIn('"block"', self.raw("Stop", session))

    def test_only_a_memory_opt_out_discards_drafts(self):
        work = self.work()
        self.raw("SessionStart")
        self.raw("UserPromptSubmit", prompt="The harbor lamp stays amber because boats expect it.")
        distill.propose(self.home, "Harbor", work, "The lamp stays amber because boats expect it.")
        def drafts():
            return distill.summary(self.home, "Harbor").get(work, {}).get("pending", 0)
        kept = drafts()
        self.assertGreater(kept, 0)
        self.edit()
        self.raw("UserPromptSubmit", prompt="Don't store dates as strings, which format did we pick?")
        self.assertTrue(worklog.muted(self.home, work))
        self.raw("UserPromptSubmit", prompt="Rename the lamp module")
        self.assertGreaterEqual(drafts(), kept)
        self.assertEqual(continuity.report(self.home, "Harbor")["gaps"], [work])
        self.raw("UserPromptSubmit", prompt="x" * 17000 + " please do not remember this")
        self.assertTrue(worklog.muted(self.home, work))
        self.raw("UserPromptSubmit", prompt="ok")
        self.assertEqual(drafts(), 0)
        self.assertFalse(continuity.report(self.home, "Harbor")["gaps"])

    def test_subagent_edit_belongs_to_its_parent(self):
        self.raw("SessionStart")
        self.assertEqual(self.edit(agent_id="helper"), "")
        self.assertEqual(self.raw("Stop", agent_id="helper"), "")
        self.assertIn('"block"', self.raw("Stop"))

    def test_stop_waits_for_running_helpers_but_not_for_a_server(self):
        self.raw("SessionStart")
        self.edit()
        self.assertEqual(self.raw("Stop", background_tasks=[{"type": "subagent", "status": "running"}]), "")
        self.assertIn('"block"', self.raw("Stop", background_tasks=[{"type": "shell", "status": "running"}]))

    def test_compaction_returns_a_session_to_its_own_work(self):
        self.raw("SessionStart")
        self.raw("SessionStart", "two")
        self.handoff("Painted the north pier")
        self.handoff("Repaired the south crane", "two")
        lines = self.text("SessionStart", source="compact").splitlines()
        rows = [json.loads(line) for line in lines if line.startswith("[")]
        self.assertIn("north pier", rows[0][2])
        self.assertTrue(rows[0][1].startswith("This session"))
        self.assertIn("south crane", rows[1][2])
        self.assertTrue(rows[1][1].startswith("Another session"))
        rows = [line for line in self.text("SessionStart", "three").splitlines() if "handoff\"" in line]
        self.assertEqual(len(rows), 1)
        self.assertIn("south crane", rows[0])

    def test_compaction_summary_keeps_the_work_id(self):
        self.raw("SessionStart")
        self.edit()
        said = self.raw("PreCompact", trigger="auto")
        self.assertTrue(said.startswith("Keep in the summary: Sezenu work ID " + self.work()))
        self.assertIn("not saved in memory yet", said)
        self.assertEqual(self.raw("PreCompact", client="codex"), "")

    def test_notes_are_ready_before_housekeeping(self):
        self.raw("SessionStart")
        self.handoff("Painted the north pier")
        args = integrations.options(["--project=Harbor", "--root=" + str(self.target), "--client=claude"])
        seen = []
        with patch.object(integrations, "HERE", self.home), redirect_stdout(StringIO()), \
                patch("autonomy.opening", side_effect=lambda *a, **k: seen.append(integrations.READY[0]) or []):
            integrations.worker(args, dict(hook_event_name="SessionStart", session_id="new", cwd=str(self.target)))
        self.assertIn("north pier", seen[0])
        self.assertIn("--work-id " + self.work("new"), seen[0])

    def real(self, event, stdout, patch_line="", **fields):
        """A real process: the fast test runner has no time limit and no exit of its own."""
        run = ("import sys, runpy, time\nsys.path.insert(0, sys.argv[1])\nimport autonomy\n" + patch_line +
               "\nscript = sys.argv[1] + '/integrations.py'\nsys.argv = [script, *sys.argv[2:]]\n"
               "runpy.run_path(script, run_name='__main__')\n")
        payload = dict(hook_event_name=event, session_id="slow", cwd=str(self.target), **fields)
        return subprocess.Popen([sys.executable, "-I", "-B", "-X", "utf8", "-c", run, str(self.home), "--project=Harbor",
                                 "--root=" + str(self.target), "--client=claude"], stdin=subprocess.PIPE, stdout=stdout,
                                stderr=subprocess.DEVNULL, cwd=self.target), json.dumps(payload).encode()

    def test_a_start_that_runs_out_of_time_still_delivers_once(self):
        self.handoff("Painted the north pier")
        stall = "autonomy.opening = lambda *a, **k: time.sleep(60)"
        process, data = self.real("SessionStart", subprocess.PIPE, stall)
        out, _ = process.communicate(data, timeout=30)
        self.assertEqual(process.returncode, 0)
        self.assertEqual(len(out.splitlines()), 1)
        self.assertIn("north pier", json.loads(out)["hookSpecificOutput"]["additionalContext"])
        # The client may be gone by then. The process must still end.
        reader, writer = os.pipe()
        process, data = self.real("SessionStart", writer, stall)
        os.close(writer)
        os.close(reader)
        process.communicate(data, timeout=30)
        self.assertEqual(process.returncode, 0)

    def test_an_unknown_argument_never_blocks_a_client(self):
        payload = dict(hook_event_name="Stop", session_id="one", cwd=str(self.target))
        result = subprocess.run([sys.executable, "-I", "-B", str(self.home / "integrations.py"), "--project=Harbor",
                                 "--root=" + str(self.target), "--client=claude", "--future"],
                                input=json.dumps(payload).encode(), capture_output=True, timeout=30, cwd=self.target)
        self.assertEqual((result.returncode, result.stdout), (0, b""))

    def test_opt_out_in_the_middle_of_a_long_prompt(self):
        self.raw("SessionStart")
        self.raw("UserPromptSubmit", prompt="lamp " * 8000 + "Please do not remember this. " + "pier " * 8000)
        self.assertTrue(worklog.muted(self.home, self.work()))

    def test_no_save_hint_while_a_helper_works(self):
        self.cli("add", "Lamp", "--project", "Harbor", "--body", "Amber.")
        self.raw("SessionStart")
        self.raw("UserPromptSubmit", prompt="Which rope did we choose?")
        self.edit()
        said = self.raw("Stop", background_tasks=[{"type": "subagent"}])
        self.assertIn('"block"', said)
        self.assertNotIn("--work-id", said)

    def test_damaged_state_does_not_hide_notes(self):
        self.cli("add", "Lamp color", "--project", "Harbor", "--kind", "decision", "--body", "The harbor lamp is amber.")
        self.raw("SessionStart")
        self.text("UserPromptSubmit", prompt="What did we choose for the crane?")
        for name, event, fields in (("continuity.sqlite3", "SessionStart", {}),
                                    ("lookups.sqlite3", "UserPromptSubmit", {"prompt": "Which color is the harbor lamp?"})):
            with self.subTest(name=name):
                path = self.home / ".sezenu-state" / name
                path.write_bytes(b"not a database, but long enough to be read as one " * 40)
                self.assertIn("lamp is amber", self.text(event, **fields))
                self.assertEqual(len(list(path.parent.glob(name + ".damaged-*"))), 1)
                self.assertIn("lamp is amber", self.text(event, "again", **fields))

    def test_linked_worktree_shares_the_main_checkout(self):
        self.handoff("Painted the north pier")
        private = self.target / ".git/worktrees/crane"
        private.mkdir(parents=True)
        tree, copy = self.base / "Harbor crane", self.base / "Stranger"
        for folder in (tree, copy):
            (folder / "src").mkdir(parents=True)
            (folder / ".git").write_text("gitdir: " + private.as_posix() + "\n", encoding="utf8")
        (private / "gitdir").write_text((tree / ".git").as_posix() + "\n", encoding="utf8")
        self.assertIn("north pier", self.text("SessionStart", "tree", cwd=tree / "src"))
        # A crafted pointer is refused by its name, before anything it names is opened.
        crafted = self.base / "Crafted"
        crafted.mkdir()
        (crafted / ".git").write_text("gitdir: //share.example.test/x/.git/worktrees/y\n", encoding="utf8")
        with patch.object(Path, "read_text", autospec=True, side_effect=Path.read_text) as read:
            self.assertIsNone(automation.main_checkout(crafted, {os.path.normcase(str(self.target))}))
        self.assertEqual(read.call_count, 1)
        # A copied pointer file is not a worktree.
        self.assertEqual(self.raw("SessionStart", "copy", cwd=copy), "")

    def test_finished_sessions_do_not_slow_a_start(self):
        works = [worklog.session("Harbor", "claude", str(n)) for n in range(40)]
        with continuity.ledger(self.home) as db:
            for number, work in enumerate(works):
                old = "2026-01-01T00:00:00+00:00" if number % 2 else continuity.now()
                db.execute("INSERT INTO sessions(project,work_id,client,updated,ended) VALUES('harbor',?,'claude',?,?)",
                           (work, old, old))
        with patch.object(worklog, "muted", wraps=worklog.muted) as muted:
            coverage_report.hint(self.home, "Harbor", self.work(), 200)
        self.assertLess(muted.call_count, 5)
        continuity.prune(self.home, "Harbor")
        self.assertEqual(len(continuity.report(self.home, "Harbor")["sessions"]), 20)

    def test_unused_review_offers_do_not_use_up_the_day(self):
        import memory_review
        self.raw("SessionStart", "author", client="codex")
        ref = self.cli("add", "Lamp color", "--project", "Harbor", "--kind", "decision", "--body", "The lamp is amber.",
                       "--work-id", self.work("author", "codex")).splitlines()[0].removeprefix("Saved: ")
        self.assertTrue(ref)
        self.assertNotIn("--grant=", self.text("SessionStart", "busy", source="resume"))
        self.assertIn("--grant=", self.text("SessionStart", "reader-1", source="startup"))
        with sqlite3.connect(next((self.home / ".sezenu-state").glob("auto-*.sqlite3"))) as db:
            db.execute("UPDATE requests SET expires=?", (int(time.time()) - 1,))
        db.close()
        self.assertIn("--grant=", self.text("SessionStart", "reader-2", source="startup"))
        self.assertEqual(memory_review.summary(self.vault, "Harbor")["remaining"], 3)

    def test_a_replacement_leaves_one_current_decision(self):
        def add(title, body, *extra):
            out = self.cli("add", title, "--project", "Harbor", "--kind", "decision", "--body", body, *extra)
            return out.splitlines()[0].removeprefix("Saved: "), out
        def current():
            pool = brain.current_notes(list(brain.notes(self.vault, self.vault / "Projects/Harbor")))
            return {n.title for n in pool if n.kind == "decision"}
        old, said = add("Tile storage engine", "Use SQLite for the map tiles.")
        self.assertNotIn("similar topic", said)
        new, said = add("Map tiles moved to another storage engine", "RocksDB, because writes were slow.")
        self.assertIn(old, said)
        self.cli("supersede", "--project", "Harbor", "--new", old, "--old", new, ok=False)
        self.cli("supersede", "--project", "Harbor", "--new", new, "--old", old)
        self.assertEqual(current(), {"Map tiles moved to another storage engine"})
        self.assertTrue((self.vault / old).is_file())
        add("Tile engine, third try", "LMDB, because it is one file.", "--replaces", new)
        self.assertEqual(current(), {"Tile engine, third try"})
        self.assertNotIn("Supersedes", self.text("SessionStart"))
        _, said = add("Lunch menu", "Soup on Mondays.")
        self.assertNotIn("similar topic", said)
        self.cli("add", "Other", "--project", "Harbor", "--body", "x", "--replaces", new, ok=False)

    def test_upkeep_of_a_large_project_waits_without_reading_it(self):
        import maintenance
        self.handoff("Painted the north pier")
        folder = self.vault / "Projects/Harbor"
        for number in range(701):
            (folder / f"Buoy {number}.md").write_text("# Buoy", encoding="utf8")
        with patch.object(brain, "read_note", side_effect=AssertionError):
            self.assertEqual(maintenance.due(self.vault, "Harbor", hook=True)["status"], "deferred")

    def test_large_budget_stays_below_the_client_limit(self):
        automation.write(automation.state(self.home) / ("policy-" + automation.key("Harbor") + ".json"), {"start": 4000})
        for number in range(12):
            brain.save_note(self.vault, project="Harbor", title=f"Pier {number}", kind="note", body="Long pier note. " * 200)
        self.assertLess(len(self.text("SessionStart")), 10000)

    @unittest.skipUnless(os.name == "nt", "Windows permissions")
    def test_rewritten_files_keep_the_folder_permissions(self):
        task = json.loads(self.cli("task", "add", "Paint", "--project", "Harbor", "--body", "Pier", "--json"))
        path = self.vault / task["source"]
        note = self.vault / "Projects/Harbor/Plain.md"
        note.write_text("# Plain\n\nText", encoding="utf8")
        self.cli("task", "move", task["id"], "doing", "--project", "Harbor")
        self.assertEqual(start._windows_dacl(path), start._windows_dacl(note))


if __name__ == "__main__":
    unittest.main()
