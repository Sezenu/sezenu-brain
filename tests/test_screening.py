"""Credential screening: ordinary long runs pass, generated credentials do not."""
import base64
import random
import re
import string
import time
import unittest

import agent_lookup
import evidence
import integrations
import recall


HARMLESS = [
    "C:/work/orchard/irrigation/frost-warning-checklist/README.md",
    r"C:\work\bakery\AppData\Local\Temp\scratch\flour-orders\recall.py",
    "warehouse/inventory/transfers/StockTransferRequestValidator.cs",
    "/home/dev/.config/systemd/user/greenhouse-sensor-reader-nightly",
    "https://example.test/museum/loan-register/blob/main/export.py",
    "0f8fad5b-d9cb-469f-a165-70867728950e",
    "/var/tmp/clipboard-052ddd3d-68b8-4327-91e4-bb1f394e5897.png",
    "museum/loans/register-2026-10-21/README",
    "survey/results/wave-004/export/chart-options/AB",
    "the-quick-brown-fox-jumps-over-the-lazy-dog",
    "CLINIC_APPOINTMENT_REMINDER_HOURS=24",
    "mcp__weather_station_tools__get_reading",
    "docs/how-to/findRecipeByName-with-usePantryList",
    "Projects/Atlas/Handoff-2026-10-21-211345-UTC-summary",
    "docs/tide-table-import-plan/open-items-list",
    "call_" + "Ab3dEf6hIj9kLm2nOp5qRs8tUv1wXy4z",
]
# A published example access key and example token parts, plus made-up values.
CREDENTIALS = [
    "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
    "my token", "api_key = x", "password", "Authorization: Basic", "sk-" + "a1" * 6, "ghp_x",
    "https://user:pw@example.test/x", "AKIAIOSFODNN7EXAMPLE",
    "docs/0123456789abcdef0123456789abcdef/readme",
    "\uff21" * 2 + "0123456789abcdef0123456789abcdef",
]
# One name for a secret per added language.
SECRET_WORDS = [
    "كلمة المرور", "পাসওয়ার্ড", "парола", "adgangskode", "salasana", "पासवर्ड", "kata sandi",
    "parola d'ordine", "비밀번호", "kata laluan", "passord", "رمز عبور", "lösenord", "รหัสผ่าน",
    "şifre", "mật khẩu",
]
# Names that are also everyday words.
EVERYDAY_WORDS = ["lozinka", "heslo", "κωδικός", "סיסמה", "jelszó", "parola", "parolă", "암호", "hasło"]
ORDINARY = [
    "Traduci questa parola: ciao", "la parola sha256 compare", "Ο κωδικός: 404", "κωδικοποίηση: utf-8",
    "암호화: AES", "암호화폐: 비트코인", "Şifreleme: AES-256",
]


def shapes():
    hexes = "0123456789abcdef"
    b64 = string.ascii_letters + string.digits + "+/"
    url = string.ascii_letters + string.digits + "-_"
    upper = string.ascii_uppercase + string.digits
    mixed = string.ascii_letters + string.digits

    def pick(alphabet, size):
        return lambda g: "".join(g.choice(alphabet) for _ in range(size))

    def blocks(alphabet, size, count, joiner="-"):
        return lambda g: joiner.join(pick(alphabet, size)(g) for _ in range(count))

    def token(g):
        return ".".join(base64.urlsafe_b64encode(part).decode().rstrip("=") for part in
                        (b'{"alg":"HS256"}', b'{"sub":"example"}', g.randbytes(32)))

    return {"hex32": pick(hexes, 32), "hex64": pick(hexes, 64), "base64-40": pick(b64, 40),
            "base64-32": pick(b64, 32), "base64-padded": lambda g: base64.b64encode(g.randbytes(32)).decode(),
            "base64url-32": pick(url, 32), "base64url-43": pick(url, 43), "signed-token": token,
            "lower": pick(string.ascii_lowercase, 32), "upper": pick(string.ascii_uppercase, 32),
            "lower-digits": pick(string.ascii_lowercase + string.digits, 32),
            "base32": pick(string.ascii_uppercase + "234567", 32),
            "digits-8x6": blocks(string.digits, 6, 8), "digits-4x10": blocks(string.digits, 4, 10),
            "hex-2x16": blocks(hexes, 2, 16), "hex-4x8": blocks(hexes, 4, 8),
            "hex-8x4": blocks(hexes, 8, 4), "hex-5x7": blocks(hexes, 5, 7),
            "base32-4x8": blocks(string.ascii_uppercase + "234567", 4, 8),
            "base32-4x8-underscore": blocks(string.ascii_uppercase + "234567", 4, 8, "_"),
            "lower-4x8": blocks(string.ascii_lowercase, 4, 8), "lower-5x6": blocks(string.ascii_lowercase, 5, 6),
            "upper-digits-4x8": blocks(upper, 4, 8), "upper-digits-5x6": blocks(upper, 5, 6),
            "upper-digits-6x6": blocks(upper, 6, 6), "upper-digits-8x4": blocks(upper, 8, 4),
            "mixed-4x8": blocks(mixed, 4, 8), "mixed-4x8-underscore": blocks(mixed, 4, 8, "_"),
            "mixed-5x7": blocks(mixed, 5, 7), "mixed-8x4": blocks(mixed, 8, 4),
            "prefixed-groups": lambda g: "A3-" + "-".join(pick(upper, n)(g) for n in (6, 6, 5, 5, 5, 5)),
            "in-path": lambda g: "C:/dev/app/" + pick(mixed, 32)(g) + "/config",
            "in-url": lambda g: "https://example.test/hooks/" + pick(b64, 40)(g)}


