"""Local passage retrieval over caller-selected notes. No persistent search state."""

from collections import Counter, defaultdict
from heapq import heappush, heappushpop
from math import log
from pathlib import Path
import json
import os
import re
import stat
import unicodedata


# Conversational scaffolding for the default query language. Keep unfamiliar text.
_GENERIC = set("""
a an and are as at be by can could did do does for from had has have how i in is
it its me my of on or our should that the this to was we were what when where
which who why will with would you your again also back check choose continue
decide describe done earlier explain first get give go hello help hey hi just
last latest let look make memory more new next no now note notes ok okay please
previous project recall remember see show start still task tasks thank thanks
time today try update use work yes yesterday yep sure great got fine proceed ahead
""".split())
_WORD = re.compile(r"[^\W_]+(?:-[^\W_]+)*")
_ID = re.compile(r"(?:[a-z][a-z0-9]*(?:-[a-z0-9]+)*-[0-9][a-z0-9]*|[a-f0-9]{12})\Z")
_DATE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
_DASH = str.maketrans("‐‑‒–—−", "------")
_MAX_DICT = 65536
# Scripts written without spaces. A run becomes overlapping pairs, so a word matches inside a sentence.
_DENSE = re.compile("([\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+)")
_KANA = re.compile("[\u3040-\u309f]+")
# Letters that Unicode does not split into a base letter and a mark. People type them without the mark.
UNACCENTED = str.maketrans("łøđı", "lodi")


def _fold(text):
    if text.isascii():
        return text.lower()
    folded = unicodedata.normalize("NFKD", text.casefold().translate(_DASH))
    marks = {ord(c): None for c in set(folded) if unicodedata.combining(c)}
    return unicodedata.normalize("NFC", folded.translate(marks)).translate(UNACCENTED)


def _split(run):
    """The words of one unbroken run of letters, digits and hyphens."""
    for word in (run,) if run.isascii() else _DENSE.split(run):
        if _DENSE.fullmatch(word):
            if len(word) <= 2 or _KANA.fullmatch(word):
                if len(word) <= 96:
                    yield word
            else:
                yield from (word[i:i + 2] for i in range(len(word) - 1))
        elif 0 < len(word) <= 96:
            word = word.strip("-")
            # A date is one word. Its year alone would match every dated title.
            if _ID.fullmatch(word) or _DATE.fullmatch(word):
                yield word
            else:
                yield from filter(None, word.split("-"))


def _tokens(text):
    for run in _WORD.findall(_fold(text)):
        yield from _split(run)


def _bag(text, table, known):
    """The distinct terms of a text. Notes share most of their words, so known keeps how each run was split."""
    if table:
        return set(_terms(text, table))
    found = set()
    for run in set(_WORD.findall(_fold(text))):
        words = known.get(run)
        if words is None:
            words = known[run] = tuple(filter(_useful, _split(run)))
        found.update(words)
    return found


# The first letters of each month's name, in about 25 languages.
_MONTHS = tuple("|".join(sorted({_fold(name) for name in row.split()}, key=lambda name: (-len(name), name))) for row in (
    "januar janvier enero janeiro gennaio stycz leden ledna tammiku ocak ianuarie янв січ ιανουαρ يناير ינואר जनवरी",
    "februar fevrier febrero fevereiro febbraio luty lutego unor helmiku subat februarie фев лют φεβρουαρ فبراير פברואר फरवरी",
    "march mars marzo marco marzec marca marz maart brezen brezna maaliskuu mart maret marcius марта март берез μαρτ مارس מרץ मार्च",
    "april avril abril aprile kwiet duben dubna huhtiku nisan aprilie апр квіт απριλ ابريل אפריל अप्रैल",
    "may mai mayo maio maggio maj maja kveten kvetna toukoku mayis mei majus мая маи трав μαι مايو מאי मई",
    "june juin junio junho giugno czerw cerven cervna kesaku haziran iunie juni junius июн черв ιουν يونيو יוני जून",
    "july juillet julio julho luglio lipiec lipca cervenec cervence heinaku temmuz iulie juli julius июл лип ιουλ يوليو יולי जुलाई",
    "august aout agosto sierp srpen srpna eloku agustos agustus авг серп αυγουστ اغسطس אוגוסט अगस्त",
    "september septembre septiembre setembro settembre wrzes zari syysku eylul septembrie szeptember сен верес σεπτεμβρ سبتمبر ספטמבר सितंबर",
    "october octobre octubre outubro ottobre oktober pazdz rijen rijna lokaku ekim octombrie окт жовт οκτωβρ اكتوبر אוקטובר अक्टूबर",
    "november novembre noviembre novembro listopad marrasku kasim noiembrie ноя листопад νοεμβρ نوفمبر נובמבר नवंबर",
    "december decembre diciembre dezembro dicembre dezember grudzien grudnia prosin jouluku aralik desember decembrie дек груд δεκεμβρ ديسمبر דצמבר दिसंबर"))
