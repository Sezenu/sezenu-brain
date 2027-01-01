"""Which notes a prompt gets without asking, in several languages, and how their files are opened."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
import brain
import lexical


def note(title, body, created=0.):
    return brain.Note(f"Projects/shop/{title}.md", title, "note", created, body)


FILLER = [note(f"Filler {n}", f"Shelf {n} holds paper cups and a spare lamp.") for n in range(30)]


class PromptRanking(unittest.TestCase):
    def found(self, query, *notes):
        return [n.title for _, n, _ in lexical.answer([*notes, *FILLER], query)]

    def test_another_ending_is_the_same_word(self):
        for title, body, query in (
                ("Yazıcı", "Depodaki yazıcıların toneri cuma günü değişiyor.", "depo yazıcısının tonerini ne zaman değiştiriyorduk"),
                ("Drucker", "Der Toner der Lagerdrucker wird freitags gewechselt.", "wann wechseln wir den Toner im Lagerdruckers"),
                ("Impresora", "El tóner de las impresoras del almacén se cambia los viernes.", "cuándo cambiamos el tóner de la impresora del almacén"),
                ("Принтер", "Тонер складских принтеров меняют по пятницам.", "когда меняем тонер складского принтера"),
                ("Printers", "The toner of the warehouse printers is replaced on Fridays.", "when do we replace toner in the warehouse printer")):
            with self.subTest(query):
                self.assertEqual(self.found(query, note(title, body)), [title])

    def test_chance_words_stay_silent(self):
        lamp = note("Lantern", "The lantern stock is counted every Monday by Ada.")
        for query in ("write a short poem about Monday", "what is a good name for a cat",
                      "please fix the button color in this component and run the build again before you continue"):
            with self.subTest(query):
                self.assertEqual(self.found(query, lamp), [])
        self.assertEqual(self.found("who counts the lantern stock", lamp), ["Lantern"])

    def test_a_newer_note_comes_along(self):
        old = note("Lantern count", "The lantern stock is counted every Monday by Ada.", 1e9)
        new = note("Lantern count moved", "The lantern stock is now counted on Thursday.", 1e9 + 9e5)
        self.assertEqual(set(self.found("when is the lantern stock counted", old, new)), {"Lantern count", "Lantern count moved"})

    def test_many_matches_stay_few(self):
        pool = [note(f"Lantern {n}", f"Lantern harbor invoice number {n}.") for n in range(9)]
        self.assertLessEqual(len(self.found("lantern harbor invoice", *pool)), lexical.MOST + 1)


class OpeningFiles(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = brain.open_vault(Path(temp.name) / "Brain", True)
        self.folder = self.root / "Projects" / "shop"
        self.folder.mkdir(parents=True)
        for n in range(150):
            (self.folder / f"Row {n:03}.md").write_text(f"# Row {n:03}\n\nShelf {n}.\n", encoding="utf-8")
        (self.folder / "Row 050.md").write_bytes(b"\xff\x00broken")
        (self.folder / "Row 051.txt").write_text("No note.", encoding="utf-8")

    def read(self, **options):
        with patch("sys.stderr"):
            return list(brain.notes(self.root, self.folder, **options))

    def test_several_at_once_give_the_same_notes_in_the_same_order(self):
        together = self.read()
        with patch.object(brain, "AHEAD", 10_000):
            self.assertEqual(self.read(), together)
        self.assertEqual([n.title for n in together], sorted(n.title for n in together))
        self.assertEqual(len(together), 149)
        audit = brain.Audit()
        self.read(audit=audit)
        self.assertEqual(audit.skipped, ["Projects/shop/Row 050.md"])

    def test_nothing_is_opened_that_was_not_wanted(self):
        opened, plain = [], brain._bytes
        with patch.object(brain, "_bytes", side_effect=lambda path, info: opened.append(path.name) or plain(path, info)):
            self.assertEqual(len(self.read(include=lambda p: p.name == "Row 140.md")), 1)
            self.assertEqual(opened, ["Row 140.md"])
            opened.clear()
            reading = brain.notes(self.root, self.folder)
            next(reading)
            reading.close()
            self.assertLessEqual(len(opened), brain.AHEAD)


if __name__ == "__main__":
    unittest.main()
