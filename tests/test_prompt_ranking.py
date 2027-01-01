"""Which notes a prompt gets without asking, in several languages, and how their files are opened."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

APP = Path(__file__).resolve().parents[1] / "app"
sys.path.insert(0, str(APP))
import agent_lookup
import brain
import lexical
import recall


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

    def test_ordinary_words_are_no_subject(self):
        """Rare in these notes, because the notes are in another language. Still they say nothing about the subject."""
        for words, chat, real in (
            ("kurze Antwort | erste Zeile fertig | Drucker Patrone", "schreib mir eine kurze Antwort, die erste Zeile ist fertig, danach Nachbarn grüßen",
             "welche Patrone braucht der Drucker"),
            ("respuesta corta | primera línea lista | cartucho impresora", "dame una respuesta corta, la primera línea está lista, luego saluda al vecino",
             "qué cartucho usa la impresora"),
            ("réponse courte | première ligne prête | cartouche imprimante", "fais une réponse courte, la première ligne est prête, puis salue le voisin",
             "quelle cartouche pour l'imprimante"),
            ("krótka odpowiedź | pierwsza linia gotowa | wkład drukarki", "napisz krótką odpowiedź, pierwsza linia jest gotowa, potem pozdrów sąsiada",
             "jaki wkład do drukarki"),
            ("короткий ответ | первая строка готова | картридж принтера", "напиши мне короткий ответ, первая строка уже готова, потом поздравь соседа",
             "какой картридж у принтера"),
            ("kısa cevap | ilk satır hazır | yazıcı kartuşu", "bana kısa bir cevap yaz, ilk satır hazır, sonra komşuya selam söyle", "yazıcının kartuşu hangisiydi"),
            ("jawaban singkat | baris pertama siap | tinta pencetak", "beri saya jawaban singkat, baris pertama sudah siap, lalu salam untuk tetangga",
             "tinta apa untuk pencetak"),
            ("short answer | first line ready | printer cartridge", "give me a short answer, the first line is ready, then greet the neighbor",
             "which cartridge does the printer take"),
        ):
            target = note("Toner", "Third floor.\n\nAliases: " + words)
            self.assertEqual(self.found(chat, target), [], chat)
            self.assertEqual(self.found(real, target), ["Toner"], real)

    def test_a_long_prompt_still_tells_its_language(self):
        target = note("Kettle", "Steel kettle.\n\nAliases: bu da her şey gibi | ve bir de şu")
        self.assertEqual(self.found("şelale fotoğrafını kırpıp köşelerini yuvarlat, gölgesi hafif kalsın, bulutların rengi solmasın, "
                                    "ve bu çerçeve her tarafta eşit dursun, şey gibi olmasın da sırıtmasın", target), [])

    def test_an_ending_behind_an_apostrophe_is_no_subject(self):
        target = note("Ten", "Ten lamps.\n\nAliases: ten | nin")
        self.assertEqual(self.found("Paris'ten Viyana'nin trenleri", target), [])
        self.assertEqual(self.found("dell'orto l'ottone", note("Orto", "Ottone e orto.")), ["Orto"])

    def test_one_numbered_name_is_enough(self):
        pool = note("Main line", "The main line waits for depot-1228."), note("Crane", "The crane follows depot-1228.")
        self.assertIn("Main line", self.found("did the crew bring depot-1228 into the main line before sunset", *pool))

    def test_a_newer_note_comes_along(self):
        old = note("Lantern count", "The lantern stock is counted every Monday by Ada.", 1e9)
        new = note("Lantern count moved", "The lantern stock is now counted on Thursday.", 1e9 + 9e5)
        self.assertEqual(set(self.found("when is the lantern stock counted", old, new)), {"Lantern count", "Lantern count moved"})

    def test_the_newer_note_arrives_in_a_script_of_two_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = brain.open_vault(Path(temp) / "Brain", True)
            body = "Складские фонари считают {}. " + "Это решение принято после долгого разговора с командой магазина и склада. " * 3
            for title, day, month in (("Учёт фонарей", "по понедельникам", 1), ("Учёт фонарей изменён", "по четвергам", 6)):
                brain.save_note(root, project="shop", title=title, kind="decision", body=body.format(day),
                                now=datetime(2026, month, 1, tzinfo=timezone.utc))
            stats = {}
            prompt = "когда считают складские фонари"
            text = recall.build(brain, "shop", "UserPromptSubmit", {"prompt": prompt}, budget=350, workspace=Path(temp), stats=stats)
            shown = agent_lookup.plan(Path(temp), "shop", "a" * 24, "claude", prompt, text, 350, "balanced", "x", "off", stats)
        self.assertIn("четвергам", shown)
        self.assertIn("понедельникам", shown)

    def test_a_large_vocabulary_has_a_time_limit(self):
        rng = random.Random(3)
        word = lambda head="": head + "".join(rng.choices("abcdefghijklmnopqrstuvwxyz", k=8))
        for head in ("", "lamp"):
            pool = [note(f"Row {n}", " ".join(word(head) for _ in range(60))) for n in range(900)]
            pool.append(note("Target", "The quartz heron sleeps."))
            start = time.process_time()
            found = lexical.answer(pool, "quartz heron " + " ".join(word(head) for _ in range(160)))
            self.assertLess(time.process_time() - start, 6)
        self.assertLessEqual(len(found), lexical.MOST)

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


class SearchWords(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.vault = Path(temp.name) / "Brain"
        brain.open_vault(self.vault, True)

    def cli(self, *args, ok=True):
        done = subprocess.run([sys.executable, "-B", "-X", "utf8", str(APP / "brain.py"), "--vault", str(self.vault), *args],
                              capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(done.returncode == 0, ok, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def test_every_kind_of_save_takes_them(self):
        said = self.cli("handoff", "--project", "shop", "--done", "Replaced the toner.", "--next", "Order more.",
                        "--alias", "yazıcı kartuşu", "--alias", "cartouche imprimante")
        self.assertNotIn("No search words", said)
        source = re.search(r"Saved: (.+)", said)[1]
        found = [n.source for _, n, _ in lexical.answer(list(brain.notes(self.vault, self.vault / "Projects")), "yazıcı kartuşu ne oldu")]
        self.assertEqual(found, [source])
        self.cli("choice", "--project", "shop", "--situation", "Ink", "--proposed", "Blue", "--chosen", "Black", "--work-id",
                 "a" * 24, "--alias", "tinta", ok=False)  # Only the unknown session is refused, not the flag.

    def test_a_note_without_them_is_saved_and_can_get_them(self):
        said = self.cli("add", "Toner", "--project", "shop", "--body", "The toner is replaced on Fridays.")
        self.assertIn('alias --project "shop" --source "Projects/shop/Toner.md"', said)
        path = self.vault / "Projects/shop/Toner.md"
        path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        before = path.read_bytes()
        self.cli("alias", "--project", "shop", "--source", "Projects/shop/Toner.md", "--alias", "kartuş")
        self.assertEqual(path.read_bytes(), before.rstrip() + "\r\n\r\nAliases: kartuş\r\n".encode())
        self.cli("alias", "--project", "shop", "--source", "Projects/shop/Toner.md", "--alias", "cartucho", "--alias", "kartuş")
        self.assertEqual(path.read_bytes(), before.rstrip() + "\r\n\r\nAliases: kartuş | cartucho\r\n".encode())
        self.assertEqual(said.count("Saved:"), 1)
        for place, flags in (("Notes", ()), ("Owner", ("--owner",))):
            command = re.search(r"Add two to four: alias --source (\S+)", self.cli("add", "Loose", "--body", "A loose lamp.", *flags))[1]
            self.cli("alias", "--source", json.loads(command), "--alias", "lampe")
            self.assertIn("Aliases: lampe", (self.vault / place / "Loose.md").read_text(encoding="utf-8"))
        for source in ("Projects/shop/Nothing.md", "Projects/other/Toner.md", "../Toner.md"):
            self.cli("alias", "--project", "shop", "--source", source, "--alias", "x", ok=False)
        self.cli("alias", "--project", "shop", "--source", "Projects/shop/Toner.md", "--alias", "a|b", ok=False)

    def test_a_file_written_by_hand_keeps_its_date_properties_and_examples(self):
        folder = self.vault / "Projects/shop"
        folder.mkdir(parents=True)
        for name, head in (("Bom", b"\xef\xbb\xbf"), ("Blank", b"\n"), ("Plain", b"")):
            path = folder / f"{name}.md"
            old = head + b"---\naliases:\n  - old beacon\n---\n# Lamp\n\n\x60\x60\x60\nAliases: example\n\x60\x60\x60\nLamp text.\n"
            path.write_bytes(old)
            os.utime(path, (1_600_000_000, 1_600_000_000))
            for _ in range(2):
                self.cli("alias", "--project", "shop", "--source", f"Projects/shop/{name}.md", "--alias", "lanterne")
            self.assertEqual(path.read_bytes(), old.rstrip() + b"\n\nAliases: lanterne\n", name)
            self.assertEqual(int(path.stat().st_mtime), 1_600_000_000)

    def test_an_alias_that_hides_a_note_says_so(self):
        self.cli("add", "Toner", "--project", "shop", "--body", "The toner.", "--alias", "kartuş")
        said = self.cli("alias", "--project", "shop", "--source", "Projects/shop/Toner.md", "--alias", "password", "--alias", "Hunter2024x")
        self.assertIn("no longer show", said)
        said = self.cli("alias", "--project", "shop", "--source", "Projects/shop/Toner.md", "--alias", "ink")
        self.assertNotIn("Hunter", said)

    def test_old_notes_are_listed_and_get_them_together(self):
        for title, body in (("Toner", "The toner."), ("Lamp", "The lamp."), ("Door", "password: harbor")):
            self.cli("add", title, "--project", "shop", "--body", body)
        self.cli("add", "Ink", "--project", "shop", "--body", "The ink.", "--alias", "encre")
        self.cli("add", "Else", "--project", "other", "--body", "Elsewhere.")
        said = self.cli("alias", "--project", "shop", "--missing")
        self.assertEqual({json.loads(row)["title"] for row in said.splitlines() if row[:1] == "{"}, {"Toner", "Lamp"})
        self.assertIn("1 of 2 notes", self.cli("alias", "--project", "shop", "--missing", "--limit", "1"))
        self.assertIn("without search words: 3", self.cli("doctor"))
        words = self.vault.parent / "words.json"
        words.write_text(json.dumps({"Projects/shop/Toner.md": ["kartuş", "yazıcı"], "Projects/shop/Lamp.md": ["lampe"],
                                     "Projects/other/Else.md": ["ailleurs"]}), encoding="utf-8")
        said = self.cli("alias", "--project", "shop", "--from", str(words), ok=False)
        self.assertIn("added to 2 of 3", said)
        self.assertIn("Not changed: Projects/other/Else.md", said)
        self.assertIn("Aliases: kartuş | yazıcı", (self.vault / "Projects/shop/Toner.md").read_text(encoding="utf-8"))
        self.assertIn("0 of 0", self.cli("alias", "--project", "shop", "--missing"))
        words.write_text('{"Projects/shop/Lamp.md": ["a|b"]}', encoding="utf-8")
        for flags in (("--from", str(words)), ("--missing", "--from", str(words)), ("--source", "Projects/shop/Lamp.md"), ()):
            self.cli("alias", "--project", "shop", *flags, ok=False)

    def test_all_twelve_are_searched(self):
        names = [f"{'long phrase ' * 5}{n:02} zebra{chr(97 + n)}" for n in range(12)]
        pool = [note("Lamp", "Lamp text.\n\nAliases: " + " | ".join(names)), *FILLER]
        self.assertIn("zebral", lexical._layout(pool[0])[0])

    def test_a_lookup_may_name_a_token_but_not_hold_one(self):
        for query in ("auth token refresh for the shop", "password reset mail", "database credentials", "printer " * 30):
            self.assertTrue(agent_lookup.reviewed_query(query), query)
        for query in ("password: hunter2abc", "printer [no-memory] toner", "the key sk-abcdef1234567890abcd", "printer " * 41):
            self.assertFalse(agent_lookup.reviewed_query(query), query)

    def test_an_assistant_does_not_read_them(self):
        (self.vault / "Projects/shop").mkdir(parents=True)
        self.cli("handoff", "--project", "shop", "--done", "Replaced the toner.", "--next", "Order more.", "--alias", "zebra words")
        text = recall.build(brain, "shop", "SessionStart", {}, workspace=self.vault.parent)
        self.assertIn("Order more.", text)
        self.assertNotIn("zebra", text)
        text = recall.build(brain, "shop", "UserPromptSubmit", {"prompt": "where are the zebra words"}, workspace=self.vault.parent, stats={})
        self.assertIn("Handoff", text)
        self.assertNotIn("zebra", text)


if __name__ == "__main__":
    unittest.main()
