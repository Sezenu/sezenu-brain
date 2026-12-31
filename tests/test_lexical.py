"""Synthetic passage and dictionary checks. No workspace or model is required."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import os
import unittest
from unittest.mock import patch

import lexical


def note(title, body, task_id=None):
    return SimpleNamespace(title=title, body=body, task_id=task_id)


class RetrievalTests(unittest.TestCase):
    def test_topicless(self):
        for text in (" ", "Ok, thanks!", "show my tasks", "yes, go ahead please", "👍"):
            self.assertTrue(lexical.topicless(text), text)
        for text in ("星図", "маршрут", "الخريطة", "café", "AB-9"):
            self.assertFalse(lexical.topicless(text), text)

    def test_identity(self):
        a = note("Issue", "Find gx-204 in the queue.")
        b = note("Issue", "GX-20")
        c = note("Archive", "shelf", "123456789abc")
        self.assertEqual(lexical.identifiers("GX‑20's mid-ep-07"), {"gx-20", "mid-ep-07"})
        self.assertEqual(lexical.rank([a, b], "GX-20 queue", strict=True)[0][1], b)
        self.assertFalse(lexical.rank([a, b], "GX-2 queue"))
        self.assertIs(lexical.rank([c], "123456789ABC", strict=True)[0][1], c)
        self.assertIs(lexical.rank([a], "gx-", strict=True)[0][1], a)

    def test_standards_are_words_and_ticket_series_are_ids(self):
        pool = [note("CSV export and Excel", "The export opens correctly in Excel."), note("Crane", "OPS-72 crane inspection")]
        self.assertIs(lexical.rank(pool, "Does the UTF-8 export open correctly in Excel?", strict=True)[0][1], pool[0])
        self.assertIs(lexical.rank(pool, "crane inspection OPS-72", strict=True)[0][1], pool[1])
        self.assertFalse(lexical.rank(pool, "crane inspection OPS-99", strict=True))
        pool.append(note("Checksums", "Archives use SHA-1 today."))
        self.assertIs(lexical.rank(pool, "Does the SHA-256 export open correctly in Excel?", strict=True)[0][1], pool[0])
        pool.append(note("Crew handoff 2026-10-02", "Painted the pier."))
        self.assertFalse(lexical.rank(pool, "Update the copyright to 2026", strict=True))
        self.assertIs(lexical.rank(pool, "What happened on 2026-10-02?", strict=True)[0][1], pool[-1])
        pool.append(note("Error 2006", "The database closed the connection."))
        self.assertIs(lexical.rank(pool, "Why do we see error 2006?", strict=True)[0][1], pool[-1])
        pool.append(note("Export ticket", "ES-123 covers the export."))
        self.assertIs(lexical.rank(pool, "What is ES-123 about?", strict=True)[0][1], pool[-1])

    def test_numbers(self):
        pool = [note("Ports", "The metrics page runs on 9090."), note("Rate limit 429", "Retry after a pause."),
                note("Lamp", "Dims after 30 minutes.")]
        for query, found in (("What runs on 9090?", 0), ("Why do we get 429 responses?", 1)):
            self.assertIs(lexical.rank(pool, query, strict=True)[0][1], pool[found], query)
        self.assertFalse(lexical.rank(pool, "requests time out after 30 seconds", strict=True))

    def test_a_spoken_date_finds_the_day(self):
        pool = [note("Handoff 2026-12-03 101010 UTC", "Fixed the pump."), note("Handoff 2026-11-03 101010 UTC", "Moved the lamp."),
                note("Handoff 2025-12-03 101010 UTC", "Painted the pier.")]
        for query in ("on 3 December", "December 3rd", "3 décembre", "3. Dezember", "3 de diciembre", "3 grudnia", "3 aralıkta", "3 joulukuuta",
                      "3 декабря", "12月3日", "12월 3일", "3.12.2026"):
            self.assertIs(lexical.rank(pool, query, strict=True)[0][1], pool[0], query)
        self.assertIs(lexical.rank(pool, "3 December 2025", strict=True)[0][1], pool[2])
        self.assertEqual(lexical.dated("4 December, may 3 pumps run?", pool), "4 December, may 3 pumps run?")

    def test_ordinary_words_are_no_months(self):
        pool = [note("Handoff 2026-05-03", "Fixed the pump."), note("Handoff 2026-06-02", "Moved the lamp."), note("Handoff 2026-12-03", "Rested."),
                note("PostGIS", "The PostGIS setup uses tiles.")]
        for query in ("3 major bugs", "fix the 3 mails", "2 junior devs", "3 майки"):
            self.assertEqual(lexical.dated(query, pool), query)
        self.assertIn("2026-05-03", lexical.dated("3 mayısta", pool))
        self.assertTrue(any(form.search("3 december") for form in lexical.spoken_dates()))
        # A date in the question leaves the product name as it was typed.
        self.assertIs(lexical.rank(pool, "What about our PostGIS setup from 3 December then", strict=True)[0][1], pool[3])

    def test_everyday_words_belong_to_their_language(self):
        self.assertEqual(lexical.query_terms("warum ist der Server heute so langsam"), {"server", "langsam"})
        self.assertEqual(lexical.query_terms("bana bunun için kaç lamba var söyle"), {"lamba"})
        self.assertEqual(lexical.query_terms("the die is cast"), {"die", "cast"})
        self.assertEqual(lexical.query_terms("the son of the king"), {"son", "king"})
        self.assertTrue(lexical.topicless("ne var ne yok"))
        # Every list holds the words as the search splits them.
        for query in ("और यह क्या है", "y qué es esto", "und was ist das", "и что это", "ما هذا من هنا", "to je co", "ini apa ya"):
            with self.subTest(query=query):
                self.assertTrue(lexical.topicless(query))

    def test_a_short_number_says_which_one(self):
        pool = [note("Lab 5 notes", "The green pump and its hose."), note("Lab 4 notes", "The green pump."), note("Lab 14", "The green pump.")]
        self.assertIs(lexical.rank(pool, "green pump in lab 4", strict=True)[0][1], pool[1])
        self.assertIs(lexical.rank(pool, "green pump in the 5th lab", strict=True)[0][1], pool[0])

    def test_text_without_spaces(self):
        pool = [note("保存先", "データベースはPostgreSQLを採用した。"), note("港", "港のクレーンはOPS-72で点検する。"),
                note("地図", "地图图块保存在本地磁盘。")]
        for query, found in (("PostgreSQL", 0), ("データベースは何を採用した？", 0), ("OPS-72", 1),
                             ("クレーンの点検", 1), ("地图图块保存在哪里？", 2)):
            result = lexical.rank(pool, query, strict=True)
            self.assertTrue(result, query)
            self.assertIs(result[0][1], pool[found], query)
        self.assertFalse(lexical.rank(pool, "今日の昼食は何ですか", strict=True))

    def test_distinctive(self):
        pool = [note("Ledger", "anorthosite rock"), note("Rock", "basalt rock")]
        self.assertIs(lexical.rank(pool, "anorthosite", strict=True)[0][1], pool[0])
        self.assertFalse(lexical.rank(pool, "rock", strict=True))
        self.assertFalse(lexical.rank(pool, "describe rock climbing", strict=True))
        self.assertFalse(lexical.rank(pool, "unrelated words in this rock fragment", strict=True))

    def test_variants(self):
        for word, query in (("dépôt", "depot"), ("экран", "экранами"),
                            ("prism", "prisms"), ("metadatos", "metdaatos"),
                            ("планета", "планеты"), ("landmark", "landmakr"),
                            ("catalogue", "catalouge"), ("landmark", "lamdmark"), ("archivos", "archivós")):
            target = note("Guide", word + " orbit")
            self.assertTrue(lexical.rank([target], query + " orbit", strict=True), query)
            self.assertTrue(lexical.rank([target], query), query)

    def test_letters_typed_without_their_mark(self):
        for word, query in (("kır yıldızı", "KIR YILDIZI"), ("ırmak kapısı", "irmak kapisi"), ("łąka źródło", "laka zrodlo"),
                            ("smørrebrød kødgryde", "smorrebrod kodgryde"), ("đường biển", "duong bien")):
            target = note("Guide", word)
            for pair in ((word, query), (query, word)):
                target = note("Guide", pair[0])
                self.assertTrue(lexical.rank([target, note("Other", "orbit")], pair[1], strict=True), pair)

    def test_a_long_chatty_question_finds_its_note(self):
        chatter = ("so I was on the phone with the neighbour again this morning and she kept talking about her roses, "
                   "anyway before I forget, ")
        right = note("Greenhouse", "The boiler man is Osric. He charges ninety crowns for each visit.")
        pool = [right, *(note(f"Diary {i}", f"Neighbour called about roses, day {i}. Forgot the phone.") for i in range(12)),
                *(note(f"Shelf {i}", f"Paint shelf {i} in the workshop.") for i in range(20))]
        found = lexical.rank(pool, chatter + "what does the greenhouse boiler man charge for each visit", strict=True)
        self.assertIs(found[0][1], right)
        self.assertFalse(lexical.rank(pool, "tell me a joke about a penguin who wants to paint the moon, my day was long and grey",
                                      strict=True))

    def test_a_short_question_that_a_note_covers_is_answered(self):
        pool = [note("Oven repair", "The oven door hinge was replaced in March."),
                *(note(f"Bakery {i}", "The bakery oven door schedule.") for i in range(5)), *(note(f"Garden {i}", "Water the beans.") for i in range(5))]
        self.assertIs(lexical.rank(pool, "oven door", strict=True)[0][1], pool[0])

    def test_best_passage(self):
        target = note("News", "Introductory text. " * 90 + "Glasswork cobalt schedule.")
        pool = [note("Intro", "News general schedule glasswork"), target]
        query = " ".join("unseen" + str(i) for i in range(190)) + " glasswork cobalt " + " ".join("extra" + str(i) for i in range(180))
        result = lexical.rank(pool, query, strict=True)
        self.assertEqual(len(result), 1)
        score, original, passage = result[0]
        self.assertIs(original, target)
        self.assertIn("Glasswork cobalt", passage)
        self.assertGreater(score, 0)
        self.assertLessEqual(len(passage), 205)

    def test_distant_hits_do_not_combine(self):
        target = note("Comment", "short " + "padding " * 60 + "field")
        self.assertFalse(lexical.rank([target], "short field", strict=True))

    def test_alias_metadata(self):
        for intro in ("Aliases: windmill | water wheel\n",
                      "---\naliases: [windmill, water wheel]\n---\n",
                      "---\naliases:\n  - windmill\n  - water wheel\n---\n"):
            target = note("Map", intro + "Near the bend.")
            self.assertEqual(lexical.rank([target], "windmill", strict=True)[0][2], "Near the bend.")

    def test_glossary(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "glossary.json"
            target = note("Map", "the polar star is visible")
            self.assertFalse(lexical.rank([target], "北極星", root=root))
            path.write_text(json.dumps({"groups": [["polar star", "北極星", "Polaris"]]}), encoding="utf-8")
            self.assertEqual(lexical.aliases("POLAR STAR", root=root), ["北極星", "Polaris"])
            self.assertTrue(lexical.rank([target], "北極星", root=root, strict=True))
            self.assertFalse(lexical.rank([target], "polar bear", root=root))
            copy = root / "other.json"
            os.link(path, copy)
            self.assertFalse(lexical.aliases("Polaris", root=root))
            copy.unlink()
            path.write_text("[]", encoding="utf-8")
            self.assertFalse(lexical.aliases("Polaris", root=root))
            path.write_text("{" * 100000, encoding="utf-8")
            self.assertFalse(lexical.aliases("Polaris", root=root))

    def test_redirected_ancestor(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "glossary.json").write_text('{"groups":[["one","two"]]}', encoding="utf-8")
            self.assertEqual(lexical.aliases("one", root=root), ["two"])
            original = Path.lstat

            def redirected(path):
                if path == root:
                    return SimpleNamespace(st_mode=0, st_file_attributes=0x400)
                return original(path)

            with patch.object(Path, "lstat", redirected), patch.object(Path, "open", side_effect=AssertionError):
                self.assertFalse(lexical.aliases("one", root=root))


if __name__ == "__main__":
    unittest.main()
