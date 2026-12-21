"""Offline update tests with fictional releases and a disposable workspace."""

import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import bootstrap
from app import update


def engine(version):
    return f'VERSION = "{version}"\nMARKER = "<!-- sezenu-brain-v1 -->"\n'.encode()


class OneStepUpdate(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.workspace = self.base / "test workspace"
        self.workspace.mkdir()
        (self.workspace / "brain.py").write_bytes(engine("2.9.0") + b"raise AssertionError\n")
        self.fetch = self.enterContext(patch.object(bootstrap, "fetch"))

    def release(self, version="2.10.0", *, omit=None, tamper=False, mismatch=False):
        files = {name: b"fixture" for name in ("GET-STARTED.md", "brain.py", "bootstrap.py",
                 "app/start.py", "app/clients.py", "app/update.py", "app/previous-runtime.json")}
        files["VERSION"] = version.encode()
        files["app/brain.py"] = engine("1.0.0" if mismatch else version)
        files["start.py"] = b"""from pathlib import Path
import sys
assert sys.flags.isolated and sys.dont_write_bytecode
assert Path.cwd() == Path(__file__).parent
assert sys.argv[1] == 'update'
Path(sys.argv[2], 'brain.py').write_bytes(Path('app/brain.py').read_bytes())
"""
        if omit:
            del files[omit]
        files["SHA256SUMS"] = "".join(
            f"{hashlib.sha256(data).hexdigest()}  {name}\n"
            for name, data in sorted(files.items())).encode()
        if tamper:
            files["start.py"] += b"# changed"
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w") as archive:
            for name, content in files.items():
                archive.writestr(name, content)
        payload = data.getvalue()
        self.fetch.side_effect = [json.dumps(dict(tag_name="v" + version, draft=False,
            prerelease=False)).encode(), hashlib.sha256(payload).hexdigest().encode(), payload]

    def test_preview_then_explicit_apply(self):
        self.release()
        with patch.object(update.subprocess, "run") as run:
            self.assertEqual(update.upgrade(self.workspace, bootstrap.stage, False), 0)
            run.assert_not_called()
        self.release()
        self.assertEqual(update.upgrade(self.workspace, bootstrap.stage, True), 0)
        self.assertEqual((self.workspace / "brain.py").read_bytes(), engine("2.10.0"))
        self.assertEqual(list(self.base.iterdir()), [self.workspace])

    def test_refuse_invalid_and_older_packages(self):
        with patch.object(update.subprocess, "run") as run:
            for options in (dict(version="2.8.9"), dict(tamper=True), dict(mismatch=True),
                            dict(omit="app/start.py")):
                with self.subTest(options=options), self.assertRaises(ValueError):
                    self.release(**options)
                    update.upgrade(self.workspace, bootstrap.stage, True)
            self.release("2.9.0")
            self.assertEqual(update.upgrade(self.workspace, bootstrap.stage, True), 0)
            run.assert_not_called()

    def test_propagate_failure_and_check_success(self):
        with patch.object(update.subprocess, "run") as run:
            self.release()
            run.return_value.returncode = 7
            self.assertEqual(update.upgrade(self.workspace, bootstrap.stage, True), 7)
            self.release()
            run.return_value.returncode = 0
            with self.assertRaisesRegex(ValueError, "after update"):
                update.upgrade(self.workspace, bootstrap.stage, True)

    def test_installed_command_uses_sibling_bootstrap(self):
        import subprocess
        import sys
        (self.workspace / "update.py").write_bytes(Path(update.__file__).read_bytes())
        (self.workspace / "bootstrap.py").write_text(
            "def stage(destination):\n    return 'v2.9.0', 'fixture', destination\n",
            encoding="ascii")
        command = [sys.executable, "-I", "-B", "update.py"]
        result = subprocess.run(command, cwd=self.workspace, capture_output=True, check=True)
        self.assertIn(b"Already current", result.stdout)
        result = subprocess.run(command + ["--app"], cwd=self.workspace, capture_output=True)
        self.assertEqual(result.returncode, 2)
