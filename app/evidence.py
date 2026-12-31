"""Bounded evidence selection over an already scoped, current set of notes."""

from dataclasses import dataclass
import re
import unicodedata

import lexical


_NEGATION = re.compile(
    r"\b(?:no|not|never|without|except|unless|cannot|avoid|forbid(?:den)?|prohibit(?:ed)?|"
    r"reject(?:ed)?|disallow(?:ed)?|den(?:y|ied)|disabled?|blocked?|ban(?:ned)?|"
    r"nicht|kein|jamais|pas|"
    r"nunca|sin|non|não|нет|не|لا)\b|n['’]t\b|禁止|不要|しない", re.I)
_LINK = re.compile(r"\[\[([^\]\[\n|#]{1,256})(?:[|#][^\]\n]*)?\]\]")
_ACTION = re.compile(r"\b(?:allow(?:ed)?|enable[ds]?|approve[ds]?|use|require[ds]?|"
                     r"must|should|permit(?:ted)?|accept(?:ed)?|always)\b", re.I)


def plain(word):
    """Case and accent folding, so text typed without accents still compares."""
    text = unicodedata.normalize("NFKD", word.casefold())
    return "".join(c for c in text if not unicodedata.combining(c)).translate(lexical.UNACCENTED)


# The negation and number words above cover only some languages. A prompt mostly
# in another one cannot be compared word by word. These are common request words,
# written without accents, that do not occur in the covered languages.
_UNLISTED = set("""
tohle tento tato jak ktery kdo protoze velmi jsem jsme bude muze potrebuji prosim jeste nebo udelej pridej smaz oprav napis soubor
dette denne hvorfor hvordan hvor hvilken ikke ogsa eller fordi meget skal jeg tilfoj slet skriv fil filen aldrig ingen nej tak
deze waarom waar welke niet ook maar omdat veel moet ik wij het een voeg verwijder maak schrijf bestand nooit geen nee bedankt graag
tama miksi miten missa mika kuka myos koska erittain pitaa haluan mina sina meidan lisaa poista korjaa kirjoita tiedosto kylla kiitos
ez miert hogyan hol melyik vagy mert nagyon kell lehet akarok torold javitsd irj fajl soha igen koszonom
itu mengapa kenapa bagaimana mana yang tidak jangan juga atau karena sangat harus bisa mau saya kami kita tambah hapus perbaiki tulis berkas terima kasih untuk dengan
veldig deg legg rett takk
tego dlaczego gdzie ktory kto tez lub albo poniewaz bardzo musi moze chce dodaj usun popraw napisz plik nigdy tak dziekuje zrob czy
acesta aceasta asta unde nu sau pentru foarte trebuie poate vreau adauga sterge scrie fisier fisierul niciodata multumesc
hii hiyo kwa nini vipi wapi gani siyo lazima naomba ongeza rekebisha andika faili kamwe ndiyo asante
denna varfor vilken inte ocksa eftersom mycket vill behover lagg radera ratta aldrig
ito iyan bakit paano saan alin huwag rin kasi napaka dapat pwede ako kami tayo idagdag burahin ayusin isulat oo salamat ang mga
bu bunu neden nasil nerede hangi degil icin ama cunku cok lazim gerekli ekle sil duzelt yaz dosya asla evet hayir tesekkurler
dau khong cung hoac phai muon chung xoa tep vang
""".split())
# Frequent words of English, Spanish, French, German, Portuguese and Italian.
_LISTED = set("""
the of and with for from into about before after this that these those is are was were be been
do does don did should would will can could must we you it its he she they our your my
please what why how when where which who use keep make add
el los las una por para con que como pero muy este esta donde cuando porque
le les des du une pour avec est sur dans pas mais tres cette ce qui quoi
der die das und ist nicht mit fur auf ein eine den dem wir ich wie warum
os um uma com nao mas muito esse isso onde quando
il lo gli che per sono questo questa dove perche anche
""".split())
_KNOWN_NEGATION = re.compile(r"\b(?:never|without|cannot|avoid|nicht|kein|jamais|nunca|sin|non|não|нет|не|لا|"
                             r"(?:do|does|did|must|should|is|are|was) not)\b|n['’]t\b", re.I)
