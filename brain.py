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


VERSION = "0.2.0"
KINDS = ("note", "decision", "preference", "handoff")
MAX_BYTES = 4 * 1024 * 1024
MAX_CONTEXT_RESULTS = 20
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
        root.mkdir(parents=True, exist_ok=True)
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
    header = f"# {title}\n\nKind: {kind}  \nCreated: {now.isoformat()}  \n"
    if args.project:
        folder = project_folder(root, args.project)
        folder.mkdir(exist_ok=True)
        name = folder.name
        hub = check(folder / f"{name}.md")
        if hub.exists() and (not hub.is_file() or hub.stat().st_nlink != 1):
            raise ValueError("Unsafe project hub.")
        if not hub.exists():
            create(hub, f"# {name}\n\n{HUB_BODY}\n")
        header += f"Project: [[Projects/{name}/{name}|{name}]]\n"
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
        print(f"Saved: {path.relative_to(root).as_posix()}")
        return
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
    if meta:
        kind = meta[1] if meta[1] in KINDS else "note"
        try:
            stamp = datetime.fromisoformat(meta[2])
            if stamp.tzinfo is None:
                stamp = stamp.replace(tzinfo=timezone.utc)
            created = stamp.astimezone(timezone.utc).timestamp()
        except (ValueError, OverflowError, OSError):
            pass
        text = text[meta.end():].strip()
    elif heading and not heading.start():
        text = text[heading.end():].strip()
    return Note(path.relative_to(root).as_posix(), title, kind, created, text)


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


def notes(root, folder, audit=None):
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
                yield from notes(root, path, audit)
            elif path.suffix.casefold() == ".md":
                if path == root / "Brain.md" and audit is None:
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


def retrieve(root, args):
    project = project_folder(root, args.project) if args.project else root
    kind = getattr(args, "kind", None)
    exact = getattr(args, "exact", False)
    query = normalize(args.query) if exact else terms(args.query)
    if (args.query or exact) and not query:
        raise ValueError("Try a more specific query.")
    pool = sorted((n for n in notes(root, project) if not kind or n.kind == kind),
                  key=lambda n: n.created, reverse=True)
    pins = []
    limit = args.limit
    if args.command == "context":
        limit = min(limit, MAX_CONTEXT_RESULTS)
        latest = next((n for n in pool if n.kind == "handoff"), None)
        if latest:
            pins.append(latest)
        preferences = [n for n in pool if n.kind == "preference"]
        if args.project and project.is_dir() and kind in (None, "preference"):
            preferences.extend(n for n in notes(root, check(root / "Notes"))
                               if n.kind == "preference")
        preferences.sort(key=lambda n: n.created, reverse=True)
        pins.extend(preferences[:5])
    selected = {n.source for n in pins}
    remaining = [n for n in pool if n.source not in selected]
    ranked = exact_rank(remaining, query) if exact else rank(remaining, query)
    rows = []
    for note in pins + [n for _, n in ranked[:limit]]:
        pinned = note.source in selected
        rows.append(dict(source=note.source, title=clipped(note.title, 200), kind=note.kind,
                         created=timestamp(note), pinned=pinned,
                         text=clipped(note.body, 2000) if pinned else excerpt(note, query, exact)))
    if getattr(args, "json", False):
        print(json.dumps(rows, ensure_ascii=False))
    elif not rows:
        print("No matching notes.")
    else:
        for row in rows:
            date = f" {row['created']}" if args.command == "recent" else ""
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
    add.add_argument("--link", type=line, action="append", default=[])
    add.add_argument("--project", type=line)
    handoff = commands.add_parser("handoff", help="Record progress and the next step.")
    handoff.add_argument("--project", type=line, required=True)
    for field in ("done", "next", "decision"):
        handoff.add_argument("--" + field, type=required, required=field != "decision")
    commands.add_parser("doctor", help="Count notes, skipped entries and wiki link issues.")
    commands.add_parser("projects", help="List project counts and latest dates.")
    for command, help_text in (("search", "Find notes."), ("context", "Resume work."),
                               ("recent", "List newest notes first.")):
        read = commands.add_parser(command, help=help_text)
        if command != "recent":
            read.add_argument("query", type=required, **({"nargs": "?"} if command == "context" else {}))
            read.add_argument("--exact", action="store_true", help="Match consecutive normalized words.")
        read.add_argument("--project", type=line)
        read.add_argument("--kind", choices=KINDS)
        read.add_argument("--json", action="store_true", help="Print a JSON array.")
        read.add_argument("--limit", type=int, default=5,
                          help="Maximum ranked results, excluding pins (context caps this at 20).")
    args = parser.parse_args()
    if getattr(args, "limit", 1) < 1:
        parser.error("--limit must be positive")
    try:
        root = open_vault(args.vault, args.command == "init")
        if args.command in ("add", "handoff"):
            save(root, args)
        elif args.command == "doctor":
            if doctor(root):
                raise SystemExit(1)
        elif args.command == "projects":
            projects(root)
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
