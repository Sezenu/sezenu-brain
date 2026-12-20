"""Bounded automation for connected workspaces. No hidden provider or model calls."""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import time
import unicodedata

import automation
import brain
import continuity
import recall
import worklog


def active(home, project):
    from integrations import recall_mode
    return (automation.preferences(home, project)["autonomy"] == "autonomous"
            and recall_mode(home, project) in ("balanced", "thorough"))


@contextmanager
def ledger(home, project):
    folder = automation.state(home)
    path = brain.check(folder / ("auto-" + automation.key(project) + ".sqlite3"))
    folder.mkdir(mode=0o700, exist_ok=True)
    if not path.exists():
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe automation store.")
    db = sqlite3.connect(path, timeout=.35)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS turns(
            work TEXT PRIMARY KEY, updated INTEGER, units INTEGER DEFAULT 0, turns INTEGER DEFAULT 0,
            cue INTEGER DEFAULT 0, query TEXT, snapshot TEXT, original INTEGER, outcome TEXT)""")
        db.execute("""CREATE TABLE IF NOT EXISTS fixes(
            query TEXT PRIMARY KEY, source TEXT, content TEXT, stamp INTEGER)""")
        db.execute("CREATE TABLE IF NOT EXISTS misses(query TEXT PRIMARY KEY, stamp INTEGER, attempts INTEGER)")
        db.execute("DELETE FROM misses WHERE stamp < ?",(time.time()-7*86400,))
        db.execute("CREATE TABLE IF NOT EXISTS counters(name TEXT PRIMARY KEY, total INTEGER)")
        db.execute("DELETE FROM turns WHERE updated < ?", (time.time()-7*86400,))
        db.execute("DELETE FROM fixes WHERE stamp < ?", (time.time()-30*86400,))
        yield db
        db.commit()
    finally:
        db.close()


def count(db, name):
    db.execute("INSERT INTO counters VALUES (?,1) ON CONFLICT(name) DO UPDATE SET total=total+1", (name,))


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()


def content_id(note):
    return fingerprint(json.dumps([note.kind, note.source, note.title, note.body], ensure_ascii=False))


def query_id(prompt):
    return fingerprint(" ".join(unicodedata.normalize("NFC", prompt).split()))


def reset(home, project, work, *, forget=False):
    with ledger(home, project) as db:
        if forget:
            db.execute("DELETE FROM turns WHERE work=?", (work,))
            if db.execute("SELECT 1 FROM sqlite_master WHERE name='requests'").fetchone():
                db.execute("UPDATE requests SET expires=1 WHERE parent=? AND expires>0", (work,))
        else:
            db.execute("UPDATE turns SET units=0,cue=0,turns=0 WHERE work=?", (work,))


def prepare(home, project, work, prompt, settings):
    """Reserve less space as injected bytes accumulate. Never estimate total client usage."""
    key = query_id(prompt)
    with ledger(home, project) as db:
        row = db.execute("SELECT * FROM turns WHERE work=?", (work,)).fetchone()
        fix = db.execute("SELECT source,content FROM fixes WHERE query=?", (key,)).fetchone()
        cap = max(128, min(4000, int(settings["prompt"])))
        ratio = (row["units"] if row else 0) / settings["context_budget"]
        if ratio >= .8:
            cap = max(128, int(cap * .65))
        elif ratio >= .55 or (len(prompt) < 35 and prompt.isascii() and "?" not in prompt):
            cap = max(128, int(cap * .85))
        cue = bool(row and ratio >= .8 and not row["cue"])
        miss = db.execute("SELECT attempts FROM misses WHERE query=?", (key,)).fetchone()
        hint = dict(fix) if fix else {}
        if miss and not fix:
            hint["attempts"] = miss[0]
        return cap, hint, cue


def safe_record(*args, **kwargs):
    try:
        record(*args, **kwargs)
    except (ValueError, OSError, sqlite3.Error):
        pass


def record(home, project, work, context, *, prompt=None, stats=None, ticket=False, cue=False):
    data = stats or {}
    now = int(time.time())
    with ledger(home, project) as db:
        db.execute("""INSERT INTO turns(work,updated,units) VALUES(?,?,?)
                    ON CONFLICT(work) DO UPDATE SET updated=excluded.updated,units=units+excluded.units""",
                   (work, now, (len(context.encode())+2)//3))
        if prompt is None:
            db.execute("UPDATE turns SET query=NULL, outcome=NULL WHERE work=?", (work,))
        if prompt is not None:
            usable = bool(context and any(x.startswith("[") for x in context.splitlines()))
            match = re.search(r'--ticket(?:", "| )([a-f0-9]{24})',context)
            outcome = "waiting-"+match[1] if ticket and match else ("direct" if usable else "silent")
            db.execute("""UPDATE turns SET turns=turns+1,cue=max(cue,?),query=?,original=?,outcome=?
                       WHERE work=?""", (int(cue), query_id(prompt), int(usable), outcome, work))
            count(db, "prompts")
            if ticket:
                count(db, "requested")
            if usable:
                count(db, "direct")
            if data.get("feedback_used"):
                count(db, "reused_corrections")


def search_result(home, project, work, result, hits, ticket):
    if not active(home, project):
        return
    with ledger(home, project) as db:
        changed = db.execute("""UPDATE turns SET units=units+?,outcome=CASE WHEN original=1 OR ? THEN
                'matched' ELSE 'empty' END WHERE work=? AND outcome=?""",
                ((len(result.encode())+2)//3, int(hits > 0), work, "waiting-"+ticket))
        if changed.rowcount:
            count(db, "completed")
            if not hits:
                count(db, "empty_searches")
            row = db.execute("SELECT query,outcome FROM turns WHERE work=?", (work,)).fetchone()
            if row["query"] and row["outcome"] == "empty":
                db.execute("""INSERT INTO misses VALUES(?,?,1) ON CONFLICT(query) DO UPDATE SET
                              attempts=attempts+1,stamp=excluded.stamp""",(row["query"],int(time.time())))
                db.execute("DELETE FROM misses WHERE rowid IN (SELECT rowid FROM misses ORDER BY stamp DESC LIMIT -1 OFFSET 500)")
            elif row["query"]:
                db.execute("DELETE FROM misses WHERE query=?", (row["query"],))


def feedback(root, project, work, outcome, source):
    home = root.parent
    worklog.validate(project, work)
    if (not active(home, project) or not work or worklog.muted(home, work)
            or not any(r["work_id"] == work and not r["ended"] for r in continuity.report(home, project)["sessions"])):
        raise ValueError("Use an active, unmuted project work ID.")
    if bool(source) != (outcome == "corrected"):
        raise ValueError("Only corrected feedback requires --source.")
    if source:
        eligible = recall.eligible_notes(brain,root,project,history=True)
        if source.startswith("Library/"):
            eligible.extend(brain.library_notes(root,project,source=source))
        note = next((n for n in eligible
                     if n.source == source), None)
        if not note:
            raise ValueError("Check the current project source.")
    with ledger(home, project) as db:
        row = db.execute("SELECT query,outcome,updated FROM turns WHERE work=?", (work,)).fetchone()
        if (not row or not row["query"] or row["outcome"] not in ("direct", "silent", "matched", "empty")
                or time.time()-row["updated"] > 3600):
            raise ValueError("No recent unrated lookup. Complete any pending English search first.")
        if source:
            db.execute("INSERT OR REPLACE INTO fixes VALUES (?,?,?,?)",
                       (row["query"], recall.source_id(source), content_id(note), int(time.time())))
            db.execute("DELETE FROM fixes WHERE rowid IN (SELECT rowid FROM fixes ORDER BY rowid DESC LIMIT -1 OFFSET 500)")
        if outcome in ("corrected","useful"):
            db.execute("DELETE FROM misses WHERE query=?", (row["query"],))
        elif outcome == "wrong":
            db.execute("INSERT OR REPLACE INTO misses VALUES(?,?,1)", (row["query"],int(time.time())))
            db.execute("DELETE FROM fixes WHERE query=?", (row["query"],))
        db.execute("UPDATE turns SET outcome=?,query=NULL WHERE work=?", (outcome, work))
        count(db, outcome)
    return {"outcome": outcome}


def metrics(home, project):
    with ledger(home, project) as db:
        totals = dict(db.execute("SELECT name,total FROM counters"))
        total = sum(totals.get(k, 0) for k in ("useful", "wrong", "corrected"))
        return dict(totals=totals, rated=total, useful_fraction=totals.get("useful", 0)/total if total else None,
                    active_corrections=db.execute("SELECT count(*) FROM fixes").fetchone()[0])


def enqueue(root, project, work, source):
    if not work or not active(root.parent, project) or worklog.muted(root.parent, work):
        return
    import memory_review
    return memory_review.enqueue(root, project, work, source)


def register(commands):
    parser = commands.add_parser("autonomy", help="Inspect automation or rate the last completed project lookup.")
    parser.add_argument("--project", type=brain.component, required=True)
    parser.add_argument("--feedback", choices=("useful", "wrong", "corrected"))
    parser.add_argument("--work-id")
    parser.add_argument("--source")


def run(root, args):
    project = args.project
    if args.feedback:
        result = feedback(root, project, args.work_id, args.feedback, args.source)
    else:
        import memory_review
        settings = automation.preferences(root.parent, project)
        result = dict(profile=settings["autonomy"], enabled=active(root.parent, project),
                      learning=settings["learning"] is True, save_retry=settings["save_retry"] is True,
                      recall=metrics(root.parent, project), reviews=memory_review.summary(root, project),
                      unresolved=len(continuity.report(root.parent, project)["gaps"]))
    print(json.dumps(result, ensure_ascii=False, indent=2))

def reviewer_hint(root, project, work, role="", child_id=None, client=None, task=None):
    """Delegate through the connected host only. Never start a provider in a hook."""
    import memory_review
    queue = memory_review.summary(root, project)
    if not queue["enabled"]:
        return ""
    if child_id:
        if not queue["pending"] or not queue["remaining"]:
            return ""
        if role not in ("reviewer", "memory-reviewer", "memory_reviewer", "astra_reviewer"):
            return ""
        with ledger(root.parent, project) as db:
            if not db.execute("SELECT 1 FROM sqlite_master WHERE name='requests'").fetchone():
                return ""
            reservation = db.execute("SELECT item FROM requests WHERE parent=? AND expires>? ORDER BY rowid DESC LIMIT 1",
                                     (work, time.time())).fetchone()
            if not reservation or not isinstance(task, str) or not re.search(r"(?<![\w-])" + re.escape(reservation[0]) + r"(?![\w-])",task):
                return ""
            item = reservation[0]
            db.execute("UPDATE requests SET expires=0 WHERE item=?", (item,))
        reviewer = worklog.session(project, client, "review:" + work + ":" + child_id)
        if not reviewer:
            return ""
        with continuity.ledger(root.parent) as db:
            continuity.touch(db, project, reviewer, client)
        grant = memory_review.grant(root, project, reviewer, item)
        return ("Only if assigned independent memory review, run memory-review claim --project="
                + json.dumps(project) + " --id " + item + " --reviewer " + reviewer + " --grant=" + grant + " . Verify evidence. Never delegate again.")
    if queue["pending"] and queue["remaining"]:
        return ("Pending memory review. If delegated review is permitted, assign ONE independent reviewer (role reviewer or memory-reviewer) and include the item ID in its task. "
                "Use its own work ID for memory-review claim. Never approve your own work or recurse.")
    return ""


def opening(root, project, work, *, allow_review=True):
    import maintenance
    import memory_review
    lines = []
    summary = continuity.report(root.parent, project)
    gaps = summary["gaps"]
    if gaps:
        lines.append(f"{len(gaps)} unresolved edit windows. Check continuity --project={json.dumps(project)}. Never invent progress.")
    mine = next((r for r in summary["sessions"] if r["work_id"] == work), None)
    if mine and mine["source"]:
        lines.append("Resume this thread with continuity --resume " + work + " --project=" + json.dumps(project))
    queue = memory_review.summary(root, project)
    if queue["returned"] or queue["escalated"]:
        lines.append("Review memory-review status before relying on returned notes. Escalate protected changes to the owner.")
    if allow_review and queue["pending"] and queue["remaining"]:
        item = reserve(root, project, work, own=False)
        if item:
            grant = memory_review.grant(root, project, work, item)
            lines.append("Independently review one earlier session. Use the project CLI prefix (or python brain.py here) and append memory-review claim --project="
                         +json.dumps(project)+" --id "+item+" --reviewer "+work+" --grant="+grant+" . Never re-delegate this claim.")
    lines.append("Autonomous. Record verified results with this work ID. For a missed lookup found manually, "
                 "use autonomy --feedback corrected --source SOURCE with the same project and work ID.")
    try:
        report = maintenance.due(root, project, hook=True)
    except (OSError, ValueError, sqlite3.Error):
        lines.append("Local maintenance unavailable. Check autonomy status.")
        return lines
    if report.get("status") == "deferred":
        lines.append("Maintenance deferred. Run nightly --now for this project outside the hook.")
    return lines


def reserve(root, project, work, *, own):
    """Request one independent review per item, within the same daily dispatch cap."""
    import memory_review
    queue = memory_review.summary(root, project)
    if not queue["pending"] or not queue["remaining"]:
        return None
    with memory_review._queue(root, project) as queue_db:
        if queue_db is None:
            return None
        candidates = [r["id"] for r in queue_db.execute(
            "SELECT id,author FROM reviews WHERE status='pending' ORDER BY rowid LIMIT 100")
            if (r["author"] == work) == own and not worklog.muted(root.parent, r["author"])]
    if not candidates:
        return None
    import datetime
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    with ledger(root.parent, project) as db:
        db.execute("CREATE TABLE IF NOT EXISTS requests(item TEXT PRIMARY KEY, day TEXT, parent TEXT, expires INTEGER)")
        db.execute("DELETE FROM requests WHERE day<>?", (day,))
        if not own:
            for item in candidates:
                # A client with no assignment field cannot deliver the child grant.
                # Transfer its unused reservation once to a later independent session.
                if db.execute("""UPDATE requests SET parent=NULL, expires=0
                        WHERE item=? AND parent IS NOT NULL AND parent<>? AND expires>0
                        AND expires<=?""",
                              (item, work, int(time.time()))).rowcount:
                    return item
        if db.execute("SELECT count(*) FROM requests").fetchone()[0] >= automation.preferences(root.parent, project)["review_limit"]:
            return None
        for item in candidates:
            if db.execute("INSERT OR IGNORE INTO requests VALUES (?,?,?,?)", (item, day, work if own else None, int(time.time()) + 300)).rowcount:
                return item


def review_request(root, project, work):
    item = reserve(root, project, work, own=True)
    if not item:
        return None
    return {"decision":"block", "reason": "Sezenu review " + work + ". " + reviewer_hint(root,project,work)
            + " Use --id " + item + " for project " + json.dumps(project) +
            ". If unavailable, leave it queued. Do not repeat the initial task."}
