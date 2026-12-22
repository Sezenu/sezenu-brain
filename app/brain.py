"""Sezenu Brain: a local Markdown notebook for people and their assistants."""

import argparse
import json
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from math import log
from pathlib import Path
import re
import stat
import sys
import unicodedata
from uuid import uuid4


VERSION = "2.4.1"
KINDS = ("note", "decision", "preference", "handoff")
MAX_BYTES = 4 * 1024 * 1024
MAX_CONTEXT_RESULTS = 20
VIEW_FILES = 5000
VIEW_BYTES = 64 * 1024**2
HUB_BODY = "[[Brain]]\n\nOpen backlinks for this project's notes and handoffs."
MARKER = "<!-- sezenu-brain-v1 -->"
WELCOME = f"""{MARKER}
# Brain

Keep shared notes in Notes and project work in Projects.
Open a project's backlinks to see its notes, decisions and handoffs.
You can edit the Markdown directly. Keep the first line of this file.
"""
INVALID = re.compile(r'[\x00-\x1f<>:"/\\|?*#\[\]^]')
DEVICE = re.compile(r"^(?:con|prn|aux|nul|com[0-9¹²³]|lpt[0-9¹²³])(?:\.|$)", re.I)


def component(name):
    name = name.strip()
    if (not name or name.startswith(".") or name.endswith(".")
            or INVALID.search(name) or DEVICE.match(name)
            or len(name.encode()) > 200):
        raise ValueError("Use a short, visible, portable file name for the project.")
    return name


def filename(title):
    stem = INVALID.sub(" ", title).strip(" .")
    stem = " ".join(stem.split()) or "Note"
    stem = stem.encode()[:180].decode(errors="ignore").rstrip(" .")
    if DEVICE.match(stem):
        stem = "Note " + stem
    return stem


def blocked(path):
    """Catch symlinks, Windows junctions and other reparse points."""
    try:
        info = path.lstat()
    except FileNotFoundError:
        return False
    attrs = getattr(info, "st_file_attributes", 0)
    return stat.S_ISLNK(info.st_mode) or bool(
        attrs & (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_HIDDEN)
    )


def check(path):
    if blocked(path):
        raise ValueError(f"Cannot use a hidden or linked path: {path}")
    return path