# Letters that English, Spanish, French, German, Portuguese and Italian use.
_LATIN = set("abcdefghijklmnopqrstuvwxyzàáâãäçèéêëìíîïñòóôõöùúûüÿœß")


def _script(word):
    """'listed', 'letters' (a covered script with other letters) or 'script' (another script)."""
    for c in word:
        code = ord(c)
        if code < 0x250 or 0x1E00 <= code < 0x1F00:
            if c not in _LATIN:
                return "letters"
        elif 0x400 <= code < 0x530:
            if not ("а" <= c <= "я" or c == "ё"):
                return "letters"
        elif 0x600 <= code < 0x780:
            if not "ء" <= c <= "ي":
                return "letters"
        elif not (0x3040 <= code < 0x3100 or 0x3400 <= code < 0xA000
                  or 0xF900 <= code < 0xFB00 or 0xFF66 <= code < 0xFFA0):
            return "script"
    return "listed"


def unlisted(text):
    """Whether a short text is mostly in a language without negation and number words here.

    Paths and capitalised words in mid-sentence are not evidence, and listed function
    words, number words and negations weigh against it: a foreign name in an English
    sentence must not switch off the full comparison. Negations count double.
    """
    text = re.sub(r"\S+", lambda m: " " if "/" in m[0] or "\\" in m[0] else m[0],
                  unicodedata.normalize("NFKC", text))
    shouting = text.isupper()
    words = lettered = scripted = latin = known = short = 0
    for match in re.finditer(r"[^\W\d_]+", text):
        if match[0][0].isupper() and not shouting and re.search(
                r"[^\s.!?:;•\n][^\S\n]*\Z", text[max(0, match.start() - 8):match.start()]):
            continue
        word = "".join(c for c in match[0].casefold() if not unicodedata.combining(c))
        folded, script = plain(word), _script(word)
        known += folded in _LISTED or word in _CARDINALS
        short += folded in ("no", "not")
        if folded in _UNLISTED:
            words += 1
        elif script == "letters":
            lettered += 1
        elif script == "script":
            scripted += 1
        elif folded.isascii():
            latin += 1
    # Words in another script decide only when they outnumber the Latin ones.
    scripted = scripted if scripted > latin else 0
    known += 2 * len(_KNOWN_NEGATION.findall(text))
    # "no" and "not" are everyday words elsewhere too. They count without other word evidence.
    if not words and not scripted:
        known += short
    return words + lettered + scripted > known


def loose(text):
    """Requirements that survive translation from an unlisted language."""
    ids, numbers, _, connectivity = constraints(text)
    if unlisted(text):
        numbers = [unicodedata.normalize("NFKC", text)]
    digits = {"".join(str(unicodedata.decimal(c)) for c in run) for run in re.findall(r"\d+", " ".join(numbers))}
    return sorted(set(ids)), digits, connectivity


def negative(text):
    """A conservative polarity flag, not a language or entailment classifier."""
    if unlisted(text):
        return False
    # In Portuguese "no" can be a contraction of "em" and "o".
    if re.search(r"\b(?:do|da|dos|das|uma|para|na|ao|em)\b", text, re.I) and re.search(r"[ãõçà]", text, re.I):
        text = re.sub(r"\bno\b", "", text, flags=re.I)
    return bool(_NEGATION.search(text))


