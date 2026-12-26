"""Prepare a portable runtime for a private, single-project Cloud adapter."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def build(destination, tag):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT)
    commit = git("rev-parse", "--verify", "--end-of-options", tag + "^{commit}").decode().strip()
    names = git("ls-tree", "--name-only", commit + ":app").decode().splitlines()
    destination.mkdir(mode=0o700)
    archive = destination / "runtime.zip"
    with zipfile.ZipFile(archive, "x") as out:
        for name in names:
            if name in ("start.py", "clients.py", "update.py", "project_sync.py", "sync_git.py"):
                continue
            if name.endswith(".py") or name == "languages.json":
                out.writestr(zipfile.ZipInfo(name), git("show", commit + ":app/" + name),
                             compress_type=zipfile.ZIP_DEFLATED)
        out.writestr(zipfile.ZipInfo("LICENSE"), git("show", commit + ":LICENSE"))
    for name in ("project_sync.py", "sync_git.py"):
        shutil.copyfile(ROOT / "app" / name, destination / name)
    print("Runtime SHA-256", hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--tag", required=True, help="Reviewed local release tag")
    args = parser.parse_args()
    build(args.destination, args.tag)
