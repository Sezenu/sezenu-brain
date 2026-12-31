"""Credential screening: ordinary long runs pass, generated credentials do not."""
import base64
import random
import re
import string
import time
import unittest
from unittest.mock import patch

import agent_lookup
import brain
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
# V stands for a made-up value.
COMMANDS = [
    "sshpass -p V ssh a@host.example.test", "sshpass -e -p 'V' scp a b", "mysql -uroot -pV", "mysqldump -u a -pV bookings",
    "mysqladmin -p'V' status", 'mariadb -h db -p"V"', "mariadb-dump -pV", "docker login -u me -p V",
    "podman login -p=V registry.example.test", "az login -u a@example.test -p V", "redis-cli -h cache -a V ping",
    "curl -u user:V https://example.test", "curl -su user:V x", "curl -uuser:V x", "curl --user 'user:V' x",
    "curl -U user:V x", "curl --proxy-user=user:V x", "sqlcmd -S db -U sa -P V", "osql -U sa -PV", "bcp t out f -P V",
    "mongosh -u a -p V", "ldapsearch -D cn=a -w V", "7z a -pV out.7z notes", "zip -P V out.zip notes",
    "openssl enc -aes-256-cbc -pass pass:V", "//registry.example.test/:_auth=V",
    r'"C:\Program Files\MySQL\bin\mysql.exe" -uroot -pV', r"C:\tools\redis-cli.exe -a V", "mysql -uroot \\\n  -pV",
]
STAND_INS = ["$DB_PASS", "${TOKEN}", '"$PASS"', "%PASS%", "<password>", "***", "...", "your-password", "PASSWORD"]
FLAG_TALK = [
    "run mysql -p and type it when asked", "curl -u takes a user name", "`docker login -p` is better avoided",
    "docker run -p 8080:80 web", "mkdir -p dir/name1", "ssh -p 2222 host", "cp -a src dst", "mysql -P3306 -h db",
    "mysql -u root -p bookings", "sshpass -e ssh -p 2222 host", "docker login && docker run -p 80:80 web",
    "Open mysql.\nThen tar -pxzf site.tgz", "unzip -p site.zip index.html",
]
WORDS = "apple bridge candle donkey engine forest garden hammer island jacket kitten ladder".split()
NUMBERED = "\n".join(f"{i}. {word}" for i, word in enumerate(WORDS, 1))
BULLETS = "\n".join("- " + word for word in WORDS)
PHRASES = [
    "Recovery phrase: " + " ".join(WORDS), "Seed phrase\n\n" + NUMBERED, "My mnemonic is " + " ".join(WORDS) + ".",
    "seed words " + " ".join(WORDS), "my recovery phrase " + " ".join(WORDS) + ".",
    "## Backup words\n\n" + BULLETS, "frase de recuperaci\u00f3n: " + ", ".join(WORDS),
    "Frase de recupera\u00e7\u00e3o: " + " ".join(WORDS), "Wiederherstellungsw\u00f6rter: " + " ".join(WORDS),
    "kurtarma kelimeleri: " + " ".join(WORDS), "\u0444\u0440\u0430\u0437\u0430 \u0432\u043e\u0441\u0441\u0442\u0430\u043d\u043e\u0432\u043b\u0435\u043d\u0438\u044f: " + " ".join(WORDS),
    "\u52a9\u8bb0\u8bcd\uff1a" + " ".join(WORDS), "\ubcf5\uad6c \ubb38\uad6c: " + " ".join(WORDS), "Recovery phrase:\n" + BULLETS,
    # Single Chinese characters, and Korean words.
    "\u52a9\u8bb0\u8bcd\uff1a\u7684 \u4e00 \u662f \u5728 \u4e0d \u4e86 \u6709 \u548c \u4eba \u8fd9 \u4e2d \u5927",
    "\ubcf5\uad6c \ubb38\uad6c: \uac00\uaca9 \uac00\ub054 \uac00\ub09c \uac00\ub2a5 \uac00\ub4dd \uac00\ub974\uce68 "
    "\uac00\ubb44 \uac00\ubc29 \uac00\uc0c1 \uac00\uc2b4 \uac00\uc6b4\ub370 \uac00\uc744",
    "\n\n".join(f"{i}) {word}" for i, word in enumerate(WORDS + WORDS, 1)),
]
PHRASE_TALK = [
    "The recovery phrase is shown once. Write the twelve words down and keep them somewhere safe.",
    "Recovery phrase: users should keep all these words safe because nobody else can help them.",
    "Never share your seed phrase with anyone who asks for it by mail or phone.",
    "La frase de recuperaci\u00f3n se muestra una sola vez y no se guarda en el servidor.",
    "\n".join(f"{i}. water the {word} bed" for i, word in enumerate(WORDS, 1)),
    "\n".join(f"{i}. {word}" for i, word in enumerate(WORDS[:11], 1)), NUMBERED + "\n13. mango", "tags:\n" + BULLETS,
    # A list without numbers or a label above it names things.
    BULLETS,
    "Frasa pemulihan: simpan catatan tersebut dengan aman karena tidak seorang pun dapat membantu jika hilang nanti",
    "\u52a9\u8bb0\u8bcd\u53ea\u663e\u793a\u4e00\u6b21\uff0c\u8bf7\u6284\u5199\u5728\u7eb8\u4e0a\u5e76\u59a5\u5584\u4fdd\u7ba1\u3002",
]
SECRET_ROWS = [
    "| \u015fifre | lantern |", "| item | value |\n|---|---|\n| salasana | lyhty42 |", "| **\ube44\ubc00\ubc88\ud638** | `lantern` |",
    "kata sandi | lentera", "| has\u0142o | latarnia42 |", "| \u043f\u0430\u0440\u043e\u043b\u0430 | fener |",
    "| password | marigold |", "| passwort | laterne |", "| salasana | lyhtyPolku | muistiinpano |",
]
OPEN_ROWS = [
    "| \u015fifre | kullan\u0131c\u0131 |\n|---|---|", "| has\u0142o | reset |", "| \u015fifre | <password> |", "| \u015fifre | yes |",
    "| passord | 8 |", "| field | \u015fifre |\n|---|---|",
    # Rows of a schema or a glossary.
    "| \u015fifre | metin | evet |", "| \ube44\ubc00\ubc88\ud638 | \uc7ac\uc124\uc815 |", "| password | text | not null |", "| password | hashed |",
]
# Ordinary commands. None of them passes a password.
ORDINARY_COMMANDS = [
    "docker run -d --name mongo -p 27017:27017 mongo:7", "docker run --name mysql -p3306:3306 mysql:8",
    "Start mongo with docker compose -p atlas up", "Run docker login, then docker run -p 8080:80 web",
    "Create the mysql data folder with mkdir -pv /srv/data",
    "To zip the build, run Compress-Archive -Path dist -DestinationPath out.zip",
    "Expand-Archive -Path out.zip -DestinationPath dist  # unzip", "7z is slow, use tar -pczf out.tgz dist",
    "docker compose -p atlas up -d mongo", "docker run -p 127.0.0.1:5432:5432 db", "kubectl port-forward svc/mysql 3306:3306",
    "redis-cli -h cache -p 6379", "mysql -h db -P3306 -u root -p", "docker exec -it db mysql -u root -p", "scp -P 2222 a host:/tmp",
    "psql -h db -p 5432", "zip -r out.zip dir && cp -pr a b", "7z x backup.7z -o/tmp", "az vm open-port -p 80",
    "oc new-app -p NAME=web", "cf push -p build/app.jar", "openssl req -newkey rsa:4096 -passout file:pw.txt",
    "The mongo service uses docker compose -p atlas2026 up", "We pack the zip with tar -pczf out2026.tgz dist",
    "Reach mysql through docker run -p3307:3306", "The old mysql -pencil joke", "ldapsearch -x -b dc=example -W", "curl -u $USER https://example.test", "docker login ghcr.io -u me --password-stdin",
]
# A command where a note may well put it. V stands for a made-up value.
PLACED_COMMANDS = [
    "docker exec -it db mysql -uroot -pV", "kubectl exec db -- mysql -pV", "sudo -u root mysql -pV", "MYSQL_HOST=db mysql -pV",
    "$ mysql -uroot -pV", "PS C:\\dev> sqlcmd -U sa -P V", "Connect: mysql -u a -pV", "Use `docker login -u me -p V` here",
    'bash -c "mysql -pV"', "make build && sshpass -p V ssh h", "/usr/bin/mysql -pV", "- mysql -pV", "1. curl -u a:V x",
    "mysql -uroot -p'$ecret-V'", "curl https://example.test/x?a=1&b=2 -u user:V",
    "We connect with mysql -uroot -pV", "ssh host mysql -pV", "Log in there, docker login -u me -p V works",
]
# An element or a field that holds a value, and the stand-in that does not.
ELEMENTS = [
    "<password>marigold", "<token>marigold\n<user>admin", "<password>marigold<br/>x</password>",
    "login <admin> <password>: marigold7", "<password> marigold7",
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

    def test_saved_notes_may_discuss_secrets_but_not_hold_them(self):
        def shown(body, title="Plan", **extra):
            return recall._safe(brain.Note("Projects/Atlas/Plan.md", title, "note", 1.0, body, **extra))
        for body in ("Refresh tokens rotate on every use and live for fourteen days.",
                     "Password reset links expire after one hour.",
                     "The API key for the weather service is read from the environment.",
                     "Authorization is checked in the service layer.", "Bearer tokens travel in a header.",
                     "The token is rotated weekly.", "The password is hashed with bcrypt before it is saved.",
                     "The token is invalid. Log in again.", "max_tokens: 4096", "Set max_tokens to 4096", "Secretary: Dana", "sort_key = created_at", "The tokenizer: a fast one",
                     "Primary key: bookings use a UUID.", "We do not remember why the pier closed.",
                     "Merged in commit " + "0123456789abcdef0123" * 2 + ".", "git clone https://user@example.test/harbor",
                     "Never store full card numbers.", "Do not save drafts on every keystroke.",
                     "The export has no memory leak.", "Moved the task-scheduler out of the desk-booking-form."):
            with self.subTest(body=body):
                self.assertTrue(shown(body))
        for body in ("password: swordfish", "The password is swordfish", "The password is swordfish. Change it soon.",
                     '{"clientId": "atlas-web", "clientSecret": "marigold-lantern"}', "export PGPASSWORD=marigold-lantern",
                     "SECRET_KEY=marigold-lantern", "jwtSecret: marigold", "os.environ['DB_PASSWORD'] = 'marigold'",
                     "| user | password |\n| --- | --- |\n| admin | marigold |", "<password>marigold</password>", "Password> marigold",
                     "The password for staging is Marigold7! and it was changed.", "redis://:marigold@cache.example.test",
                     "login --password marigold", "token: 482913", "https://" + "a1b2" * 5 + "@example.test/harbor",
                     "Ask it\nDo not remember this", 'password "marigold"', "# Harbor\n\n## Credentials\n\nadmin / marigold",
                     "sk_live_" + "a1b2" * 4, "glpat-" + "a1b2" * 4, "Das Passwort lautet Marigold7",
                     "The pin was `blue`", "password is blue-lamp7 for now", "password swordfish9", "| token | 8f3k2l9d |",
                     "**Token**: lantern", "Passwort: hallo1", "пароль: луна7", "密码:abc123", "pin: 4821",
                     "Authorization: Basic abc", "bearer a1b2c3d4e5", "-----BEGIN RSA PRIVATE KEY-----",
                     "[no-memory] plan", "Do not remember this plan", "AKIAIOSFODNN7EXAMPLE", *CREDENTIALS[:2]):
            with self.subTest(body=body):
                self.assertFalse(shown(body))
        self.assertFalse(shown("swordfish", "Wi-Fi password"))
        self.assertTrue(shown("Send a link that works once.", "Reset password"))
        self.assertFalse(shown("harbor plan", properties="tags: [no-memory]"))
        with patch.object(recall, "_PRIVATE_TERMS", ("token",)):
            self.assertFalse(shown("Refresh tokens rotate on every use."))

    def test_words_that_only_look_like_a_key_or_an_opt_out(self):
        for text in ("fix the task-scheduler module", "update the risk-assessment page", "check disk-usage-report",
                     "I don't remember what we decided about the lamp", "we never save on Fridays",
                     "the parser has no memory leaks", "it works without memory pressure"):
            with self.subTest(text=text):
                self.assertFalse(recall.suppressed(text))
        for text in ("Keep the calendar in SQLite. Please check it\nDo not remember this", "This is for us, not for them, and we\nnever save this",
                     "we do not save this conversation", "Do not\nremember any of it", "use sk-" + "a1" * 6, "[no-memory] hello", "no memory please", "work without memory"):
            with self.subTest(text=text):
                self.assertTrue(recall.suppressed(text))

    def test_a_plain_request_to_leave_the_notes_out(self):
        for text in ("don't use my notes for this", "Please ignore my notes.", "answer without using my notes", "no uses mis notas",
                     "Benutze meine Notizen nicht", "n'utilise pas mes notes", "não use as minhas notas", "non usare le mie note",
                     "gebruik mijn notities niet", "nie używaj moich notatek", "använd inte mina anteckningar",
                     "bruk ikke notatene mine", "jangan gunakan catatan saya", "notlarımı kullanma", "hafızayı kullanma",
                     "не используй мои заметки", "不要用我的笔记", "メモを使わないで", "메모를 사용하지 마", "لا تستخدم الملاحظات"):
            with self.subTest(text=text):
                self.assertTrue(recall.opted_out(text, recall.NO_NOTES))
                self.assertTrue(recall.suppressed(text))
                # A note may quote the request.
                self.assertFalse(brain.withheld(brain.Note("Projects/Atlas/Plan.md", "Plan", "note", 1.0, text)))
        for text in ("don't forget to use my notes", "use my notes from yesterday", "do not use tabs in my notes app", "ignore the notes column",
                     "never use memory-mapped files here", "ignore memory usage for now", "notlarımı kullan", "no notes were found, why?"):
            with self.subTest(text=text):
                self.assertFalse(recall.opted_out(text, recall.NO_NOTES))

    def test_a_request_to_use_the_notes_is_no_opt_out(self):
        for text in ("Don't ignore my notes, use them", "Why did you ignore my notes?", "Don't answer without reading my notes",
                     "Never start without checking my notes first", "why don't you use my notes?", "No respondas sin leer mis notas",
                     "Ne réponds pas sans lire mes notes", "Antworte nicht, ohne meine Notizen zu lesen", "Notlarıma bakmadan cevap verme"):
            with self.subTest(text=text):
                self.assertFalse(recall.opted_out(text, recall.NO_NOTES))
        for text in ("don't use any of my notes for this", "don't look at my old notes", "answer without my notes", "no notes for this please",
                     "No, ignore my notes", "I said no. Answer without using my notes", "responde sin mis notas", "antworte ohne meine Notizen",
                     "notlarıma bakmadan cevap ver"):
            with self.subTest(text=text):
                self.assertTrue(recall.opted_out(text, recall.NO_NOTES))

    def test_plain_words_can_be_a_value(self):
        for text in ("pw: correct horse battery staple", "WiFi key: sunny meadow river stone", "auth: alice sunny meadow",
                     "Cookie: session alpha bravo charlie", "| Card | PIN |\n|---|---|\n| Blue card | 4821 |",
                     "| Card | PIN code |\n|---|---|\n| Blue card | 4821 |", "PIN of the blue card is 4821", "Changed the PIN to 4821",
                     "PIN `blue`", "PIN: four eight two one", "PIN: 1234.5678", "**No memory**", '"no memory"', "`no memory`",
                     "No memory - this is between us", "No memory \u2014 ours", "No memory this time", "no memory of this please"):
            self.assertDelivery(text, True)

    def test_values_without_a_label_beside_them(self):
        for text in ("## Password\nlighthouse", "## Password\n\n- lighthouse", "Wi-Fi password:\nLighthouse", "**Kennwort:**\n`Leuchtturm`",
                     "## API key\nab12Cd34Ef", "DbPass: Tiger-Lamp-42", "SmtpPwd=Lamp-4242", "PIN:\n4821", "pin code is 482133", "PIN: lighthouse"):
            self.assertDelivery(text, True)
        for text in ("## Password\nReaders reset it by mail.", "## Token\n- refresh\n- access", "## Password\n- validator.ts",
                     "## Password\n[[Login flow]]", "She forgot the password\nyesterday", "Pin 2.4.1 of the parser", "pin a1b2c3d is active",
                     "PIN: see the panel label", "Cookie: accept only essential ones", "Auth: handled by the gateway team.",
                     "The export has no memory cliff in the last step."):
            self.assertDelivery(text, False)
        for text in ("no memory", "Plan the fair, no memory please", "no-memory"):
            self.assertDelivery(text, True)

    def test_new_expressions_stay_fast(self):
        for seed in ("a", " ", "-", "pin: ", "## password\n", "do not use my ", "<<<<<<<\n", "data:a/", "3 dec ", "`", "\n"):
            text = (seed * 250_000)[:250_000]
            started = time.perf_counter()
            recall.opted_out(text, recall.NO_NOTES)
            recall._value_below(text)
            brain._EMBEDDED.sub("", text)
            brain.private_mark(text)
            brain._CLOSED.search(text)
            integrations.helper_report(text)
            with self.subTest(seed=seed):
                self.assertLess(time.perf_counter() - started, 6)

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

    def assertDelivery(self, text, held):
        with self.subTest(text=text):
            note = brain.Note("Projects/Atlas/Plan.md", "Plan", "note", 1.0, text)
            self.assertEqual(recall._safe(note), not held)

    def test_command_line_passwords(self):
        for command in COMMANDS:
            text = command.replace("V", "Marigold7x")
            self.assertScreened(text, True)
            self.assertDelivery(text, True)
            self.assertNotIn("Marigold7x", recall.withheld(brain.Note("Projects/Atlas/Plan.md", "Plan", "note", 1.0, text)))

    def test_commands_without_a_value_stay(self):
        for command in ("mysql -uroot -pV", "sshpass -p V ssh a@host", "docker login -u me -p V", "redis-cli -a V",
                        "curl -u user:V x", "sqlcmd -U sa -P V", "_auth=V"):
            for stand_in in STAND_INS:
                self.assertDelivery(command.replace("V", stand_in), False)
        for text in FLAG_TALK:
            self.assertScreened(text, False)
            self.assertDelivery(text, False)

    def test_ordinary_commands_stay(self):
        for text in ORDINARY_COMMANDS:
            if "password" not in text:
                self.assertScreened(text, False)
            self.assertDelivery(text, False)
            self.assertEqual(recall.SENSITIVE.structured(text), "")

    def test_placed_commands(self):
        for command in PLACED_COMMANDS:
            self.assertDelivery(command.replace("V", "Marigold7x"), True)

    def test_elements_and_stand_ins(self):
        for text in ELEMENTS:
            self.assertDelivery(text, True)
        self.assertDelivery("sshpass -p <password> ssh host", False)

    def test_recovery_phrases(self):
        for text in PHRASES:
            self.assertScreened(text, True)
            self.assertDelivery(text, True)
        for text in PHRASE_TALK:
            self.assertDelivery(text, False)

    def test_table_rows_with_secret_words(self):
        for text in SECRET_ROWS:
            self.assertDelivery(text, True)
        for text in OPEN_ROWS:
            self.assertDelivery(text, False)

    def test_private_marks(self):
        def mark(front):
            return brain.private_mark("---\n" + front + "\n---\n\nPier colors.")
        for front in ("tags: '#work #private'", "tags: work, private", "tags: [work, private]", "tags:\n  - private/health", "tags:\n- a\n- confidential", "tag: '#Confidential'",
                      "Tags: PRIVATE", "tags: [a,\n  private]", "isPrivate: true", "is-private: yes", "Is_Private: TRUE",
                      "confidential: true", "sensitivity: High", "Sensitivity: restricted", "privacy: confidential",
                      "access: secret", "remote_allowed: false", "remoteAllowed: no", "Remote Allowed: off"):
            with self.subTest(front=front):
                self.assertTrue(mark(front))
        for front in ("tags: [private equity]", "tags:\n- private equity", "tags: [private-api]", "tags:\n  - work\nowner: private", "tags: [work] # not private",
                      "tags:\nstatus: done", "is_private: false", "confidential: no", "sensitivity: low", "access: public",
                      "privacy: none", "remote_allowed: true", "private: false # for now", "title: private"):
            with self.subTest(front=front):
                self.assertEqual(mark(front), "")

    def test_private_marks_in_other_languages(self):
        def mark(front):
            return brain.private_mark("---\n" + front + "\n---\n\nPier colors.")
        for front in ("privado: true", "priv\u00e9: oui", "prive\u0301: true", "Vertraulich: ja", "gizli: evet", "G\u0130ZL\u0130: true", "poufne: tak",
                      "luottamuksellinen: true", "конфиденциально: да", "απόρρητο: true", "סודי: true", "محرمانه: true", "गोपनीय: true",
                      "非公開: true", "机密: true", "비공개: true", "riêng tư: true", "ความลับ: true", "tags: [privé]", "tags:\n  - trabajo\n  - privado",
                      "etiquetas: [privado]", "schlagwörter: vertraulich", "теги: [приватно]", "タグ: [非公開]", "tags: '#ev #gizli'",
                      "access: vertraulich", "status: poufne", "sensitive: true", "secret: true",
                      # A second tag field on the same line.
                      "{labels: fiction, tags: private}", '{"labels": "x", "tags": "private"}', "labels: [garden\ntags: private",
                      # Misspelled, with a clear value.
                      "visibilty: private", "visiblity: privado", "prviate: true", "confidental: yes"):
            with self.subTest(front=front):
                self.assertTrue(mark(front))
        for front in ("privado: false", "privé: non", "vertraulich: nein", "gizli: hayır", "非公開: いいえ", "tags: [jardin privé]",
                      "etiquetas: [trabajo]", "title: privado", "primate: true", "privates: 3", "tags: [kubernetes, secret]", "keywords: [private, public]", "visibilty: public", "topic: vertraulich"):
            with self.subTest(front=front):
                self.assertEqual(mark(front), "")

    def test_more_ways_to_write_a_password(self):
        for text in ("user/pass: admin/marigold", "login and pass = admin marigold", "Wi-Fi password (guest): marigold", "Access Key [None]: marigold",
                     "Password 2: marigold", "Wi-Fi lösenord (gäst): marigold", "wifi_salasana: 12345678", "Heslo 2: marigold7",
                     "password\\u003dmarigold", "password%3Dmarigold", "password&#61;marigold", "password&nbsp;:&nbsp;marigold",
                     "<password><![CDATA[marigold]]></password>", "define( 'DB_PASSWORD', 'marigold' );",
                     "CREATE USER app IDENTIFIED BY 'marigold';", "$env:DB_PASS = 'marigold'",
                     "https://box.example.test/a?sv=1&sig=abcDEF123456ghiJKL7890%3D",
                     # A stand-in beside a real value, or a name that only resembles one.
                     "password: [REDACTED]\ntoken: marigold", "password: ${x}marigold", "password: $marigold", "password: required7",
                     "password: must marigold", "token: 482913", "password: <b>marigold</b>", "DB_PASSWORD=$UMMER2024", "password: %MARIGOLD%",
                     "password: must be exactly marigold77", "password: [REDACTED] marigold", "password: $DB_PASS  # marigold",
                     "Password: required\nmarigold77", "password: [REDACTED]\n\nmarigold77", "password: {{marigold77}}", "token: 482.913",
                     "DB_PASSWORD=$DB_PASS\n# old value marigold77", "password: ***\n---\nmarigold77", "Password: <password>\n```\nmarigold77\n```",
                     "password: [REDACTED]\nvalue: marigold", "password: ***\nmarigold77 | wifi", '{"password": "[REDACTED]", "value": "marigold"}',
                     "password: ***" + "\n" * 2100 + "marigold77", "token: 482.913.204", "Backup tokens: 482,913",
                     # A stand-in must not hide what the other rules read.
                     "Assistant: must never remember this", "PORT=$DB_PORT mysql -uroot -pmarigold", "AUTH=$AUTH docker login -u ci -p marigold",
                     "Recovery phrase: [REDACTED]\n" + " ".join(WORDS), "session%3AaZ3kQ9xWv7LmT2pRb8YcN4dHs6JfGe"):
            self.assertDelivery(text, True)
        for text in ("password: [REDACTED]", '"password": "[REDACTED]", "user": "dana"', "password: ********", "password: ${DB_PASS}", "password: $DB_PASS",
                     "password = %DB_PASS%", "token: {{ api_token }}", "password: <your-password>", "password: [REDACTED]\nuser: dana", "passwort: ${DB_PASS}",
                     "salasana: [REDACTED]", "Total tokens: 12.500.000", "Total token: 12,500,000", "# Setup\n\npassword: [REDACTED]\n\n## Next\n\nCall the port office.",
                     "Tokens: 1.2 million", "tokens: 200k", "Pin 4: ground", "PIN [4]: ground", "Token 3: the red one", "Tokens [1]: a survey", "define('CACHE_KEY', 'articles');",
                     "The bug was identified by 'Marigold' last week.", "The first_pass = 3 of 5", "bypass: on"):
            self.assertDelivery(text, False)

    def test_long_notes_are_fast(self):
        size = 1 << 20

        def fill(unit, head="", tail=""):
            return head + (unit * (size // len(unit) + 1))[:size - len(head) - len(tail)] + tail

        # Each of these once took many seconds. The limit leaves room for a slow computer.
        for text in (fill(" " * 4000 + "\n", "|\n"), fill(" ", "docker login -p"), fill(" ", "- a", "b"), fill("mnemonic "),
                     fill("mysql "), fill('mysql "'), fill("; mysql -p "), fill('"', "mysql "), fill(";", "mysql"),
                     fill("recovery phrase: "), fill("1. ", "seed phrase: "), fill("- abc\n"), fill("| \u015fifre "),
                     fill("\n", "", "| mysql"), fill("password (a) "), fill("password: ${A"), fill("password: ****\n"), fill("password: ***, 'a': 1, "), fill("user a "), fill("token: 1.000"), fill("%3d"),
                     fill("define('"), fill("identified with a ")):
            with self.subTest(start=text[:12]):
                start = time.perf_counter()
                recall.NOTE_SENSITIVE.structured(text)
                recall.NOTE_SENSITIVE.keyword(recall._written(text))
                self.assertLess(time.perf_counter() - start, 5)
        for front in (fill("status: ok\n"), fill("tags: [\n"), fill("{status:"), fill("{tags: a "), fill("- x, tags:\n", "tags:\n"),
                      fill("visible: x\n"), fill("a: b, privado: ")):
            with self.subTest(front=front[:12]):
                start = time.perf_counter()
                brain.private_mark("---\n" + front + "\n---\nx")
                self.assertLess(time.perf_counter() - start, 5)

    def test_long_input_is_fast(self):
        for text in ("a" * 16000, "aB" * 8000, "a/" * 8000, "0f8fad5b-" * 1700, "abcd-" * 3200,
                     "parola" * 2600, "parola " * 2200, "漢字" * 8000, "ภาษา" * 4000, "/" * 16000,
                     "\\a" * 8000, "a" * 8000 + "/" + "b" * 7999, "mysql " * 2700, 'curl "' * 2700, "curl -u " * 2000,
                     "sshpass -e " * 1500, "seed phrase " * 1400, "seed phrase: " + "abc " * 4000, "mnemonic" + " 1" * 8000,
                     "- abc\n" * 2700, "| \u015fifre " * 2000, "|\n" + " " * 4000 + "\n" + " " * 12000, "docker login -p" + " " * 16000,
                     '"' * 16000, "; mysql -p " * 1500, "|" * 16000, "1. " * 5400):
            text = text[:16000]
            for check in (recall.suppressed, evidence.unlisted, evidence.constraints, agent_lookup.routine):
                with self.subTest(start=text[:8], check=check.__name__):
                    start = time.perf_counter()
                    check(text)
                    self.assertLess(time.perf_counter() - start, 2)


if __name__ == "__main__":
    unittest.main()
