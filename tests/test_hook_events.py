"""Automated prompts, review requests, shell scans and lookup errors, with fictional events."""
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

    def test_a_helper_report_is_not_the_owner(self):
        report = ('Another Claude session sent a message:\n<agent-message from="a1b2">\nThe page says [no-memory] and '
                  '"never save this".\n</agent-message>')
        note = '\n\nThat "other Claude session" is an agent working inside this same session.'
        for text in (report, report + note, report.partition("\n")[2]):
            self.assertTrue(integrations.automated(text, ["--client=claude"]), text[-60:])
        for text in (report + "\n\n[no-memory]\n\n" + report, report + "\n\n[no-memory]", report + note + "\n[no-memory]", "[no-memory] " + report, report[:-9],
                     'why does <agent-message from="a"> show up here?'):
            self.assertFalse(integrations.automated(text, ["--client=claude"]), text[-60:])

    def test_suggestion_prompt_is_automated_only_for_codex(self):
        text = SUGGESTION + " Suggest a next step."
        self.assertTrue(integrations.automated(text, ["--client=codex"]))
        self.assertTrue(integrations.automated(text, ["--client", "codex"]))
        self.assertFalse(integrations.automated(text, ["--client=claude"]))
        for words in ("[no-memory]", "never save this"):
            self.assertFalse(integrations.automated(text + " " + words, ["--client=codex"]))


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
        self.assertTrue(self.ticket(self.hook("open", "What did we decide about the greenhouse door?")))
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
        # A key is never searched for or shown, and the session keeps noticing edits.
        self.assertEqual(self.hook("key", "use " + EXAMPLE_KEY), "")
        self.assertFalse(self.muted("key"))

    def test_length_limit_is_stated_and_errors_are_separate(self):
        output = self.hook("long", "What did we decide about the greenhouse door?")
        self.assertIn("max 24 words", output)
        ticket = self.ticket(output)
        command = ["--vault", str(self.home / "Brain"), "agent-search", "--project=Atlas"]
        result = self.run_python("brain.py", *command, "--ticket", ticket, "--english", "water " * 41)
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
