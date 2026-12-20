"""Private, review-only session signals. No transcript or edit dependency."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import time

import automation
import brain
import continuity
import learning
import session_import
import worklog

REASON = re.compile(r"\b(?:because|so that|in order to|rationale|the reason|to avoid)\b", re.I)
CLIENTS = ("claude", "codex")
STATUSES = ("pending", "published", "dismissed")


@contextmanager
def queue(home, project, create=False, *, readonly=False):
    folder = automation.state(home)
    path = brain.check(folder / ("distill-" + automation.key(brain.component(project)) + ".sqlite3"))
    if not path.exists():
        if not create:
            yield None
            return
        folder.mkdir(mode=0o700, exist_ok=True)
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe distillation database.")
    db = sqlite3.connect(path.as_uri() + ("?mode=ro" if readonly else "?mode=rw"), uri=True, timeout=.4)
    try:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA trusted_schema=OFF")
        if readonly:
            yield db
            return
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS signals(
            id TEXT PRIMARY KEY, fingerprint TEXT UNIQUE, work TEXT, client TEXT,
            category TEXT, excerpt TEXT, stamp INTEGER, status TEXT)""")
        db.execute("DELETE FROM signals WHERE stamp < ?", (int(time.time()) - 30*86400,))
        yield db
        db.commit()
    finally:
        db.close()


def pending_purge(home, work):
    return worklog.marker(home, work, "distill-purge").exists()


def hidden(home, work):
    return worklog.muted(home, work) or pending_purge(home, work)


def allowed(home, project, work):
    worklog.validate(project, work)
    settings = automation.preferences(home, project)
    return (work and not hidden(home, work) and settings["autonomy"] == "autonomous"
            and settings["learning"] is True)


def signals(prompt):
    if not isinstance(prompt, str) or len(prompt) > 1500:
        return
    for category, line in session_import.filter_message(prompt)[:3]:
        if len(line) > 240 or learning.RESTRICTED.search(line) or learning.CUE.search(line):
            continue
        # Leave decisions, fixes, preferences and rejections to learning.observe.
        if category in ("architecture", "open work"):
            yield category, line
        elif category == "note" and REASON.search(line) and len(line.split()) >= 5:
            yield "reason", line


def host_line(text):
    if (not isinstance(text, str) or not 12 <= len(text) <= 240
            or learning.RESTRICTED.search(text) or '\n' in text or '\r' in text):
        return False
    parts = session_import.filter_message(text)
    return len(parts) == 1 and parts[0][1] == text


def identity(project, work, client, category, line):
    return session_import.digest(project.casefold(), work, client, category, line)


def store(home, project, work, client, items):
    added = 0
    with queue(home, project, True) as db:
        if not allowed(home, project, work):
            return 0
        for category, line in items:
            key = identity(project, work, client, category, line)
            added += db.execute("""INSERT INTO signals VALUES(?,?,?,?,?,?,?,'pending')
                ON CONFLICT(fingerprint) DO NOTHING""",
                (key, learning.proposal_key(project, line), work, client, category, line,
                 int(time.time()))).rowcount
        db.execute("""DELETE FROM signals WHERE id IN
            (SELECT id FROM signals ORDER BY rowid DESC LIMIT -1 OFFSET 200)""")
    return added


def observe(home, project, work, prompt, client):
    if client not in CLIENTS or not allowed(home, project, work):
        return 0
    items = list(signals(prompt))
    return store(home, project, work, client, items) if items else 0


def propose(home, project, work, text):
    import integrations
    if (not allowed(home, project, work) or integrations.recall_mode(home, project) in ("manual", "economy")
            or not host_line(text)):
        raise ValueError("Use one safe, short summary in an active session with learning enabled.")
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=8)).isoformat()
    with continuity.ledger(home, False) as db:
        row = db and db.execute("""SELECT client FROM sessions WHERE project=? AND work_id=?
            AND ended IS NULL AND updated>=?""", (project.casefold(), work, cutoff)).fetchone()
    if not row or row["client"] not in CLIENTS:
        raise ValueError("Use the current active work ID.")
    with learning.inbox(home, project) as db:
        if db and db.execute("SELECT 1 FROM proposals WHERE id IN (?,?)",
                             (learning.proposal_key(project, text), session_import.digest(project, text))).fetchone():
            return 0
    return store(home, project, work, row["client"], [("summary", text)])


