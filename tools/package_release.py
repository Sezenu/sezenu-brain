"""Build a release from a reviewed Git tree. Run from the repository root."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = {"CHANGELOG.md", "GET-STARTED.md", "INSTALL.md", "Install.cmd",
          "Install.command", "LICENSE", "README.md", "SECURITY.md", "SUPPORT.md",
          "Start Here.html", "VERSION", "bootstrap.py", "brain.py", "sezenu.sh", "start.py"}
FOLDERS = {"app", "assets", "docs", "skills"}
TYPES = {".py", ".md", ".webp", ".svg", ".html", ".json"}


def git(*args, data=None):
    return subprocess.check_output(["git", *args], input=data, cwd=ROOT)


def package(destination, revision):
    tree = git("rev-parse", "--verify", "--end-of-options", revision + "^{tree}").decode().strip()
    entries = {}
    for entry in git("ls-tree", "-rz", tree).split(b"\0"):
        if not entry:
            continue
        head, raw = entry.split(b"\t", 1)
        name = raw.decode()
        mode, kind, oid = head.split()
        path = Path(name)
        if name not in PUBLIC and path.parts[0] not in FOLDERS:
            continue
        if name not in PUBLIC and (path.suffix not in TYPES or path.name.startswith("test_")):
            raise ValueError(f"Unexpected distribution file: {name}")
        if (kind != b"blob" or mode not in (b"100644", b"100755") or
                any(p.startswith(".") for p in path.parts) or path.name in ("AGENTS.md", "CLAUDE.md")):
            raise ValueError(f"Review file: {name}")
        entries[name] = oid
    readme, version = (git("show", f"{tree}:{name}").decode() for name in ("README.md", "VERSION"))
    if f"State in {version.strip()} |" not in readme:
        # The README is the first page a visitor reads, and it was left behind more than once.
        raise ValueError(f"Compare README.md with the changes of {version.strip()}, then name that version in its table.")
    required = PUBLIC | {"app/start.py", "app/brain.py", "app/previous-runtime.json", "docs/SETUP.md"}
    if required - entries.keys() or sum(n.endswith("/SKILL.md") for n in entries) != 7:
        raise ValueError("Incomplete release tree.")
    import io
    stream = io.BytesIO(git("cat-file", "--batch", data=b"\n".join(entries.values()) + b"\n"))
    files = {}
    for name, oid in entries.items():
        actual, kind, size = stream.readline().split()
        if actual != oid or kind != b"blob":
            raise ValueError("Unexpected Git object.")
        files[name] = stream.read(int(size))
        if stream.read(1) != b"\n":
            raise ValueError("Invalid Git stream.")
    files["SHA256SUMS"] = "".join(
        f"{hashlib.sha256(content).hexdigest()}  {name}\n" for name, content in sorted(files.items())
    ).encode()
    destination.mkdir(parents=True, exist_ok=False)
    archive = destination / "sezenu-brain.zip"
    with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name, content in sorted(files.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = (0o100755 if name in ("Install.command", "sezenu.sh") else 0o100644) << 16
            bundle.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED)
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(digest + "  " + archive.name + "\n", encoding="ascii", newline="\n")
    print(tree, len(files), digest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--revision", default="HEAD")
    args = parser.parse_args()
    package(args.destination, args.revision)
