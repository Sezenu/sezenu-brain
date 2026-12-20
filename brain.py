"""Sezenu Brain: a local Markdown notebook for people and their assistants."""

import argparse
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from math import log
from pathlib import Path
import re
import stat
import sys
import unicodedata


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
    with check(path).open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(text)


def open_vault(path, init):
    root = path.expanduser().absolute()
    for parent in reversed([root, *root.parents]):
        # System ancestors can be hidden. Only reject redirects there.
        if parent.is_symlink() or (parent.exists() and getattr(
                parent.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise ValueError(f"Linked vault path: {parent}")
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
    for item in projects.iterdir():
        if item.name.casefold() == project.casefold():
            return check(item)
    return projects / project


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
        folder = project_folder(root, component(args.project))
        folder.mkdir(exist_ok=True)
        name = folder.name
        hub = check(folder / f"{name}.md")
        if not hub.exists():
            create(hub, f"# {name}\n\n[[Brain]]\n\nOpen backlinks for this project's notes and handoffs.\n")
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


def read_note(root, path):
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return None
    text = path.read_text(encoding="utf-8-sig").strip()
    heading = re.search(r"^# +(.+)$", text, re.M)
    title = heading[1].strip() if heading else path.stem
    kind, created = "note", info.st_mtime
    meta = re.match(r"^# [^\n]+\n\nKind: (\w+) *\nCreated: (\S+) *\n(?:(?:Project|Home): \[\[.*?\]\]\n)?", text)
    if meta:
        kind = meta[1]
        try:
            created = datetime.fromisoformat(meta[2]).timestamp()
        except (ValueError, OverflowError, OSError):
            pass
        text = text[meta.end():].strip()
    elif heading and not heading.start():
        text = text[heading.end():].strip()
    return Note(path.relative_to(root).as_posix(), title, kind, created, text)


def notes(root, folder):
    if not folder.is_dir():
        return
    for path in sorted(folder.iterdir()):
        if path.name.startswith(".") or blocked(path):
            continue
        if path.is_dir():
            yield from notes(root, path)
        elif path.suffix.casefold() == ".md" and path != root / "Brain.md":
            try:
                note = read_note(root, path)
            except UnicodeDecodeError:
                print(f"Skipped non-UTF-8 file: {path.name}", file=sys.stderr)
                continue
            if note and note.body.removeprefix("[[Brain]]\n\n") != "Open backlinks for this project's notes and handoffs.":
                yield note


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


def display(note, query, full=False):
    print(f"\n{note.title} [{note.kind}]\n  {note.source}")
    if full:
        print(note.body)
        return
    body = " ".join(note.body.split())
    match = next((m for m in re.finditer(r"[^\W_]+", body)
                  if set(terms(m[0])).intersection(query)), None)
    start = max(0, match.start() - 55) if match else 0
    if body:
        print("  " + ("…" if start else "") + body[start:start+220]
              + ("…" if start + 220 < len(body) else ""))


def retrieve(root, args):
    project = project_folder(root, component(args.project)) if args.project else root
    pool = sorted(notes(root, project), key=lambda n: n.created, reverse=True)
    query = terms(args.query)
    if args.query and not query:
        raise ValueError("Try a more specific query.")
    selected = set()
    if args.command == "context":
        latest = next((n for n in pool if n.kind == "handoff"), None)
        preferences = [n for n in pool if n.kind == "preference"]
        if args.project:
            preferences.extend(n for n in notes(root, check(root / "Notes"))
                               if n.kind == "preference")
        for note in ([latest] if latest else []) + preferences:
            display(note, query, full=True)
            selected.add(note.source)
    ranked = rank([n for n in pool if n.source not in selected], query)
    for points, note in ranked[:args.limit]:
        if points:
            display(note, query)
            selected.add(note.source)
    if not selected:
        print("No matching notes.")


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
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Create or reopen a vault.")
    add = commands.add_parser("add", help="Save a new Markdown note.")
    add.add_argument("title", type=line)
    add.add_argument("--body", type=required, required=True)
    add.add_argument("--kind", choices=("note", "decision", "preference", "handoff"), default="note")
    add.add_argument("--link", type=line, action="append", default=[])
    add.add_argument("--project", type=line)
    handoff = commands.add_parser("handoff", help="Record progress and the next step.")
    handoff.add_argument("--project", type=line, required=True)
    for field in ("done", "next", "decision"):
        handoff.add_argument("--" + field, type=required, required=field != "decision")
    for command in ("search", "context"):
        read = commands.add_parser(command, help="Find notes" + (" and resume work." if command == "context" else "."))
        read.add_argument("query", type=required, **({"nargs": "?", "default": None} if command == "context" else {}))
        read.add_argument("--project", type=line)
        read.add_argument("--limit", type=int, default=5, help="Maximum ranked results, excluding pinned context.")
    args = parser.parse_args()
    if getattr(args, "limit", 1) < 1:
        parser.error("--limit must be positive")
    try:
        root = open_vault(args.vault, args.command == "init")
        if args.command in ("add", "handoff"):
            save(root, args)
        elif args.command != "init":
            args.query = args.query or ""
            retrieve(root, args)
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    main()
