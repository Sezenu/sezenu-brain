"""The word index only saves time. What a prompt brings, and what stays private, is the same without it."""
from contextlib import closing
import json
import os
from pathlib import Path
import random
import sqlite3
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
import automation
import brain
import owner
import recall
import start
import word_index

PROJECT = "harbor"
NOTES = {
    "Toner": "The printer on the third floor takes the violet cartridge.\n\nAliases: kartuş değişimi | cartouche violette",
    "Pier": "Heron pier opens on 2026-12-03 after the crane inspection.",
    "Lab 4": "In lab 4 the turbine ran too hot and the gasket failed.",
    "Lab 5": "In lab 5 the turbine ran cold and the gasket held.",
    "Каталог": "Старые фотографии лежат в синем ящике под лестницей.",
    "倉庫": "古い写真は青い箱の中にあり、倉庫の二階に保管する。",
    "Tides": "Lantern tides follow the almanac. " + "The gauge is read twice a day by the keeper. " * 60 + "Zirconium anchors rust slowly.",
}
PROMPTS = ("which cartridge does the printer take", "where are the violet cartridges for the printers", "kartuş değişimi nasıldı",
           "when does the pier open, 3 December?", "turbine gasket lab 4", "turbine gasket in lab 5", "где старые фотографии",
           "古い写真はどこ", "zirconium anchors rust", "printr cartrige violet", "thanks, looks good", "sort this list by length")