def create(path, text):
    if len(text.encode("utf-8")) > MAX_BYTES:
        raise ValueError("Notes must be at most 4 MiB including metadata.")
    with check(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def open_vault(path, init):
    root = path.expanduser().absolute()
    for parent in reversed([root, *root.parents]):
        # System ancestors can be hidden. Only reject redirects there.
        if parent.is_symlink() or (parent.exists() and getattr(
                parent.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"Linked vault path: {parent}")
    check(root)
    if init:
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
    marker = check(root / "Brain.md")
    if init and not any(root.iterdir()):
        create(marker, WELCOME)
    if not marker.is_file() or marker.stat().st_nlink != 1:
        raise ValueError("Run init on a new or empty folder, then copy your notes into it.")
    with marker.open(encoding="utf-8-sig") as stream:
        if stream.readline(100).strip() != MARKER:
            raise ValueError("Unrecognized Brain.md. Use a fresh folder.")
    if init:
        for name in ("Notes", "Projects"):
            check(root / name).mkdir(exist_ok=True)
        print(f"Ready: {root}")
    return root


def project_folder(root, project):
    projects = check(root / "Projects")
    project = component(project)
    matches = [item for item in projects.iterdir() if item.name.casefold() == project.casefold()]
    if len(matches) > 1:
        raise ValueError("Ambiguous project name. Use distinct project folder names.")
    folder = check(matches[0] if matches else projects / project)
    if folder.exists() and (not matches or not folder.is_dir()):
        raise ValueError("Project path must be a directory.")
    return folder


def ensure_project(root, project):
    folder = project_folder(root, project)
    folder.mkdir(exist_ok=True)
    name = folder.name
    hub = check(folder / f"{name}.md")
    if hub.exists() and (not hub.is_file() or hub.stat().st_nlink != 1):
        raise ValueError("Unsafe project hub.")
    if not hub.exists():
        create(hub, f"# {name}\n\n{HUB_BODY}\n")
    return folder, f"Project: [[Projects/{name}/{name}|{name}]]\n"


def save(root, args):
    now = datetime.now(timezone.utc)
    if args.command == "handoff":
        title = now.strftime("Handoff %Y-%m-%d %H%M%S UTC")
        kind, links = "handoff", []
        body = f"## Done\n\n{args.done}\n\n"
        if args.decision:
            body += f"## Decision\n\n{args.decision}\n\n"
        body += f"## Next\n\n{args.next}"
    else:
        title, kind, body, links = args.title, args.kind, args.body, args.link
    if getattr(args, "alias", []):
        aliases = list(dict.fromkeys(args.alias))
        if len(aliases) > 12 or any(len(a) > 80 or "|" in a for a in aliases):
            raise ValueError("Use at most twelve short aliases without the pipe character.")
        body += "\n\nAliases: " + " | ".join(aliases)
    work = getattr(args, "work_id", None)
    if work:
        import worklog
        if not args.project:
            raise ValueError("A work ID requires a project.")
        worklog.validate(args.project, work)
        if root.resolve() != Path(__file__).resolve().parent / "Brain" or worklog.muted(root.parent, work):
            raise ValueError("Use an active installation with memory enabled.")
    result = save_note(root, project=args.project, title=title, kind=kind,
                       body=body, links=links, now=now)
    print(f"Saved: {result['source']}")
    if work:
        if args.command == "handoff":
            worklog.acknowledge(root, args.project, work, result["source"])
        import autonomy
        import sqlite3
        try:
            item = autonomy.enqueue(root, args.project, work, result["source"])
            if item:
                print("Queued for independent memory review:", item)
            if kind in ("note", "decision") and autonomy.active(root.parent, args.project):
                import lesson_review
                if lesson_review.enabled(root):
                    print("Reusable finding? Propose a short, anonymous observation with lesson-review "
                          "propose using this source and work ID. A separate session must check it.")
        except (OSError, ValueError, sqlite3.Error):
            print("Saved, but review queue unavailable.", file=sys.stderr)


def save_note(root, *, project, title, kind, body, links=(), now=None):
    """Save one note and return its vault-relative source."""
    now = now or datetime.now(timezone.utc)
    header = f"# {title}\n\nKind: {kind}  \nCreated: {now.isoformat()}  \n"
    if project:
        folder, link = ensure_project(root, project)
        header += link
    else:
        folder = check(root / "Notes")
        folder.mkdir(exist_ok=True)
        header += "Home: [[Brain]]\n"
    text = header + "\n" + body + "\n"
    if links:
        text += "\n## Related\n\n" + "".join(f"- [[{filename(link)}]]\n" for link in links)
    stem = filename(title)
    for number in range(1, 10001):
        suffix = "" if number == 1 else f" ({number})"
        path = folder / f"{stem}{suffix}.md"
        try:
            create(path, text)
        except FileExistsError:
            continue
        return {"source": path.relative_to(root).as_posix()}
    raise ValueError("Too many notes with this title.")


STOP = set("""a an and are as at be by can did do does for from have how i in is it
me my of on or our should that the this to was we were what when where which who
why with would you your about please show find tell could has had which
us there any our need want know s""".split())

# A small transparent vocabulary for common English recall questions.
FORMS = {
    "chose": "choose", "chosen": "choose", "choosing": "choose", "choice": "choose",
    "decisions": "decide", "decision": "decide", "decided": "decide", "deciding": "decide",
    "changed": "change", "changes": "change", "changing": "change",
    "fixed": "fix", "fixing": "fix", "saved": "save", "saving": "save",
    "preferred": "prefer", "preferences": "prefer", "preference": "prefer",
    "wrote": "write", "written": "write", "writing": "write",
    "meetings": "meeting", "children": "child", "people": "person",
    "picked": "choose", "select": "choose", "selected": "choose", "choices": "choose",
    "sent": "send", "sending": "send", "bought": "buy", "ran": "run", "running": "run",
    "built": "build", "building": "build", "preferring": "prefer",
    "scheduled": "schedule", "scheduling": "schedule",
    "shipping": "ship", "shipped": "ship", "planned": "plan", "planning": "plan",
}


def normalize(text):
    folded = unicodedata.normalize("NFKD", text.casefold())
    return re.findall(r"[^\W_]+", "".join(c for c in folded if not unicodedata.combining(c)))


def singular(word):
    if word in FORMS:
        return FORMS[word]
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("ches", "shes", "xes", "sses", "zes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def terms(text):
    return [singular(w) for w in normalize(text) if w not in STOP]


@dataclass
class Note:
    source: str
    title: str
    kind: str
    created: float
    body: str
    task_id: str | None = None
    status: str | None = None
    search_aliases: tuple[str, ...] = ()


def read_note(root, path, audit=None):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > MAX_BYTES:
        return None
    with path.open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or b"\0" in data:
        return None
    text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n").strip()
    if audit is not None:
        audit.record(path.relative_to(root).as_posix(), text)
    heading = re.search(r"^# +(.+)$", text, re.M)
    title = heading[1].strip() if heading else path.stem
    kind, created = "note", info.st_mtime
    meta = re.match(r"^# [^\n]+\n\nKind: (\w+) *\nCreated: (\S+) *\n(?:(?:Project|Home): \[\[.*?\]\]\n)?", text)
    task_id = None
    if meta:
        kind = meta[1] if meta[1] in KINDS else "note"
        body_start = meta.end()
        if meta[1] in ("task", "completion") and path.parent.parent == root / "Projects":
            identity = re.match(r"Task ID: ([a-f0-9]{12})(?:\n|$)", text[meta.end():])
            if identity:
                task_id, kind = identity[1], meta[1]
                body_start += identity.end()
        try:
            stamp = datetime.fromisoformat(meta[2])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            created = stamp.astimezone(timezone.utc).timestamp()
        except (ValueError, OverflowError, OSError):
            pass
        text = text[body_start:].strip()
    elif heading and not heading.start():
        text = text[heading.end():].strip()
    return Note(path.relative_to(root).as_posix(), title, kind, created, text, task_id)


class Audit:
    """Resolve links against scanned Markdown names, never against the filesystem."""

    def __init__(self):
        self.names = Counter()
        self.links = Counter()
        self.skipped = 0
        self.projects = set()

    def record(self, source, text):
        name = source[:-3].casefold()
        for key in {name, name.rsplit("/", 1)[-1]}:
            self.names[key] += 1
        for raw in re.findall(r"\[\[([^\[\]\n]+)\]\]", text):
            target = raw.split("|", 1)[0].split("#", 1)[0].strip()
            if target:
                self.links[target.casefold().removesuffix(".md")] += 1


def notes(root, folder, audit=None, include=None):
    def skip():
        if audit is not None:
            audit.skipped += 1
        else:
            print("Skipped an unsafe, oversized or unreadable entry.", file=sys.stderr)

    try:
        if blocked(folder):
            skip()
            return
        if not folder.is_dir():
            return
        paths = sorted(folder.iterdir())
    except OSError:
        skip()
        return
    for path in paths:
        if path.name.startswith("."):
            continue
        try:
            if blocked(path):
                skip()
                continue
            if path.is_dir():
                if audit is not None and folder == root / "Projects":
                    audit.projects.add(path.name)
                yield from notes(root, path, audit, include)
            elif path.suffix.casefold() == ".md":
                if path == root / "Brain.md" and audit is None:
                    continue
                if include and not include(path):
                    continue
                note = read_note(root, path, audit)
                if note is None:
                    skip()
                elif path != root / "Brain.md" and not (
                    path.parent.parent == root / "Projects"
                    and path.stem == path.parent.name and note.body == HUB_BODY
                ):
                    yield note
        except (UnicodeError, OSError):
            skip()


def doctor(root):
    audit = Audit()
    count = sum(1 for _ in notes(root, root, audit))
    broken = sum(n for key, n in audit.links.items() if not audit.names[key])
    ambiguous = sum(n for key, n in audit.links.items() if audit.names[key] > 1)
    print(f"Notes: {count}\nProjects: {len(audit.projects)}\nWiki links: {audit.links.total()}")
    print(f"Broken links: {broken}\nAmbiguous links: {ambiguous}\nSkipped entries: {audit.skipped}")
    return int(bool(broken or ambiguous or audit.skipped))


def timestamp(note):
    try:
        return datetime.fromtimestamp(note.created, timezone.utc).isoformat()
    except (OverflowError, ValueError, OSError):
        return None


def projects(root):
    base = check(root / "Projects")
    found = False
    for folder in sorted(base.iterdir(), key=lambda p: p.name.casefold()):
        if folder.name.startswith(".") or blocked(folder) or not folder.is_dir():
            continue
        found = True
        pool = list(notes(root, folder))
        latest = max(pool, key=lambda note: note.created, default=None)
        date = timestamp(latest) if latest else None
        print(f"{folder.name} | Notes: {len(pool)} | Latest: {date[:10] if date else '-'}")
    if not found:
        print("No projects.")


def current_notes(pool):
    """Only explicit, same-project decision replacements suppress prior results."""
    by_path = {n.source: n for n in pool if n.kind == "decision"}
    old = set()
    for note in by_path.values():
        link = re.match(r"\ASupersedes: \[\[([^\]\n]+)\]\]\n", note.body)
        previous = by_path.get(link[1] + ".md") if link else None
        if (previous and previous.source.startswith("Projects/") and
                previous.source.split("/")[:2] == note.source.split("/")[:2]
                and previous.created <= note.created and previous is not note):
            old.add(previous.source)
    return [n for n in pool if n.source not in old]


def rank(pool, query):
    """Weight rare English terms, then reward exact phrases and title hits."""
    if not query:
        return [(1, note) for note in pool]
    docs, frequency = [], Counter()
    for note in pool:
        title, body = terms(note.title), terms(note.body)
        counts = Counter(body)
        words = set(title) | counts.keys()
        frequency.update(words)
        docs.append((note, title, body, counts))
    weights = {w: log(1 + (len(pool) + 0.5) / (frequency[w] + 0.5)) for w in query}
    phrase = " " + " ".join(query) + " "
    ranked = []
    for note, title, body, counts in docs:
        hits = [w for w in weights if w in title or w in counts]
        points = sum(weights[w] * (2.5 * (w in title) + min(2, counts[w])) for w in hits)
        if len(query) > 1:
            points += 7 * (phrase in " " + " ".join(title) + " ")
            points += 4 * (phrase in " " + " ".join(body) + " ")
            points *= len(hits) / len(weights)
        if points:
            # Gentle age decay on broad matches. Never suppress a source or unpin active tasks.
            days = max(0, (datetime.now(timezone.utc).timestamp() - note.created) / 86400)
            if note.kind not in ("task", "preference"):
                points *= .85 + .15 / (1 + days / 180)
            ranked.append((points, note))
    return sorted(ranked, key=lambda pair: pair[0], reverse=True)


def clipped(text, size):
    return text if len(text) <= size else text[:size - 1] + "…"


def excerpt(note, query, exact=False):
    body = " ".join(note.body.split())
    start = 0
    if query:
        if exact:
            phrase = " " + " ".join(query) + " "
            normalized = " ".join(normalize(body))
            offset = (" " + normalized + " ").find(phrase)
            if offset >= 0:
                index = normalized[:offset].count(" ")
                match = next((m for i, m in enumerate(re.finditer(r"[^\W_]+", body))
                              if i == index), None)
                if match:
                    start = max(0, match.start() - 55)
        else:
            words = set(query)
            match = next((m for m in re.finditer(r"[^\W_]+", body)
                          if words.intersection(terms(m[0]))), None)
            if match:
                start = max(0, match.start() - 55)
    return ("…" if start else "") + clipped(body[start:], 220)


def display(note, query, full=False):
    print(f"\n{clipped(note.title, 200)} [{note.kind}]\n  {note.source}")
    print(clipped(note.body, 2000) if full else excerpt(note, query))


def exact_rank(pool, query):
    phrase = " " + " ".join(query) + " "
    hits = []
    for note in pool:
        if phrase in " " + " ".join(normalize(note.title)) + " ":
            hits.append((2, note))
        elif phrase in " " + " ".join(normalize(note.body)) + " ":
            hits.append((1, note))
    return sorted(hits, key=lambda pair: pair[0], reverse=True)


def library_notes(root, project, query="", source=None, exact=False):
    if (not project or root != Path(__file__).resolve().parent / "Brain"
            or not (root.parent/".sezenu-state"/"workspaces.json").is_file()):
        return []
    import vault_library
    return vault_library.records(root,project,query,source,exact=exact)


def read_one(root, args):
    # Match real directory entries to exclude aliases and Windows short names.
    if args.source.startswith("Library/"):
        items = library_notes(root,args.project,source=args.source)
        if not items:
            raise ValueError("Unbound or unavailable library note.")
        item = items[0]
        print(json.dumps(dict(source=item.source,title=item.title,kind=item.kind,
                              created=timestamp(item),text=item.body),ensure_ascii=False)
              if args.json else f"{item.title} [{item.source}]\n{item.body}")
        return
    parts = args.source.replace("\\", "/").split("/")
    if not parts[-1].lower().endswith(".md"):
        raise ValueError("Expected a vault-relative Markdown path.")
    path = root
    if args.project:
        path = project_folder(root, args.project)
        if parts[:2] != ["Projects", path.name]:
            raise ValueError("Path outside the selected project.")
        parts = parts[2:]
    for part in parts:
        if component(part) != part or not any(p.name == part for p in path.iterdir()):
            raise ValueError("Invalid or missing note path.")
        path = check(path / part)
    note = read_note(root, path)
    if note is None:
        raise ValueError("Unsafe, oversized or unreadable note.")
    if args.json:
        print(json.dumps(dict(source=note.source, title=note.title, kind=note.kind,
                              created=timestamp(note), text=note.body), ensure_ascii=False))
    else:
        print(f"{note.title} [{note.kind}]\n  {note.source}\n{note.body}")


def tasks(pool):
    """Pair each task with its completion receipt in the same project."""
    def key(note):
        return (note.source.rsplit("/", 1)[0], note.task_id)

    completed = {key(n) for n in pool if n.kind == "completion"}
    for note in pool:
        if note.kind == "task":
            note.status = "done" if key(note) in completed else "open"
            yield note


def task_row(note):
    match = re.match(r"Status: (doing|waiting)\b", note.body)
    column = match[1] if note.status == "open" and match else note.status
    return dict(id=note.task_id, status=note.status, column=column, source=note.source,
                title=note.title, created=timestamp(note), text=note.body)


def task_command(root, args):
    rows = task_rows(root, args.action, project=args.project,
                     title=getattr(args, "title", None), body=getattr(args, "body", ""),
                     status=getattr(args, "status", "open"), selected_id=getattr(args, "id", None),
                     include_all=getattr(args, "all", False))
    if args.json:
        print(json.dumps(rows if args.action == "list" else rows[0], ensure_ascii=False))
    elif not rows:
        print("No matching tasks.")
    else:
        for row in rows:
            print(format_task(row))


def format_task(row):
    return f"{row['id']} [{row['column']}] {row['title']} | {row['source']}"


def task_rows(root, action, *, project, title=None, body="", status="open",
              selected_id=None, include_all=False):
    """Return matching task rows or a single row for a successful mutation."""
    if action not in ("add", "move", "done", "list"):
        raise ValueError("Unknown task action.")
    if action == "add":
        if not isinstance(title, str) or not title.strip() or len(title.splitlines()) != 1:
            raise ValueError("A task needs a single-line title.")
        title = title.strip()
    if action in ("add", "move") and status not in ("open", "doing", "waiting"):
        raise ValueError("Invalid task status.")
    now = datetime.now(timezone.utc)
    if action == "add":
        folder, link = ensure_project(root, project)
        task_id = uuid4().hex[:12]
        path = folder / f"Task {task_id}.md"
        if status != "open":
            body = f"Status: {status}\n\n{body or ''}".strip()
        create(path, f"# {title}\n\nKind: task  \nCreated: {now.isoformat()}  \n"
                     f"{link}Task ID: {task_id}\n\n{body or ''}\n")
        note = Note(path.relative_to(root).as_posix(), title, "task",
                    now.timestamp(), body or "", task_id, "open")
        rows = [task_row(note)]
    else:
        folder = project_folder(root, project)
        pool = sorted(notes(root, folder), key=lambda n: n.created, reverse=True)
        entries = list(tasks(pool))
        if action in ("done", "move"):
            matches = [n for n in entries if n.task_id == selected_id]
            if len(matches) != 1:
                raise ValueError("Expected one matching task in this project.")
            note = matches[0]
            if action == "move":
                import tempfile
                if note.status != "open":
                    raise ValueError("Completed tasks cannot move.")
                path = check(root / note.source)
                if path.name != f"Task {selected_id}.md" or path.stat().st_nlink != 1:
                    raise ValueError("Only move standard task files.")
                original = path.read_bytes()
                text = original.decode("utf-8").replace("\r\n", "\n")
                header, separator, body = text.partition(f"Task ID: {selected_id}\n\n")
                if not separator:
                    raise ValueError("Edited task header. Review the note manually.")
                body = re.sub(r"\AStatus: (open|doing|waiting)\n+", "", body)
                with tempfile.TemporaryDirectory(dir=folder) as temp:
                    staged = Path(temp) / "task"
                    create(staged, header + separator + f"Status: {status}\n\n" + body)
                    if check(path).read_bytes() != original:
                        raise ValueError("Task changed during update.")
                    staged.replace(path)
                note.body = f"Status: {status}\n\n" + body.strip()
            elif note.status == "open":
                # Exclusive creation preserves edits to both files, even on retries.
                create(folder / f"Done {selected_id}.md",
                       f"# Completed {selected_id}\n\nKind: completion  \nCreated: {now.isoformat()}  \n"
                       f"Task ID: {selected_id}\n\n{note.title}\n")
                note.status = "done"
            rows = [task_row(note)]
        else:
            rows = [task_row(n) for n in entries if include_all or n.status == "open"]
    return rows


def retrieve(root, args):
    project = project_folder(root, args.project) if args.project else root
    kind = getattr(args, "kind", None)
    exact = getattr(args, "exact", False)
    query = normalize(args.query) if exact else terms(args.query)
    if (args.query or exact) and not query and (exact or not normalize(args.query)):
        raise ValueError("Try a more specific query.")
    include = None
    model, english = getattr(args, "model", None), getattr(args, "english", None)
    if exact and (model or english):
        raise ValueError("Exact search cannot be combined with an encoder or a paraphrase.")
    if args.command == "search" and not exact and not model and not english and (
            root / ".sezenu-index.sqlite3").is_file():
        import index_store
        include = index_store.candidates(root, query, raw=args.query)
    pool = sorted(notes(root, project, include=include), key=lambda n: n.created, reverse=True)
    if args.command in ("search", "context"):
        pool = current_notes(pool)
        if args.query and args.project:
            pool.extend(library_notes(root,args.project,args.query+" "+(english or ""),exact=exact))
    open_tasks = [n for n in tasks(pool) if n.status == "open"]
    if kind:
        pool = [n for n in pool if n.kind == kind]
    pins = []
    limit = args.limit
    if args.command == "context":
        limit = min(limit, MAX_CONTEXT_RESULTS)
        latest = next((n for n in pool if n.kind == "handoff"), None)
        if latest:
            pins.append(latest)
        if kind in (None, "task"):
            pins.extend(open_tasks[:3])
        preferences = [n for n in pool if n.kind == "preference"]
        preferences.sort(key=lambda n: n.created, reverse=True)
        pins.extend(preferences[:5])
    selected = {n.source for n in pins}
    remaining = [n for n in pool if n.source not in selected]
    passages = {}
    if not exact and args.query and (Path(__file__).parent / "retrieval.py").is_file():
        import retrieval
        results = retrieval.search(remaining, args.query, root=root, project=args.project,
                                   model=model, english=english, limit=limit)
        ranked = [(score, n) for score, n, _, _ in results]
        for _, n, part, _ in results:
            if not model and not english and len(query) == 1 and query[0] in terms(n.body):
                continue
            passages[n.source] = part
        if not results and query and not model and not english:
            import lexical
            if not lexical.identifiers(args.query):
                ranked = rank(remaining, query)
    else:
        ranked = exact_rank(remaining, query) if exact else rank(remaining, query)
    rows = []
    for note in pins + [n for _, n in ranked[:limit]]:
        pinned = note.source in selected
        rows.append(dict(source=note.source, title=clipped(note.title, 200), kind=note.kind,
                         created=timestamp(note), pinned=pinned,
                         text=clipped(note.body, 2000) if pinned else (passages.get(note.source) or excerpt(note, query, exact))))
        if note.task_id:
            rows[-1].update(id=note.task_id, status=note.status or "done")
    if getattr(args, "json", False):
        print(json.dumps(rows, ensure_ascii=False))
    elif not rows:
        print("No matching notes.")
    else:
        for row in rows:
            date = f" {row['created']}" if args.command == "recent" else ""
            if "id" in row:
                date += f" {row['id']} ({row['status']})"
            print(f"\n{row['title']} [{row['kind']}]{date}\n  {row['source']}")
            print(row["text"] if row["pinned"] else "  " + row["text"])


def required(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("Expected nonempty text.")
    return value.strip()


def line(value):
    if len(value.splitlines()) > 1:
        raise argparse.ArgumentTypeError("Expected one line.")
    return required(value)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=Path("Brain"))
    parser.add_argument("--version", action="version", version=VERSION)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create or reopen a vault.")
    add = commands.add_parser("add", help="Save a new Markdown note.")
    add.add_argument("title", type=line)
    add.add_argument("--body", type=required, required=True)
    add.add_argument("--kind", choices=KINDS, default="note")
    add.add_argument("--alias", type=line, action="append", default=[], help="Reviewed alternate name. Repeat as needed.")
    add.add_argument("--link", type=line, action="append", default=[])
    add.add_argument("--project", type=line)
    add.add_argument("--work-id", help="Attribute and queue a scoped result for independent review.")
    handoff = commands.add_parser("handoff", help="Record progress and the next step.")
    handoff.add_argument("--work-id", help="Opaque session reference supplied by the hook.")
    handoff.add_argument("--project", type=line, required=True)
    for field in ("done", "next", "decision"):
        handoff.add_argument("--" + field, type=required, required=field != "decision")
    single = commands.add_parser("read", help="Read a single note by vault-relative path.")
    single.add_argument("source", type=line)
    single.add_argument("--project", type=line)
    single.add_argument("--json", action="store_true")
    task = commands.add_parser("task", help="Track project tasks.")
    actions = task.add_subparsers(dest="action", required=True)
    new = actions.add_parser("add", help="Open a task.")
    new.add_argument("title", type=line)
    new.add_argument("--body", type=required)
    new.add_argument("--status", choices=("open", "doing", "waiting"), default="open")
    move = actions.add_parser("move", help="Change the board column of an unfinished task.")
    move.add_argument("id", type=line)
    move.add_argument("status", choices=("open", "doing", "waiting"))
    done = actions.add_parser("done", help="Record completion by ID.")
    done.add_argument("id", type=line)
    listing = actions.add_parser("list", help="Show open tasks.")
    listing.add_argument("--all", action="store_true", help="Include completed tasks.")
    for action in (new, move, done, listing):
        action.add_argument("--project", type=line, required=True)
        action.add_argument("--json", action="store_true")
    commands.add_parser("doctor", help="Count notes, skipped entries and wiki link issues.")
    commands.add_parser("projects", help="List project counts and latest dates.")
    for command, help_text in (("search", "Find notes."), ("context", "Resume work."),
                               ("recent", "List newest notes first.")):
        read = commands.add_parser(command, help=help_text)
        if command != "recent":
            read.add_argument("query", type=required, **({"nargs": "?"} if command == "context" else {}))
            read.add_argument("--english", type=line, help="Supplement the original with an English paraphrase.")
            read.add_argument("--model", type=Path, help="Optional local encoder folder.")
            read.add_argument("--exact", action="store_true", help="Match consecutive normalized words.")
        read.add_argument("--project", type=line)
        read.add_argument("--kind", choices=KINDS + ("task", "completion"))
        read.add_argument("--json", action="store_true", help="Print a JSON array.")
        read.add_argument("--limit", type=int, default=5,
                          help="Maximum ranked results, excluding pins (context caps this at 20).")
    scoped_commands = {}
    if (Path(__file__).parent / "workspace_tools.py").is_file():
        vectors = commands.add_parser("vector-index", help="Build or update private project passage embeddings.")
        vectors.add_argument("--project", type=component, required=True)
        vectors.add_argument("--model", type=Path, required=True)
        vectors.add_argument("--refresh", action="store_true")
        if str(Path(__file__).resolve().parent) not in sys.path:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
        import agent_lookup
        agent_lookup.register(commands)
        import continuity, learning, devices, autonomy, maintenance, memory_review
        import engines, workspaces, vault_library
        import distill, coverage_report, wiki_bridge, shared_lessons, global_memory, lesson_review
        scoped_commands = {
            "workspace": workspaces, "engine": engines, "library": vault_library,
            "continuity": continuity, "learning": learning, "devices": devices,
            "memory-review": memory_review, "nightly": maintenance, "autonomy": autonomy,
            "coverage": coverage_report, "recover": coverage_report, "distill": distill,
            "wiki": wiki_bridge, "lesson": shared_lessons,
            "global-memory": global_memory, "lesson-review": lesson_review,
        }
        for module in dict.fromkeys(scoped_commands.values()):
            module.register(commands)
        import session_import
        session_import.register(commands)
        import workspace_tools
        workspace_tools.register(commands)
        import insights
        insights.register(commands)
        import extensions
        extensions.register(commands)
    args = parser.parse_args()
    if getattr(args, "limit", 1) < 1:
        parser.error("--limit must be positive")
    try:
        root = open_vault(args.vault, args.command == "init")
        if args.command in ("add", "handoff"):
            save(root, args)
        elif args.command in ("brief", "weekly", "health", "timeline", "suggest", "ask", "dump", "decide", "activity"):
            insights.run(root, args)
        elif args.command in scoped_commands:
            import sqlite3
            try:
                if root.resolve() != Path(__file__).resolve().parent / "Brain":
                    raise ValueError("Use the installed workspace's Brain folder.")
                scoped_commands[args.command].run(root, args)
            except sqlite3.Error as exc:
                raise ValueError("Local state unavailable.") from exc
        elif args.command == "session-import":
            session_import.run(root, args)
        elif args.command in ("agent-search", "recall-audit", "recall-detail"):
            agent_lookup.run(root, args)
        elif args.command == "vector-index":
            import sqlite3
            import vector_index
            try:
                print(json.dumps(vector_index.build(root, args.project, args.model, refresh=args.refresh)))
            except (ImportError, sqlite3.Error) as exc:
                raise ValueError("Cannot build vector cache. Check permissions and model dependencies.") from exc
        elif args.command == "index":
            import index_store
            import sqlite3
            try:
                index_store.build(root, sys.modules[__name__])
            except sqlite3.Error as exc:
                raise ValueError("Cannot build the local index.") from exc
        elif args.command in ("mode", "import", "capture", "receipt", "bridge"):
            workspace_tools.run(root, args)
        elif args.command == "task":
            task_command(root, args)
        elif args.command == "read":
            read_one(root, args)
        elif args.command == "doctor":
            if doctor(root):
                raise SystemExit(1)
        elif args.command == "projects":
            projects(root)
        elif args.command not in ("init", "search", "recent", "context"):
            extensions.run(root, args)
        elif args.command != "init":
            args.query = getattr(args, "query", None) or ""
            retrieve(root, args)
    except (ValueError, OSError) as error:
        parser.error("Cannot inspect this vault." if args.command == "doctor" else str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    main()