# Recognize common written quantities without changing the stored note or query.
_CARDINALS = {}
for _small, _tens in (
    ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen", "twenty thirty forty fifty sixty seventy eighty ninety"),
    ("cero uno dos tres cuatro cinco seis siete ocho nueve diez", "veinte treinta cuarenta cincuenta sesenta setenta ochenta noventa"),
    ("zéro un deux trois quatre cinq six sept huit neuf dix", "vingt trente quarante cinquante soixante"),
    ("null eins zwei drei vier fünf sechs sieben acht neun zehn", "zwanzig dreißig vierzig fünfzig sechzig siebzig achtzig neunzig")
):
    _CARDINALS.update({word: i for i, word in enumerate(_small.split()) if i != 1})
    _CARDINALS.update({word: 10*i for i, word in enumerate(_tens.split(), 2)})


def quantities(text):
    tokens = list(re.finditer(r"(?:(?<!\w)[+-])?\d+(?:[.:/-]\d+)*|[^\W\d_]+", text.replace("−", "-")))
    values, end, tens = [], -1, False
    for match in tokens:
        word = match[0].casefold()
        number = _CARDINALS.get(word)
        if word in ("one", "uno", "eins", "un") and tens:
            number = 1
        if number is None and word[0].isalpha():
            tens = False
            continue
        if tens and number is not None and 1 <= number < 10 and text[end:match.start()] in (" ", "-", " y ", " et "):
            values[-1] = str(int(values[-1]) + number)
        else:
            values.append(str(number) if number is not None else word)
        tens = number is not None and number >= 10 and number % 10 == 0
        end = match.end()
    return values


def constraints(text):
    """Comparable syntactic requirements, shared by ticket and local rewrites."""
    text = unicodedata.normalize("NFKC", text)
    known = lexical.identifiers(text)
    ids = [word for word in lexical._tokens(text) if word in known]
    numbers = quantities(text)
    # Lack of connectivity is a condition. Do not confuse it with a prohibition.
    # Keep the condition in its own field so "online" cannot replace "offline".
    condition = re.compile(
        r"\b(?:off[- ]?line|(?:without|no)\s+(?:an?\s+)?(?:internet|network|connectivity|wi-?fi)(?:\s+connection)?(?!\s+(?:requests?|calls?|traffic|uploads?)\b)|"
        r"sans (?:connexion|internet)|sin (?:conexión|internet)|ohne (?:internet|netz))\b", re.I)
    online = re.search(r"\b(?:on[- ]?line|en ligne|en línea)\b", text, re.I)
    connectivity = "mixed" if online and condition.search(text) else (
        "offline" if condition.search(text) else ("online" if online else ""))
    # A negative purpose clause can be rendered as a positive objective
    # ("so readers don't leave" / "reader retention"). Keep independent prohibitions.
    policy = condition.sub(" ", text)
    policy = re.sub(r"\bso\s+(?:that\s+)?(?:[\w'-]+\s+){0,3}?(?:do(?:es)?\s+not|do(?:es)?n['’]t)\s+(?:leave|drop\s+off|quit|exit|abandon)\b",
                    " ", policy, flags=re.I)
    return ids, numbers, negative(policy), connectivity


def compatible(original, rewrite):
    if unlisted(original):
        (ids, numbers, network), after = loose(original), loose(rewrite)
        return ids == after[0] and not numbers - after[1] and network in ("", after[2])
    before, after = constraints(original), constraints(rewrite)
    return before[:3] == after[:3] and (not before[3] or before[3] == after[3])


# What someone said, quoted in a note. Its everyday words match everyday words of any prompt in that language.
_SPEECH = re.compile(r"\b(?:owner's words|reported words, not verified):[ \t]*\"[^\n]*", re.I)


def spoken(note, terms):
    """Whether a match rests on quoted speech alone: the quote shares a word, the title, aliases and other text none."""
    body = note.body[:65536]
    quoted = " ".join(_SPEECH.findall(body))

    def shares(text):
        return bool(lexical._matches(terms, dict.fromkeys(lexical.topic_terms(text), 1)))
    return bool(quoted) and shares(quoted) and not shares(
        " ".join((note.title, *getattr(note, "search_aliases", ()), _SPEECH.sub(" ", body))))


