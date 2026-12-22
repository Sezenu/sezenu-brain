"""Preview the latest stable Sezenu Brain release or explicitly apply it."""

import argparse
import glob
import hashlib
from pathlib import Path
import re
import runpy
import stat
import subprocess
import sys
import tempfile
import zipfile


def ordinary(path):
    info = path.lstat()
    if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
            or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
        raise ValueError("Expected an ordinary, unlinked file.")
    return path


def engine_version(path):
    # Inspect the literal as data. Never import the installed or staged engine.
    source = ordinary(path).read_text(encoding="utf-8")
    matches = re.findall(r'^VERSION = "([0-9]+\.[0-9]+\.[0-9]+)"$', source, re.M)
    if len(matches) != 1 or '<!-- sezenu-brain-v1 -->' not in source:
        raise ValueError("Expected a stable Sezenu Brain engine.")
    return matches[0]


def interrupted(workspace):
    """Point at the original that a stopped update left in its backup."""
    found = sorted(workspace.parent.glob(glob.escape(workspace.name) + "-backup-*/runtime-recovery/original/brain.py"))
    if not found:
        return "brain.py is missing. Restore it from your backup, then repeat the update."
    return (f"brain.py is missing, probably from an interrupted update. Copy {found[-1]} "
            "back into the workspace, then repeat the update.")


def verify(root, tag):
    required = {"VERSION", "GET-STARTED.md", "start.py", "brain.py", "bootstrap.py",
                "app/start.py", "app/brain.py", "app/clients.py", "app/update.py",
                "app/previous-runtime.json"}
    files = {}
    for path in root.rglob("*"):
        if path.is_dir():
            continue
        name = path.relative_to(root).as_posix()
        if name != "SHA256SUMS":
            files[name] = hashlib.sha256(ordinary(path).read_bytes()).hexdigest()
    expected = "".join(f"{digest}  {name}\n" for name, digest in sorted(files.items()))
    if (not required.issubset(files)
            or ordinary(root / "SHA256SUMS").read_bytes() != expected.encode()
            or "v" + engine_version(root / "app/brain.py") != tag):
        raise ValueError("Release contents do not match the expected package.")


def upgrade(workspace, stage, apply):
    if not (workspace / "brain.py").exists():
        raise ValueError(interrupted(workspace))
    current = engine_version(workspace / "brain.py")
    with tempfile.TemporaryDirectory(dir=workspace.parent, prefix=".sezenu-update-",
                                     ignore_cleanup_errors=True) as tmp:
        tag, digest, root = stage(Path(tmp) / "release")
        print(f"Installed v{current} / latest stable {tag} / SHA-256 {digest}", flush=True)
        latest = tuple(map(int, tag[1:].split(".")))
        installed = tuple(map(int, current.split(".")))
        if latest < installed:
            raise ValueError("Refusing a downgrade.")
        if latest == installed:
            print("Already current.")
            return 0
        verify(root, tag)
        if not apply:
            print("Preview only. Close writers and repeat with --apply to back up and update.")
            return 0
        result = subprocess.run(
            [sys.executable, "-I", "-B", str(root / "start.py"), "update", str(workspace)],
            cwd=root, check=False)
        if result.returncode:
            return result.returncode
        if "v" + engine_version(workspace / "brain.py") != tag:
            raise ValueError("Unexpected installed version after update. Inspect the backup.")
        return 0


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--apply", action="store_true", help="Run the verified release updater")
    args = parser.parse_args(argv)
    if not sys.flags.isolated:
        parser.error("Run python -I -B update.py from the installed workspace.")
    try:
        workspace = ordinary(Path(__file__).absolute()).parent.resolve()
        bootstrap = ordinary(workspace / "bootstrap.py")
        stage = runpy.run_path(str(bootstrap))["stage"]
        return upgrade(workspace, stage, args.apply)
    except (OSError, ValueError, RuntimeError, EOFError, zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__ == "__main__":
    raise SystemExit(main())