_SHORT = {name: at + 1 for at, row in enumerate(("jan ene janv", "feb fev", "mar", "apr abr avr", "", "jun", "jul", "aug ago", "sep sept", "oct okt",
                                                 "nov", "dec dez dic des")) for name in row.split()}
_MONTH = "(?:" + "|".join(f"(?P<m{at}>{row})" for at, row in enumerate(_MONTHS, 1)) + r")\w{0,6}|(?P<short>" + "|".join(_SHORT) + r")\.?"
_YEAR = r"(?:,? (?:de |del )?(?P<year>[12]\d{3})(?!\w))?"
_SPOKEN = tuple(re.compile(form) for form in (
    r"(?<![\w.:-])(?P<day>\d{1,2})(?:\.|st|nd|rd|th|er)? (?:of |de |η )?(?:" + _MONTH + r")(?!\w)" + _YEAR,
    r"(?<!\w)(?:" + _MONTH + r") (?:the )?(?P<day>\d{1,2})(?:st|nd|rd|th)?(?![\w:]|[.,]\d)" + _YEAR,
    r"(?<![\w.])(?P<day>\d{1,2})\.(?P<month>\d{1,2})\.(?P<year>[12]\d{3})(?!\w)",
    r"(?<!\w)(?P<day>\d{1,2}) thang (?P<month>\d{1,2})(?!\w)(?: nam (?P<year>[12]\d{3}))?",
    r"(?:(?P<year>[12]\d{3}) ?[年년] ?)?(?<!\d)(?P<month>\d{1,2}) ?[月월] ?(?P<day>\d{1,2}) ?[日일]"))


def dated(query, pool):
    """Write a spoken date the way notes do, "3 December" as 2026-12-03, when a note here has that day."""
    if len(query) > 1500 or not any(map(str.isdecimal, query)):
        return query
    text = _fold(query)
    for form in _SPOKEN:
        found = form.search(text)
        if not found:
            continue
        parts = found.groupdict()
        month = parts.get("month") or _SHORT.get(parts.get("short")) or next(at for at in range(1, 13) if parts.get(f"m{at}"))
        month, day = int(month), int(parts["day"])
        if not (1 <= month <= 12 and 1 <= day <= 31):
            continue
        written = re.compile(rf"(?<!\d){parts['year'] or '[12][0-9]{3}'}-{month:02}-{day:02}(?!\d)")
        known = {m for note in pool for m in written.findall(note.title + " " + note.body[:65536])}
        return text[:found.start()] + " " + max(known) + " " + text[found.end():] if known else query
    return query


# "Lab 4", "week 12", "4. hafta": too short to be a word of its own, but it says which one is meant.
_NUMBERED = re.compile(r"(?<![\w.:-])([^\W\d_]{2,24})[ #-]{1,2}(\d{1,2})(?![\w%:]|[.,-]\d)|"
                       r"(?<![\w.:-])(\d{1,2})(?:\.|st|nd|rd|th|er|e|a|o)? ([^\W\d_]{2,24})(?!\w)")


def _numbered(text):
    pairs = {}
    for a, number, other, b in _NUMBERED.findall(text):
        word = a or b
        if word not in _GENERIC and len(pairs) < 8:
            pairs.setdefault(word[:5], set()).add(int(number or other))
    return pairs


def _agreement(wanted, text):
    """More for the number that was asked for, less for another number beside the same word."""
    if not wanted:
        return 1.
    held = defaultdict(set)
    for a, number, other, b in _NUMBERED.findall(_fold(text)):
        held[(a or b)[:5]].add(int(number or other))
    shared = [(numbers, held[word]) for word, numbers in wanted.items() if word in held]
    return 1. if not shared else 1.35 if any(a & b for a, b in shared) else .75


