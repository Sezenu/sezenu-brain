"""An untouched installation of an earlier release must stay updatable."""
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import start


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


class PreviousReleases(unittest.TestCase):
    def test_the_last_releases_are_known(self):
        try:
            tags = git("tag", "--list", "v*", "--sort=-version:refname").decode().split()[:3]
        except (OSError, subprocess.CalledProcessError):
            tags = []
        if not tags:
            self.skipTest("Needs the release tags of a full checkout.")
        previous = json.loads((ROOT / "app/previous-runtime.json").read_text(encoding="utf-8"))
        for tag in tags:
            with tarfile.open(fileobj=io.BytesIO(git("archive", tag, "app", "skills"))) as archive:
                shipped = {item.name: archive.extractfile(item).read() for item in archive if item.isfile()}
            for name, data in [*start.runtime_files(), ("brain.py", start.ENGINE.read_bytes())]:
                key = "skills/" + name.split("/skills/", 1)[1] if "/skills/" in name else name
                source = key if key.startswith("skills/") else "app/" + name
                if source not in shipped:
                    continue
                old = start._digest_bytes(shipped[source])
                known = start.PREVIOUS_ENGINES if name == "brain.py" else previous.get(key, [])
                with self.subTest(release=tag, file=name):
                    self.assertTrue(old == start._digest_bytes(data) or old in known)


if __name__ == "__main__":
    unittest.main()