class Screening(unittest.TestCase):
    def test_paths_ids_and_names_are_not_secrets(self):
        for value in HARMLESS:
            with self.subTest(value=value):
                text = "please look at " + value + " again"
                self.assertFalse(recall.suppressed(text))
                self.assertFalse(recall.private_text(text))
                self.assertIsNone(integrations.SENSITIVE.search(text))

    def test_credentials_still_match(self):
        for value in CREDENTIALS:
            with self.subTest(value=value):
                self.assertTrue(recall.suppressed("use " + value))
                self.assertTrue(recall.private_text(value))

    def test_generated_credentials(self):
        for name, make in shapes().items():
            generator = random.Random("seed-" + name)
            values = [make(generator) for _ in range(2000)]
            for label, check in (("prompt", recall.suppressed), ("write", integrations.SENSITIVE.search)):
                with self.subTest(shape=name, check=label):
                    self.assertGreaterEqual(sum(bool(check(v)) for v in values) / len(values), 0.99)

    def assertScreened(self, text, expected):
        with self.subTest(text=text):
            self.assertEqual(recall.suppressed(text), expected)
            self.assertEqual(recall.private_text(text), expected)
            self.assertEqual(bool(integrations.SENSITIVE.search(text)), expected)

    def test_added_secret_words_need_a_value(self):
        for word in SECRET_WORDS:
            for text in (word + ": lantern", word + " Lantern42x", "**" + word + "**: x"):
                self.assertScreened(text, True)
            for text in (word, "reset the " + word + " screen", word + " 8"):
                self.assertScreened(text, False)

    def test_everyday_words_need_a_value_with_a_digit(self):
        for word in EVERYDAY_WORDS:
            for text in (word + ": hunter22", word + " Lantern42x", "**" + word + "**: ab12cd"):
                self.assertScreened(text, True)
            for text in (word, word + ": lantern", word + ": 404", word + " sha256"):
                self.assertScreened(text, False)

    def test_ordinary_phrases_stay(self):
        for text in ORDINARY:
            self.assertScreened(text, False)

    def test_listed_words_still_need_no_value(self):
        for word in ("password", "mot de passe", "contraseña", "Passwort", "senha", "wachtwoord",
                     "пароль", "密码", "パスワード", "clave privada"):
            with self.subTest(word=word):
                self.assertTrue(recall.suppressed("where is the " + word))

    def test_carried_over_expressions(self):
        policy = {"SENSITIVE": r"harbor ledger|[a-z0-9_+/=-]{32,}", "OPT_OUT": r"\bskip the journal\b"}
        sensitive, opt_out = recall._merged(recall.SENSITIVE, recall.OPT_OUT, policy)
        self.assertTrue(sensitive.search("open the harbor ledger"))
        self.assertTrue(sensitive.search("password"))
        self.assertTrue(sensitive.search("passord: lantern"))
        self.assertTrue(sensitive.search(CREDENTIALS[0]))
        self.assertIsNone(sensitive.search(HARMLESS[0]))
        self.assertTrue(opt_out.search("skip the journal"))
        self.assertTrue(opt_out.search("no memory"))

    def test_long_input_is_fast(self):
        for text in ("a" * 16000, "aB" * 8000, "a/" * 8000, "0f8fad5b-" * 1700, "abcd-" * 3200,
                     "parola" * 2600, "parola " * 2200, "漢字" * 8000, "ภาษา" * 4000, "/" * 16000,
                     "\\a" * 8000, "a" * 8000 + "/" + "b" * 7999):
            text = text[:16000]
            for check in (recall.suppressed, evidence.unlisted, evidence.constraints, agent_lookup.routine):
                with self.subTest(start=text[:8], check=check.__name__):
                    start = time.perf_counter()
                    check(text)
                    self.assertLess(time.perf_counter() - start, 2)


if __name__ == "__main__":
    unittest.main()
