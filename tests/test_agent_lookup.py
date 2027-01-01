"""Run installed hook and CLI processes in isolation, without an AI client or model."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import agent_lookup
import recall
import start


class AgentSearch(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.home = Path(temp).resolve() / "Private workspace"
        self.target = self.home.parent / "Working folder"
        self.target.mkdir()
        with redirect_stdout(StringIO()):
            start.install(self.home)
        self.cli("add", "Storage", "--project", "Atlas", "--body", "SQLite supports offline search on flights.")
        self.cli("add", "Other", "--project", "Beta", "--body", "Other private offline search.")
        self.client = "codex"

    def cli(self, *args, ok=True):
        p = subprocess.run([sys.executable, "-I", "-B", self.home / "brain.py", "--vault", self.home / "Brain", *args],
                           capture_output=True, cwd=self.target, encoding="utf8")
        self.assertEqual(p.returncode == 0, ok, p.stderr)
        return p.stdout

    def hook(self, event="UserPromptSubmit", session="fixture", **data):
        payload = dict(hook_event_name=event, cwd=str(self.target), session_id=session, **data)
        out = subprocess.check_output([sys.executable, "-I", "-B", self.home / "integrations.py",
                                       "--project=Atlas", "--client", self.client, "--root", self.target],
                                      cwd=self.target, input=json.dumps(payload), encoding="utf8", timeout=12)
        return json.loads(out or "{}")

    def pending(self, text="Quelle base de données fonctionne en avion ?", session="fixture"):
        msg = self.hook(prompt=text, session=session)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("agent-search", msg)
        return re.search(r'"--ticket", "([a-f0-9]{24})"', msg)[1]

    def report(self):
        return json.loads(self.cli("recall-audit", "--project", "Atlas", "--json"))

    def test_real_search_and_no_replay(self):
        text = "Welche Datenbank haben wir für die Suche im Flugzeug gewählt?"
        for client in ("claude", "codex"):
            self.client = client
            ticket = self.pending(text)
            self.assertEqual(self.report()[0]["status"], "pending")
            query = "offline search database flights"
            self.cli("agent-search", "--project", "Beta", "--ticket", ticket, "--english", query, ok=False)
            self.cli("agent-search", "--project", "Atlas", "--ticket", ticket, "--english", text, ok=False)
            self.cli("agent-search", "--project", "Atlas", "--ticket", ticket, "--english", "ENGLISH", ok=False)
            args = ["agent-search", "--project", "Atlas", "--ticket", ticket, "--english", query]
            rows = json.loads(self.cli(*args))["results"]
            self.assertEqual([n["source"] for n in rows], ["Projects/Atlas/Storage.md"])
            self.cli(*args, ok=False)
            result = self.report()[0]
            self.assertEqual((result["client"], result["status"], result["hits"]), (client, "searched", 1))
            self.assertFalse(self.hook("Stop"))
            db = (self.home / ".sezenu-state/lookups.sqlite3").read_bytes()
            for private in (text, query, "SQLite supports offline search on flights.", "Storage.md", "fixture"):
                self.assertFalse(private.encode() in db, "Private test content found in the ledger")

    def test_claim_is_not_evidence_and_retry_is_bounded(self):
        ticket = self.pending("Which database did we decide on for airplanes?")
        self.cli("search", "flight", "--english", "offline search", "--project", "Atlas")
        retry = self.hook("Stop", last_assistant_message="I searched in English.")
        self.assertEqual(retry["decision"], "block")
        self.assertIn(ticket, retry["reason"])
        self.assertFalse(self.hook(prompt=retry["reason"]))
        self.assertIn("systemMessage", self.hook("Stop", stop_hook_active=True))
        self.assertFalse(self.hook("Stop"))
        self.assertEqual(self.report()[0]["status"], "missed")

    def test_zero_matches_and_superseded_tickets(self):
        old = self.pending("Which database did we decide on for airplanes?")
        new = self.pending("Where did we decide to park the bicycle?")
        self.cli("agent-search", "--ticket", old, "--project", "Atlas", "--english", "offline search", ok=False)
        self.assertFalse(self.hook("Stop", session="another"))
        self.assertEqual(self.hook("Stop")["decision"], "block")
        self.cli("agent-search", "--ticket", new, "--project", "Atlas", "--english", "bicycle parking")
        self.assertFalse(self.hook("Stop", stop_hook_active=True))
        self.assertEqual([(r["status"], r["hits"]) for r in self.report()], [("searched", 0), ("missed", None)])

    def test_suppression_and_policy(self):
        for text in ("[no-memory] airplane decision", "password: never put this in a note", "ok", "👍"):
            self.assertFalse(self.hook(prompt=text))
        self.assertFalse(self.report())
        ticket = self.pending()
        self.hook(prompt="[no-memory] change topic")
        self.assertFalse(self.hook("Stop"))
        self.cli("agent-search", "--ticket", ticket, "--project", "Atlas", "--english", "offline search", ok=False)
        self.cli("mode", "economy", "--project", "Atlas")
        self.assertFalse(self.hook(prompt="Quelle décision avons-nous prise ?"))
        self.assertFalse(self.hook("Stop"))

    def test_modes_and_compact_context(self):
        prompt = "How does SQLite support offline search?"
        exact = "Does SQLite support offline search on flights?"
        question = "Where is SQLite offline search?"
        for level in ("balanced", "normal"):
            self.cli("mode", level, "--project", "Atlas")
            context = self.hook(prompt=question, session=level)["hookSpecificOutput"]["additionalContext"]
            self.assertIn("Storage.md", context)
            self.assertNotIn("agent-search", context)
            self.assertFalse(self.hook(prompt=question, session=level))
            self.assertFalse(self.hook(prompt="Please run the tests"))
            for text in (prompt, exact):
                context = self.hook(prompt=text, session=level + text)["hookSpecificOutput"]["additionalContext"]
                self.assertIn("Storage.md", context)
                self.assertNotIn("agent-search", context)
        self.assertFalse(self.report())
        self.cli("mode", "thorough", "--project", "Atlas")
        self.pending(question)
        self.assertEqual(self.hook("Stop")["decision"], "block")
        for level in ("manual", "economy"):
            self.cli("mode", level, "--project", "Atlas")
            self.assertFalse(self.hook(prompt=question))

    def test_reuse_only_completed_positive_search(self):
        text = "Quelle base de données fonctionne en avion ?"
        ticket = self.pending(text)
        self.cli("agent-search", "--ticket", ticket, "--project", "Atlas", "--english", "offline search")
        self.assertFalse(self.hook(prompt=text))
        self.assertFalse(self.hook("Stop"))
        self.pending(text, session="elsewhere")
        self.cli("add", "Travel", "--project", "Atlas", "--body", "New airplane policy.")
        ticket = self.pending(text)
        self.cli("agent-search", "--ticket", ticket, "--project", "Atlas", "--english", "bicycle parking")
        self.pending(text)
        self.hook(prompt="[no-memory] private")
        self.pending(text)

    def test_advisory_and_duplicate_passage(self):
        self.pending("Vérifie la base de données pour les avions")
        self.assertFalse(self.hook("Stop"))  # The request allows skipping it. Doing so is no failure.
        self.assertEqual(self.report()[0]["status"], "skipped")
        self.cli("mode", "thorough", "--project", "Atlas")
        ticket = self.pending("Which SQLite database?")
        answer = self.cli("agent-search", "--project", "Atlas", "--ticket", ticket, "--english", "offline search")
        self.assertEqual(json.loads(answer)["results"], [])
        self.assertEqual(self.report()[0]["hits"], 1)
        self.cli("mode", "balanced", "--project", "Atlas")
        self.hook("PreCompact")
        self.assertIn("Storage.md", str(self.hook(prompt="Where is SQLite offline search?")))

    def test_integrity_detail_and_shared_budget(self):
        self.cli("add", "SR-417", "--project", "Atlas", "--body", "SR-417 retain backups for 7 days.")
        self.cli("add", "SR-418", "--project", "Atlas", "--body", "SR-418 retain backups for 30 days.")
        self.cli("mode", "thorough", "--project", "Atlas")
        ticket = self.pending("SR-417 durante 7 días?")
        args = ("agent-search", "--project", "Atlas", "--ticket", ticket, "--english")
        for invalid in ("SR-418 retention 7 days", "SR-417 retention 30 days", "retention 7 days"):
            self.cli(*args, invalid, ok=False)
        self.assertEqual("pending", self.report()[0]["status"])
        self.cli(*args, "SR-417 retention 7 days")
        item = self.report()[0]
        self.assertTrue(item["verified"])
        self.assertLessEqual(item["bytes"], item["budget"])
        self.assertLessEqual(item["delivered"], 3)
        self.assertNotIn("tags", item)
        detail = ("recall-detail", "--project", "Atlas", "--source")
        self.assertIn("7 days", self.cli(*detail, "Projects/Atlas/SR-417.md"))
        for bad in ("Projects/Beta/Other.md", "../Beta/Other.md"):
            self.cli(*detail, bad, ok=False)
        ticket = self.pending("No public release?")
        self.cli("agent-search", "--ticket", ticket, "--project", "Atlas", "--english", "public release", ok=False)

    def test_a_match_arrives_with_its_text_and_without_a_request(self):
        reason = ("Atlas uses SQLite because trains lose signal and the timetable must work offline. "
                  "The depot script copies the file to every tablet each morning, so a lost signal in a tunnel "
                  "never blocks a departure.")
        self.cli("add", "Timetable storage", "--project", "Atlas", "--kind", "decision", "--body", reason)
        context = self.hook(prompt="Why did Atlas choose SQLite for the timetable? Show me the source.")
        context = context["hookSpecificOutput"]["additionalContext"]
        self.assertIn("because trains lose signal", context)
        self.assertNotIn("agent-search", context)
        # Thorough always asks. The request must not push the note out.
        self.cli("mode", "thorough", "--project", "Atlas")
        context = self.hook(prompt="Why did Atlas choose SQLite for the timetable? Show me the source.", session="other")
        context = context["hookSpecificOutput"]["additionalContext"]
        self.assertIn("because trains lose signal", context)
        self.assertIn("agent-search", context)

    def test_no_request_without_something_to_find(self):
        for text in ("Rename the settings page to Preferences.", "Write a unit test for the delay filter.",
                     "Fix typo in README", "Remove unused imports"):
            self.assertFalse(self.hook(prompt=text))
        for text in ("Follow the convention we chose for error codes", "Commit les changements du module",
                     "Fix den Bug beim Import"):
            self.pending(text)
        self.pending("Which color is the greenhouse door?")
        self.pending("Mets à jour la page des réglages")
        for path in (self.home / "Brain/Projects/Atlas").glob("*.md"):
            path.unlink()
        self.assertFalse(self.hook(prompt="Mets à jour la page des réglages", session="empty"))

    def test_only_words_about_the_past_make_the_search_a_duty(self):
        for text, duty in (("Quelle heure est-il à Lima ?", False), ("Which cabin did we decide on?", True)):
            context = self.hook(prompt=text, session=text)["hookSpecificOutput"]["additionalContext"]
            self.assertEqual(agent_lookup.SKIP in context, not duty)
            self.assertEqual("decision" in self.hook("Stop", session=text), duty)
        self.pending("Quelle heure est-il à Lima ?", session="next")
        self.pending("Quelle heure est-il à Oslo ?", session="next")  # A skipped request that a new prompt replaces.
        self.assertEqual([r["status"] for r in self.report()], ["pending", "skipped", "retry_requested", "skipped"])
        self.cli("mode", "thorough", "--project", "Atlas")
        context = self.hook(prompt="Quelle heure est-il à Lima ?", session="thorough")
        self.assertNotIn(agent_lookup.SKIP, context["hookSpecificOutput"]["additionalContext"])

    def test_a_weak_match_in_another_language_still_asks(self):
        folder = self.home / "Brain/Owner"
        folder.mkdir(exist_ok=True)
        (folder / "Maps.md").write_text(
            "# Printed maps\n\nKind: preference  \nCreated: 2026-01-05T10:00:00+00:00  \nSaid: owner  \n\n"
            "Owner's words: \"creo que esto es una cosa bien hecha\"\n\nKeep the printed maps.\n", encoding="utf-8")
        self.cli("add", "Bicycle shed", "--project", "Atlas", "--body", "Bicycles stay in the north shed.")
        self.cli("add", "Bicycle locks", "--project", "Atlas", "--body", "Bicycles need two locks.")
        prompt = "creo que falta una cosa sobre bicis"
        context = self.hook(prompt=prompt)["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn("Owner/Maps.md", context)  # Everyday words are all that it shares.
        ticket = re.search(r'"--ticket", "([a-f0-9]{24})"', context)[1]
        answer = json.loads(self.cli("agent-search", "--ticket", ticket, "--project", "Atlas", "--english", "bicycle shed locks"))
        self.assertEqual({row["title"] for row in answer["results"]}, {"Bicycle shed", "Bicycle locks"})
        self.assertIn("agent-search", str(self.hook(prompt="Has visto que falta una cosa sobre bicis", session="has")))
        # Two notes that each share a few words with the prompt are no known disagreement.
        for name, rule in (("Tram", "Permite una cosa en el tranvia"), ("Boat", "Nunca una cosa en el barco")):
            self.cli("add", name, "--project", "Atlas", "--kind", "decision", "--body", rule)
        context = str(self.hook(prompt="creo que falta una cosa en el garaje", session="opposed"))
        self.assertIn("agent-search", context)
        self.assertNotIn(agent_lookup.WARNING, context)
        # A match of every word is an answer, and so is any match of an English prompt.
        self.assertNotIn("agent-search", str(self.hook(prompt="¿Bicycle shed?", session="full")))
        self.assertNotIn("agent-search", str(self.hook(prompt="Move the bicycles to the north wall", session="english")))

    def test_a_weak_match_brings_the_later_note_or_nothing(self):
        def shown(*rows, **stats):
            text = "\n".join([recall.HEADER, *(json.dumps(row) for row in rows)])
            return agent_lookup.plan(self.home, "Atlas", f"{abs(hash(text + str(stats))):024x}"[:24], "claude", "wo steht das regal im lager", text, 350, "balanced",
                                     str(rows) + str(stats), "retry", stats)
        old = ["note", "Shelf", "The shelf stands in the north.", "2026-01-05", "Projects/Atlas/Shelf.md"]
        new = ["note", "Shelf moved", "The shelf stands in the south.", "2026-03-05", "Projects/Atlas/Shelf moved.md"]
        other = ["note", "Lamp", "A lamp hangs in the store.", "2025-01-05", "Projects/Atlas/Lamp.md"]
        found = shown(old, other, new)
        self.assertIn("Shelf.md", found)
        self.assertIn("Shelf moved.md", found)
        self.assertNotIn("Lamp.md", found)
        self.assertNotIn("Shelf moved.md", shown(new, old).partition("Shelf moved.md")[2])
        # One or two words that only its text shares are chance.
        self.assertNotIn("Shelf.md", shown(old, shared=(2, 5, 0)))
        self.assertIn("agent-search", shown(old, shared=(2, 5, 0)))
        self.assertIn("Shelf.md", shown(old, shared=(2, 5, 1)))

    def test_routine_git_messages(self):
        for text in ("commit and push", "ok, commit it", "haz commit y push", "commit et push", "commit ve push et", "закоммить", "提交 推送"):
            self.assertTrue(agent_lookup.routine(text), text)
        for text in ("why did we push the release", "commit message convention", "push notifications", "commit and push?"):
            self.assertFalse(agent_lookup.routine(text), text)

    def test_thanks_and_praise_need_no_note(self):
        for text in ("thanks, looks good", "LGTM, commit and push", "Teşekkürler, iyi görünüyor", "Danke, sieht gut aus!",
                     "Merci, c'est bon", "看起来不错，谢谢", "выглядит хорошо, спасибо"):
            self.assertTrue(agent_lookup.routine(text), text)
        for text in ("looks good but the port is wrong", "great, now the printer setup", "cool roof plan"):
            self.assertFalse(agent_lookup.routine(text), text)

    def test_a_continued_turn_ends_the_way_the_client_shows_it(self):
        for client, words in (("codex", "complete answer"), ("claude", "do not repeat it")):
            self.assertIn(words, agent_lookup.retry_reason(self.home, "Atlas", dict(ticket="a" * 24, client=client)))

    def test_best_match_is_shortened_rather_than_replaced(self):
        best = ["decision", "Moved tile storage", "Map tiles moved to RocksDB. " + "The old engine was slow. " * 8,
                "Projects/Atlas/Moved tile storage.md"]
        weak = ["decision", "Tile storage", "Tiles use SQLite.", "Projects/Atlas/Tile storage.md"]
        text = "\n".join([recall.HEADER, *(json.dumps(row) for row in (best, weak))])
        for budget in (110, 120, 140, 350):
            with self.subTest(budget=budget):
                result = agent_lookup.plan(self.home, "Atlas", "a" * 24, "codex", "Which engine stores tiles?", text,
                                           budget, "balanced", "", "retry", {})
                self.assertLessEqual(len(result.encode()), budget * 3)
                self.assertIn("RocksDB", result)
                self.assertIn("Moved tile storage.md", result.split("\n")[1])

    def test_long_passage_is_shortened_not_removed(self):
        for number in range(3):
            self.cli("add", f"Flight log {number}", "--project", "Atlas",
                     "--body", f"Entry {number}. Offline flight search uses the cabin index. " + "Checked the seat map. " * 9)
        ticket = self.pending("Quelle recherche marche en avion ?")
        answer = json.loads(self.cli("agent-search", "--ticket", ticket, "--project", "Atlas",
                                     "--english", "offline flight search cabin"))
        rows = [row for row in answer["results"] if row["title"].startswith("Flight log")]
        self.assertTrue(rows)
        for row in rows:
            self.assertIn("cabin", row.get("passage", ""))
            self.assertRegex(row["date"], r"^20\d\d-\d\d-\d\d$")

    def test_short_queries_and_conflicting_decisions(self):
        for text in ("API-123", "好的", "sí", "merci"):
            self.assertFalse(self.hook(prompt=text))
        self.pending("quelle couverture")
        for title, body in (("Approved", "Allow amber release"), ("Rejected", "Never allow amber release")):
            self.cli("add", title, "--project", "Atlas", "--kind", "decision", "--body", body)
        context = self.hook(prompt="Where is amber release?")["hookSpecificOutput"]["additionalContext"]
        for phrase in ("Possible conflicting", "Approved.md", "Rejected.md"):
            self.assertIn(phrase, context)
        self.assertNotIn("agent-search", context)
