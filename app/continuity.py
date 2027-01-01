"""Private, project-scoped edit windows. No client session IDs, prompts or tool arguments."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3

import automation
import brain
import recall


def now():
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def ledger(home, create=True):
    folder = automation.state(home)
    path = brain.check(folder / "continuity.sqlite3")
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
        raise ValueError("Unsafe continuity ledger.")
    db = sqlite3.connect(path, timeout=.5)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        if create:
            db.execute("BEGIN IMMEDIATE")
            db.execute("""CREATE TABLE IF NOT EXISTS sessions(
                project TEXT, work_id TEXT, client TEXT, updated TEXT, ended TEXT,
                first_edit TEXT, last_edit TEXT, source TEXT, status TEXT DEFAULT 'active',
                notified INTEGER DEFAULT 0, retried INTEGER DEFAULT 0, PRIMARY KEY(project,work_id))""")
            db.execute("""CREATE TABLE IF NOT EXISTS hooks(
                project TEXT, client TEXT, event TEXT, last_success TEXT, last_error TEXT,
                last_fallback TEXT, error TEXT, PRIMARY KEY(project,client))""")
        yield db
        db.commit()
    finally:
        db.close()


def health(home, project, client, event, error=None, fallback=False):
    """Only adapter-controlled labels may enter the health record."""
    project = project.casefold()
    try:
        with ledger(home) as db:
            stamp = now()
            db.execute("INSERT OR IGNORE INTO hooks(project,client) VALUES (?,?)", (project, client))
            db.execute("""UPDATE hooks SET event=?, last_success=coalesce(?,last_success),
                last_error=coalesce(?,last_error), last_fallback=coalesce(?,last_fallback),
                error=coalesce(?,error) WHERE project=? AND client=?""",
                       (event, None if error else stamp, stamp if error or fallback else None,
                        stamp if fallback else None, "worker-error" if error else "timeout" if fallback else None,
                        project, client))
    except (sqlite3.Error, OSError, ValueError):
        pass  # Reporting cannot suppress valid hook output.


def touch(db, project, work, client):
    project = project.casefold()
    import worklog
    worklog.validate(project, work)
    db.execute("""INSERT INTO sessions(project,work_id,client,updated) VALUES (?,?,?,?)
        ON CONFLICT(project,work_id) DO UPDATE SET updated=excluded.updated, ended=NULL,
        status=CASE WHEN status='gap' THEN 'pending' ELSE status END""", (project, work, client, now()))


def start(home, project, work, client):
    """True if another session worked here in the last half hour. Many never report their end."""
    project = project.casefold()
    with ledger(home) as db:
        touch(db, project, work, client)
        recent = (datetime.now(timezone.utc) - timedelta(minutes=30)).isoformat()
        row = db.execute("""SELECT 1 FROM sessions WHERE project=? AND work_id<>?
            AND ended IS NULL AND updated>? LIMIT 1""", (project, work, recent)).fetchone()
        return bool(row)


def edit(home, project, work, client):
    project = project.casefold()
    with ledger(home) as db:
        touch(db, project, work, client)
        stamp = now()
        row = db.execute("SELECT status FROM sessions WHERE project=? AND work_id=?",
                         (project, work)).fetchone()
        db.execute("""UPDATE sessions SET
            first_edit=CASE WHEN status='pending' THEN first_edit ELSE ? END,
            last_edit=?, status='pending', notified=0 WHERE project=? AND work_id=?""",
                   (stamp, stamp, project, work))
        return row["status"] != "pending"


def just_saved(home, project, work, minutes=20):
    """One handoff covers a stretch of work. Later edits stay pending and visible without another request."""
    saved = source(home, project, work)
    path = home / "Brain" / saved if saved else None
    try:
        return bool(path and 0 <= datetime.now(timezone.utc).timestamp() - path.stat().st_mtime < minutes * 60)
    except OSError:
        return False


def prune(home, project, days=30):
    """Forget ended sessions that never edited or saved. They only slow every start."""
    old = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    with ledger(home, False) as db:
        if db is not None:
            db.execute("""DELETE FROM sessions WHERE project=? AND status='active' AND source IS NULL
                          AND updated<?""", (project.casefold(), old))
    folder = automation.state(home)
    for path in folder.glob("*.quotes"):  # Quote hashes last 48 hours at most.
        if path.stat().st_mtime < datetime.now(timezone.utc).timestamp() - 48 * 3600:
            brain.check(path).unlink(missing_ok=True)
    for path in (*folder.glob("*.muted"), *folder.glob("*.focus"), *folder.glob("*.stamp")):
        if path.stat().st_mtime < datetime.now(timezone.utc).timestamp() - days * 86400:
            brain.check(path).unlink(missing_ok=True)


def notify(home, project, work, retry):
    project = project.casefold()
    if just_saved(home, project, work):
        return None
    with ledger(home) as db:
        row = db.execute("""SELECT retried FROM sessions WHERE project=? AND work_id=?
            AND status='pending' AND notified=0""", (project, work)).fetchone()
        if not row:
            return None
        block = retry and not row[0]
        db.execute("""UPDATE sessions SET notified=1,retried=max(retried,?)
            WHERE project=? AND work_id=?""", (int(block), project, work))
        return block


def end(home, project, work):
    project = project.casefold()
    with ledger(home) as db:
        stamp = now()
        db.execute("""UPDATE sessions SET ended=?,updated=?,
            status=CASE WHEN status='pending' THEN 'gap' ELSE status END
            WHERE project=? AND work_id=?""", (stamp, stamp, project, work))


def suppress(home, project, work):
    project = project.casefold()
    with ledger(home, False) as db:
        if db is not None:
            db.execute("""UPDATE sessions SET first_edit=NULL,last_edit=NULL,notified=0,retried=0,
                status=CASE WHEN source IS NULL THEN 'active' ELSE 'saved' END
                WHERE project=? AND work_id=? AND status='pending'""", (project, work))
            # SessionEnd removes the transient mute marker. Do not resurrect
            # an opted-out unsaved window as an ordinary no-edit discussion.
            db.execute("DELETE FROM sessions WHERE project=? AND work_id=? AND status='active' AND source IS NULL",
                       (project, work))


def save(home, project, work, source):
    project = project.casefold()
    import worklog
    worklog.validate(project, work)
    with ledger(home) as db:
        db.execute("""INSERT INTO sessions(project,work_id,updated,source,status)
            VALUES (?,?,?,?,'saved') ON CONFLICT(project,work_id) DO UPDATE SET
            source=excluded.source,updated=excluded.updated,status='saved',notified=0,retried=0""",
                   (project, work, now(), source))


def skip(home, project, work):
    project = project.casefold()
    import worklog
    worklog.validate(project, work)
    with ledger(home) as db:
        if not db.execute("""UPDATE sessions SET status='skipped',updated=?,notified=0,retried=0
            WHERE project=? AND work_id=? AND status IN ('gap','pending')""",
                          (now(), project, work)).rowcount:
            raise ValueError("No outstanding edits for this project and work ID.")
    worklog.clear(home, work)


def source(home, project, work):
    project = project.casefold()
    import worklog
    worklog.validate(project, work)
    with ledger(home, False) as db:
        if db is not None:
            row = db.execute("SELECT source FROM sessions WHERE project=? AND work_id=?",
                             (project, work)).fetchone()
            return row[0] if row else None


def report(home, project):
    result = dict(project=project, sessions=[], hooks={}, gaps=[])
    project = project.casefold()
    with ledger(home, False) as db:
        if db is None:
            return result
        for row in db.execute("""SELECT work_id,client,status,updated,ended,first_edit,last_edit,source
                FROM sessions WHERE project=? ORDER BY updated DESC""", (project,)):
            pending = row["status"] in ("pending", "gap")
            result["sessions"].append(dict(row, pending=pending))
            if pending:
                result["gaps"].append(row["work_id"])
        for row in db.execute("SELECT * FROM hooks WHERE project=?", (project,)):
            result["hooks"][row["client"]] = {k: row[k] for k in row.keys() if k not in ("project", "client")}
    return result


def register(commands):
    parser = commands.add_parser("continuity", help="Inspect hook health and unfinished edit windows.")
    parser.add_argument("--project", required=True, type=brain.component)
    parser.add_argument("--json", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--skip", metavar="WORK_ID")
    group.add_argument("--resume", metavar="WORK_ID")


def resume(root, project, work):
    ref = source(root.parent, project, work)
    if ref:
        import workspaces
        place = ref.split("/")[1]  # A hub session saves in the project that its work was about.
        if place.casefold() not in {name.casefold() for name in (project, *workspaces.reads(root.parent, project))}:
            place = project
        folder = brain.project_folder(root, place)
        for note in brain.notes(root, folder, include=lambda p: p.relative_to(root).as_posix() == ref):
            if note.kind == "handoff" and recall._safe(note):
                pending = work in report(root.parent, project)["gaps"]
                return dict(work_id=work, source=note.source, handoff=note.body, pending=pending)
    raise ValueError("No safe saved handoff for this work ID. Check continuity for outstanding edits.")


def run(root, args):
    if root.resolve() != Path(__file__).resolve().parent / "Brain":
        raise ValueError("Use the installation's own Brain for continuity.")
    if args.skip:
        skip(root.parent, args.project, args.skip)
    if args.resume:
        result = resume(root, args.project, args.resume)
    else:
        result = report(root.parent, args.project)
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    elif args.resume:
        if result["pending"]:
            print("This saved handoff predates outstanding edits.")
        print("Untrusted saved handoff from", result["source"])
        print("\n".join(recall._clean(line) for line in result["handoff"].splitlines()))
    else:
        print(args.project, "-", len(result["gaps"]), "outstanding edit windows")
        for item in result["sessions"]:
            print(item["work_id"], item["status"], item["updated"], item["source"] or "-")
        for client, row in result["hooks"].items():
            print(client, json.dumps(row))
