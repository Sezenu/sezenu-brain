"""The owner's memory: quote checks, the owner block, built-in memory import, forget and known."""
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import hmac
from html import escape
import json
import os
from pathlib import Path
import re
import secrets
import sqlite3
import stat
import time

import automation
import brain

# Text a client or a paste put into the prompt. The owner did not type it.
_PUT_IN = re.compile(
    r"<(pasted[_-]content|task-notification|system-reminder|cross-session-message|teammate-message|agent-message|"
    r"local-command-stdout|local-command-caveat|bash-stdout|bash-stderr|ide_[\w-]*)\b[^>]*>(?:.*</\1>|.*\Z)"
    # The editor's own block ends where the request starts. Without that heading, nothing after it was typed.
    r"|(?m:^)#[ \t]+Context from my IDE setup(?:.*(?m:^)##[ \t]+My request for[^\n]*|.*\Z)", re.S | re.I)
_SENTENCE = re.compile(r"(?<=[.!?…。！？؟])\s+|[\r\n]+")  # A full stop or a line break.
_LETTER = re.compile(r"[^\W\d_]")
KEPT_SECONDS = 48 * 3600
MAX_WORDS, MAX_TAGS, TAG = 2000, 5000, 16
# A quote made only of these agrees with something. It does not say what.
_ASSENT = frozenset("""a absolutely agree agreed ahead all alright and approved awesome carry continue cool correct
definitely do exactly fine for go good great happy i is it just let lets lgtm like looks love me nice now ok okay on
perfect please proceed right s sound sounds sure thank thanks that the then this to totally very we with works yeah
yep yes you""".split())


def substantial(quote):
    """More than an approval: enough to replace something that quotes the owner."""
    import agent_lookup
    import lexical
    words = brain.normalize(quote)
    return (len(words) >= 4 and not set(words) <= _ASSENT
            and not agent_lookup.routine(quote) and not lexical.topicless(quote))


def _runs(words):
    return [" ".join(words[i:i + 3]) for i in range(len(words) - 2)]


def local_key(home):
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
    key = local_key(home)
    return [hmac.new(key, run.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:16] for run in runs]


def _marker(home, work):
    import worklog
    return worklog.marker(home, work, "quotes")


def _fresh(home, work):
    since = time.time() - KEPT_SECONDS
    return [row for row in automation.read(_marker(home, work), []) if row[0] > since]


def _sentences(text):
    """The words of typed text and the word numbers where its sentences start and end.

    A full stop or a line break before a lowercase letter ends no sentence.
    """
    words, edges, breaks = [], [0], []
    for piece in _SENTENCE.split(text):
        letter = _LETTER.search(piece)
        if letter:
            if not letter[0].islower():
                edges += breaks
            breaks = []
        words += brain.normalize(piece)
        breaks.append(len(words))
    return words, sorted({*edges, *breaks})  # The end of the text is always an edge.


