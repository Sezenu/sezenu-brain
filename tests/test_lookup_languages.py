"""Lookup validation and short approvals across languages, with fictional requests."""
import json
from pathlib import Path
import unittest

import agent_lookup
import evidence


# (request in a language without negation and number words here, English rewrite with a negation)
UNLISTED = [
    ("Nemaž starý seznam knih, ještě ho potřebuji", "Do not delete the old book list"),
    ("Slet ikke den gamle bogliste, jeg skal bruge den", "Do not delete the old book list"),
    ("Verwijder de oude boekenlijst niet, ik heb die nog nodig", "Do not delete the old book list"),
    ("Älä poista vanhaa kirjalistaa, tarvitsen sitä vielä", "Do not delete the old book list"),
    ("Μην διαγράψεις την παλιά λίστα βιβλίων", "Do not delete the old book list"),
    ("אל תמחק את רשימת הספרים הישנה", "Do not delete the old book list"),
    ("पुरानी किताबों की सूची मत हटाओ", "Do not delete the old book list"),
    ("Ne töröld a régi könyvlistát, még nagyon kell", "Do not delete the old book list"),
    ("Jangan hapus daftar buku yang lama", "Do not delete the old book list"),
    ("오래된 도서 목록을 삭제하지 마세요", "Do not delete the old book list"),
    ("Nie usuwaj starej listy książek, bo jeszcze jej potrzebuję", "Do not delete the old book list"),
    ("Nu șterge lista veche de cărți, o mai folosesc", "Do not delete the old book list"),
    ("Radera inte den gamla boklistan, jag behöver den", "Do not delete the old book list"),
    ("อย่าลบรายการหนังสือเก่า", "Do not delete the old book list"),
    ("Eski kitap listesini silme, bana lazım", "Do not delete the old book list"),
    ("Đừng xóa danh sách sách cũ, tôi vẫn cần", "Do not delete the old book list"),
]
# (request, English rewrite, accepted)
REWRITES = [
    # Digits, identifiers and connectivity stay mandatory.
    ("Przygotuj etykietę dla półki 4", "Prepare a label for shelf 4", True),
    ("Przygotuj etykietę dla półki 4", "Prepare a label for shelf 5", False),
    ("Przygotuj etykietę dla półki 4", "Prepare a label for the shelf", False),
    ("Popraw to dla wo-bike-006, proszę", "Fix this for wo-bike-007", False),
    ("Ten tryb ma działać offline, nie online", "This mode should work online", False),
    # English and the listed languages keep the full comparison.
    ("Do not delete the backup file", "Delete the backup file", False),
    ("Delete the backup file", "Do not delete the backup file", False),
    ("Prepare two trays for the nursery", "Prepare trays for the nursery", False),
    # Words that another language's list also contains do not decide.
    ("Never spend mana on healing", "Spend mana on healing", False),
    ("Lub the chain without water", "Lub the chain with water", False),
    ("Die Sau nicht füttern", "Feed the sow", False),
    ("Nunca cierres la mina antigua", "Close the old mine", False),
    # A short English request keeps its negation.
    ("kde not working", "kde working", False),
    ("no kde", "kde", False),
    ("dvořák layout, not qwerty", "dvořák layout, qwerty", False),
    ("fix ø rendering, no fallback", "fix rendering with fallback", False),
    ("لا تحذف ملف پایتون", "Delete the Python file", False),
    ("не менять цвет, їжак", "Change the colour, hedgehog", False),
    # Digits from other scripts compare by value.
    ("अलमारी ४ की सूची बनाओ", "List the items on shelf 4", True),
    ("अलमारी ४ की सूची बनाओ", "List the items on shelf 5", False),
    ("Prepara dos bandejas para el vivero", "Prepare trays for the nursery", False),
    # A foreign name or an odd word does not switch the comparison off.
    ("Never publish Søren grades", "Publish Søren grades", False),
    ("Publish the Søren grades", "Never publish Søren grades", False),
    ("Prepare two Łucja samples", "Prepare Łucja samples", False),
    ("prepare two łucja samples", "prepare łucja samples", False),
    ("Never publish łucja grades", "Publish łucja grades", False),
    ("Publish the łucja grades", "Never publish łucja grades", False),
    ("Never publish דנה grades", "Publish דנה grades", False),
    ("Keep docs/ikke/slet-fil.md out, do not ship it", "Ship docs/ikke/slet-fil.md", False),
]
APPROVALS = [
    "نعم، تابع", "да, продължи", "ano, pokračuj", "ja, fortsæt", "ja, ga door", "kyllä, jatka",
    "ναι, συνέχισε", "כן, תמשיך", "हाँ, जारी रखो", "igen, folytasd", "ya, lanjutkan", "sì, procedi",
    "네, 계속해", "ja, fortsett", "tak, dalej", "da, continuă", "да, продолжай", "ja, fortsätt",
    "ใช่ ดำเนินการต่อ", "evet, devam et", "так, продовжуй", "vâng, tiếp tục",
    "tak dziekuje", "OK, thank you", "go ahead",
]
TOPICS = [
    "why did the build stop", "tak, ale zmień godzinę", "nie rób tego", "ja, maar verander de kop",
    "evet, sonra testleri çalıştır", "которая полка свободна", "dừng lại",
]


class Lookup(unittest.TestCase):
    def test_unlisted_languages_skip_word_comparison(self):
        for prompt, english in UNLISTED:
            with self.subTest(prompt=prompt):
                self.assertTrue(evidence.unlisted(prompt))
                self.assertFalse(evidence.negative(prompt))
                self.assertTrue(evidence.compatible(prompt, english))

    def test_rewrites(self):
        for prompt, english, accepted in REWRITES:
            with self.subTest(prompt=prompt, english=english):
                self.assertEqual(evidence.compatible(prompt, english), accepted)

    def test_listed_languages_are_not_unlisted(self):
        cases = json.loads((Path(evidence.__file__).with_name("languages.json")).read_text(encoding="utf-8"))["cases"]
        listed = [c for c in cases if c["language"] in ("ar", "de", "en", "es", "fr", "it", "ja", "pt", "ru", "zh")]
        self.assertTrue(listed)
        for case in listed:
            with self.subTest(query=case["query"]):
                self.assertFalse(evidence.unlisted(case["query"]))

    def test_ticket_requirement(self):
        ticket = "ab" * 12
        need = agent_lookup.requirement(ticket, "Nie usuwaj etykiety z półki 4 dla wo-bike-006")
        self.assertNotIn("wo-bike-006", need)
        self.assertTrue(agent_lookup.satisfied(ticket, need, "Keep the shelf 4 label for wo-bike-006"))
        self.assertFalse(agent_lookup.satisfied(ticket, need, "Keep the label for wo-bike-006"))
        strict = agent_lookup.requirement(ticket, "Do not delete two labels")
        self.assertTrue(agent_lookup.satisfied(ticket, strict, "Never delete 2 labels"))
        self.assertFalse(agent_lookup.satisfied(ticket, strict, "Delete 2 labels"))

    def test_approvals_skip_lookup(self):
        for prompt in APPROVALS:
            with self.subTest(prompt=prompt):
                self.assertTrue(agent_lookup.routine(prompt))

    def test_requests_still_search(self):
        for prompt in TOPICS:
            with self.subTest(prompt=prompt):
                self.assertFalse(agent_lookup.routine(prompt))


if __name__ == "__main__":
    unittest.main()
