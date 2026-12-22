"""Update a real 2.5.1 workspace, built from its tag, with fictional notes."""
from contextlib import redirect_stdout
import hashlib
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import clients
import start

ROOT = Path(__file__).resolve().parents[1]
OLD = "v2.5.1"


def tagged():
    return subprocess.run(["git", "rev-parse", "--verify", "--quiet", OLD], cwd=ROOT,
                          capture_output=True).returncode == 0


def digests(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file() and "__pycache__" not in p.parts}


@unittest.skipUnless(tagged(), "Needs the 2.5.1 tag")
class UpdateFrom251(unittest.TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory(ignore_cleanup_errors=True))).resolve()
        self.home, self.project = base / "Private workspace", base / "Harbor"
        self.project.mkdir()
        users = base / "user settings"
        self.enterContext(patch.dict(os.environ, {"CLAUDE_CONFIG_DIR": str(users / "claude"),
                                                  "CODEX_HOME": str(users / "codex")}))
        release = base / "release"
        archive = subprocess.run(["git", "archive", OLD], cwd=ROOT, capture_output=True, check=True).stdout
        with tarfile.open(fileobj=BytesIO(archive)) as tar:
            tar.extractall(release, filter="data")
        self.run_python(release / "start.py", "install", self.home)
        self.run_python(release / "start.py", "connect", self.home, "--project", "Harbor", "--target", self.project)
        self.cli("add", "Lantern colour", "--project", "Harbor", "--kind", "decision",
                 "--body", "The harbor lantern stays violet.")
        self.hook("SessionStart")

    def run_python(self, script, *args):
        done = subprocess.run([sys.executable, str(script), *map(str, args)], capture_output=True,
                              encoding="utf-8", timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def cli(self, *args):
        return self.run_python(self.home / "brain.py", "--vault", self.home / "Brain", *args)

    def hook(self, event, **extra):
        """Run the definition that is in the project's settings now."""
        settings = json.loads((self.project / ".claude" / "settings.local.json").read_text(encoding="utf-8"))
        handler = settings["hooks"][event][0]["hooks"][0]
        payload = json.dumps(dict(hook_event_name=event, session_id="one", cwd=str(self.project), **extra))
        command, shell = ([handler["command"], *handler["args"]], False) if "args" in handler else (
            (["powershell", "-NoProfile", "-Command", handler["command"]], False) if handler.get("shell") == "powershell"
            else (handler["command"], True))
        done = subprocess.run(command, shell=shell, input=payload, capture_output=True, encoding="utf-8", timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        return done.stdout

    def test_update_keeps_data_and_working_hooks(self):
        changed = self.home / "evaluate.py"
        changed.write_bytes(changed.read_bytes() + b"# mine\n")
        installed = digests(self.home)
        current = {name for name, _ in clients.runtime_files()}
        retired = {name for name in installed if name not in current
                   and (name.endswith((".py", ".html", ".ico")) or "/skills/" in name)
                   and name not in ("brain.py", "evaluate.py")}
        output = StringIO()
        with redirect_stdout(output):
            start.update(self.home)
        after = digests(self.home)
        self.assertEqual(sorted(retired & set(after)), [])
        self.assertIn("evaluate.py", after)
        self.assertIn("no longer uses: evaluate.py", output.getvalue())
        for name in installed:
            if name.startswith(("Brain/", ".sezenu-state/")):
                self.assertEqual(after.get(name), installed[name], name)
        self.assertIn("stays violet", self.hook("SessionStart"))
        self.assertIn("stays violet", self.hook("UserPromptSubmit", prompt="Which colour is the harbor lantern?"))


if __name__ == "__main__":
    unittest.main()