def remember(home, work, prompt):
    """Keep keyed hashes of the three-word runs of one typed prompt, in order. Never the text.

    Each part between pasted blocks keeps the word numbers where its sentences start and end.
    """
    for path in automation.state(home).glob("*.quotes"):
        if path.stat().st_mtime < time.time() - KEPT_SECONDS:
            brain.check(path).unlink(missing_ok=True)
    parts, room = [], MAX_WORDS
    for text in _PUT_IN.split(prompt)[::2]:
        words, edges = _sentences(text)
        if len(words) > room:
            words, edges = words[:room], [edge for edge in edges if edge < room]  # The cut is not an end.
        room -= len(words)
        if len(words) >= 3:
            parts.append(["".join(_tags(home, _runs(words))), edges])
    if not parts:
        return
    rows = [row for row in _fresh(home, work) if row[1] != parts] + [[time.time(), parts]]
    while len(rows) > 1 and sum(len(tags) // TAG for _, found in rows for tags, _ in found) > MAX_TAGS:
        rows.pop(0)
    automation.write(_marker(home, work), rows)


def verify(home, work, quote):
    """Where one prompt of this session holds these words as one run: (starts inside, ends inside), or None."""
    words = brain.normalize(quote)
    if not 3 <= len(words) <= MAX_WORDS:
        return None  # Never check only a part of a quote.
    wanted = "".join(_tags(home, _runs(words)))
    best = None
    for _, parts in _fresh(home, work):
        for tags, edges in parts:
            at = tags.find(wanted)
            while at >= 0:
                if not at % TAG:
                    start = at // TAG
                    cut = (start not in edges, start + len(words) not in edges)
                    best = cut if best is None or sum(cut) < sum(best) else best
                at = tags.find(wanted, at + 1)
    return best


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
        # Per memory folder and file: [source digest, note, digest of what was written].
        # A note of None was forgotten and is never copied again.
        key = str(path)
        mark = marks.get(key, [])
        if mark and mark[1] is None or mark[:1] == [digest]:
            continue
        if not (mark and mark[1]) and any(other[0] == digest for name, other in marks.items() if name != key):
            marks[key] = [digest, "", ""]  # The same file in another folder of this project.
            automation.write(_marks(home, project), marks)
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
        old = vault / mark[1] if mark and mark[1] else None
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
        marks[key] = [digest, source, hashlib.sha256((vault / source).read_bytes()).hexdigest()]
        automation.write(_marks(home, project), marks)
        copied += 1
    return copied


# What memory sent recently: dates and source paths only.
def _log(home, project):
    return automation.state(home) / ("delivered-" + automation.key(project) + ".json")


def delivered(home, project, event, sources):
    if sources:
        rows = _rows(_log(home, project))
        rows.append([datetime.now(timezone.utc).isoformat(timespec="seconds"), event, list(dict.fromkeys(sources))])
        automation.write(_log(home, project), rows[-20:])


def _rows(path):
    """The delivery log. A damaged one counts as empty."""
    try:
        rows = automation.read(path, [])
    except ValueError:
        return []
    return rows if isinstance(rows, list) and all(
        isinstance(row, list) and len(row) == 3 and isinstance(row[2], list) for row in rows) else []


def rows_sources(text):
    return [json.loads(line)[-1] for line in text.splitlines() if line.startswith("[\"")]


def register(commands):
    forget = commands.add_parser("forget", help="Remove one note and what was recorded about it. Preview by default.")
    forget.add_argument("source")
    forget.add_argument("--apply", action="store_true")
    known = commands.add_parser("known", help="Show what memory would send now and what it sent lately.")
    known.add_argument("--html", type=Path, help="Also write one static page.")
    for action in (forget, known):
        action.add_argument("--project", type=brain.component, required=True)


def _note_path(root, project, source):
    parts = source.replace("\\", "/").split("/")
    folder = brain.project_folder(root, project)
    if len(parts) == 2 and parts[0] == "Owner":
        path = root
    elif len(parts) > 2 and parts[:2] == ["Projects", folder.name]:
        path, parts = folder, parts[2:]
    else:
        raise ValueError("Name a note in this project or in Owner/.")
    for part in parts:
        if brain.component(part) != part or not path.is_dir() or not any(p.name == part for p in path.iterdir()):
            raise ValueError("Invalid or missing note path.")
        path = brain.check(path / part)
    if (path.suffix.lower() != ".md" or not path.is_file() or path.stat().st_nlink != 1
            or path == folder / f"{folder.name}.md"):
        raise ValueError("Name an ordinary note.")
    return path


def _linking(root, source):
    names = {source[:-3].casefold(), source[:-3].rsplit("/", 1)[-1].casefold()}
    for note in brain.notes(root, root):
        if note.source != source:
            targets = (re.split(r"[|#]", raw)[0].strip().casefold().removesuffix(".md")
                       for raw in re.findall(r"\[\[([^\[\]\n]+)\]\]", note.body))
            if names.intersection(targets):
                yield note.source


def _records(home, root, source):
    """Every index or ledger entry that names the note, each with the step that removes it."""
    import continuity
    import index_store
    import recall
    state = automation.state(home)
    index = brain.check(index_store.path_for(root))
    if index.is_file():
        with closing(sqlite3.connect(index, timeout=2)) as db:
            found = db.execute("SELECT count(*) FROM files WHERE source=?", (source,)).fetchone()[0]
            found += db.execute("SELECT count(*) FROM words WHERE source=?", (source,)).fetchone()[0]

        def unindex():
            with closing(sqlite3.connect(index, timeout=2)) as db:
                db.execute("PRAGMA secure_delete=ON")
                with db:
                    for table in ("files", "words"):
                        db.execute(f"DELETE FROM {table} WHERE source=?", (source,))
                db.execute("VACUUM")  # Leave no copy of the removed words in free pages.
        # The bytes too: an earlier build leaves the path of a decision in free space.
        if found or source.encode() in index.read_bytes():
            yield f"search index: {found} rows", unindex
    import word_index
    if found := word_index.held(home, source):
        yield f"word index: {found} rows", lambda: word_index.drop(home, source)
    with continuity.ledger(home, False) as db:
        found = db.execute("SELECT count(*) FROM sessions WHERE source=?", (source,)).fetchone()[0] if db else 0

    def unsession():
        with continuity.ledger(home) as db:
            db.execute("DELETE FROM sessions WHERE source=?", (source,))
    if found:
        yield f"session ledger: {found} rows", unsession

    def rewrite(path, value):
        return lambda: automation.write(path, value)
    for path in sorted(state.glob("*.json")) if state.is_dir() else ():
        if path.name.startswith("delivered-"):
            rows = _rows(path)
            if any(source in row[2] for row in rows):
                yield "delivery log", rewrite(path, [[*row[:2], [s for s in row[2] if s != source]] for row in rows])
        elif path.name.startswith("imported-"):
            marks = automation.read(path, {})
            digests = {mark[0] for mark in marks.values() if mark[1] == source}
            names = [n for n, mark in marks.items() if mark[0] in digests]  # Each folder that holds this text.
            if names:
                yield ("built-in import record (the file is not copied again)",
                       rewrite(path, {**marks, **{n: [marks[n][0], None, None] for n in names}}))
        elif re.fullmatch("[0-9a-f]{24}", path.stem):
            record = automation.read(path, {})
            if isinstance(record, dict) and record.get("handoff") == source:
                yield "checkpoint pointer", rewrite(path, {**record, "handoff": None})
    mark = recall.source_id(source)
    for path in sorted(state.glob("*.focus")) if state.is_dir() else ():
        ids = automation.read(path, [])
        if mark in ids:
            yield "recent match marker", rewrite(path, [i for i in ids if i != mark])


def forget(home, root, args):
    source = args.source.replace("\\", "/")
    path = _note_path(root, args.project, source)
    note = brain.read_note(root, path)
    print(("Removing: " if args.apply else "Would remove: ") + source)
    if note and note.body.startswith("Supersedes: [["):
        print("It replaced an older note, which becomes current again.")
    for other in _linking(root, source):
        print("Links to it, left unchanged:", other)
    found = list(_records(home, root, source))
    for label, step in found:
        print("Record:", label)
        if args.apply:
            step()
    if args.apply:
        path.unlink()
    else:
        print("Nothing changed. Repeat with --apply when the owner asked for this.")
    print("Not reached: Git history and synced copies, backups, provider transcripts and a client's own memory files.")


def known(home, root, args):
    import integrations
    import recall
    project = args.project
    folder = brain.project_folder(root, project)
    settings = automation.preferences(home, project)
    if integrations.recall_mode(home, project) in ("balanced", "economy", "thorough"):
        start = recall.build(brain, project, "SessionStart", {}, budget=max(128, min(3166, int(settings["start"]))),
                             workspace=home)
        start = recall.with_shared(start, recall.shared_handoffs(brain, root, project))
        start = recall.with_owner(start, recall.owner_block(brain, root, int(settings["owner"])))
    else:
        start = "Automatic recall is off for this project."

    def listed(pool):
        return [f"{(brain.timestamp(n) or '')[:10]} {brain.voice(n)} | {brain.unclaimed(n, n.title)} | {n.source}"
                for n in sorted(pool, key=lambda n: -n.created) if recall._safe(n)]
    decisions = brain.current_decisions(root, folder).values() if folder.is_dir() else ()
    sections = [
        ("Sent at the next session start", start.splitlines()),
        ("Notes about you", listed(brain.current_notes(list(brain.owner_notes(root))))),
        ("Current decisions", listed(decisions)),
        ("Recent deliveries", [f"{when} {event}: {', '.join(sources)}"
                               for when, event, sources in reversed(_rows(_log(home, project)))]),
    ]
    import workspaces
    shares, visible = workspaces.partners(home, project), workspaces.titles_shared(home, project)
    read = workspaces.reads(home, project)
    if read:
        sections.append(("This project is a hub", ["Reads the notes of: " + ", ".join(read)]))
    if shares or visible:
        sections.append(("Other projects", [
            "Shares notes with: " + (", ".join(shares) or "no project"),
            "Other projects can see the titles of these notes: " + ("yes" if visible else "no")]))
    for title, lines in sections:
        print(f"\n## {title}\n")
        print("\n".join(lines) or "Nothing.")
    if args.html:
        target = brain.check(args.html.expanduser().absolute())
        if target.suffix.lower() != ".html" or target.resolve().is_relative_to(home / "Brain") or (
                target.resolve().is_relative_to(home / ".sezenu-state")):
            raise ValueError("Write the page to an .html file outside Brain/ and .sezenu-state/.")
        page = "".join(f"<h2>{escape(title)}</h2>\n<pre>{escape(chr(10).join(lines) or 'Nothing.')}</pre>\n"
                       for title, lines in sections)
        page = (f'<!doctype html>\n<meta charset="utf-8">\n<title>Sezenu Brain: {escape(project)}</title>\n'
                "<style>body{font:15px sans-serif;margin:2rem}pre{white-space:pre-wrap}</style>\n"
                f"<h1>{escape(project)}</h1>\n{page}")
        brain.publish(target, page.encode())
        print("\nPage written:", target)


def run(root, args):
    home = Path(__file__).resolve().parent
    (forget if args.command == "forget" else known)(home, root, args)
