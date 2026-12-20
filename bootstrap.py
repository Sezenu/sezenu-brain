"""Stage the latest official Sezenu Brain release without running its code."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import stat
import sys
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
import zipfile

REPO = "Sezenu/sezenu-brain"
LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"
PACKAGE = "sezenu-brain.zip"
HOSTS = {"github.com", "api.github.com", "release-assets.githubusercontent.com",
         "objects.githubusercontent.com"}
MIB = 1024 * 1024


class OfficialRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        url = urlsplit(newurl)
        if url.scheme != "https" or url.netloc not in HOSTS:
            raise ValueError("Unexpected download redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, limit):
    with build_opener(OfficialRedirects()).open(url, timeout=30) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download exceeds the size limit.")
    return data


def download():
    release = json.loads(fetch(LATEST, MIB))
    tag = release.get("tag_name") if isinstance(release, dict) else None
    if (not isinstance(tag, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag)
            or release.get("draft") is not False or release.get("prerelease") is not False):
        raise ValueError("Expected a stable release tag.")
    url = f"https://github.com/{REPO}/releases/download/{tag}/{PACKAGE}"
    checksum = fetch(url + ".sha256", 1024).decode("ascii").strip()
    match = re.fullmatch(r"([0-9a-fA-F]{64})(?:[ \t]+\*?sezenu-brain\.zip)?", checksum)
    if not match:
        raise ValueError("Invalid checksum file.")
    data = fetch(url, 64 * MIB)
    digest = hashlib.sha256(data).hexdigest()
    if digest != match[1].lower():
        raise ValueError("SHA-256 mismatch. Discard this download.")
    return tag, digest, data


def members(archive):
    seen = set()
    total = 0
    for entry in archive.infolist():
        name = entry.orig_filename
        parts = name.removesuffix("/").split("/")
        kind = stat.S_IFMT(entry.external_attr >> 16)
        if (name != entry.filename or len(parts) > 32
                or kind not in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG)
                or entry.flag_bits & 1 or name.casefold() in seen):
            raise ValueError("Unsafe or duplicate ZIP entry.")
        for part in parts:
            if (not re.fullmatch(r'[ -~]+', part) or set(part) & set('<>:"\\|?*')
                    or part.endswith((" ", ".")) or re.fullmatch(
                        r"CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9]|CONIN\$|CONOUT\$",
                        part.split(".")[0].rstrip().upper())):
                raise ValueError("Unsafe ZIP path.")
        seen.add(name.casefold())
        total += entry.file_size
        if len(seen) > 5000 or total > 128 * MIB:
            raise ValueError("Expanded package exceeds the size limit.")
        yield entry, parts


def stage(destination):
    if destination.exists() or destination.is_symlink():
        raise ValueError("Choose a new directory. Existing files are never updated.")
    tag, digest, data = download()
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = list(members(archive))
        destination.mkdir(mode=0o700)
        try:
            for entry, parts in entries:
                path = destination.joinpath(*parts)
                if entry.is_dir():
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(entry) as source, path.open("xb") as target:
                        shutil.copyfileobj(source, target)
            root = destination
            children = list(destination.iterdir())
            if len(children) == 1 and children[0].is_dir():
                root = children[0]
            if (not all((root / name).is_file() for name in
                        ("VERSION", "GET-STARTED.md", "brain.py", "start.py"))
                    or (root / "VERSION").read_text(encoding="utf-8").strip() != tag[1:]):
                raise ValueError("Incomplete package or release version mismatch.")
        except BaseException:
            shutil.rmtree(destination)
            raise
    return tag, digest, root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="New folder under an existing private directory")
    args = parser.parse_args()
    try:
        tag, digest, root = stage(args.destination.expanduser())
    except (OSError, ValueError, zipfile.BadZipFile, RuntimeError, EOFError) as error:
        sys.exit(f"Staging failed: {error}")
    print(f"Verified {tag} SHA-256 {digest}\nStaged in {root.absolute()}")
    print("Review GET-STARTED.md and start.py. Ask for approval before running setup.")


if __name__ == "__main__":
    main()