def identifiers(query):
    return {w for w in _tokens(query) if _ID.fullmatch(w)}


_STANDARDS = {"utf", "sha", "iso", "aes", "rsa", "tls", "ecma", "ipv", "ubuntu"}


def binding(ids, known):
    """IDs that must match: present here, a task ID, or a sibling of a key series in use.

    Without any OPS-n in these notes OPS-72 is unknown and stays quiet through the other rules,
    and a standard such as UTF-8 stays an ordinary word.
    """
    series = {key.rpartition("-")[0] for key in known} - _STANDARDS
    return {key for key in ids if "-" not in key or key.rpartition("-")[0] in series
            or key in known and key.rpartition("-")[0] not in _STANDARDS}


def _useful(word):
    if len(word) == 2 and _KANA.fullmatch(word):
        return False  # Particles and endings inside a longer Japanese run.
    return word not in _GENERIC and (not word.isascii() or
                                     len(word) >= (3 if word.isdecimal() else 2))


def topic_terms(query):
    return {w for w in _tokens(query) if _useful(w)}


def topicless(query):
    return not any(_useful(w) for w in _tokens(query))


def _groups(root):
    if root is None:
        return []
    path = Path(root).absolute() / "glossary.json"
    try:
        for part in reversed([path, *path.parents]):
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                return []
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > _MAX_DICT:
            return []
        with path.open("rb") as stream:
            if not os.path.samestat(info, os.fstat(stream.fileno())):
                return []
            data = stream.read(_MAX_DICT + 1)
        if len(data) > _MAX_DICT:
            return []
        config = json.loads(data.decode("utf-8-sig"))
        rows = config.get("groups") if isinstance(config, dict) else None
        if not isinstance(rows, list):
            return []
        return [row for row in rows[:256] if isinstance(row, list) and 2 <= len(row) <= 24
                and all(isinstance(s, str) and 0 < len(s) <= 80 and s.isprintable()
                        and 1 <= len(list(_tokens(s))) <= 24 and not identifiers(s) for s in row)]
    except (OSError, ValueError, RecursionError):
        return []


def _dictionary(root):
    table = {}
    for row in _groups(root):
        for item in row:
            table.setdefault(tuple(_tokens(item)), row)
    return table


def _scan(text, table):
    words = list(_tokens(text))
    i = 0
    while i < len(words):
        if table:
            for size in range(min(24, len(words) - i), 0, -1):
                key = tuple(words[i:i + size])
                if key in table:
                    yield " ".join(key), table[key]
                    i += size
                    break
            else:
                yield words[i], None
                i += 1
        else:
            yield words[i], None
            i += 1


def aliases(text, *, root=None, limit=12):
    """Return user-defined alternatives, never generated translations."""
    table = _dictionary(root)
    if not table or limit <= 0:
        return []
    found = list(_scan(text[:16000], table))
    seen = {term for term, _ in found}
    result = []
    for _, row in found:
        for alt in row or ():
            key = " ".join(_tokens(alt))
            if key not in seen:
                result.append(alt)
                seen.add(key)
                if len(result) >= limit:
                    return result
    return result


def _terms(text, table):
    for term, row in _scan(text, table):
        if row:
            yield " ".join(_tokens(row[0]))
        elif _useful(term):
            yield term


def _layout(note):
    """The title with the search aliases, and the note's own prose on one line."""
    body = note.body[:65536]
    title = note.title[:512] + " " + (getattr(note, "task_id", None) or "")
    if body.startswith("---\n"):
        header, sep, rest = body[4:].partition("\n---")
        if sep:
            body = rest
            header = re.sub(r"\n[ \t]*-[ \t]+", " | ", header)
            title += " " + " ".join(re.findall(r"(?im)^aliases:[ \t]*(.*)$", header))
    lines = []
    for line in body.splitlines():
        if line.lower().startswith("aliases:"):
            if len(title) < 4096:
                title += " " + line[8:512]
        else:
            lines.append(line)
    body = " ".join(" ".join(lines).split())
    return title[:4096], body


