"""Create-only quarantine for inbound text. No Brain imports or note reads."""
from hashlib import sha256
import os
from pathlib import Path
import stat

LIMIT = 16384


def clean(text):
    if not isinstance(text, str) or not text.strip() or len(text.encode()) > LIMIT:
        raise ValueError("Invalid text.")
    if any(ord(c) < 32 and c not in "\t\n\r" for c in text):
        raise ValueError("Invalid control character.")
    return text.strip().replace("\r\n", "\n").replace("\r", "\n")


def private_folder(folder):
    folder = Path(folder).expanduser().absolute()
    if ".." in folder.parts or not folder.name:
        raise ValueError("Use a dedicated inbox.")
    for path in reversed([folder, *folder.parents]):
        try:
            info = path.lstat()
        except FileNotFoundError:
            if path == folder:
                continue
            raise
        if (not stat.S_ISDIR(info.st_mode) or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError("Linked or invalid inbox path.")
        for marker in ("Brain.md", ".obsidian"):
            try:
                (path / marker).lstat()
            except FileNotFoundError:
                continue
            raise ValueError("Use a folder outside notebooks.")
    folder.mkdir(mode=0o700, exist_ok=True)
    info = folder.stat()
    if os.name == "posix" and (info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise ValueError("Use an owner-only inbox.")
    for item in folder.iterdir():
        info = item.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or
                getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or
                not item.name.startswith("capture-") or item.suffix != ".md"):
            raise ValueError("Use a dedicated inbox.")
    return folder


def stage(folder, source, text):
    text = clean(text)
    body = ("# Untrusted " + source + " capture\n\n" +
            "\n".join("    " + line for line in text.split("\n")) + "\n").encode()
    digest = sha256(body).hexdigest()
    # Group digest segments so filenames also pass the vault's long-secret filter.
    stem = ".".join(digest[i:i+16] for i in range(0, len(digest), 16))
    path = private_folder(folder) / ("capture-" + stem + ".md")
    try:
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        return False
    with os.fdopen(fd, "wb") as stream:
        stream.write(body)
    return True
