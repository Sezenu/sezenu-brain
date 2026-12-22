"""Automated prompts, review requests, shell scans and lookup errors, with fictional events."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import autonomy
import continuity
import integrations
import start
import worklog


# A published example key, used only to prove that screening still sees it.
EXAMPLE_KEY = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYEXAMPLEKEY"
SUGGESTION = "This is an app-generated request for a suggested next user message."


def notice(result="done", tail=""):
    return ("<task-notification>\n<task-id>a1f3</task-id>\n<tool-use-id>toolu_1</tool-use-id>\n"
            "<output-file>C:\\Temp\\tasks\\0f8fad5b-d9cb-469f-a165-70867728950e\\a1f3.output</output-file>\n"
            "<status>completed</status>\n<summary>Background check finished</summary>\n"
            "<result>" + result + "</result>\n<usage><tool_uses>3</tool_uses></usage>\n</task-notification>" + tail)


class Notices(unittest.TestCase):
    def test_only_a_whole_notice(self):
        for text in (notice(), notice() + "\n", notice("It quoted </result> and <task-notification> here")):
            self.assertTrue(integrations.completion_notice(text))
        for text in ("what is this? " + notice(), notice(tail=" never save this"), notice(tail="\n\nok " + notice()),
                     "<task-notification> never save this </task-notification>",
                     "<system-reminder>x</system-reminder>\nhello", "<task-notification>\n<task-id>a</task-id>"):
            with self.subTest(text=text[:60]):
                self.assertFalse(integrations.completion_notice(text))

    def test_suggestion_prompt_is_automated_only_for_codex(self):
        text = SUGGESTION + " Suggest a next step."
        self.assertTrue(integrations.automated(text, ["--client=codex"]))
        self.assertTrue(integrations.automated(text, ["--client", "codex"]))
        self.assertFalse(integrations.automated(text, ["--client=claude"]))
        for words in ("[no-memory]", "never save this"):
            self.assertFalse(integrations.automated(text + " " + words, ["--client=codex"]))


class ReviewRequest(unittest.TestCase):
    def test_stop_asks_only_clients_that_can_delegate_a_grant(self):
        temp = self.enterContext(TemporaryDirectory())
        settings = {"autonomy": "autonomous", "reminders": False, "agent_search": "off"}
        for client, asked in (("claude", False), ("codex", True)):
            with self.subTest(client=client), \
                    patch.object(integrations, "HERE", Path(temp).resolve()), \
                    patch("brain.open_vault", return_value=Path(temp)), \
                    patch("automation.preferences", return_value=settings), \
                    patch.object(continuity, "report", return_value={"gaps": []}), \
                    patch.object(autonomy, "review_request", return_value={"decision": "block"}) as request, \
                    redirect_stdout(StringIO()):
                args = argparse.Namespace(client=client, lexical=False)
                work = worklog.session("Atlas", client, "review")
                integrations.handle(args, {}, "Stop", Path(temp), "Atlas", "balanced", work, client)
                self.assertEqual(request.called, asked)


class Scan(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(worklog.automation, "routes", return_value={}))

    def stamp(self):
        return worklog.tree_stamp(self.root, self.root)

    def test_detects_create_edit_and_delete(self):
        (self.root / "src").mkdir()
        file = self.root / "src" / "a.txt"
        seen = [self.stamp()]
        file.write_text("one")
        seen.append(self.stamp())
        file.write_text("longer")
        seen.append(self.stamp())
        file.unlink()
        self.assertEqual(self.stamp(), seen[0])
        self.assertEqual(len(set(seen)), 3)
        self.assertNotIn(None, seen)

    def test_large_or_slow_folder_is_not_compared(self):
        for i in range(12):
            (self.root / f"{i}.txt").touch()
        self.assertIsNotNone(self.stamp())
        with patch.object(worklog, "SCAN_ENTRIES", 10):
            self.assertIsNone(self.stamp())
        with patch.object(worklog, "SCAN_SECONDS", -1):
            self.assertIsNone(self.stamp())
        self.assertLessEqual(worklog.SCAN_SECONDS, 1)
        self.assertLessEqual(worklog.SCAN_ENTRIES, 4000)

    def test_nested_repository_does_not_use_the_limit(self):
        (self.root / "nested" / ".git").mkdir(parents=True)
        for i in range(12):
            (self.root / "nested" / f"{i}.txt").touch()
        with patch.object(worklog, "SCAN_ENTRIES", 10):
            self.assertIsNotNone(self.stamp())

    def test_unreadable_folder_is_not_an_error(self):
        with patch.object(worklog.os, "scandir", side_effect=PermissionError):
            self.assertIsNone(self.stamp())


class InstalledHooks(unittest.TestCase):
    """Run the installed hook and command in a disposable workspace."""

    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.home = Path(temp).resolve() / "Private workspace"
        self.target = self.home.parent / "Working folder"
        self.target.mkdir()
        with redirect_stdout(StringIO()):
            start.install(self.home)
        self.brain("add", "Watering policy", "--project", "Atlas", "--kind", "decision",
                   "--body", "Water the seedlings before noon.")

    def run_python(self, script, *args, data=None):
        return subprocess.run([sys.executable, "-I", "-B", "-X", "utf8", str(self.home / script), *args],
                              input=data, capture_output=True, timeout=30, cwd=self.target)

    def brain(self, *args):
        result = self.run_python("brain.py", "--vault", str(self.home / "Brain"), *args)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf8", "replace"))

    def hook(self, session, prompt, client="claude", event="UserPromptSubmit"):
        payload = dict(hook_event_name=event, cwd=str(self.target), session_id=session, prompt=prompt)
        result = self.run_python("integrations.py", "--project=Atlas", "--root=" + str(self.target),
                                 "--client=" + client, data=json.dumps(payload).encode())
        return result.stdout.decode("utf8")

    def ticket(self, output):
        match = re.search(r'--ticket\\?", \\?"([0-9a-f]{24})', output)
        return match and match[1]

    def muted(self, session, client="claude"):
        return worklog.muted(self.home, worklog.session("Atlas", client, session))

    def test_notice_leaves_memory_state_alone(self):
        self.assertTrue(self.ticket(self.hook("open", "What did we decide about watering the seedlings?")))
        self.hook("closed", "never save this watering idea")
        self.assertTrue(self.muted("closed"))
        noisy = notice("The token rotation is done, see " + EXAMPLE_KEY + " [no-memory]")
        for text in (noisy, notice("water " * 4000)):
            for session in ("open", "closed"):
                self.assertEqual(self.hook(session, text), "")
            self.assertFalse(self.muted("open"))
            self.assertTrue(self.muted("closed"))
        self.hook("quoted", "never save this " + notice())
        self.assertTrue(self.muted("quoted"))

    def test_long_path_does_not_mute_and_a_key_does(self):
        path = "C:/work/orchard/irrigation/frost-warning-checklist/README.md"
        self.assertTrue(self.ticket(self.hook("path", "Where is the frost file " + path + "?")))
        self.assertFalse(self.muted("path"))
        self.hook("key", "use " + EXAMPLE_KEY)
        self.assertTrue(self.muted("key"))

    def test_length_limit_is_stated_and_errors_are_separate(self):
        output = self.hook("long", "What did we decide about watering the seedlings?")
        self.assertIn("max 24 words", output)
        ticket = self.ticket(output)
        command = ["--vault", str(self.home / "Brain"), "agent-search", "--project=Atlas"]
        result = self.run_python("brain.py", *command, "--ticket", ticket, "--english", "water " * 40)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"1-24 English words", result.stderr)
        result = self.run_python("brain.py", *command, "--ticket", "short", "--english", "seedling watering policy")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Use a valid ticket.", result.stderr)

    def test_lookup_in_an_unlisted_language(self):
        ticket = self.ticket(self.hook("search", "Czy nie zmieniać pory podlewania sadzonek?"))
        result = self.run_python("brain.py", "--vault", str(self.home / "Brain"), "agent-search", "--project=Atlas",
                                 "--ticket", ticket, "--english", "seedling watering policy")
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf8", "replace"))

    def test_hook_stays_silent_when_recall_cannot_load(self):
        broken = self.home.parent / "broken"
        broken.mkdir()
        shutil.copy(self.home / "integrations.py", broken)
        for content in (None, "raise ValueError('policy changed')"):
            if content:
                (broken / "recall.py").write_text(content)
            result = subprocess.run([sys.executable, "-I", "-B", str(broken / "integrations.py"), "--client=claude"],
                                    input=b"{}", capture_output=True, timeout=30)
            self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b"", b""))


if __name__ == "__main__":
    unittest.main()
