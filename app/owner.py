"""The owner's memory: quote checks, the owner block, built-in memory import, forget and known."""
from datetime import datetime, timezone
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import stat
import time

import automation
import brain

# Text a client or a paste put into the prompt. The owner did not type it.
_PUT_IN = re.compile(
    r"<(pasted[_-]content|task-notification|system-reminder|cross-session-message|teammate-message|agent-message|"
    r"local-command-stdout|local-command-caveat|bash-stdout|bash-stderr)\b[^>]*>(?:.*</\1>|.*\Z)", re.S | re.I)
KEPT_SECONDS = 48 * 3600
MAX_TAGS = 6000


def _runs(text):
    words = brain.normalize(text)[:2000]
    return [" ".join(words[i:i + 3]) for i in range(len(words) - 2)]


def _key(home):
    path = brain.check(automation.state(home) / "quote.key")
    if not path.is_file():
        path.parent.mkdir(mode=0o700, exist_ok=True)
        try:
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
                stream.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
    return path.read_bytes()


def _tags(home, runs):
    key = _key(home)
    return [hmac.new(key, run.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:16] for run in runs]


def _marker(home, work):
    import worklog
    return worklog.marker(home, work, "quotes")


def _fresh(home, work):
    since = time.time() - KEPT_SECONDS
    return [row for row in automation.read(_marker(home, work), []) if row[0] > since]


def remember(home, work, prompt):
    """Keep keyed hashes of the three-word runs of one typed prompt. Never the text."""
    for path in automation.state(home).glob("*.quotes"):
        if path.stat().st_mtime < time.time() - KEPT_SECONDS:
            brain.check(path).unlink(missing_ok=True)
    runs = [run for part in _PUT_IN.split(prompt)[::2] for run in _runs(part)]
    if not runs:
        return
    tags = sorted(set(_tags(home, runs)))
    rows = [row for row in _fresh(home, work) if row[1] != tags] + [[time.time(), tags]]
    while len(rows) > 1 and sum(len(row[1]) for row in rows) > MAX_TAGS:
        rows.pop(0)
    automation.write(_marker(home, work), rows)


def verify(home, work, quote):
    """True when every run of a quote of three words or more is in one prompt of this session."""
    runs = _runs(quote)
    if not runs:
        return False
    wanted = set(_tags(home, runs))
    return any(wanted <= set(tags) for _, tags in _fresh(home, work))


def drop(home, work):
    _marker(home, work).unlink(missing_ok=True)


# Copying from Claude's auto memory, when the policy says so. Nothing is ever written back there.
IMPORT_FILES, IMPORT_BYTES, IMPORT_SECONDS = 40, 64 * 1024, 1.


def memory_folder(root):
    """Claude names it after the repository, or after the folder outside one."""
    for folder in (root, *root.parents):
        if folder == Path.home() and folder != root:
            break
        if (folder / ".git").exists():
            if folder != root or not (folder / ".git").is_dir():
                return None  # That memory belongs to more than this connected folder.
            break
    config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    return config / "projects" / re.sub("[^A-Za-z0-9]", "-", str(root)) / "memory"


def _wanted(path):
    """The type and text of a feedback or user file. Others are read no further than their front matter."""
    info = path.lstat()
    if brain.blocked(path) or not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > IMPORT_BYTES:
        return None
    with path.open("rb") as stream:
        head = [stream.readline(1024).lstrip(b"\xef\xbb\xbf")]
        if head[0].strip() != b"---":
            return None
        while len(head) < 40:
            head.append(stream.readline(1024))
            if head[-1].strip() == b"---" or not head[-1]:
                break
        found = re.search(rb"(?m)^[ \t]*type:[ \t]*[\x22']?(feedback|user)\b", b"".join(head))
        if head[-1].strip() != b"---" or not found:
            return None
        data = b"".join(head) + stream.read(IMPORT_BYTES)
    return found[1].decode(), data


def _marks(home, project):
    return automation.state(home) / ("imported-" + automation.key(project) + ".json")


def import_builtin(home, root, project):
    """Copy new or changed files of one project's auto memory into notes marked as an agent's summary."""
    if automation.preferences(home, project)["builtin_memory"] != "import":
        return 0
    folder = memory_folder(root)
    if not folder or brain.blocked(folder) or not folder.is_dir():
        return 0
    lock = brain.check(automation.state(home) / "import.lock")
    lock.parent.mkdir(mode=0o700, exist_ok=True)
    if lock.is_file() and lock.stat().st_mtime < time.time() - 60:
        lock.unlink(missing_ok=True)  # Left by a session that was stopped.
    try:
        lock.open("x").close()
    except FileExistsError:
        return 0  # Another session is copying.
    try:
        return _copy(home, folder, project)
    finally:
        lock.unlink(missing_ok=True)


def _copy(home, folder, project):
    import recall
    deadline = time.monotonic() + IMPORT_SECONDS
    vault = brain.open_vault(home / "Brain", False)
    marks = automation.read(_marks(home, project), {})
    files = [p for p in folder.glob("*.md") if p.name != "MEMORY.md"]
    copied = 0
    for path in sorted(files, key=lambda p: p.lstat().st_mtime, reverse=True)[:IMPORT_FILES]:
        if time.monotonic() > deadline:
            break
        found = _wanted(path)
        if not found:
            continue
        kind, data = found
        digest = hashlib.sha256(data).hexdigest()
        # [source digest, note, digest of what was written]. None means forgotten: never copy it again.
        mark = marks.get(path.name, [])
        if mark is None or mark[:1] == [digest]:
            continue
        text = brain.decode(data).replace("\r\n", "\n")
        parts = re.match(r"---\n(.*?\n)---[ \t]*\n(.*)\Z", text, re.S)
        if not parts or brain.private_mark(text):
            continue
        name = re.search(r"(?m)^name:[ \t]*(.+)$", parts[1])
        title = " ".join((name[1].strip(" \"'") if name else "").split())[:80] or path.stem[:80]
        # Links between memory files would be broken here, or would read as a replacement.
        body = re.sub(r"\[\[([^\]\n]*)\]\]", r"\1", parts[2]).strip()
        if not body:
            continue
        body += "\n\nOrigin: Claude auto memory, " + path.name
        if recall.withheld(brain.Note("Owner/import.md", title, "preference", 0, body)):
            continue
        old = vault / mark[1] if mark else None
        if old and brain.check(old).is_file():
            before = old.read_bytes()
            if hashlib.sha256(before).hexdigest() != mark[2]:
                continue  # Edited here. That copy is the owner's now.
            head = brain._META.match(brain.decode(before).replace("\r\n", "\n"))
            if not head:
                continue
            stamp = datetime.now(timezone.utc).isoformat()
            updated = re.sub(r"(?m)^Created: \S+", "Created: " + stamp, head[0]) + "\n" + body + "\n"
            brain.publish(old, updated.encode(), lambda: old.read_bytes() == before)
            source = mark[1]
        else:
            source = brain.save_note(vault, project=project, title=title, kind="preference", body=body,
                                     owner=kind == "user")["source"]
        marks[path.name] = [digest, source, hashlib.sha256((vault / source).read_bytes()).hexdigest()]
        automation.write(_marks(home, project), marks)
        copied += 1
    return copied