@dataclass
class _Candidate:
    row: tuple
    words: set
    hits: set
    negated: bool
    linked: bool = False
    weight: float = 0.
    spoken: bool = False


def _candidate(row, terms, ids, linked=False):
    _, note, passage = row
    text = note.title + " " + passage
    if ids and ids.isdisjoint(lexical.identifiers(" ".join((text, note.task_id or "", *note.search_aliases)))):
        return None
    words = lexical.topic_terms(text)
    for alias in getattr(note, "search_aliases", ()):
        words.update(lexical.topic_terms(alias))
    return _Candidate(row, words, terms & words, constraints(text)[2], linked)


def _neighbors(pool, lead, terms, ids, seen):
    """Follow explicit, unambiguous outgoing wiki links once, entirely in memory."""
    targets = set()
    for match in _LINK.finditer(lead.row[1].body[:65536]):
        targets.add(match[1].strip().replace("\\", "/").casefold().removesuffix(".md"))
        if len(targets) == 8:
            break
    if not targets:
        return
    resolved = {}
    for note in pool:
        path = note.source.casefold().removesuffix(".md")
        for key in {path, path.rsplit("/", 1)[-1], note.title.casefold()} & targets:
            resolved[key] = note if key not in resolved else None
    for key in sorted(targets):
        note = resolved.get(key)
        if note is None or note.source in seen:
            continue
        # The prose only, without title aliases and front matter.
        passage = max(lexical._windows(lexical._layout(note)[1]), key=lambda s: len(terms & lexical.topic_terms(s)), default="")
        if not passage:
            continue
        item = _candidate((lead.row[0] * .55, note, passage), terms, ids, True)
        if item and len(item.hits) >= min(2, len(terms)) and item.hits & lead.hits:
            seen.add(note.source)
            yield item


def _opposed(left, right):
    if left.negated == right.negated or left.spoken or right.spoken or not left.hits & right.hits:
        return False
    a, b = left.row[1], right.row[1]
    if a.kind not in ("decision", "preference") or b.kind not in ("decision", "preference"):
        return False
    # A common subject is necessary. Require more than one shared word unless
    # the titles match or the positive statement contains an explicit directive.
    positive = right if left.negated else left
    return (len(left.words & right.words) >= 2 or a.title.casefold() == b.title.casefold()
            or bool(_ACTION.search(positive.row[2]) and left.hits == right.hits))


def _similarity(a, b):
    return len(a.words & b.words) / max(1, len(a.words | b.words))


def select(pool, query, ranked, limit=3):
    """Select from live notes first. The archive fills only the places they leave empty."""
    pool = list(pool)
    query = lexical.dated(query, pool)
    old = [n for n in pool if n.source.startswith("Library/")]
    if not old or len(old) == len(pool):
        return _select(pool, query, ranked, limit)
    chosen, stats = _select([n for n in pool if not n.source.startswith("Library/")], query,
                            [r for r in ranked if not r[1].source.startswith("Library/")], limit)
    rest, more = _select(old, query, [r for r in ranked if r[1].source.startswith("Library/")], limit - len(chosen))
    if not chosen:
        return rest, more
    for key in ("conflicts", "related", "diverse"):
        stats[key] += more[key]
    return chosen + rest, stats


