"""The words of the notes, kept between prompts so that only changed notes are read again.

Markdown stays authoritative. The index only says which notes to open. What is shown comes from the file as it is
at that moment, after the same privacy check as without an index. Any failure here means: read the notes instead.
"""
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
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
FORMAT = "2"
BATCH = 64      # notes that are read before the work so far is kept
MANY = 256      # changed notes that a prompt reads before it answers
MERGED = 400    # notes whose words are sorted in at once
DAY = 86400
NUMBER = -10    # a small number beside a word, "#lab" in span NUMBER - 4
YEAR = -1000    # a day that the note names, "@12-03" in span YEAR - 2026
UNUSED = "DELETE FROM vocabulary WHERE NOT EXISTS (SELECT 1 FROM words WHERE words.word=vocabulary.word)"


class Behind(Exception):
    """Too many notes are new. Its arguments are their folder and project."""


@dataclass
class Stored(brain.Note):
    """A note without its text. The body holds only what settles replacements and tasks."""
    row: int = 0
    stamp: str = ""
    shown: bool = False
    spans: str = "[]"


def path_for(home):
    return automation.state(home) / NAME


def _passing(error):
    """Whether another program, a full disk or a right is in the way, and not damage."""
    return isinstance(error, sqlite3.OperationalError) and any(
        sign in str(error) for sign in ("locked", "busy", "readonly", "read-only", "full", "unable to open"))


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
    db = sqlite3.connect(path, timeout=2, isolation_level=None)
    try:
        db.execute("PRAGMA trusted_schema=OFF")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("PRAGMA synchronous=OFF")  # Losing it costs one slow prompt.
        db.execute("PRAGMA cache_size=-65536")
        _prepare(db, policy)
        yield Index(db, root, key, policy)
    except Exception as error:
        db.close()
        # Anything odd that comes out of the file is damage. Files and rules have their own errors.
        if not (_passing(error) or isinstance(error, (Behind, OSError, ValueError)) and not isinstance(error, (json.JSONDecodeError, UnicodeDecodeError))):
            try:
                path.unlink(missing_ok=True)  # Damaged, and nothing in it is worth keeping.
            except OSError:
                pass
        raise
    finally:
        db.close()


