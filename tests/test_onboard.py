"""One command connects a notebook folder and the folder where the user works."""

from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

import clients
import connections
import start


class Onboard(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.root / "Private notes"
        self.target = self.root / "Lantern app"
        self.target.mkdir()

    def run_cli(self, *extra, action="onboard", client="claude", target=True):
        argv = ["start.py", action, str(self.home), "--project", "Lantern", "--client", client]
        if target:
            argv += ["--target", str(self.target)]
        out, err, code = StringIO(), StringIO(), 0
        with mock.patch.object(sys, "argv", argv + list(extra)), redirect_stdout(out), redirect_stderr(err):
            try:
                start.main()
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def tree(self):
        return {p.relative_to(self.root).as_posix(): p.read_bytes() if p.is_file() else None
                for p in self.root.rglob("*")}

    def settings(self, client="claude"):
        return self.target / clients.CLIENTS[client][1]

    def checked_quickly(self):
        # The hook has a short deadline. A busy computer must not decide what these tests prove.
        self.enterContext(mock.patch.object(connections, "fresh_session", return_value=True))

    def existing(self, doc):
        path = self.settings()
        path.parent.mkdir()
        path.write_text(json.dumps(doc), encoding="utf-8")
        return path

    def test_preview_writes_nothing(self):
        before = self.tree()
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertEqual(self.tree(), before)
        self.assertIn(str(self.settings()), out)
        self.assertIn("SessionStart", out)
        self.assertIn("new file", out)
        self.assertIn("--root=" + str(self.target), out)

    def test_apply_connects_both_folders_keeps_other_settings_and_repeats(self):
        self.checked_quickly()
        unrelated = {"permissions": {"allow": ["Read"]},
                     "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo lantern"}]}]}}
        path = self.existing(unrelated)
        self.assertIn("other handlers", self.run_cli()[1])
        code, out, _ = self.run_cli("--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("Recovery copy", out)
        self.assertLess(out.index("Installed and connected."), out.index('"runtime_matches"'))
        self.assertTrue((self.home / clients.CLIENTS["claude"][1]).is_file())
        doc = json.loads(path.read_bytes())
        self.assertEqual(doc["permissions"], unrelated["permissions"])
        self.assertEqual(doc["hooks"]["SessionStart"][0], unrelated["hooks"]["SessionStart"][0])
        self.assertEqual(len(doc["hooks"]["SessionStart"]), 2)
        before = {p: p.read_bytes() for p in self.target.rglob("*") if p.is_file()}
        code, out, _ = self.run_cli("--apply")
        self.assertEqual(code, 0, out)
        self.assertIn("none, already connected", out)
        self.assertEqual({p: p.read_bytes() for p in self.target.rglob("*") if p.is_file()}, before)

    def test_refusals_come_before_any_write(self):
        self.existing({"hooks": {"Stop": [{"hooks": [{"type": "command",
                      "command": "python integrations.py --project=Orchard"}]}]}})
        before = self.tree()
        for extra in ((), ("--apply",)):
            code, _, err = self.run_cli(*extra)
            self.assertEqual(code, 2)
            self.assertIn("Another Sezenu connection", err)
            self.assertEqual(self.tree(), before)
        for bad in (self.root / "Missing", self.home, self.home / "Inside", self.root):
            self.target = bad
            code, _, err = self.run_cli("--apply")
            self.assertEqual(code, 2)
            self.assertIn("project folder", err)
            self.assertEqual(self.tree(), before)

    def test_without_target_only_notebook_is_named(self):
        code, out, _ = self.run_cli(target=False)
        self.assertEqual(code, 0)
        self.assertIn("Only the notebook folder is connected.", out)
        self.assertIn("--target", out)
        self.assertNotIn("Events to add", out)

    def test_timeout_is_reported_without_a_traceback(self):
        limits = []

        def busy(command, **options):
            limits.append(options["timeout"])
            raise subprocess.TimeoutExpired(command, options["timeout"])

        with mock.patch.object(connections.subprocess, "run", busy):
            code, out, err = self.run_cli("--apply")
            self.assertEqual(code, 1)
            self.assertNotIn("Traceback", out + err)
            self.assertIn("Installed and connected.", out)
            self.assertIn(f'verify-setup "{self.home}" --project "Lantern" --client claude '
                          f'--target "{self.target}"', out)
            code, out, _ = self.run_cli(action="verify-setup")
        self.assertEqual(code, 0)
        result = json.loads(out)
        self.assertEqual(result["synthetic_fresh_session"], "timed out, run verify-setup again")
        self.assertTrue(result["local_hooks"])
        self.assertEqual(set(limits), {60})

    def test_start_in_the_project_folder_returns_saved_context(self):
        self.checked_quickly()
        code, out, _ = self.run_cli("--apply")
        self.assertEqual(code, 0, out)
        subprocess.run([sys.executable, "-I", "-B", self.home / "brain.py", "handoff", "--project", "Lantern",
                        "--done", "Chose the amber theme", "--next", "Check contrast"], cwd=self.home,
                       check=True, capture_output=True, timeout=60)
        event = json.dumps(dict(hook_event_name="SessionStart", session_id="lantern", cwd=str(self.target)))
        proc = subprocess.run([sys.executable, "-I", "-B", self.home / "integrations.py", "--worker",
                               "--project=Lantern",
                               "--root=" + str(self.target), "--client=claude"], cwd=self.target,
                              input=event.encode(), capture_output=True, timeout=60)
        self.assertIn(b"amber theme", proc.stdout)


if __name__ == "__main__":
    unittest.main()