def _windows(body):
    """Overlapping passages of the prose."""
    start = 0
    while start < len(body):
        end = start + 205
        if end < len(body):
            space = body.rfind(" ", start + 145, end)
            if space >= 0:
                end = space
        yield body[start:end]
        if end >= len(body):
            break
        start = end - 55
        space = body.find(" ", start, start + 25)
        if space >= 0:
            start = space + 1


def _one_edit(a, b):
    """One substitution, insertion, deletion or adjacent transposition."""
    if len(a) > len(b):
        a, b = b, a
    if len(b) - len(a) > 1:
        return False
    i = next((i for i, c in enumerate(a) if c != b[i]), len(a))
    if len(a) != len(b):
        return a[i:] == b[i + 1:]
    return a[i + 1:] == b[i + 1:] or (
        a[i:i + 2] == b[i:i + 2][::-1] and a[i + 2:] == b[i + 2:])


def _matches(query, frequency):
    """Map each surface form to at most one query term, preferring exact evidence."""
    mapping = {w: (w, 1.) for w in query if w in frequency}
    buckets = defaultdict(list)
    for word in sorted(query):
        if word.isalpha() and len(word) >= 4 and len(buckets[word[:3]]) < 24:
            buckets[word[:3]].append(word)
            if len(word) >= 5 and word not in frequency and len(buckets["-" + word[-3:]]) < 24:
                buckets["-" + word[-3:]].append(word)
    for word in frequency:
        if word in mapping:
            continue
        if "-" in word and _ID.fullmatch(word):
            prefix = word.split("-")[0]
            if prefix in query and prefix != word:
                mapping[word] = (prefix, .85)
            continue
        if not word.isalpha() or len(word) < 4 or (len(word) == 12 and _ID.fullmatch(word)):
            continue
        best = 0
        for q in buckets.get(word[:3], []) + buckets.get("-" + word[-3:], []):
            short, long = sorted((word, q), key=len)
            if long.startswith(short) and len(long) <= min(len(short) + 8, len(short) * 2):
                weight = .8
            elif ((len(short) >= 6 or (len(short) == 5 and len(query & frequency.keys()) >= 1)) and long.startswith(short[:-1])
                  and len(long) <= len(short) + 4 and q not in frequency):
                weight = .72
            elif q not in frequency and len(short) >= 5 and _one_edit(word, q):
                weight = .7
            else:
                continue
            if weight > best:
                mapping[word] = (q, weight)
                best = weight
    return mapping


def _document(note, table, splits):
    """The terms of the title and aliases, the prose, and the terms of the whole note."""
    title, body = _layout(note)
    heading = _bag(title, table, splits)
    for alias in getattr(note, "search_aliases", ()):
        heading |= _bag(alias, table, splits)
    return heading, body, heading | _bag(body, table, splits)