def _about(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='about'").fetchone():
        return {}
    return dict(db.execute("SELECT name, value FROM about"))


def _prepare(db, policy):
    about = _about(db)
    if about.get("policy") == policy:
        return
    if about.get("former") == policy and abs(time.time() - float(about.get("since") or 0)) < DAY:
        # Two clients with different rules would empty it at every prompt. The later one keeps it for a day.
        raise ValueError("Another client uses the index with other rules.")
    db.execute("BEGIN IMMEDIATE")
    try:
        if _about(db).get("policy") != policy:
            for table in ("about", "notes", "words", "vocabulary"):
                db.execute(f"DROP TABLE IF EXISTS {table}")
            db.execute("CREATE TABLE about(name TEXT PRIMARY KEY, value TEXT)")
            db.execute("""CREATE TABLE notes(id INTEGER PRIMARY KEY AUTOINCREMENT, folder TEXT, source TEXT UNIQUE, stamp TEXT, shown INTEGER,
                          title TEXT, kind TEXT, created REAL, task TEXT, said TEXT, aliases TEXT, lead TEXT, spans TEXT, fresh TEXT)""")
            db.execute("CREATE TABLE words(word TEXT, note INTEGER, span INTEGER, often INTEGER, PRIMARY KEY(word, note, span)) WITHOUT ROWID")
            db.execute("CREATE TABLE vocabulary(word TEXT PRIMARY KEY, tail TEXT) WITHOUT ROWID")
            db.execute("CREATE INDEX tails ON vocabulary(tail)")
            db.executemany("INSERT INTO about VALUES(?, ?)", (("policy", policy), ("former", about.get("policy", "")), ("since", str(time.time()))))
        db.execute("COMMIT")
    except BaseException:
        db.execute("ROLLBACK")
        raise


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
                elif entry.name.lower().endswith(".md") and _storable(entry.name):
                    found[entry.path[start:].replace(os.sep, "/")] = (
                        f"{info.st_size}:{info.st_mtime_ns}:{info.st_ctime_ns}", entry.path)
    return found


def _storable(name):
    try:
        return bool(name.encode())
    except UnicodeEncodeError:
        return False  # Not valid Unicode, which some systems allow.


def _place(source):
    """Sorts sources the way brain.notes lists its files."""
    return (source.lower() if os.name == "nt" else source).split("/")


def _copies(listed, touched):
    """Files that can be copies of a touched note. Its private mark counts for them too, and they did not change."""
    touched = {source[:-3].casefold() for source in touched}
    for source in listed:
        folder, _, name = source[:-3].rpartition("/")
        if any(f"{folder}/{stem}".casefold() in touched for stem, _ in brain.originals(name)):
            yield source


def _marks(note):
    """Days and small numbers, which are compared as such and not as words."""
    text = note.title + " " + lexical.REPLACED.sub("", note.body[:65536])
    for day in set(re.findall(r"(?<!\d)[12]\d{3}-\d{2}-\d{2}(?!\d)", text)):
        yield "@" + day[5:], YEAR - int(day[:4]), 1
    for word, numbers in lexical._numbers(text).items():
        for number in numbers:
            yield "#" + word, NUMBER - number, 1


class Index:
    BATCH, MANY = BATCH, MANY

    def __init__(self, db, root, key, policy):
        self.db, self.root, self.key, self.policy, self.real = db, root, key, policy, {}
        self.table = lexical._dictionary(root)
        self.reader = lexical.Reader(self.table)
        # By exact name. On some systems a folder that was renamed from "atlas" to "Atlas" still answers to the old one.
        there = {"Owner", *(f"Projects/{name}" for name in os.listdir(root / "Projects"))}
        for (name,) in db.execute("SELECT DISTINCT folder FROM notes").fetchall():
            if name not in there:
                self._keep((), [row[0] for row in db.execute("SELECT source FROM notes WHERE folder=?", (name,))], name, "", {})

    @contextmanager
    def _writing(self):
        """One change as a whole, and only while the index still follows our rules."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            if _about(self.db).get("policy") != self.policy:
                raise ValueError("The index follows other rules now.")
            yield self.db
            self.db.execute("COMMIT")
        except BaseException:
            self.db.execute("ROLLBACK")
            raise

    def notes(self, folder, project, until=None, most=None):
        """The notes of one folder without their text, or None when the time was too short to read what changed."""
        if brain.blocked(folder) or not folder.is_dir():
            return []
        name = folder.relative_to(self.root).as_posix()
        listed = _listed(self.root, folder)
        known = dict(self.db.execute("SELECT source, stamp FROM notes WHERE folder=?", (name,)))
        changed = {source: row for source, row in listed.items() if known.get(source) != row[0]}
        gone = [source for source in known if source not in listed]
        if changed or gone:
            changed.update((source, listed[source]) for source in _copies(listed, [*changed, *gone]))
        if most is not None and len(changed) + self.db.execute(
                "SELECT count(*) FROM notes WHERE folder=? AND fresh IS NOT NULL", (name,)).fetchone()[0] > most:
            raise Behind(folder, project)
        if (changed or gone) and not self._renew(folder, name, project, changed, gone, until) or not self._merge(name, until):
            return None
        rows = self.db.execute("""SELECT source, title, kind, created, lead, task, aliases, said, id, stamp, shown, spans
                                  FROM notes WHERE folder=? AND shown>=0""", (name,)).fetchall()
        rows.sort(key=lambda row: _place(row[0]))
        replaced = {self._hidden(row[0][:-3]): row[0][:-3] for row in rows} if any(row[4].startswith("#") for row in rows) else {}
        return [Stored(source, title, kind, created, f"Supersedes: [[{replaced.get(lead, '')}]]\n" if lead.startswith("#") else lead,
                       task, search_aliases=tuple(json.loads(aliases)), said=said, row=row, stamp=stamp, shown=bool(shown), spans=spans)
                for source, title, kind, created, lead, task, aliases, said, row, stamp, shown, spans in rows]

    def catch_up(self, folder, project, until):
        """Read on without an answer to give."""
        try:
            self.notes(folder, project, until)
        except Exception:
            pass  # The answer is ready. The next prompt tries again.

    def _hidden(self, target):
        return "#" + hashlib.blake2b(target.encode(), key=self.key, digest_size=12, person=b"replaced").hexdigest()

    def _lead(self, note, shown):
        """The one line of a note that decides whether another note or a task is still current."""
        if note.kind == "task":
            if brain._CLOSED.match(note.body) or brain._CLOSED.search(note.properties):
                return "status: done"
            found = re.match(r"Status: (?:doing|waiting)\b", note.body)
            return found[0] if found else ""
        found = re.match(r"Supersedes: \[\[([^\]\n]+)\]\]\n", note.body)
        # A withheld note still replaces another one. Its text says which, so only a keyed hash of that is kept.
        return "" if not found else found[0] if shown else self._hidden(found[1])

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
        # What could not be read is tried again next time.
        self._keep(batch, (), name, project, changed, [source for source in left if self._page(source, changed[source][1])])
        return True

    def _page(self, source, path):
        """Whether this is the page that lists a project. It is no note."""
        parts = source[:-3].split("/")
        if len(parts) != 3 or parts[1] != parts[2]:
            return False
        try:
            page = brain.read_note(self.root, Path(path))
        except (OSError, ValueError):
            return False
        return page is not None and page.body == brain.HUB_BODY

    def _keep(self, batch, gone, name, project, changed, pages=()):
        """Replace the rows of these notes. A withheld note leaves no title and no word."""
        if not batch and not gone and not pages:
            return
        passed = {id(note) for note in recall.screened(self.root, project, batch, part=True)} if batch else set()
        rows = [(name, source, changed[source][0], -1, "", "", 0, None, "", "[]", "", "[]", None) for source in pages]
        for note in batch:
            shown = id(note) in passed
            words, sizes = self.reader.digest(note) if shown else ((), ())
            rows.append((name, note.source, changed[note.source][0], shown, note.title if shown else "", note.kind, note.created, note.task_id,
                         note.said, json.dumps(note.search_aliases if shown else ()), self._lead(note, shown), json.dumps(sizes),
                         json.dumps([*words, *_marks(note)]) if shown else None))
        with self._writing() as db:
            old = [row[0] for source in [*gone, *(row[1] for row in rows)] for row in db.execute("SELECT id FROM notes WHERE source=?", (source,))]
            for start in range(0, len(old), 500):
                part = old[start:start + 500]
                marks = ",".join("?" * len(part))
                db.execute(f"DELETE FROM words WHERE note IN ({marks})", part)
                db.execute(f"DELETE FROM notes WHERE id IN ({marks})", part)
            if old:
                db.execute(UNUSED)
            db.executemany("""INSERT INTO notes(folder, source, stamp, shown, title, kind, created, task, said, aliases, lead, spans, fresh)
                              VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""", rows)

    def _merge(self, name, until):
        """Sort the words of new notes in. Many notes at once take little longer than a few."""
        waiting = "SELECT id, fresh FROM notes WHERE folder=? AND fresh IS NOT NULL LIMIT ?"
        while self.db.execute(waiting, (name, 1)).fetchone():
            if until is not None and time.monotonic() > until:
                return False
            with self._writing() as db:
                notes = db.execute(waiting, (name, MERGED)).fetchall()
                rows = sorted({(word, row, span): often for row, fresh in notes for word, span, often in json.loads(fresh)}.items())
                db.executemany("INSERT OR REPLACE INTO words VALUES(?,?,?,?)", ((*place, often) for place, often in rows))
                db.executemany("INSERT OR IGNORE INTO vocabulary VALUES(?,?)", sorted(
                    {(word, word[-3:]) for (word, _, _), _ in rows if len(word) >= 5 and word.isalpha()}))
                db.executemany("UPDATE notes SET fresh=NULL WHERE id=?", [(row,) for row, _ in notes])
        return True

    def load(self, note):
        """The note as the file is now, or None if it is gone or may not be shown."""
        if not isinstance(note, Stored):
            return note
        if not note.shown:
            return None
        if note.source not in self.real:
            self.real[note.source] = self._read(note.source)
            if self.real[note.source] is None:
                # Its words go, and the next prompt checks it anew.
                self._keep((), [note.source], note.source.rsplit("/", 1)[0], "", {})
        real = self.real[note.source]
        if real is None:
            return None
        # A replacement is named only to its own project.
        return replace(real, title=note.title if note.title.endswith(real.title) else real.title,
                       body=real.body if note.body else lexical.REPLACED.sub("", real.body))

    def _read(self, source):
        path = self.root
        try:
            for part in source.split("/"):
                path = brain.check(path / part)
            real = brain.read_note(self.root, path)
        except (OSError, ValueError):
            return None
        if real is not None:
            real.body = brain.without_pictures(real.body)
            return real if recall._safe(real) else None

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
                found.update(map(int, written.findall(note.title + " " + lexical.REPLACED.sub("", note.body[:65536]))))
        return found

    def load(self, place):
        if place not in self.loaded:
            self.loaded[place] = self.index.load(self.notes[place])
        return self.loaded[place]

    def filled(self, rows):
        """The pool with the text of the shown notes and of those they link to, for the check of opposite decisions."""
        targets = {found[1].strip().replace("\\", "/").casefold().removesuffix(".md")
                   for _, note, _ in rows for found in list(re.finditer(r"\[\[([^\]\[\n|#]{1,256})", note.body[:65536]))[:8]}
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