def forget(home, project, work):
    if not work:
        raise ValueError("Missing work ID.")
    worklog.validate(project, work)
    marker = worklog.marker(home, work, "distill-purge")
    # A busy database must not make an opt-out disappear when SessionEnd
    # clears the transient mute. Remove the marker only after commit.
    worklog.toggle(marker, True)
    with queue(home, project) as db:
        removed = db.execute("DELETE FROM signals WHERE work=?", (work,)).rowcount if db else 0
    worklog.toggle(marker, False)
    return removed


def summary(home, project):
    result = {}
    with queue(home, project, readonly=True) as db:
        if db:
            for work, status, count in db.execute(
                    "SELECT work,status,count(*) FROM signals WHERE stamp>=? GROUP BY work,status",
                    (int(time.time()) - 30*86400,)):
                worklog.validate(project, work)
                if work and status in STATUSES and not hidden(home, work):
                    result.setdefault(work, dict.fromkeys(STATUSES, 0))[status] = count
    return result


def candidate(home, project, row):
    work, client, category, line = (row[k] for k in ("work", "client", "category", "excerpt"))
    worklog.validate(project, work)
    if (not work or hidden(home, work) or client not in CLIENTS
            or row["id"] != identity(project, work, client, category, line)
            or not (host_line(line) if category == "summary" else (category, line) in signals(line))):
        return None
    return dict(id=row["id"], work=work, client=client, category=category, text=line,
                date=datetime.fromtimestamp(row["stamp"], timezone.utc).isoformat())


def review(root, project, work=None):
    worklog.validate(project, work)
    with queue(root.parent, project, readonly=True) as db:
        rows = db.execute("""SELECT * FROM signals WHERE status='pending' AND stamp>=?
            AND (? IS NULL OR work=?) ORDER BY rowid DESC""", (int(time.time()) - 30*86400, work, work)) if db else ()
        return dict(candidates=[item for row in rows if (item := candidate(root.parent, project, row))])


def decide(root, project, key, choice, work=None):
    worklog.validate(project, work)
    with queue(root.parent, project) as db:
        row = db and db.execute("SELECT * FROM signals WHERE id=? AND status='pending'", (key,)).fetchone()
        if not row or (work is not None and row["work"] != work) or choice not in ("publish", "dismiss"):
            raise ValueError("Choose a current candidate in this project.")
        result = {}
        if choice == "publish":
            item = candidate(root.parent, project, row)
            if not item:
                raise ValueError("Cannot publish this candidate.")
            # Stable session filenames make a retry safe after a crash between writes.
            result = session_import.apply(root, dict(project=project, rows=[item]), [key])
        status = "published" if choice == "publish" else "dismissed"
        db.execute("UPDATE signals SET status=?,excerpt=NULL WHERE id=?", (status, key))
        return dict(status=status, **result)


def register(commands):
    p = commands.add_parser("distill", help="Review private session signals and summaries.")
    p.add_argument("--project", required=True, type=brain.component)
    p.add_argument("--work")
    options = p.add_mutually_exclusive_group()
    options.add_argument("--publish")
    options.add_argument("--dismiss")
    options.add_argument("--propose")
    options.add_argument("--purge", action="store_true")


def run(root, args):
    if root.resolve() != Path(__file__).resolve().parent / "Brain":
        raise ValueError("Use the installed workspace's Brain folder.")
    project, work = args.project, args.work
    if args.propose is not None:
        value = dict(added=propose(root.parent, project, work, args.propose))
    elif args.purge:
        if work is not None:
            value = dict(removed=forget(root.parent, project, work))
        else:
            with queue(root.parent, project) as db:
                value = dict(removed=db.execute("DELETE FROM signals").rowcount if db else 0)
    elif args.publish is not None or args.dismiss is not None:
        value = decide(root, project, args.publish or args.dismiss,
                       "publish" if args.publish is not None else "dismiss", work)
    else:
        value = review(root, project, work)
    print(json.dumps(value, ensure_ascii=False, indent=2))
