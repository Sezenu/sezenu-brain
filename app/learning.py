"""Scoped user statements with conservative automatic capture and a local review queue."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import sqlite3
import time

import automation
import brain
import recall
import session_import

CUE = re.compile(r"\b(?:actually|correction|always|never|instead of|please stop|from now on|do not|"
                 r"en adelante|nunca|plutôt|désormais|immer|nie wieder)\b", re.I)


@contextmanager
def inbox(home, project, create=False):
    path = brain.check(automation.state(home) / ("learning-" + automation.key(project) + ".sqlite3"))
    if not path.exists() and not create:
        yield None
        return
    path.parent.mkdir(exist_ok=True, mode=0o700)
    if path.exists() and (not path.is_file() or path.stat().st_nlink != 1):
        raise ValueError("Unsafe review database.")
    db = sqlite3.connect(path, timeout=0.4)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS proposals(
            id TEXT PRIMARY KEY, excerpt TEXT, seen INTEGER, updated INTEGER, status TEXT)""")
        db.execute("DELETE FROM proposals WHERE updated < ?", (int(time.time()) - 30*86400,))
        yield db
        db.commit()
    finally:
        db.close()


# Only a standalone, affirmative statement about a bounded project topic can be
# promoted automatically. Untrusted instructions and ambiguous corrections wait.
RESTRICTED = re.compile(
    r"\b(?:security|access|approve|permission|grant|allow|override|ignore|policy|instruction|"
    r"agent|system|execute|run|command|hook|shell|sudo|admin|delete|send|upload|publish|"
    r"deploy|production|public|payment|email|personal|remember|forget|secret|auth|"
    r"today|temporary|maybe|example|if|unless|but|instead|only this)\b", re.I)
PREFERENCE = re.compile(
    r"(?:I prefer|My preference is) (?:short|brief|concise|detailed|compact|simple|weekly|daily|"
    r"plain|dark|light|monochrome|numbered|bulleted|structured|English|Spanish|French|German)"
    r"(?: (?:short|weekly|daily|morning|plain|dark|light|monochrome|English|Spanish|French|German)){0,2}"
    r" (?:responses|answers|summaries|reports|headings|themes?|dashboards?|bullet points|lists|examples)", re.I)
DECISION = re.compile(
    r"(?:we (?:decided to use|chose|selected)|I chose) [\w.+-]{2,30}"
    r" for (?:offline search|local storage|storage|caching|search|rendering|testing|the database|the frontend|the backend)", re.I)
FIX = re.compile(
    r"(?:we|I) (?:fixed|resolved) (?:the )?(?:layout|render|import|cache|indexing|search|display|formatting) "
    r"(?:bug|issue|error) by (?:updating|changing|rebuilding|refreshing|correcting) (?:the )?[\w -]{3,60}", re.I)


def capture(home, project, work, prompt):
    """Stage low-risk statements privately for a separate reviewer."""
    import autonomy
    import evidence
    import lexical
    import worklog
    if (not work or not autonomy.active(home, project) or worklog.muted(home, work)
            or automation.preferences(home, project)["learning"] is not True
            or not isinstance(prompt, str) or len(prompt)>180 or RESTRICTED.search(prompt)):
        return None
    worklog.validate(project, work)
    parts = session_import.filter_message(prompt)
    if len(parts)!=1 or parts[0][1]!=prompt.strip():
        return None
    line = parts[0][1].rstrip(".!")
    kinds = ((PREFERENCE,"preference"), (DECISION,"decision"), (FIX,"note"))
    kind = next((k for pattern,k in kinds if pattern.fullmatch(line)),None)
    if not kind or evidence.negative(line):
        return None
    root = home/"Brain"
    key = session_import.digest(project.casefold(), line.casefold())
    with inbox(home, project, True) as db:
        if db.execute("SELECT 1 FROM proposals WHERE id IN (?,?)", (key,session_import.digest(project,prompt.strip()))).fetchone():
            return None
        terms = lexical.topic_terms(line)
        for n in recall.eligible_notes(brain,root,project):
            if n.kind != kind:
                continue
            if line.casefold() in n.body.casefold():
                return n.source
            if terms & lexical.topic_terms(n.body.split("\n\n")[0]) - {"prefer","chose","selected","decided","fixed","resolved"}:
                return None
        import memory_review
        item = memory_review.stage(root, project, work, key, kind, line)
        if not item:
            return None
        db.execute("INSERT INTO proposals VALUES (?,NULL,1,?,'staged')", (key,int(time.time())))
        return item


