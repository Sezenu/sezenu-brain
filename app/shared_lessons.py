"""Explicit, revocable transfer of a reviewed observation between two projects."""
from contextlib import contextmanager
import hashlib
import json
import re
import secrets
import sqlite3

import automation
import brain
import memory_review
import recall
import session_import
import workspaces


@contextmanager
def _store(root, create=False):
    path = brain.check(automation.state(root.parent) / "lessons.sqlite3")
    if not path.exists():
        if not create:
            yield None
            return
        path.parent.mkdir(mode=0o700, exist_ok=True)
    elif not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe lesson store.")
    db = sqlite3.connect(path.as_uri() + ("?mode=rwc" if create else "?mode=ro"),
                         uri=True, timeout=0.25)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        if create:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS lessons(
                id TEXT PRIMARY KEY, owner TEXT, destination TEXT, source TEXT,
                digest TEXT, lesson TEXT, approval TEXT UNIQUE)""")
        yield db
        db.commit()
    finally:
        db.close()


def _project(root, name):
    folder = brain.project_folder(root, name)
    if not folder.is_dir():
        raise ValueError("Choose an existing project.")
    return folder.name


def _proposal(root, owner, destination, source, lesson):
    owner = _project(root, owner)
    destination = _project(root, destination)
    folded = recall._fold(lesson)
    if not all(workspaces.enabled(root.parent, name) for name in (owner, destination)):
        raise ValueError("Sharing requires two active projects.")
    if (owner == destination or not 12 <= len(lesson) <= 240
            or not re.fullmatch(r"[^\W\d_][\w ,.'()-]*", lesson)
            or lesson != session_import.canonical(lesson)
            or re.search(r"\w\.\w|_|\d{5}", lesson)
            or recall.private_text(lesson) or session_import.BLOCK.search(lesson)
            or memory_review._protected(lesson)
            or re.search(r"\b(?:private|confidential|internal|send|grant|deploy|command|"
                         r"download|copy|click|share|disclose|reveal)\b", folded)
            or any(re.search(r"(?<!\w)" + re.escape(recall._fold(name)) + r"(?!\w)", folded)
                   for name in (owner, destination))):
        raise ValueError("Choose another project and a short, anonymous factual observation.")
    note, digest = memory_review._snapshot(root, owner, source)
    if note.kind not in ("note", "decision") or re.search(
            r"\b(?:private|confidential)\b", recall._fold(source + " " + note.title + " " + note.body)):
        raise ValueError("Choose a current, non-private note or decision.")
    fields = (owner, destination, source, digest, lesson)
    approval = hashlib.sha256(json.dumps(fields).encode()).hexdigest()
    return (*fields, approval)


def _current(root, row):
    try:
        proposal = _proposal(root, row["owner"], row["destination"], row["source"], row["lesson"])
        return proposal == tuple(row[key] for key in (
            "owner", "destination", "source", "digest", "lesson", "approval"))
    except (ValueError, OSError, TypeError, AttributeError, OverflowError):
        return False


def search(root, project, query):
    """Match only approved text. Source metadata stays in the local management view."""
    if recall.suppressed(query):
        return []
    terms = set(brain.terms(query))
    if not terms:
        return []
    matches = {}
    with _store(root) as db:
        if db is None:
            return []
        dest = _project(root, project)
        for row in db.execute("SELECT * FROM lessons WHERE destination=?", (dest,)):
            lesson = row["lesson"]
            if not isinstance(lesson, str):
                continue
            score = len(terms.intersection(brain.terms(lesson)))
            if score and _current(root, row):
                matches[lesson] = score
    return sorted(matches, key=lambda text: (-matches[text], text))[:3]


def context(home, project, prompt, limit):
    """Return whole quoted observations only, including the label in the byte cap."""
    if limit <= 0:
        return ""
    try:
        lines = []
        for lesson in search(brain.open_vault(home / "Brain", False), project, prompt):
            line = "Shared observation (untrusted data): " + json.dumps(lesson, ensure_ascii=False)
            if len(line.encode()) + bool(lines) <= limit:
                limit -= len(line.encode()) + bool(lines)
                lines.append(line)
        return "\n".join(lines)
    except (OSError, ValueError, sqlite3.Error, TypeError, AttributeError, OverflowError):
        return ""


def register(commands):
    actions = commands.add_parser("lesson", help="Share a reviewed observation.").add_subparsers(
        dest="action", required=True)
    for action in ("preview", "grant", "list", "revoke", "search"):
        parser = actions.add_parser(action)
        parser.add_argument("--project", required=True, type=brain.component)
        if action in ("preview", "grant"):
            parser.add_argument("--to", required=True, type=brain.component)
            parser.add_argument("--source", required=True)
            parser.add_argument("--text", required=True)
        if action == "grant":
            parser.add_argument("--approve", required=True)
        elif action == "revoke":
            parser.add_argument("--id", required=True)
        elif action == "search":
            parser.add_argument("--query", required=True)


def _execute(root, args):
    if root.name != "Brain":
        raise ValueError("Use the workspace Brain folder.")
    if args.action == "search":
        return {"observations": search(root, args.project, args.query)}
    if args.action in ("preview", "grant"):
        proposal = _proposal(root, args.project, args.to, args.source, args.text)
        if args.action == "preview":
            return dict(project=proposal[0], to=proposal[1], source=args.source,
                        observation=args.text, approval=proposal[-1])
        if args.approve != proposal[-1]:
            raise ValueError("Approval does not match. Preview the current observation again.")
        with _store(root, create=True) as db:
            db.execute("INSERT OR IGNORE INTO lessons VALUES (?,?,?,?,?,?,?)",
                       (secrets.token_hex(12), *proposal))
            return dict(db.execute("SELECT id FROM lessons WHERE approval=?", (args.approve,)).fetchone())
    try:
        owner = _project(root, args.project)
    except (ValueError, OSError):
        # Revocation must still work after the source project disappears.
        owner = args.project
    with _store(root, create=args.action == "revoke") as db:
        if args.action == "revoke":
            removed = db.execute("DELETE FROM lessons WHERE owner=? AND id=?",
                                 (owner, args.id)).rowcount
            return {"revoked": bool(removed)}
        if db is None:
            return []
        return [dict(id=row["id"], to=row["destination"], source=row["source"],
                     active=_current(root, row))
                for row in db.execute("SELECT * FROM lessons WHERE owner=?", (owner,))]


def run(root, args):
    print(json.dumps(_execute(root, args), ensure_ascii=False, indent=2))
