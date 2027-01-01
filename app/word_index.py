"""The words of the notes, kept between prompts so that only changed notes are read again.

Markdown stays authoritative. The index only says which notes to open. What is shown comes from the file as it is
at that moment, after the same privacy check as without an index. Any failure here means: read the notes instead.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import sys
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))  # Python leaves it out with -I.
import automation
import brain
import lexical
import recall

NAME = "words.sqlite3"
FORMAT = "1"
BATCH = 64      # notes that are read before the work so far is kept
NUMBER = -10    # a small number beside a word, "#lab" in span NUMBER - 4
YEAR = -1000    # a day that the note names, "@12-03" in span YEAR - 2026
UNUSED = "DELETE FROM vocabulary WHERE NOT EXISTS (SELECT 1 FROM words WHERE words.word=vocabulary.word)"


@dataclass
class Stored(brain.Note):
    """A note without its text. The body holds only what settles replacements and tasks."""
    row: int = 0
    stamp: str = ""
    shown: bool = False
    spans: str = "[]"


def path_for(home):
    return automation.state(home) / NAME


@contextmanager
def opened(home, root):
    """The index of this workspace, emptied first when a rule or the program changed."""
    import owner
    folder = automation.state(home)
    if not folder.is_dir():
        raise ValueError("No local state.")
    path = brain.check(path_for(home))
    if not path.exists():
        try:
            os.close(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        except FileExistsError:
            pass
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Unsafe word index.")
    key = owner.local_key(home)
    policy = recall._policy(key) if len(key) == 32 else ""
    if not policy:
        raise ValueError("The rules changed while this program ran.")
    code = b"".join(Path(module.__file__).read_bytes() for module in (brain, lexical)) + Path(__file__).read_bytes()
    policy += hashlib.sha256(code + json.dumps(lexical._groups(root)).encode()).hexdigest() + FORMAT
    db = sqlite3.connect(path, timeout=1, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA synchronous=OFF")  # Losing it costs one slow prompt.
        try:
            known = db.execute("SELECT value FROM about WHERE name='policy'").fetchone()
        except sqlite3.OperationalError as error:
            if "no such table" not in str(error):
                raise
            known = None
        if not known or known[0] != policy:
            db.execute("BEGIN IMMEDIATE")
            for table in ("about", "notes", "words", "vocabulary"):
                db.execute(f"DROP TABLE IF EXISTS {table}")
            db.execute("CREATE TABLE about(name TEXT PRIMARY KEY, value TEXT)")
            db.execute("""CREATE TABLE notes(id INTEGER PRIMARY KEY, folder TEXT, source TEXT UNIQUE, stamp TEXT, shown INTEGER,
                          title TEXT, kind TEXT, created REAL, task TEXT, said TEXT, aliases TEXT, lead TEXT, spans TEXT)""")
            db.execute("CREATE TABLE words(word TEXT, note INTEGER, span INTEGER, often INTEGER, PRIMARY KEY(word, note, span)) WITHOUT ROWID")
            db.execute("CREATE TABLE vocabulary(word TEXT PRIMARY KEY, tail TEXT) WITHOUT ROWID")
            db.execute("CREATE INDEX tails ON vocabulary(tail)")
            db.execute("INSERT INTO about VALUES('policy', ?)", (policy,))
            db.execute("COMMIT")
        yield Index(db, root)
    except sqlite3.DatabaseError as error:
        db.close()
        if any(sign in str(error) for sign in ("not a database", "malformed")):
            path.unlink(missing_ok=True)  # Nothing in it is worth keeping.
        raise
    finally:
        db.close()


def held(home, source):
    """How many rows name this note or its words. A damaged index counts as one."""
    path = brain.check(path_for(home))
    if not path.is_file():
        return 0
    with closing(sqlite3.connect(path, timeout=2)) as db:
        try:
            found = db.execute("SELECT count(*) FROM words WHERE note IN (SELECT id FROM notes WHERE source=?)", (source,)).fetchone()[0]
            return found + db.execute("SELECT count(*) FROM notes WHERE source=?", (source,)).fetchone()[0]
        except sqlite3.DatabaseError as error:
            return 0 if "no such table" in str(error) else 1


def drop(home, source):
    """Remove this note and every word that no other note holds, also from the free pages."""
    path = brain.check(path_for(home))
    try:
        with closing(sqlite3.connect(path, timeout=2, isolation_level=None)) as db:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM words WHERE note IN (SELECT id FROM notes WHERE source=?)", (source,))
            db.execute("DELETE FROM notes WHERE source=?", (source,))
            db.execute(UNUSED)
            db.execute("COMMIT")
            db.execute("VACUUM")
    except sqlite3.DatabaseError:
        path.unlink(missing_ok=True)  # The next prompt makes a new one.


def _listed(root, folder):
    """{source: (stamp, path)} of the Markdown files that brain.notes would read."""
    found, waiting, start = {}, [str(folder)], len(str(root)) + 1
    while waiting:
        with os.scandir(waiting.pop()) as listing:
            for entry in listing:
                if entry.name.startswith("."):
                    continue
                info = entry.stat(follow_symlinks=False)
                if brain.blocked(None, info):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    waiting.append(entry.path)
                elif entry.name.lower().endswith(".md"):
                    found[entry.path[start:].replace(os.sep, "/")] = (
                        f"{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}", entry.path)
    return found


def _lead(note):
    """The one line of a note that decides whether another note or a task is still current."""
    if note.kind == "task":
        if brain._CLOSED.match(note.body) or brain._CLOSED.search(note.properties):
            return "status: done"
        found = re.match(r"Status: (?:doing|waiting)\b", note.body)
    else:
        found = re.match(r"Supersedes: \[\[[^\]\n]+\]\]\n", note.body)
    return found[0] if found else ""


def _marks(note):
    """Days and small numbers, which are compared as such and not as words."""
    text = note.title + " " + note.body[:65536]
    for day in set(re.findall(r"(?<!\d)[12]\d{3}-\d{2}-\d{2}(?!\d)", text)):
        yield "@" + day[5:], YEAR - int(day[:4]), 1
    for word, numbers in lexical._numbers(text).items():
        for number in numbers:
            yield "#" + word, NUMBER - number, 1


class Index:
    BATCH = BATCH

    def __init__(self, db, root):
        self.db, self.root = db, root
        self.table = lexical._dictionary(root)
        self.reader = lexical.Reader(self.table)
        for (name,) in db.execute("SELECT DISTINCT folder FROM notes").fetchall():
            if not (root / name).is_dir():
                sources = [row[0] for row in db.execute("SELECT source FROM notes WHERE folder=?", (name,))]
                self._keep((), sources, name, "", {})

    def notes(self, folder, project, until=None, most=None):
        """The notes of one folder without their text, or None when the time was too short to read what changed."""
        if brain.blocked(folder) or not folder.is_dir():
            return []
        name = folder.relative_to(self.root).as_posix()
        listed = _listed(self.root, folder)
        known = dict(self.db.execute("SELECT source, stamp FROM notes WHERE folder=?", (name,)))
        changed = {source: row for source, row in listed.items() if known.get(source) != row[0]}
        gone = [source for source in known if source not in listed]
        if most is not None and len(changed) > most:
            raise ValueError("Too many new notes for the time of a session start.")
        if (changed or gone) and not self._renew(folder, name, project, changed, gone, until):
            return None
        rows = self.db.execute("""SELECT source, title, kind, created, lead, task, aliases, said, id, stamp, shown, spans
                                  FROM notes WHERE folder=? AND shown>=0""", (name,))
        return [Stored(source, title, kind, created, lead, task, search_aliases=tuple(json.loads(aliases)), said=said,
                       row=row, stamp=stamp, shown=bool(shown), spans=spans)
                for source, title, kind, created, lead, task, aliases, said, row, stamp, shown, spans in rows]

    def _renew(self, folder, name, project, changed, gone, until):
        paths = {path for _, path in changed.values()}
        batch, left = [], dict(changed)
        self._keep([], gone, name, project, changed)
        for note in brain.notes(self.root, folder, include=lambda path: str(path) in paths):
            if until is not None and time.monotonic() > until:
                self._keep(batch, (), name, project, changed)  # The next prompt gets further.
                return False
            batch.append(note)
            left.pop(note.source, None)
            if len(batch) == BATCH:
                self._keep(batch, (), name, project, changed)
                batch = []
        # The page that lists a project is no note. What could not be read is tried again next time.
        pages = [source for source in left if source.rsplit("/", 1)[-1][:-3] == source.split("/")[-2]]
        self._keep(batch, pages, name, project, changed, pages)
        return True

    def _keep(self, batch, gone, name, project, changed, pages=()):
        """Replace the rows of these notes. A withheld note leaves no title and no word."""
        if not batch and not gone:
            return
        passed = {id(note) for note in recall.screened(self.root, project, batch, part=True)} if batch else set()
        db = self.db
        db.execute("BEGIN IMMEDIATE")
        try:
            old = [row[0] for source in [*gone, *(note.source for note in batch)]
                   for row in db.execute("SELECT id FROM notes WHERE source=?", (source,))]
            for start in range(0, len(old), 500):
                part = old[start:start + 500]
                marks = ",".join("?" * len(part))
                db.execute(f"DELETE FROM words WHERE note IN ({marks})", part)
                db.execute(f"DELETE FROM notes WHERE id IN ({marks})", part)
            for source in pages:
                db.execute("INSERT INTO notes(folder, source, stamp, shown) VALUES(?,?,?,-1)", (name, source, changed[source][0]))
            for note in batch:
                shown = id(note) in passed
                rows, sizes = self.reader.digest(note) if shown else ((), ())
                row = db.execute("""INSERT INTO notes(folder, source, stamp, shown, title, kind, created, task, said, aliases, lead, spans)
                                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                                 (name, note.source, changed[note.source][0], shown, note.title if shown else "", note.kind, note.created,
                                  note.task_id, note.said, json.dumps(note.search_aliases if shown else ()), _lead(note), json.dumps(sizes))).lastrowid
                if shown:
                    rows = [*rows, *_marks(note)]
                    db.executemany("INSERT OR IGNORE INTO words VALUES(?,?,?,?)", ((word, row, span, often) for word, span, often in rows))
                    db.executemany("INSERT OR IGNORE INTO vocabulary VALUES(?,?)",
                                   {(word, word[-3:]) for word, _, _ in rows if len(word) >= 5 and word.isalpha()})
            if old:
                # A word that no note holds any more must not stay behind.
                db.execute(UNUSED)
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise

    def load(self, note):
        """The note as the file is now, or None if it is gone or may not be shown."""
        if not isinstance(note, Stored):
            return note
        path = self.root
        try:
            for part in note.source.split("/"):
                path = brain.check(path / part)
            real = brain.read_note(self.root, path)
        except (OSError, ValueError):
            return None
        if real is None or not recall._safe(real):
            return None
        real.body = brain.without_pictures(real.body)
        if not note.body:  # A replacement is named only to its own project.
            real.body = recall._REPLACES.sub("", real.body)
        real.title = note.title if note.title.endswith(real.title) else real.title
        return real

    def shelf(self, pool):
        return Shelf(self, pool)