class WordIndex(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.home / "Brain"
        brain.open_vault(self.root, True)
        for project in (PROJECT, "quarry"):
            brain.ensure_project(self.root, project)
        automation.state(self.home).mkdir(exist_ok=True)
        owner.local_key(self.home)
        for number in range(12):
            self.write(f"Shelf {number}", f"Shelf {number} holds paper cups and a spare lamp.")
        for title, body in NOTES.items():
            self.write(title, body)

    def write(self, title, body, project=PROJECT):
        path = self.root / "Projects" / project / (title + ".md")
        path.write_text(f"# {title}\n\n{body}\n", encoding="utf-8")
        return path

    def ask(self, prompt, event="UserPromptSubmit", **options):
        return recall.build(brain, PROJECT, event, {"prompt": prompt}, workspace=self.home, budget=3000, stats={}, **options)

    def plain(self, prompt):
        with patch.object(word_index, "opened", side_effect=OSError):
            return self.ask(prompt)

    def same(self, prompt):
        found = self.ask(prompt)
        self.assertEqual(found, self.plain(prompt), prompt)
        return found

    def rows(self, query, *values):
        with closing(sqlite3.connect(word_index.path_for(self.home))) as db:
            return db.execute(query, values).fetchall()

    def holds(self, text):
        return text.encode() in word_index.path_for(self.home).read_bytes()

    def test_it_changes_no_answer(self):
        found = [bool(self.same(prompt)) for prompt in PROMPTS]
        self.assertEqual(found, [True] * 10 + [False] * 2)
        self.assertIn("Lab 4", self.ask("turbine gasket lab 4").split("\n")[1])
        self.assertTrue(self.rows("SELECT 1 FROM notes"))

    def test_only_changed_notes_are_read(self):
        self.ask(PROMPTS[0])
        opened = []
        real = brain.read_note
        with patch.object(brain, "read_note", side_effect=lambda root, path, *more: opened.append(path.name) or real(root, path, *more)):
            self.ask(PROMPTS[0])
            self.assertEqual(opened, ["Toner.md"])  # The one that is shown, as its file is now.
            opened.clear()
            self.write("Pier", "Heron pier closes in winter because of the glacier.")
            self.assertIn("glacier", self.ask("does the heron pier close for the glacier"))
            self.assertEqual(sorted(opened), ["Pier.md", "Pier.md"])

    def test_edited_and_removed_notes_leave_no_word(self):
        self.ask(PROMPTS[0])
        self.assertTrue(self.holds("zirconium"))
        self.write("Tides", "Lantern tides follow the almanac.")
        (self.root / "Projects" / PROJECT / "Toner.md").unlink()
        self.assertEqual(self.same("zirconium anchors rust"), "")
        self.assertEqual(self.same("which cartridge does the printer take"), "")
        for word in ("zirconium", "cartridge", "Toner"):
            self.assertFalse(self.holds(word), word)

    def test_no_private_note_gets_in_or_out(self):
        kept = {"Vault orchard": "---\nprivate: true\n---\n# Vault orchard\n\nThe smuggler tunnel starts behind the boathouse.",
                "Cellar": "# Cellar\n\nThe smuggler tunnel starts behind the boathouse.\npassword = violet-meadow-7788"}
        for title, text in kept.items():
            (self.root / "Projects" / PROJECT / (title + ".md")).write_text(text, encoding="utf-8")
        self.assertEqual(self.same("where does the smuggler tunnel start, boathouse?"), "")
        for word in ("smuggler", "boathouse", "violet-meadow", "7788"):
            self.assertFalse(self.holds(word), word)
        self.assertEqual(self.rows("SELECT title, aliases FROM notes WHERE shown=0"), [("", "[]")] * 2)

    def test_a_note_marked_private_later_disappears_with_its_copies(self):
        original = self.write("Tunnel", "The smuggler tunnel starts behind the boathouse.")
        self.write("Tunnel 2", "The smuggler tunnel starts behind the boathouse.")
        prompt = "where does the smuggler tunnel start, boathouse?"
        self.assertIn("Tunnel", self.same(prompt))
        original.write_text("---\nprivate: true\n---\n" + original.read_text(encoding="utf-8"), encoding="utf-8")
        # The file of the copy is the same as before, so only reading it again tells.
        self.assertEqual(self.same(prompt), "")
        self.assertFalse(self.holds("smuggler"))

    def test_a_file_changed_behind_its_date_is_checked_before_it_is_shown(self):
        path = self.write("Tunnel", "The smuggler tunnel starts behind the boathouse. Nothing else here.")
        prompt = "where does the smuggler tunnel start, boathouse?"
        self.assertIn("smuggler", self.ask(prompt))
        info = path.stat()
        text = path.read_text(encoding="utf-8").replace("Nothing else here.", "password = zq81-xy")
        path.write_text(text, encoding="utf-8")
        os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
        self.assertEqual(path.stat().st_size, info.st_size)
        self.assertEqual(self.ask(prompt), "")
        self.ask(prompt)
        self.assertFalse(self.holds("smuggler"))

    def test_a_withheld_note_names_no_other_note(self):
        old = brain.save_note(self.root, project=PROJECT, title="Secret clinic", body="The clinic is on the quay.", kind="decision")["source"]
        brain.save_note(self.root, project=PROJECT, title="Mooring", kind="decision",
                        body=f"Supersedes: [[{old[:-3]}]]\nThe mooring moved.\npassword = violet-meadow-7788")
        self.assertEqual(self.same("the clinic on the quay"), "")  # Replaced all the same.
        self.assertEqual([lead[0] for lead, in self.rows("SELECT lead FROM notes WHERE shown=0")], ["#"])

    def test_a_replaced_title_is_no_text(self):
        """Another project must not find a note by the name of the note that it replaces."""
        old = brain.save_note(self.root, project=PROJECT, title="Zeppelin hangar", body="The roof is red.", kind="decision")["source"]
        brain.save_note(self.root, project=PROJECT, title="Roof", body=f"Supersedes: [[{old[:-3]}]]\nThe roof is blue now.", kind="decision")
        self.assertEqual(self.same("zeppelin hangar"), "")

    def test_changed_rules_start_it_again(self):
        prompt = "where does the smuggler tunnel start, boathouse?"
        self.write("Tunnel", "The smuggler tunnel starts behind the boathouse.")
        self.assertIn("smuggler", self.ask(prompt))
        with patch.object(recall, "_PRIVATE_TERMS", ("smuggler",)):
            self.assertEqual(self.ask("the tunnel behind the boathouse"), "")
            self.assertFalse(self.holds("smuggler"))

    def test_two_clients_with_different_rules_do_not_empty_it_in_turn(self):
        opened = []
        real = brain.read_note
        with patch.object(brain, "read_note", side_effect=lambda root, path, *more: opened.append(path.name) or real(root, path, *more)):
            for turn in range(6):
                opened.clear()
                with patch.object(recall, "_PRIVATE_TERMS", ("glacier",) if turn % 2 else ()):
                    self.assertIn("Toner", self.ask(PROMPTS[0]))
        self.assertEqual(opened, ["Toner.md"])  # The later one keeps it.

    def test_nothing_is_written_for_other_rules(self):
        self.write("Tunnel", "The smuggler tunnel starts behind the boathouse.")
        with word_index.opened(self.home, self.root) as index:
            with patch.object(recall, "_PRIVATE_TERMS", ("smuggler",)):
                with word_index.opened(self.home, self.root):
                    pass
            with self.assertRaises(ValueError):
                index.notes(self.root / "Projects" / PROJECT, PROJECT)
        self.assertFalse(self.holds("smuggler"))

    def test_the_warning_of_opposite_decisions_stays(self):
        def decision(title, day, body):
            (self.root / "Projects" / PROJECT / (title + ".md")).write_text(
                f"# {title}\n\nKind: decision\nCreated: {day}T00:00:00+00:00\n\n{body}\n", encoding="utf-8")
        decision("Gantry crane", "2024-01-01", "The gantry crane grease winch is described here.")
        decision("Winch rule", "2026-06-01", "Always use gantry crane grease for it, and see the other one. [[Policy Q]]")
        decision("Policy Q", "2026-06-01", "Never use grease on a gantry crane, it must not be allowed." + " filler" * 600)
        for prompt in ("gantry crane grease", "gantry crane winch"):
            stats, plain = {}, {}
            recall.build(brain, PROJECT, "UserPromptSubmit", {"prompt": prompt}, workspace=self.home, stats=stats)
            with patch.object(word_index, "opened", side_effect=OSError):
                recall.build(brain, PROJECT, "UserPromptSubmit", {"prompt": prompt}, workspace=self.home, stats=plain)
            self.assertEqual(stats, plain)
        self.assertTrue(stats["conflicts"])

    def test_notes_of_one_date_keep_their_order(self):
        for name in "abcdef":
            path = self.write(f"Crane {name}", f"The gantry crane {name * 3} needs oil.")
            os.utime(path, (1_700_000_000, 1_700_000_000))
        self.same("gantry crane oil")
        path = self.write("Crane a", "The gantry crane aaa needs more oil.")
        os.utime(path, (1_700_000_000, 1_700_000_000))
        self.same("gantry crane oil")

    def test_replaced_notes_and_closed_tasks_stay_away(self):
        old = brain.save_note(self.root, project=PROJECT, title="Mooring", body="Mooring ropes are hemp on the quay.", kind="decision")["source"]
        self.assertIn("hemp", self.same("mooring ropes on the quay"))
        brain.save_note(self.root, project=PROJECT, title="Mooring again", kind="decision",
                        body=f"Supersedes: [[{old[:-3]}]]\nMooring ropes are nylon on the quay.")
        found = self.same("mooring ropes on the quay")
        self.assertIn("nylon", found)
        self.assertNotIn("hemp", found)

    def test_another_project_stays_out(self):
        self.write("Blast", "The dynamite shed of the quarry has a copper lock.", "quarry")
        with word_index.opened(self.home, self.root) as index:
            index.notes(self.root / "Projects/quarry", "quarry")
        self.assertEqual(self.same("dynamite shed copper lock"), "")

    def test_a_removed_project_leaves_no_word(self):
        blast = self.write("Blast", "The dynamite shed of the quarry has a copper lock.", "quarry")
        word_index.build(self.home)
        self.assertTrue(self.holds("dynamite"))
        for path in blast.parent.iterdir():
            path.unlink()
        blast.parent.rmdir()
        self.ask(PROMPTS[0])
        self.assertFalse(self.holds("dynamite"))

    def test_a_project_renamed_by_case_leaves_no_word(self):
        blast = self.write("Blast", "The dynamite shed of the quarry has a copper lock.", "quarry")
        word_index.build(self.home)
        blast.parent.rename(blast.parent.with_name("moved"))
        blast.parent.with_name("moved").rename(blast.parent.with_name("Quarry"))
        self.ask(PROMPTS[0])
        self.assertFalse(self.holds("dynamite"))

    def test_a_page_that_could_not_be_read_once_comes_back(self):
        self.write(PROJECT, "The harbor page names a walrus statue.")
        real = brain.read_note

        def busy(root, path, *more):
            if path.stem == PROJECT:
                raise PermissionError
            return real(root, path, *more)
        with patch.object(brain, "read_note", side_effect=busy):
            self.ask(PROMPTS[0])
        self.assertIn("walrus", self.same("walrus statue"))

    def test_an_update_builds_it_with_the_installed_files(self):
        home = self.home / "Workspace"
        start.install(home)
        brain.save_note(home / "Brain", project="quarry", title="Blast", body="The dynamite shed has a copper lock.", kind="note")
        start._index_notes(home)
        self.assertFalse(word_index.path_for(home).exists())  # No state yet, so nothing was linked.
        owner.local_key(home)
        start._index_notes(home)
        self.assertIn(b"dynamite", word_index.path_for(home).read_bytes())

    def test_a_damaged_or_busy_index_costs_only_time(self):
        expected = self.ask(PROMPTS[0])
        path = word_index.path_for(self.home)
        path.write_bytes(b"no database " * 400)
        self.assertEqual(self.ask(PROMPTS[0]), expected)
        self.assertEqual(self.ask(PROMPTS[0]), expected)
        self.assertTrue(self.rows("SELECT 1 FROM notes"))  # Made again.
        data = path.read_bytes()
        for seed in range(12):
            torn = bytearray(data)
            noise = random.Random(seed)
            for _ in range(40):
                torn[noise.randrange(len(torn))] = noise.randrange(256)
            path.write_bytes(torn)
            for _ in range(3):
                self.ask(PROMPTS[0])
            with word_index.opened(self.home, self.root) as index:  # Usable again, or never unusable.
                self.assertTrue(index.notes(self.root / "Projects" / PROJECT, PROJECT), seed)
        path.unlink()
        self.write("Pier", "Heron pier closes in winter because of the glacier.")
        with closing(sqlite3.connect(path, isolation_level=None)) as db:
            db.execute("BEGIN EXCLUSIVE")
            self.assertIn("glacier", self.ask("does the heron pier close for the glacier"))
            db.execute("ROLLBACK")

    def test_an_interrupted_build_goes_on(self):
        for number in range(3 * word_index.BATCH):
            self.write(f"Crate {number}", f"Crate {number} waits on the quay.")
        folder = self.root / "Projects" / PROJECT
        with word_index.opened(self.home, self.root) as index:
            self.assertIsNone(index.notes(folder, PROJECT, until=time.monotonic() - 1))
        self.same(PROMPTS[0])
        self.assertEqual(len(self.rows("SELECT 1 FROM notes")), len(list(folder.glob("*.md"))))

    def test_very_many_new_notes_do_not_hold_up_the_answer(self):
        for number in range(word_index.MANY + 40):
            self.write(f"Crate {number}", f"Crate {number} waits on the quay.")
        order = []
        answer, catch_up = recall._answer, word_index.Index.catch_up
        with patch.object(recall, "_answer", side_effect=lambda *a: order.append("answer") or answer(*a)), \
                patch.object(word_index.Index, "catch_up", lambda *a: order.append("index") or catch_up(*a)):
            self.assertIn("Toner", self.ask(PROMPTS[0]))
        self.assertEqual(order, ["answer", "index"])
        self.assertFalse(self.rows("SELECT 1 FROM notes WHERE fresh IS NOT NULL"))
        self.same(PROMPTS[0])

    def test_a_session_start_does_not_build_it(self):
        for number in range(word_index.BATCH + 1):
            self.write(f"Crate {number}", f"Crate {number} waits on the quay.")
        self.assertIn("harbor", recall.build(brain, PROJECT, "SessionStart", {}, workspace=self.home, budget=3000))
        self.assertEqual(self.rows("SELECT 1 FROM notes"), [])
        self.ask(PROMPTS[0])
        with patch.object(word_index, "opened", side_effect=OSError):
            plain = recall.build(brain, PROJECT, "SessionStart", {}, workspace=self.home, budget=3000)
        self.assertEqual(recall.build(brain, PROJECT, "SessionStart", {}, workspace=self.home, budget=3000), plain)

    def test_forgetting_a_note_removes_its_words(self):
        source = f"Projects/{PROJECT}/Toner.md"
        self.ask(PROMPTS[0])
        self.assertTrue(word_index.held(self.home, source))
        (self.root / source).unlink()
        word_index.drop(self.home, source)
        self.assertFalse(word_index.held(self.home, source))
        for word in ("cartridge", "Toner"):
            self.assertFalse(self.holds(word), word)
        self.assertTrue(self.holds("turbine"))

    def test_a_backup_leaves_it_out(self):
        home = self.home / "Workspace"
        start.install(home)
        automation.state(home).mkdir(exist_ok=True)
        word_index.path_for(home).write_bytes(b"words")
        copy = self.home / "Backup"
        start.backup(home, copy)
        self.assertFalse((copy / "workspace" / ".sezenu-state" / word_index.NAME).exists())
        self.assertTrue(word_index.path_for(home).exists())
        start.restore(copy, self.home / "Restored")

    def test_a_large_notebook_answers_quickly(self):
        for number in range(400):
            self.write(f"Log {number}", " ".join(f"w{chr(97 + n % 26)}{chr(97 + n // 26 % 26)}{number}x{n}" for n in range(200)))
        self.ask(PROMPTS[0])
        begun = time.perf_counter()
        for prompt in PROMPTS:
            self.ask(prompt)
        self.assertLess(time.perf_counter() - begun, 6)


if __name__ == "__main__":
    unittest.main()
