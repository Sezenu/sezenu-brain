"""Opt-in local term index. Markdown is authoritative, even for a stale index."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile


def path_for(root):
    return root / ".sezenu-index.sqlite3"


def stamp(info):
    return f"{info.st_dev}:{info.st_ino}:{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}"


def build(root, brain):
    target = brain.check(path_for(root))
    if target.exists():
        if target.stat().st_nlink != 1:
            raise ValueError("Unexpected index link.")
        with closing(connect(target)) as db:
            if db.execute("pragma application_id").fetchone()[0] != 1398427202:
                raise ValueError("Unrecognized index file.")
    count = 0
    # A sibling takes the folder's Windows permissions. A private temporary folder would not.
    handle, name = tempfile.mkstemp(dir=root, prefix=".index-", suffix=".tmp")
    os.close(handle)
    path = Path(name)
    try:
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
                PRAGMA application_id=1398427202;
                PRAGMA user_version=6;
                CREATE TABLE files (source TEXT PRIMARY KEY, stamp TEXT);
                CREATE TABLE words (term TEXT, source TEXT, PRIMARY KEY(term,source)) WITHOUT ROWID;
            """)
            for record in brain.notes(root, root):
                source = record.source
                item = root / source
                before = stamp(item.lstat())
                note = brain.read_note(root, item)
                if not note or before != stamp(item.lstat()):
                    raise ValueError("Notes changed during indexing. Try again.")
                db.execute("INSERT INTO files VALUES (?,?)", (source, before))
                # A replacement must always be read, or the note it replaced comes back as current.
                if note.kind in ("task", "completion", "decision") or note.body.startswith("Supersedes: [["):
                    db.execute("DELETE FROM files WHERE source=?", (source,))
                    continue
                import lexical
                words = set(brain.terms(note.title)) | set(brain.terms(note.body))
                words.update(lexical._tokens(note.title + " " + note.body))
                db.executemany("INSERT INTO words VALUES (?,?)", ((w, source) for w in words))
                count += 1
            db.commit()
        path.replace(target)
    finally:
        path.unlink(missing_ok=True)
    print(f"Indexed {count} notes. Rebuild after large edits to refresh the cache.")


def connect(path):
    db = sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    db.execute("pragma trusted_schema=OFF")
    return db


def candidates(root, query, raw=None):
    import brain
    path = path_for(root)
    try:
        if brain.blocked(path) or not path.is_file() or path.lstat().st_nlink != 1 or len(query) > 128:
            return None
        with closing(connect(path)) as db:
            if (db.execute("pragma application_id").fetchone()[0] != 1398427202 or
                    db.execute("pragma user_version").fetchone()[0] != 6):
                return None
            known = dict(db.execute("SELECT source,stamp FROM files"))
            terms = set(query)
            if raw:
                import lexical
                # A date in words is written another way in the notes.
                if (root / "glossary.json").exists() or len(raw) > 1500 or any(form.search(lexical._fold(raw)) for form in lexical.spoken_dates()):
                    return None
                freq = {row[0]: 1 for row in db.execute("SELECT DISTINCT term FROM words")}
                terms.update(lexical._matches(set(lexical._tokens(raw)), freq))
            hits = {row[0] for term in terms
                    for row in db.execute("SELECT source FROM words WHERE term=?", (term,))}
        return lambda item: (item.relative_to(root).as_posix() in hits or
                             known.get(item.relative_to(root).as_posix()) != stamp(item.lstat()))
    except (OSError, sqlite3.Error, ValueError):
        return None