class Shelf(lexical.Shelf):
    """The same questions as in memory, answered from the index. Notes that come with their text stay in memory."""

    def __init__(self, index, pool):
        super().__init__((), index.table)
        self.index, self.place, self.asked, self.loaded = index, {}, set(), {}
        for note in pool:
            if isinstance(note, Stored):
                self.place[note.row] = len(self.notes)
                self.add(note, (), None)
            else:
                self.add(note, *index.reader.digest(note))
        self._sorted()

    def _take(self, rows):
        """Add rows of the index for notes of this pool, and return their words."""
        new = {}
        for word, note, span, often in rows:
            if word not in self.asked and (place := self.place.get(note)) is not None:
                new.setdefault(word, []).append((place, span, often))
        for word, found in new.items():
            self.rows[word].extend(found)
        self.asked.update(new)
        return new

    def holds(self, word):
        return bool(self.places((word,)))

    def starting(self, start, limit):
        end = start[:-1] + chr(ord(start[-1]) + 1)
        rows = self.index.db.execute("SELECT word, note, span, often FROM words WHERE word>=? AND word<?", (start, end)).fetchall()
        self._take(rows)
        words = {row[0] for row in rows} & self.asked
        return [*super().starting(start, limit), *sorted(word for word in words if word.isalpha())]

    def edged(self, word, limit):
        end = word[:2] + chr(ord(word[2]) + 1)
        rows = self.index.db.execute("""SELECT word FROM vocabulary WHERE word>=? AND word<? AND length(word) BETWEEN ? AND ?
                                        UNION SELECT word FROM vocabulary WHERE tail=? AND length(word) BETWEEN ? AND ?""",
                                     (word[:3], end, len(word) - 1, len(word) + 1, word[-3:], len(word) - 1, len(word) + 1))
        return [*super().edged(word, limit), *(row[0] for row in rows)]

    def places(self, words):
        words = list(words)
        missing = [word for word in words if word not in self.asked]
        for start in range(0, len(missing), 500):
            part = missing[start:start + 500]
            self._take(self.index.db.execute(
                f"SELECT word, note, span, often FROM words WHERE word IN ({','.join('?' * len(part))})", part).fetchall())
        self.asked.update(missing)
        return {word: self.rows[word] for word in words if self.rows.get(word)}

    def spans(self, place):
        note = self.notes[place]
        return json.loads(note.spans) if isinstance(note, Stored) else super().spans(place)

    def numbers(self, place, wanted):
        if not isinstance(self.notes[place], Stored):
            return super().numbers(place, wanted)
        held = self.places(["#" + word for word in wanted])
        found = {word[1:]: {NUMBER - span for where, span, _ in rows if where == place} for word, rows in held.items()}
        return {word: numbers for word, numbers in found.items() if numbers}

    def years(self, month, day):
        """The years in which a note here names this day."""
        found = {YEAR - span for rows in self.places((f"@{month:02}-{day:02}",)).values() for _, span, _ in rows}
        written = re.compile(rf"(?<!\d)([12]\d{{3}})-{month:02}-{day:02}(?!\d)")
        for note in self.notes:
            if not isinstance(note, Stored):
                found.update(map(int, written.findall(note.title + " " + note.body[:65536])))
        return found

    def load(self, place):
        if place not in self.loaded:
            self.loaded[place] = self.index.load(self.notes[place])
        return self.loaded[place]

    def filled(self, rows):
        """The pool with the text of the shown notes and of those they link to, for the check of opposite decisions."""
        targets = {found[1].strip().replace("\\", "/").casefold().removesuffix(".md")
                   for _, note, _ in rows[:1] for found in list(re.finditer(r"\[\[([^\]\[\n|#]{1,256})", note.body[:65536]))[:8]}
        pool = []
        for place, note in enumerate(self.notes):
            if isinstance(note, Stored) and place not in self.loaded and targets:
                path = note.source.casefold().removesuffix(".md")
                if {path, path.rsplit("/", 1)[-1], note.title.casefold()} & targets:
                    self.load(place)
            pool.append(self.loaded.get(place) or note)
        return pool


def build(home):
    """Read every project ahead of the first prompt, after an update for example."""
    root = brain.open_vault(home / "Brain", False)
    with opened(home, root) as index:
        for folder in sorted((root / "Projects").iterdir()):
            if folder.is_dir() and not folder.name.startswith(".") and not brain.blocked(folder):
                index.notes(folder, folder.name)
        index.notes(root / "Owner", "Owner")


if __name__ == "__main__":
    build(Path(__file__).resolve().parent)