def rank(pool, query, *, strict=False, root=None, limit=12):
    """Return (relative score, original note, best contiguous passage) in stable order."""
    if limit <= 0 or not query:
        return []
    query = dated(query, pool)
    table = _dictionary(root)
    wanted = _numbered(_fold(query)) if len(query) <= 1500 and any(map(str.isdecimal, query)) else {}
    terms = list(dict.fromkeys(_terms(query[:16000], table)))
    if not terms:
        return []
    ids = {w for w in terms if _ID.fullmatch(w)}
    docs, frequency, splits = [], Counter(), {}
    remaining = 4_000_000
    for note in pool:
        if remaining <= 0 or len(docs) >= 5000:
            break
        remaining -= min(len(note.body), 65536)
        title, body, words = _document(note, table, splits)
        frequency.update(words)
        docs.append((note, title, body, words))
    if not docs:
        return []
    ids = binding(ids, {w for w in frequency if _ID.fullmatch(w)})
    candidates = set(terms[:80]) | set(terms[-80:]) | ids | (frequency.keys() & set(terms))
    mapping = _matches(candidates, frequency)
    counts = Counter()
    for _, _, _, words in docs:
        counts.update({mapping[w][0] for w in words if w in mapping})
    # Count a concept once per note. Repeated boilerplate cannot dominate a paste. A long question
    # brings many rare words that say nothing, so too short a list loses the ones that do.
    selected = sorted((w for w in terms if counts[w]),
                      key=lambda w: (w not in ids, counts[w], -len(w)))[:24]
    pasted = len(query) > 1500 or len(terms) > 120
    if strict and pasted and len(docs) >= 5:
        selected = [w for w in selected if w in ids or counts[w] * 4 <= len(docs)]
    # Keep a distinctive product spelling even if all surrounding words use another language.
    named = {_fold(m[0]) for m in re.finditer(r"[^\W_]+", query[:1500])
             if len(m[0]) >= 5 and (any(c.isupper() for c in m[0][1:])
                                    or query[m.end():m.end()+1] in ("'", "’"))}
    weights = {w: 1 + log((1 + len(docs)) / (1 + counts[w])) for w in selected}
    # What a match must weigh to be shown unasked, counted in words that a single note holds.
    # A longer prompt shares more words by chance.
    needed = min(3.75, 1.8 + .1 * len(terms)) * (1 + log((1 + len(docs)) / 2))
    usual = sum(len(note.body) for note, *_ in docs) / len(docs) or 1

    def evidence(words):
        hits = {}
        for word in words:
            if word in mapping:
                q, factor = mapping[word]
                if q in weights:
                    hits[q] = max(hits.get(q, 0), factor)
        return hits

    def total(hits):
        return sum(weights[w] * f for w, f in hits.items())

    queue = []
    for place, (note, title, body, words) in enumerate(docs):
        if ids and ids.isdisjoint(words):
            continue
        spread = evidence(words)
        if not spread:
            continue
        headings = evidence(title)
        # Words spread over the note count half, and less in a long note, which holds some of anything.
        whole = .5 * total(spread) / (.6 + .4 * min(4, len(note.body) / usual))
        # No passage can score more than one that holds every matching word of the note.
        most = whole + 1.2 * total(spread) + 1.35 * total(headings) + (20 if ids else 0)
        agrees = _agreement(wanted, note.title + " " + body)
        queue.append((-most * agrees, place, note, headings, body, whole, agrees))
    queue.sort(key=lambda item: item[:2])
    results, kept = [], []
    for most, place, note, headings, body, whole, agrees in queue:
        if len(kept) == limit and -most < kept[0] - 1e-9:
            break  # The rest cannot enter the list, so their passages are never split.
        best, passage = 0., ""
        for text in _windows(body) if body else (note.title,):
            local = evidence(_bag(text, table, splits)) if body else {}
            hits = headings.copy()
            for key, value in local.items():
                hits[key] = max(value, hits.get(key, 0))
            if not hits:
                continue
            explicit = not ids.isdisjoint(hits)
            score = whole + sum(weights[w] * f for w, f in hits.items())
            score += .35 * sum(weights[w] * f for w, f in headings.items())
            score += .2 * sum(weights[w] * f for w, f in local.items())
            if strict and not explicit:
                if pasted and len(hits) < (4 if len(docs) >= 5 else 2):
                    continue
                if len(hits) == 1:
                    word = next(iter(hits))
                    known = word in named and counts[word] == 1 and hits[word] == 1
                    if not known and (
                            len(terms) > 3 or counts[word] > max(1, len(docs) // 5)
                            or (word.isascii() and len(word) < 6 and hits[word] != .85
                                and not (word.isdecimal() and (len(word) > 3 or word in headings)))
                            or (len(terms) > 1 and word not in headings and len(word) < 9
                                and not (word.isdecimal() and len(word) > 3))):
                        continue
                elif not pasted and score < needed and len(hits) < len(terms):
                    continue
            archive = getattr(note, "source", "").startswith("Library/")
            if archive and not explicit and len(terms) >= 5 and not headings and not named.intersection(hits):
                if not any(len(w) >= 6 and counts[w] * 2 <= len(docs) for w in hits):
                    continue
            if archive and len(headings) >= 2:
                score += sum(weights[w] * f for w, f in headings.items())
            if explicit:
                score += 20
            score *= agrees
            if score > best:
                best, passage = score, text
        if best:
            results.append((best, place, note, passage))
            (heappush if len(kept) < limit else heappushpop)(kept, best)
    results.sort(key=lambda item: (-item[0], item[1]))
    return [(score, note, passage) for score, _, note, passage in results[:limit]]