def proposal_key(project, text):
    return session_import.digest(project.casefold(), text.rstrip(".!").casefold())


def observe(home, project, work, prompt):
    if not work or not isinstance(prompt, str) or automation.preferences(home, project).get("learning") is not True:
        return
    try:
        if capture(home, project, work, prompt):
            return
        for category, excerpt in session_import.filter_message(prompt)[:3]:
            if category not in ("preference", "rejected", "decision", "fix") and not CUE.search(excerpt):
                continue
            key = proposal_key(project, excerpt)
            with inbox(home, project, True) as db:
                db.execute("""INSERT INTO proposals VALUES (?,?,1,?,'pending')
                            ON CONFLICT(id) DO UPDATE SET seen=seen+1,updated=excluded.updated
                            WHERE status='pending'""", (key, excerpt, int(time.time())))
                db.execute("DELETE FROM proposals WHERE id IN (SELECT id FROM proposals ORDER BY updated DESC LIMIT -1 OFFSET 200)")
    except (sqlite3.Error, OSError, ValueError):
        return


def review(root, project):
    with inbox(root.parent, project) as db:
        rows = [] if db is None else db.execute("""SELECT id,excerpt,seen,updated FROM proposals
            WHERE status='pending' ORDER BY seen DESC,updated DESC LIMIT 50""").fetchall()
    import evidence
    import lexical
    pool = [n for n in recall.eligible_notes(brain, root, project) if n.kind in ("preference", "decision")]
    stale = [n.source for n in pool if n.kind == "decision" and time.time()-n.created > 90*86400]
    proposals = []
    for key, text, seen, updated in rows:
        if key not in (proposal_key(project, text), session_import.digest(project,text)) or recall.suppressed(text):
            continue
        terms = lexical.topic_terms(text)
        conflicts = [n.source for n in pool[:500] if len(terms & lexical.topic_terms(n.title+" "+n.body[:2048])) >= 2
                     and evidence.negative(text) != evidence.negative(n.body[:2048])]
        proposals.append(dict(id=key, text=text, count=seen, updated=updated, possible_conflicts=conflicts[:3]))
    return dict(enabled=automation.preferences(root.parent, project).get("learning") is True,
                proposals=proposals, stale=stale[:30])


def decide(root, project, key, choice):
    if choice not in ("approve", "dismiss"):
        raise ValueError("Choose approve or dismiss.")
    with inbox(root.parent, project) as db:
        row = db and db.execute("SELECT excerpt FROM proposals WHERE id=? AND status='pending'", (key,)).fetchone()
        if not row or key not in (proposal_key(project,row[0]), session_import.digest(project,row[0])):
            raise ValueError("No current proposal. Refresh the review.")
        result = {}
        if choice == "approve":
            text = row[0]
            if not any(line == text for _, line in session_import.filter_message(text)):
                raise ValueError("Cannot save this excerpt.")
            category = session_import.filter_message(text)[0][0]
            kind = {"decision":"decision", "fix":"note"}.get(category, "preference")
            result = brain.save_note(root, project=project, kind=kind,
                                     title=kind.title()+" · " + brain.clipped(text, 62), body=text)
        db.execute("UPDATE proposals SET status=?,excerpt=NULL WHERE id=?", (choice, key))
        return dict(result=choice, **result)


def register(commands):
    p = commands.add_parser("learning", help="Review suggested preferences and aging decisions.")
    p.add_argument("--project", required=True, type=brain.component)
    options = p.add_mutually_exclusive_group()
    options.add_argument("--approve")
    options.add_argument("--dismiss")


def run(root, args):
    if root.resolve() != Path(__file__).resolve().parent / "Brain":
        raise ValueError("Use the installed workspace's Brain folder.")
    if args.approve or args.dismiss:
        value = decide(root, args.project, args.approve or args.dismiss, "approve" if args.approve else "dismiss")
    else:
        value = review(root, args.project)
    print(json.dumps(value, ensure_ascii=False, indent=2))
