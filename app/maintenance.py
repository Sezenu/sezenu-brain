"""Offline project maintenance. No transcript access, model calls or canonical rewrites."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
import json
import re
import time

import automation
import autonomy
import brain
import continuity
import evidence
import lexical
import recall


def period(hour):
    return (datetime.now()-timedelta(hours=hour)).date().isoformat()


def tables(db):
    db.execute("CREATE TABLE IF NOT EXISTS nightly(id INTEGER PRIMARY KEY, cycle TEXT, report TEXT)")
    db.execute("""CREATE TABLE IF NOT EXISTS subjects(
                term TEXT, source TEXT, digest TEXT, PRIMARY KEY(term, source)) WITHOUT ROWID""")
    db.execute("""CREATE TABLE IF NOT EXISTS edges(
                source TEXT PRIMARY KEY, target TEXT, original TEXT, related TEXT)""")


def _status(db):
    rows = {key: json.loads(report) for key, report in db.execute(
        "SELECT id,report FROM nightly WHERE id IN (1,2)")}
    success = rows.get(1, {})
    if 2 in rows:
        return dict(rows[2], last_success=success or None)
    return success


def last(home, project):
    with autonomy.ledger(home, project) as db:
        tables(db)
        return _status(db)


def _defer(home, project, cycle, reason, force):
    pending = dict(status="deferred", pending_cycle=cycle, reason=reason,
                   recovery="python brain.py nightly --now --project=" + json.dumps(project, ensure_ascii=False))
    with autonomy.ledger(home, project) as db:
        tables(db)
        if not force and db.execute("SELECT 1 FROM nightly WHERE id=1 AND cycle=?", (cycle,)).fetchone():
            return _status(db)
        db.execute("INSERT OR REPLACE INTO nightly VALUES (2,?,?)", (cycle,json.dumps(pending)))
        return _status(db)


def due(root, project, *, force=False, hook=False):
    home = root.parent
    settings = automation.preferences(home, project)
    if not autonomy.active(home, project):
        return {"status":"paused"}
    cycle = period(settings["night_hour"])
    old = last(home, project)
    if not force and (old.get("cycle") == cycle or hook and old.get("pending_cycle") == cycle):
        return old
    continuity.prune(home, project)
    # Count names first. Reading a large project only to defer it used up every start.
    if hook and sum(1 for _ in brain.project_folder(root, project).glob("*.md")) > 700:
        return _defer(home, project, cycle, "Hook limit of 600 eligible notes exceeded.", force)
    started = time.monotonic()
    pool = recall.eligible_notes(brain, root, project, history=True)
    if len(pool) > 5000:
        return _defer(home, project, cycle, "Reduce the project to 5000 eligible notes or fewer before retrying.", force)
    if hook and len(pool) > 600:
        return _defer(home, project, cycle, "Hook limit of 600 eligible notes exceeded.", force)
    if hook and time.monotonic()-started > .55:
        return _defer(home, project, cycle, "Hook time limit reached while reading notes.", force)
    fingerprints, topics, by_id, seen = {}, {}, {}, {}
    duplicates, stale, conflicts = [], [], []
    known = set()
    for note in pool:
        known.update((note.title.casefold(), note.source.removesuffix(".md").casefold(),
                      note.source.split("/")[-1].removesuffix(".md").casefold()))
    dangling, postings = 0, defaultdict(list)
    for n in pool:
        if hook and time.monotonic()-started > .85:
            return _defer(home, project, cycle, "Hook time limit reached while indexing notes.", force)
        sid = recall.source_id(n.source)
        by_id[sid] = n
        fingerprints[sid] = autonomy.content_id(n)
        body = " ".join(n.body.split())
        content = autonomy.fingerprint(body)
        if content in seen:
            duplicates.append([seen[content], sid])
            continue
        seen[content] = sid
        if n.kind == "decision" and time.time()-n.created > 90*86400:
            stale.append(sid)
        for ref in re.findall(r"\[\[([^|\]#]+)", n.body[:65536]):
            dangling += ref.strip().casefold() not in known
        words = lexical.topic_terms(n.title+" "+n.body[:1024])
        topics[sid] = sorted(w for w in words if len(w) >= 4)[:48]
        for word in topics[sid]:
            postings[word].append(sid)
    edges = []
    for sid, words in topics.items():
        if hook and time.monotonic()-started > 1.15:
            return _defer(home, project, cycle, "Hook time limit reached while linking notes.", force)
        candidates = Counter(other for w in words if len(postings[w]) <= 30
                             for other in postings[w] if other != sid)
        for other, shared in candidates.most_common(4):
            if shared < 2:
                break
            left, right = by_id[sid], by_id[other]
            if (left.kind in ("decision","preference") and right.kind in ("decision","preference")
                    and evidence.negative(left.body[:1024]) != evidence.negative(right.body[:1024])):
                if sid < other:
                    conflicts.append([sid, other])
                continue
            if shared >= 3 and shared/max(len(words), len(topics[other])) >= .4:
                edges.append((sid, other, fingerprints[sid], fingerprints[other]))
                break
    report = continuity.report(home, project)
    result = dict(status="complete", cycle=cycle, finished=int(time.time()), sources=len(pool),
                  duplicates=len(duplicates), stale=len(stale), possible_conflicts=len(conflicts),
                  unresolved_links=dangling, inferred_links=len(edges),
                  open_tasks=sum(n.kind=="task" for n in pool), unfinished=len(report["gaps"]),
                  sessions=len(report["sessions"]), checks={k:v["event"] for k,v in report["hooks"].items()},
                  recall=autonomy.metrics(home, project))
    for key, pairs in (("similar",duplicates), ("opposed",conflicts)):
        result[key] = [[by_id[a].source,by_id[b].source] for a,b in pairs[:10]]
    result["aging"] = [by_id[a].source for a in stale[:10]]
    with autonomy.ledger(home, project) as db:
        tables(db)
        if not force and db.execute("SELECT 1 FROM nightly WHERE id=1 AND cycle=?", (cycle,)).fetchone() and not db.execute(
                "SELECT 1 FROM nightly WHERE id=2 AND cycle=?", (cycle,)).fetchone():
            return json.loads(db.execute("SELECT report FROM nightly WHERE id=1").fetchone()[0])
        db.execute("DELETE FROM subjects")
        db.execute("DELETE FROM edges")
        db.executemany("INSERT INTO subjects VALUES (?,?,?)",
                       ((autonomy.fingerprint(word),sid,fingerprints[sid]) for sid,words in topics.items() for word in words))
        db.executemany("INSERT INTO edges VALUES (?,?,?,?)", edges)
        db.execute("INSERT OR REPLACE INTO nightly VALUES (1,?,?)", (cycle,json.dumps(result)))
        db.execute("DELETE FROM nightly WHERE id=2")
    return result


def related(home, project, lead, pool, query):
    """Use only links whose two endpoints are still the same eligible notes."""
    if lexical.identifiers(query) or not lead:
        return None
    with autonomy.ledger(home, project) as db:
        tables(db)
        row = db.execute("SELECT * FROM edges WHERE source=?", (recall.source_id(lead.source),)).fetchone()
        if not row or row["original"] != autonomy.content_id(lead):
            return None
        matches = Counter()
        for word in sorted(lexical.topic_terms(query))[:48]:
            for item in db.execute("SELECT source FROM subjects WHERE term=? AND source=?",
                                   (autonomy.fingerprint(word), row["target"])):
                matches[item[0]] += 1
        if matches[row["target"]] < 2:
            return None
    return next((n for n in pool if recall.source_id(n.source)==row["target"]
                 and autonomy.content_id(n)==row["related"]),None)


def register(commands):
    p = commands.add_parser("nightly", help="Inspect or run local project maintenance.")
    p.add_argument("--project", type=brain.component, required=True)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--watch", action="store_true")
    group.add_argument("--status", action="store_true")
    group.add_argument("--now", action="store_true")


def run(root, args):
    while True:
        result = last(root.parent, args.project) if args.status else due(root, args.project, force=args.now)
        print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
        if not args.watch or result.get("status") == "paused":
            return
        time.sleep(900)