def _select(pool, query, ranked, limit=3):
    """Return original triples in selection order plus confidence and selection counts.

    Input scores need only be positive and comparable within this query. The
    caller owns semantic relevance and filtering. Never read a linked file.
    """
    stats = dict(strong=False, conflicts=0, related=0, diverse=0)
    terms = lexical.query_terms(query)
    if limit <= 0 or not terms or not ranked:
        return [], stats
    ids = lexical.identifiers(query)
    eligible = {n.source: n for n in pool}
    named = ids
    if ids:
        ids = lexical.binding(ids, set().union(*(lexical.identifiers(" ".join((n.title, n.body, n.task_id or "", *n.search_aliases)))
                                                 for _, n, _ in ranked[:12])))
    items, seen = [], set()
    for row in ranked[:12]:
        score, note, passage = row
        if (score <= 0 or not passage.strip() or note.source in seen
                or eligible.get(note.source) is not note):
            continue
        item = _candidate(row, terms, ids)
        if item:
            items.append(item)
            seen.add(note.source)
    if not items:
        return [], stats

    newest = max(c.row[1].created for c in items)
    for item in items:
        score, note, _ = item.row
        # Decay is bounded even for archival evidence. Preferences do not expire.
        age = (newest - note.created) / 86400
        decay = .12 * age / (age + 90) if note.kind == "decision" else 0.
        item.weight = score * (1 - decay)
        item.spoken = spoken(note, terms)
    items.sort(key=lambda c: (c.spoken, -c.weight))
    lead = items.pop(0)
    if len(lead.hits) >= min(2, len(terms)):
        for item in _neighbors(eligible.values(), lead, terms, ids, seen):
            item.weight = item.row[0]
            items.append(item)

    # A general overview can outrank both decisions. Compare every bounded pair.
    candidates = [lead, *items]
    pairs = [(a, b) for pos, a in enumerate(candidates) for b in candidates[pos+1:] if _opposed(a, b)]
    if pairs:
        lead, opposite = max(pairs, key=lambda pair: sum(c.weight for c in pair))
        items = [opposite] + [c for c in candidates if c is not lead and c is not opposite]
    conflicts = [item for item in items if _opposed(lead, item)]
    stats["conflicts"] = len({tuple(sorted((a.row[2], b.row[2]))) for a, b in pairs})
    stats["opposed"] = bool(pairs)
    if (constraints(query)[2] and not lead.negated and not lead.spoken and not pairs
            and lead.row[1].kind in ("decision", "preference")):
        stats["conflicts"] = 1
    # Mixed-language questions can contain distinctive, verbatim technical phrases.
    # Keep single-name hits, ties, measurements and policy questions on the cautious path.
    # In an unlisted language with Latin letters its own everyday words can be plain ASCII too.
    other_script = any(c.isalpha() and not c.isascii() and not unicodedata.name(c, "").startswith("LATIN") for c in query)
    spoken_terms = lexical.topic_terms(query)  # With the everyday words: the doubt is whether the rest says enough.
    anchor = len(lead.hits) >= 2 and not query.isascii() and (other_script or not unlisted(query))
    anchor = anchor and len(lead.hits) / len(spoken_terms) >= .30
    anchor = anchor and all(w.isascii() for w in lead.hits)
    anchor = anchor and all(len(c.hits) < len(lead.hits) for c in items)
    stats["strong"] = (
        len(terms) >= 2 and not named and not lead.spoken and not re.search(r"\d", query)
        and not constraints(query)[2] and not lead.negated and not conflicts
        and (lead.hits == spoken_terms or (anchor and not quantities(query)))
        and all(c.hits != terms and c.row[0] < .8 * lead.row[0] for c in items)
    )
    heading = lexical.topic_terms(" ".join((lead.row[1].title, *lead.row[1].search_aliases)))
    stats["shared"] = len(lead.hits), len(terms), len(lexical._matches(terms, dict.fromkeys(heading, 1)))
    chosen = [lead]
    if conflicts and limit > 1:
        chosen.append(conflicts[0])
        items.remove(conflicts[0])
    while items and len(chosen) < limit:
        def utility(c):
            overlap = max(_similarity(c, other) for other in chosen)
            return c.weight * (1 - .45 * overlap)
        best = max(items, key=utility)
        if best is not items[0]:
            stats["diverse"] += 1
        items.remove(best)
        chosen.append(best)
    stats["related"] = sum(item.linked for item in chosen)
    return [item.row for item in chosen], stats
