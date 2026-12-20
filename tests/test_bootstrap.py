"""Offline release fixtures. Never contact GitHub or run the staged files."""

import hashlib
import io
import json
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import bootstrap


def package(*extra, version="1.2.3"):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("VERSION", version + "\n")
        for name in ("GET-STARTED.md", "start.py", "brain.py", "skills/example.md"):
            archive.writestr(name, "raise AssertionError('unexpected execution')")
        for name in extra:
            archive.writestr(name, "fixture")
    return data.getvalue()


class BootstrapTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.target = self.base / "new folder"
        self.fetch = self.enterContext(patch.object(bootstrap, "fetch"))

    def fixture(self, data, checksum=None, **metadata):
        release = dict(tag_name="v1.2.3", draft=False, prerelease=False)
        release.update(metadata)
        digest = hashlib.sha256(data).hexdigest()
        if checksum is None:
            checksum = f"{digest}  sezenu-brain.zip\n".encode()
        self.fetch.side_effect = [json.dumps(release).encode(), checksum, data]

    def test_verified_stage_only(self):
        data = package()
        self.fixture(data)
        tag, digest, root = bootstrap.stage(self.target)
        self.assertEqual((tag, digest, root),
                         ("v1.2.3", hashlib.sha256(data).hexdigest(), self.target))
        self.assertTrue((root / "skills/example.md").is_file())
        url = "https://github.com/Sezenu/sezenu-brain/releases/download/v1.2.3/sezenu-brain.zip"
        self.assertEqual([item.args[0] for item in self.fetch.call_args_list],
                         [bootstrap.LATEST, url + ".sha256", url])

    def test_existing_workspace_untouched(self):
        self.target.mkdir()
        marker = self.target / "hooks.json"
        marker.write_bytes(b"keep")
        with self.assertRaises(ValueError):
            bootstrap.stage(self.target)
        self.fetch.assert_not_called()
        self.assertEqual(marker.read_bytes(), b"keep")

    def test_release_validation(self):
        for metadata in (dict(draft=True), dict(prerelease=True), dict(tag_name="v1.2.3/../bad")):
            self.fixture(package(), **metadata)
            with self.assertRaises(ValueError):
                bootstrap.stage(self.target)
        for checksum in (b"wrong", b"0" * 64 + b"  other.zip", b"0" * 64 + b"  sezenu-brain.zip"):
            self.fixture(package(), checksum)
            with self.assertRaises(ValueError):
                bootstrap.stage(self.target)
        self.assertFalse(self.target.exists())

    def test_reject_unsafe_or_incomplete_archives(self):
        link = zipfile.ZipInfo("link")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        for name in ("../escape", "/absolute", "a:b", "aux.txt", "a./b", "Brain.py", link):
            with self.subTest(name=name):
                self.fixture(package(name))
                with self.assertRaises(ValueError):
                    bootstrap.stage(self.target)
                self.assertEqual(list(self.base.iterdir()), [])
        # Windows ZIP writers normalize backslashes, so inject one into both headers.
        bad_path = package("a/b").replace(b"a/b", b"a\\b")
        for data in (bad_path, package(version="9.0.0"), zipfile_empty()):
            self.fixture(data)
            with self.assertRaises(ValueError):
                bootstrap.stage(self.target)
            self.assertFalse(self.target.exists())

    def test_redirect_boundary(self):
        for url in ("http://github.com/file", "https://github.com.example.org/file", "file:///example"):
            with self.assertRaises(ValueError):
                bootstrap.OfficialRedirects().redirect_request(None, None, 302, "", {}, url)


def zipfile_empty():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w"):
        pass
    return output.getvalue()


if __name__ == "__main__":
    unittest.main()
