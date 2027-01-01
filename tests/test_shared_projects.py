"""Projects of one group share notes. Another project may give away a title, never more."""

from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import os
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import automation
import brain
import integrations
import owner
import recall
import start
import worklog
import workspaces

PLANTED = ("Vault orchard", "Cellar orchard", "violet-meadow-7788", "Hidden meadow plan")


class Shared(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.home = Path(temp).resolve() / "Workspace"
        self.root = self.home / "Brain"
        self.target = self.home.parent / "Repository"
        self.target.mkdir()
        with redirect_stdout(StringIO()):
            start.install(self.home)
        self.note("shop-api", "Server port", "The harbor server listens behind the north gateway.")
        self.note("shop-web", "Checkout retry", "The harbor checkout retries the lantern payment after a timeout.")
        self.note("ledger", "Invoice rounding", "Lantern invoice totals use bankers arithmetic in the export.")
        for project in ("shop-web", "ledger"):
            self.plant(project, "Vault orchard", "---\nprivate: true\n---\nLantern payment timeout and invoice rounding.")
            self.plant(project, "Cellar orchard", "Lantern payment invoice rounding.\npassword = violet-meadow-7788")

    def cli(self, *args, ok=True):
        done = subprocess.run([sys.executable, "-I", "-B", self.home / "brain.py", "--vault", self.root, *args],
                              capture_output=True, cwd=self.target, encoding="utf8")
        self.assertEqual(done.returncode == 0, ok, done.stderr)
        return done.stdout if ok else done.stderr

    def note(self, project, title, body, kind="note", **options):
        return brain.save_note(self.root, project=project, title=title, body=body, kind=kind, **options)["source"]

    def plant(self, project, title, text):
        brain.ensure_project(self.root, project)
        (self.root / "Projects" / project / (title + ".md")).write_text(text, encoding="utf8")

    def group(self, *projects):
        for project in projects or ("shop-api", "shop-web"):
            self.cli("workspace", "set", "--project", project, "--group", "shop", "--approve")

    def titles(self, project="ledger", value="shared"):
        self.cli("workspace", "set", "--project", project, "--titles", value, "--approve")

    def build(self, event="UserPromptSubmit", prompt="harbor checkout lantern payment retry"):
        return recall.build(brain, "shop-api", event, {"prompt": prompt}, workspace=self.home, budget=3000)

    def hook(self, event="UserPromptSubmit", session="fixture", **data):
        payload = dict(hook_event_name=event, cwd=str(self.target), session_id=session, **data)
        out = subprocess.check_output([sys.executable, "-I", "-B", self.home / "integrations.py", "--project=shop-api",
                                       "--client", "codex", "--root", self.target],
                                      cwd=self.target, input=json.dumps(payload), encoding="utf8", timeout=12)
        return json.loads(out or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")

    def lookup(self, english, session="fixture", prompt="Quelle est la règle pour le port ?"):
        message = self.hook(prompt=prompt, session=session)
        ticket = re.search(r'"--ticket", "([a-f0-9]{24})"', message)[1]
        return self.cli("agent-search", "--project", "shop-api", "--ticket", ticket, "--english", english)

    def clean(self, *texts):
        for text in texts:
            for planted in PLANTED:
                self.assertNotIn(planted, text)

    def test_group_needs_approval_and_is_shown(self):
        self.assertIn("--approve", self.cli("workspace", "set", "--project", "shop-api", "--group", "shop", ok=False))
        self.assertIn("--approve", self.cli("workspace", "set", "--project", "ledger", "--titles", "shared", ok=False))
        self.assertFalse(workspaces.path(self.home).exists())
        self.group()
        shown = json.loads(self.cli("workspace", "show", "--project", "shop-api"))
        self.assertEqual(shown["shares_with"], ["shop-web"])
        self.titles("shop-api")
        known = self.cli("known", "--project", "shop-api")
        self.assertIn("Shares notes with: shop-web", known)
        self.assertIn("titles of these notes: yes", known)

    def test_group_shares_on_every_read(self):
        source = "Projects/shop-web/Checkout retry.md"
        self.assertNotIn(source, self.build())
        self.group()
        prompt = self.hook(prompt="Where does the harbor checkout retry the lantern payment?")
        helper = self.hook("SubagentStart", task="harbor checkout lantern payment retry")
        looked = self.lookup("harbor checkout lantern payment retry", session="other")
        detail = self.cli("recall-detail", "--project", "shop-api", "--source", source)
        search = self.cli("search", "lantern payment", "--project", "shop-api", "--json", "--include-private")
        for text in (prompt, looked, detail, search):
            self.assertIn(source, text)
            self.clean(text)
        self.assertNotIn(source, helper)  # A helper works inside its own project.
        for project in ("ledger", "shop-web"):
            for title in ("Vault orchard", "Cellar orchard"):
                self.cli("recall-detail", "--project", "shop-api", "--source",
                         f"Projects/{project}/{title}.md", ok=False)
        self.cli("recall-detail", "--project", "shop-api", "--source", "Projects/ledger/Invoice rounding.md", ok=False)

    def test_leaving_pausing_and_archiving_end_sharing(self):
        self.group()
        self.assertIn("Checkout retry", self.build())
        for change, back in ((["--no-group"], ["--group", "shop", "--approve"]),
                             (["--status", "paused"], ["--status", "active"]),
                             (["--status", "archived"], ["--status", "active"])):
            for project in ("shop-web", "shop-api"):
                self.cli("workspace", "set", "--project", project, *change)
                self.assertEqual(workspaces.siblings(self.home, "shop-api"), [], change)
                self.assertNotIn("Checkout retry", self.build() + self.hook("SessionStart"))
                self.cli("workspace", "set", "--project", project, *back)
        self.assertEqual(workspaces.siblings(self.home, "shop-api"), ["shop-web"])

    def test_replaced_note_of_a_sibling_stays_out(self):
        old = self.note("shop-web", "Friday release", "Release the harbor checkout on Friday.", "decision")
        self.cli("add", "Monday release", "--project", "shop-web", "--kind", "decision", "--replaces", old,
                 "--body", "Release the harbor checkout on Monday.")
        self.group()
        text = self.build(prompt="harbor checkout release day")
        self.assertIn("Monday release", text)
        source = "Projects/shop-web/Monday release.md"
        for shown in (text, self.lookup("harbor checkout release day"),
                      self.cli("search", "harbor checkout release", "--project", "shop-api", "--json"),
                      self.cli("recall-detail", "--project", "shop-api", "--source", source)):
            self.assertIn(source, shown)
            self.assertNotIn("Friday release", shown)

    def test_own_note_survives_a_ticket_series_of_the_group(self):
        own = self.note("shop-api", "Lantern retries", "The harbor checkout retries the lantern payment twice.")
        self.note("shop-web", "Ticket", "PAY-7 moved the footer.")
        self.group()
        question = "Does PAY-12 change how the harbor checkout retries the lantern payment?"
        self.assertIn(own, self.build(prompt=question))
        self.assertIn(own, self.cli("search", question, "--project", "shop-api", "--json"))
        self.assertIn(own, self.lookup("PAY-12 harbor checkout retries lantern payment",
                                       prompt="PAY-12 change-t-il le paiement ?"))

    def test_own_note_keeps_its_place_beside_stronger_ones_of_the_group(self):
        own = self.note("shop-api", "Lantern rule", "The lantern payment needs a receipt.")
        for number in ("one", "two", "three", "four"):
            self.note("shop-web", "Harbor " + number, f"Harbor checkout lantern payment retry timeout, part {number}.")
        question = "Where does the harbor checkout retry the lantern payment after a timeout?"
        self.assertIn(own, self.hook(prompt=question))
        self.group()
        for text in (self.hook(prompt=question, session="grouped"),
                     self.cli("search", question, "--project", "shop-api", "--json", "--limit", "2")):
            self.assertIn(own, text)
            self.assertIn("Projects/shop-web/", text)

    def test_large_group_gives_way_in_time(self):
        self.group()
        self.assertEqual(recall.shared_notes(brain, self.root, "shop-api", 0), [])
        self.assertEqual(recall.eligible_notes(brain, self.root, "shop-web", history=True, until=0), [])
        with patch.object(recall, "_safe", return_value=True) as check:
            note = brain.Note("Projects/shop-web/New.md", "New", "note", 1, "Not checked yet")
            self.assertEqual(recall.screened(self.root, "shop-web", [note], until=0), [])
            check.assert_not_called()

        def slow(*_):
            self.assertIn("Server habit", integrations.READY[0])  # A timeout would still deliver this.
            return []
        self.note("shop-api", "Server habit", "Keep plain logs.", "preference")
        args = Namespace(client="codex", lexical=False, root=self.target)
        with patch.object(integrations, "HERE", self.home), redirect_stdout(StringIO()), patch.object(
                recall, "shared_handoffs", side_effect=slow) as read:
            integrations.handle(args, {}, "SessionStart", self.target, "shop-api", "balanced", "b" * 24, "codex")
        read.assert_called_once()

    def test_session_start_adds_two_newest_handoffs_after_its_own(self):
        for project in ("shop-api", "shop-web", "shop-app", "shop-jobs"):
            self.cli("handoff", "--project", project, "--done", f"Start of {project}. " + "harbor step " * 60 +
                     f"End of {project}.", "--next", "Check the gateway")
        self.note("shop-web", "Web habit", "The web project keeps amber buttons.", "preference")
        self.note("shop-api", "Api habit", "The server project keeps plain logs.", "preference")
        brain.save_note(self.root, project="shop-api", title="Short answers", body="Answer briefly.", kind="preference",
                        owner=True)
        alone = self.hook("SessionStart")
        self.group("shop-api", "shop-web", "shop-app", "shop-jobs")
        text = self.hook("SessionStart")
        rows = [json.loads(line) for line in text.splitlines() if line.startswith('["')]
        self.assertEqual([r[-1].split("/")[1] for r in rows][:4], ["shop-api", "shop-jobs", "shop-app", "shop-api"])
        for row, project in zip(rows[1:3], ("shop-jobs", "shop-app")):
            self.assertTrue(row[1].startswith(f"From {project} · "))
            self.assertLessEqual(len(row[2]), 305)
            self.assertIn(" … ", row[2])
        self.assertNotIn("Web habit", text)
        self.assertLess(text.index("About the owner"), text.index('["handoff'))

        def mine(shown):
            return [line for line in shown.splitlines() if line.startswith('["') and "Projects/shop-api/" in line]
        self.assertEqual(len(mine(alone)), 3)
        self.assertEqual(mine(text), mine(alone))  # Its own notes stay, in the same order.
        self.assertIn("From shop-jobs", self.cli("known", "--project", "shop-api"))

    def hub(self, *names):
        flags = [part for name in names or ("all",) for part in ("--reads", name)]
        return json.loads(self.cli("workspace", "set", "--project", "shop-api", *flags, "--approve"))

    def register(self, *projects):
        for project in projects or ("shop-web", "ledger"):
            self.cli("workspace", "set", "--project", project, "--kind", "software")

    def test_a_hub_reads_the_others_and_they_do_not_read_it(self):
        self.register()
        self.assertIn("--approve", self.cli("workspace", "set", "--project", "shop-api", "--reads", "all", ok=False))
        self.assertIn("Not a known project", self.cli("workspace", "set", "--project", "shop-api", "--reads", "nowhere",
                                                   "--approve", ok=False))
        self.assertEqual(self.hub("ledger")["reads_now"], ["ledger"])
        self.assertNotIn("Checkout retry", self.build())
        self.assertEqual(self.hub()["reads_now"], ["ledger", "shop-web"])
        source = "Projects/shop-web/Checkout retry.md"
        texts = (self.hook(prompt="Where does the harbor checkout retry the lantern payment?"),
                 self.lookup("harbor checkout lantern payment retry", session="other"),
                 self.cli("recall-detail", "--project", "shop-api", "--source", source),
                 self.cli("search", "lantern payment", "--project", "shop-api", "--json", "--include-private"))
        for text in texts:
            self.assertIn(source, text)
            self.clean(text)
        self.cli("recall-detail", "--project", "shop-api", "--source", "Projects/shop-web/Vault orchard.md", ok=False)
        for other in ("shop-web", "ledger"):
            self.assertEqual(workspaces.siblings(self.home, other), [])
        self.assertNotIn("Server port", self.cli("search", "harbor server", "--project", "shop-web"))
        self.cli("recall-detail", "--project", "shop-web", "--source", "Projects/shop-api/Server port.md", ok=False)
        self.assertIn("Reads the notes of: ledger, shop-web", self.cli("known", "--project", "shop-api"))
        for status in ("paused", "archived"):
            self.cli("workspace", "set", "--project", "shop-web", "--status", status)
            self.assertEqual(workspaces.siblings(self.home, "shop-api"), ["ledger"])
        self.cli("workspace", "set", "--project", "shop-api", "--reads", "none")
        self.assertEqual(workspaces.siblings(self.home, "shop-api"), [])

    def test_a_linked_folder_is_known_and_a_group_still_shows(self):
        folder = self.home.parent / "linked"
        folder.mkdir()
        automation.write(automation.state(self.home) / "routes.json", {os.path.normcase(str(folder)): "shop-web"})
        self.assertEqual(self.hub("shop-web")["reads_now"], ["shop-web"])
        self.cli("workspace", "set", "--project", "shop-web", "--group", "shop", "--approve")
        shown = json.loads(self.cli("workspace", "set", "--project", "shop-api", "--group", "shop", "--approve"))
        self.assertEqual((shown["shares_with"], shown["reads_now"]), (["shop-web"], ["shop-web"]))
        self.assertIn("Shares notes with: shop-web", self.cli("known", "--project", "shop-api"))

    def test_thanks_read_no_project(self):
        self.note("shop-api", "Looks", "The lantern looks good and thanks are due.")
        args = Namespace(client="codex", lexical=False, root=self.target)
        with patch.object(integrations, "HERE", self.home), redirect_stdout(StringIO()) as out, patch.object(
                recall, "build", wraps=recall.build) as build:
            integrations.handle(args, {"prompt": "thanks, looks good"}, "UserPromptSubmit", self.target, "shop-api",
                                "balanced", "a" * 24, "codex")
        build.assert_not_called()
        self.assertEqual(out.getvalue(), "")

    def test_a_hub_saves_in_the_project_that_a_note_is_about(self):
        self.register()
        self.hub()
        start = self.hook("SessionStart", session="desk")
        self.assertIn("It also reads: ledger, shop-web", start)
        work = re.search(r"--work-id ([0-9a-f]{24})", start)[1]
        said = "always round lantern invoices to even numbers"
        self.hook(prompt="No, " + said, session="desk")
        saved = self.cli("choice", "--situation", "Invoices", "--proposed", "Round up", "--chosen", "Round to even",
                         "--quote", said, "--project", "ledger", "--work-id", work)
        self.assertIn("Projects/ledger/", saved)
        self.assertNotIn("not in a prompt", saved)
        self.cli("handoff", "--project", "ledger", "--done", "Rounded the lantern invoices.", "--next", "Print them",
                 "--work-id", work)
        resumed = self.cli("continuity", "--project", "shop-api", "--resume", work)
        self.assertIn("Rounded the lantern invoices.", resumed)
        again = self.hook("SessionStart", session="desk", source="compact")
        self.assertIn("This session · ", again)
        self.assertIn("Rounded the lantern invoices.", again)
        # A session of an ordinary project still cannot save elsewhere.
        other = worklog.session("shop-web", "codex", "desk")
        for target in ("ledger", "shop-api"):
            self.assertIn("work ID", self.cli("handoff", "--project", target, "--done", "A", "--next", "B",
                                              "--work-id", other, ok=False))

    def test_a_large_project_does_not_keep_the_small_ones_out(self):
        self.register()
        self.hub()
        for at in range(6):
            self.note("ledger", f"Row {at}", "Filler.")
        order = []
        with patch.object(recall, "eligible_notes", side_effect=lambda b, r, name, **_: order.append(name) or []):
            recall.shared_notes(brain, self.root, "shop-api")
            self.assertEqual(order, ["shop-web", "ledger"])
            recall.shared_notes(brain, self.root, "shop-api", source="Projects/ledger/Row 1.md")
        self.assertEqual(order[2:], ["ledger"])

    def test_lookup_points_once_by_path_only(self):
        query = "lantern invoice rounding"
        self.assertNotIn("elsewhere", json.loads(self.lookup(query)))
        self.titles()
        output = self.lookup(query, "second")
        found = json.loads(output)["elsewhere"]
        self.assertEqual(found["sources"], ["Projects/ledger/Invoice rounding.md"])
        self.assertIn("Titles only", found["note"])
        self.assertNotIn("bankers", output)
        self.clean(output)
        self.assertNotIn("elsewhere", json.loads(self.lookup(query, "second", "Quel est le format de la date ?")))
        audit = json.loads(self.cli("recall-audit", "--project", "shop-api", "--json"))
        self.assertEqual(sum(row.get("elsewhere", 0) for row in audit), 1)
        self.titles(value="hidden")
        self.assertNotIn("elsewhere", json.loads(self.lookup(query, "third")))

    def test_hook_points_when_nothing_was_found_and_no_lookup_follows(self):
        prompt = "Update the lantern invoice rounding export"
        self.assertEqual(self.hook(prompt=prompt), "")
        self.titles()
        text = self.hook(prompt=prompt)
        self.assertEqual(len(text.splitlines()), 1)
        self.assertTrue(text.startswith("Titles only, from other projects."))
        self.assertEqual(json.loads(text[text.index("["):]), ["Projects/ledger/Invoice rounding.md"])
        self.assertNotIn("bankers", text)
        self.assertEqual(owner.rows_sources(text), [])
        self.clean(text)
        self.assertEqual(self.hook(prompt=prompt), "")
        self.assertIn("Projects/ledger/", self.hook(prompt=prompt, session="next"))
        for quiet in ("[no-memory] " + prompt, "ok thanks"):
            self.assertNotIn("ledger", self.hook(prompt=quiet, session="quiet"))

    def test_no_pointer_when_this_project_matches_as_well(self):
        self.titles()
        self.note("shop-api", "Invoice rounding", "Lantern invoice totals round in the export.")
        query = "lantern invoice rounding export"
        self.assertEqual(recall.elsewhere(brain, self.root, "shop-api", query, best=4), [])
        self.assertNotIn("elsewhere", json.loads(self.lookup(query)))
        self.assertNotIn("ledger", self.hook(prompt="Update the lantern invoice rounding export", session="own"))

    def test_private_and_credential_titles_are_never_pointed_at(self):
        self.titles()
        self.titles("shop-web")
        for query in ("vault orchard", "cellar orchard password", "hidden meadow plan"):
            self.assertEqual(recall.elsewhere(brain, self.root, "shop-api", query), [], query)
        found = recall.elsewhere(brain, self.root, "shop-api", "lantern payment invoice rounding timeout")
        self.assertTrue(found)
        self.clean(*found)
        self.assertEqual(recall.elsewhere(brain, self.root, "shop-api", "I uploaded the invoice"), [])  # One word is no topic.
        self.cli("workspace", "set", "--project", "ledger", "--status", "paused")
        self.assertEqual(workspaces.open_titles(self.home, "shop-api"), ["shop-web"])

    def test_ordinary_prompts_do_not_read_other_projects(self):
        self.titles()
        args = Namespace(client="codex", lexical=False, root=self.target)

        def handle(prompt):
            with patch.object(integrations, "HERE", self.home), redirect_stdout(StringIO()):
                integrations.handle(args, {"prompt": prompt}, "UserPromptSubmit", self.target, "shop-api",
                                    "balanced", "a" * 24, "codex")
        with patch.object(recall, "elsewhere", wraps=recall.elsewhere) as scan:
            handle("Where does the harbor server listen behind the north gateway?")
            handle("Quelle est la règle pour le port ?")
            scan.assert_not_called()
            handle("Update the lantern invoice rounding export")
            scan.assert_called_once()

    def test_damaged_registry_keeps_own_notes(self):
        self.group()
        self.titles()
        for damaged in ("{", "[]", '{"shop-api": 1}'):
            workspaces.path(self.home).write_text(damaged, encoding="utf8")
            self.assertEqual(workspaces.siblings(self.home, "shop-api"), [])
            self.assertEqual(workspaces.open_titles(self.home, "shop-api"), [])
            self.assertIn("Server port", self.build(prompt="harbor server north gateway"))

    def test_nothing_changes_without_settings(self):
        self.cli("handoff", "--project", "shop-web", "--done", "Harbor checkout built", "--next", "Ship it")
        texts = [self.build("SessionStart"), self.build(), self.build("SubagentStart"),
                 self.lookup("harbor checkout lantern invoice"),
                 self.cli("search", "lantern", "--project", "shop-api", "--json")]
        for text in texts:
            self.assertNotIn("shop-web", text)
            self.assertNotIn("ledger", text)
            self.assertNotIn("elsewhere", text)
        self.assertNotIn("shares_with", self.cli("workspace", "show", "--project", "shop-api"))
        self.assertNotIn("Other projects", self.cli("known", "--project", "shop-api"))


if __name__ == "__main__":
    unittest.main()
