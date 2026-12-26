"""Local Markdown snapshots with explicitly scoped, redacted search projections."""
from collections import Counter
from datetime import datetime
import hashlib
from contextlib import closing
import sqlite3
import json
import os
from pathlib import Path
import re
import stat
import tempfile

import automation
import brain
import lexical
import recall

MAX_FILES = 5000
MAX_BYTES = 64 * 1024**2
LIMIT = 65536
NAME = re.compile(r"[a-z][a-z0-9_-]{0,47}")
OPAQUE = re.compile(r"[a-zA-Z0-9_+/=-]{32,}")
CONTACT = re.compile(r"https?://\S+|[\w.+-]+@[\w.-]+|(?:[A-Za-z]:[\\/]|/(?:Users|home)/)\S+|(?:\+?\d[ .()\-]*){10,}", re.I)
PRIVATE = re.compile(r'(?im)^[ "\x27]*(?:visibility|status|private)["\x27]*\s*:\s*["\x27]?(?:private|true|secret|excluded|rejected|archived|superseded)\b')


def _name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError("Use a lowercase collection ID, e.g. editorial-notes.")
    return brain.component(value)


def _root(path):
    if not path.is_absolute() or ".." in path.parts or str(path).startswith(("//", "\\\\")):
        raise ValueError("Use an absolute local directory without traversal.")
    for part in reversed([path, *path.parents]):
        info = part.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Directories must be real directories without links.")
    return path


def _relative(value):
    if not isinstance(value, str) or len(value) > 240:
        raise ValueError("Invalid archive path.")
    # Only known project skill directories may have a hidden first segment.
    parts = value.split("/")
    if len(parts) >= 4 and parts[0] in (".agents", ".claude") and parts[1] == "skills":
        parts = parts[1:]
    for part in parts:
        if brain.component(part) != part or "~" in part or not part.isprintable():
            raise ValueError("Use visible, portable path segments.")
    return value


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(folder, top=None):
    top = top or folder
    if len(folder.relative_to(top).parts) > 40:
        raise ValueError("Archive nesting exceeds 40 levels.")
    for file in sorted(folder.iterdir()):
        if file.name.startswith(".") or brain.blocked(file):
            continue
        if file.is_dir():
            yield from files(file, top)
        elif file.suffix.lower() == ".md" and file.is_file() and file.stat().st_nlink == 1:
            yield file


def read(path, limit):
    info = brain.check(path).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
        raise ValueError("Expected a bounded regular file.")
    with path.open("rb") as f:
        if not os.path.samestat(info, os.fstat(f.fileno())):
            raise ValueError("Source changed while reading.")
        data = f.read(limit+1)
    if len(data) != info.st_size:
        raise ValueError("Source changed while reading.")
    return data


def manifest(folder):
    items = {}
    total = 0
    for p in files(folder):
        rel = p.relative_to(folder).as_posix()
        if len(rel) > 900 or len(items) >= MAX_FILES:
            raise ValueError("Choose a smaller archive.")
        info = p.stat()
        total += info.st_size
        if total > MAX_BYTES:
            raise ValueError("Archive exceeds 64 MiB.")
        data = read(p,brain.MAX_BYTES)
        items[rel] = (sha(data), info.st_mtime_ns)
    return items


# Split only ordinary prose. Never split an assignment, authentication header,
# quoted secret or fenced code into separately eligible fragments.
VALUE = re.compile(
    r"(?:\b(?:api[ _-]?key|password|passwd|pwd|pin|passphrase|auth(?:orization)?|credentials?|"
    r"(?:access[ _-]?)?token|private[ _-]?key|cookie|secret|passcode|senha)\b"
    r"\s*[\x22'\x60*_]*\s*(?:[:=|]|\bis\b|\bwas\b)|\bbearer\s+|"
    r"-----BEGIN [^\n]*PRIVATE KEY-----|://[^/\s]+@|(?:gh[pousr]_|github_pat_|(?<![a-z0-9])sk-|xox[baprs]-)[\w-]{8,})",
    re.I)
BOUNDARY = re.compile(r"(?<=[.!?。！？])\s+")
TECHNICAL = re.compile(
    r"\btokens?\b(?=\s+(?:budget|usage|count|cost|consumption|limit|quota|window|pricing|"
    r"limits|budgets|counts|costs)\b)", re.I)


def safe_prose(line):
    """Keep independently safe sentences when one sentence triggers a generic term."""
    folded = recall._fold(line)
    if VALUE.search(folded):
        return []
    if not recall.private_text(line):
        return [line]
    if any(mark in line for mark in ("\x60", "{", "}", "|")):
        return []
    # A quantity or budget is not a credential. Use a neutral search synonym
    # only in those unambiguous phrases, without touching the archived bytes.
    result = []
    for sentence in BOUNDARY.split(line):
        if recall.private_text(sentence):
            sentence = TECHNICAL.sub("usage unit", sentence)
        if recall.private_text(sentence):
            if re.search(r"\b(?:secret|credential|password|passwd|passphrase|passcode)\b",recall._fold(sentence)):
                break
            continue
        if sentence:
            result.append(sentence)
    return result


def sensitive_section(text):
    # Reject split values before filtering individual lines. Markdown list markers,
    # quote prefixes, bold labels and inline formatting must not hide the key.
    labels = re.sub(r"(?m)^[ \t>*#_+\x60\-0-9.)|\x22']+", "", text)
    labels = re.sub(r"[*_\x60\x22']", "", labels)
    if re.search(r"(?im)^(?:password|passwd|passphrase|pwd|pin|token|bearer|api[ -]?key|key|credentials?|secret|(?:access|auth|refresh)[ -]?token|authorization|private[ -]?key|passcode|mot de passe|passwort|密码|パスワード)\s*(?:[:=|]|$)",labels):
        return True
    for line in labels.splitlines():
        # Check the normalized label, including compact and localized variants,
        # before deciding whether the next line could contain a detached value.
        field = re.split(r"[:=|]", line, 1)[0].strip()
        if field and len(field) <= 72 and (len(field) < len(line.strip()) or len(field.split()) <= 3):
            normalized = recall._fold(recall._clean(field)) + ":"
            # Long opaque values are redacted at line level. A matched field
            # name instead withholds the entire block, including following lines.
            if recall.private_term(normalized) or recall.SENSITIVE.search(OPAQUE.sub(" ",normalized)):
                return True
    return False


def _frontmatter(text):
    """Return metadata, header and body together. Invalid JSON must never expose a body."""
    opening = re.match(r"^[ \t]*---[ \t]*\n", text)
    if not opening:
        return {}, "", text
    closing = re.search(r"(?m)^[ \t]*---[ \t]*(?:\n|$)", text[opening.end():])
    if not closing:
        raise ValueError("Missing metadata boundary.")
    header = text[opening.end():opening.end()+closing.start()]
    if len(header.encode("utf8")) > 32768:
        raise ValueError("Metadata too large.")
    def unique(pairs):
        result = {}
        for key, value in pairs:
            key = key.casefold()
            if key in result:
                raise ValueError("Duplicate metadata field.")
            result[key] = value
        return result
    fields = {}
    if header.lstrip().startswith(("{", "[")):
        fields = json.loads(header, object_pairs_hook=unique)
        if not isinstance(fields, dict):
            raise ValueError("Unsupported metadata.")
    elif re.search(r"(?m)^[ \t]*[\[{]", header):
        raise ValueError("Unsupported flow metadata.")
    return fields, header, text[opening.end()+closing.end():]


def _aliases(fields):
    rows = fields.get("aliases", [])
    if not isinstance(rows, list):
        return []
    return [s for s in rows[:24] if isinstance(s, str) and 2 <= len(s) <= 80
            and re.fullmatch(r"[\w .+&'-]+", s) and not recall.private_text(s)
            and not CONTACT.search(s)]


def project_text(raw, rel, mtime, *, labels=None):
    """Never send front matter, raw paths or an entire private record to a client."""
    try:
        text = raw.decode("utf-8-sig").replace("\r\n","\n").replace("\r","\n")
    except UnicodeDecodeError:
        return None
    if ("\0" in text or recall.opted_out(text)
            or PRIVATE.search(text) or brain.private_mark(text) or Path(rel).name.casefold() in {"agents.md","claude.md","skill.md"}):
        return None
    if re.search(r"-----BEGIN [^\n]*PRIVATE KEY-----", text):
        return None
    try:
        fields, meta, text = _frontmatter(text)
    except (ValueError, RecursionError):
        return None
    if (any(str(fields[k]).lower() not in ("false", "no", "off", "0")
            for k in ("private", "exclude", "excluded") if k in fields)
            or str(fields.get("visibility", "internal")).lower() not in ("internal", "shared", "public")
            or not isinstance(fields.get("status", ""), str)
            or fields.get("status", "").strip().casefold() in
            ("excluded", "archived", "superseded", "private", "rejected", "secret", "true")):
        return None
    stamp = mtime / 1e9
    if meta:
        for field in re.finditer(r"(?im)^[ \t\x22']*(private|visibility|exclude|excluded)[\x22']?[ \t]*:[ \t]*(.*)$",meta):
            key,value=field[1].lower(),field[2].strip(" \t,\x22'").casefold()
            if value not in (("internal","public","shared") if key=="visibility" else ("false","no","off","0")):
                return None
        if re.search(r"(?i)[\x22']?(?:private|visibility)[\x22']?\s*:\s*[\[\x22' ]*(?:yes|true|on|private|secret|1)\b",meta):
            return None
        recorded = re.search(r'(?im)^\s*["\x27]?created_at["\x27]?\s*:\s*["\x27]?([0-9T:Z.+-]+)',meta)
        if recorded:
            try:
                stamp = datetime.fromisoformat(recorded[1].replace("Z","+00:00")).timestamp()
            except (ValueError, OSError, OverflowError):
                pass
    # A key can span multiple lines. Withhold its section, including continuations.
    # Fence contents never introduce new section boundaries.
    sections = [[]]
    fence = None
    for raw_line in text.splitlines():
        marker = re.match(r"^\s*(\x60{3,}|~{3,})", raw_line)
        if marker:
            if not fence:
                fence = marker[1][0]
            elif marker[1][0] == fence:
                fence = None
        if not fence and re.match(r"^#{1,6}\s+\S",raw_line):
            sections.append([])
        sections[-1].append(raw_line)
    lines = []
    in_code = False
    for section in sections:
        if sensitive_section("\n".join(section)):
            # Only earlier, complete paragraphs or list items can survive.
            # Never restart at a blank line or a bullet after a credential label.
            bad = next((i for i, row in enumerate(section) if sensitive_section(row)), 0)
            boundary = max((i for i,row in enumerate(section[:bad+1])
                            if not row.strip() or re.match(r"^(?:[-*+] |\d+[.)] )",row)), default=0)
            section = section[:boundary]
            if not section or sensitive_section("\n".join(section)):
                continue
        for line in section:
            if line.strip().startswith(("\x60\x60\x60","~~~")):
                in_code = not in_code
                continue
            if in_code or not line.strip() or line.lstrip().startswith(("<","![")):
                continue
            line = recall._clean(line)
            if recall.SENSITIVE.search(line) or recall.SENSITIVE.search(recall._fold(line)):
                # Opaque references and document IDs can be dropped. Never strip a
                # credential warning to make the remainder appear safe.
                line = OPAQUE.sub(" ",line)
            line = CONTACT.sub(" ",line)
            line = re.sub(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]",lambda m:m[2] or m[1].split("/")[-1],line)
            line = " ".join(line.split())
            if line:
                lines.extend(safe_prose(line))
    body = "\n".join(lines)
    if len(re.sub(r"\W","",body)) < 8 or recall.private_text(body) or VALUE.search(recall._fold(body)):
        return None
    if labels is not None:
        labels.extend(_aliases(fields))
    return brain.clipped(lines[0].strip("# ") or "Imported note",90),body,stamp


def inventory(home, label, folder, approval=None):
    label = _name(label)
    source = _root(folder.expanduser().absolute())
    if source.is_relative_to(home) or home.is_relative_to(source) or source in (Path.home(),Path(source.anchor)):
        raise ValueError("Choose a dedicated, separate local Markdown folder.")
    parent = brain.check(home/"Libraries")
    dest = brain.check(parent/label)
    items = manifest(source)
    if not items:
        raise ValueError("No visible Markdown found.")
    identity = sha(json.dumps([str(source), str(home), label, items],sort_keys=True).encode())[:24]
    summary = dict(collection=label, files=len(items), preview=identity, applied=False,
                   groups=dict(Counter(path.split("/")[0] if "/" in path else "." for path in items)))
    if approval is None:
        return summary
    if approval != identity or dest.exists():
        raise ValueError("Changed source or existing collection. Preview under a new name.")
    parent.mkdir(mode=0o700,exist_ok=True)
    with tempfile.TemporaryDirectory(dir=parent) as tmp:
        stage = Path(tmp)/"snapshot"
        stage.mkdir(mode=0o700)
        catalog = []
        aliases = {}
        for rel,(digest,mtime) in items.items():
            path = source/rel
            _root(path.parent)
            data = read(path,brain.MAX_BYTES)
            if sha(data)!=digest:
                raise ValueError("Changed Markdown. Preview again.")
            copied = stage/"originals"/rel
            copied.parent.mkdir(parents=True, exist_ok=True)
            with copied.open("xb") as out:
                out.write(data)
            os.utime(copied,ns=(mtime,mtime))
            labels = []
            entry = project_text(data,rel,mtime, labels=labels)
            if entry:
                catalog.append([rel, *entry])
                aliases[rel] = labels
        if manifest(source)!=items:
            raise ValueError("Source changed. Preview again.")
        pin = write_index(stage, catalog, aliases)
        (stage/"manifest.json").write_text(json.dumps(dict(files=items,index=pin,searchable=len(catalog))),encoding="utf8")
        stage.rename(dest)
    summary.update(applied=True,searchable=len(catalog),withheld=len(items)-len(catalog))
    return summary


def verify(home,label):
    base=_root(brain.check(home/"Libraries")/_name(label))
    data=json.loads(read(base/"manifest.json",16*1024**2))
    copies=manifest(_root(base/"originals"))
    index=index_hash(base/"lookup.sqlite3")
    return dict(files=len(copies), exact=(set(copies)==set(data["files"]) and
                all(copies[k][0]==data["files"][k][0] for k in copies)), index=index==data["index"],
                searchable=data["searchable"], digest=index)


def binding(home,label,path):
    base=_root(brain.check(home/"Libraries")/_name(label))
    section=_relative(path) if path!="." else ""
    folder=_root(base/"originals")
    for part in section.split("/") if section else ():
        if part not in {p.name for p in folder.iterdir()}:
            raise ValueError("Use the exact folder spelling from the archive.")
        folder=_root(folder/part)
    checked=verify(home,label)
    if not checked["exact"] or not checked["index"]:
        raise ValueError("Collection changed. Take a fresh snapshot.")
    return {"name":label,"section":section,"index":checked["digest"]}


def mounts(home,project):
    cfg=automation.read(automation.state(home)/"workspaces.json",{}).get(project.casefold(),{})
    return cfg.get("libraries",[]) if cfg.get("status","active")=="active" else []


def pages(catalog):
    for rel,title,body,stamp in catalog:
        prefix = sha(rel.encode())[:20]
        start = 0
        part = 1
        while True:
            end = min(len(body), start + LIMIT)
            if end < len(body):
                cut = body.rfind(" ", end - 2048, end)
                if cut > start:
                    end = cut
            source = prefix if part == 1 else f"{prefix}-p{part}"
            yield rel, source, title, body[start:end], stamp
            if end == len(body):
                break
            # Preserve phrases across boundaries without indexing a truncated secret.
            start = max(start + 1, end - 256)
            part += 1


def write_index(stage, catalog, aliases=None):
    """Bounded local postings avoid parsing other projects' text in the hook."""
    path = stage/"lookup.sqlite3"
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
          CREATE TABLE docs(id INTEGER PRIMARY KEY, path TEXT, source TEXT UNIQUE,
                            title TEXT, body TEXT, stamp REAL);
          CREATE TABLE headings(id INTEGER PRIMARY KEY, labels TEXT);
          CREATE TABLE terms(term TEXT, id INTEGER, PRIMARY KEY(term,id)) WITHOUT ROWID;
        """)
        for i,(rel,source,title,body,stamp) in enumerate(pages(catalog)):
            db.execute("INSERT INTO docs VALUES(?,?,?,?,?,?)",(i,rel,source,title,body,stamp))
            labels = (aliases or {}).get(rel, [])
            db.execute("INSERT INTO headings VALUES(?,?)", (i, json.dumps(labels)))
            words = set(lexical._tokens(title+" "+body+" "+" ".join(labels)))
            words.update(brain.terms(title+" "+body))
            db.executemany("INSERT INTO terms VALUES(?,?)", ((word,i) for word in words))
        db.commit()
    return index_hash(path)


def index_hash(path):
    info = brain.check(path).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink!=1 or info.st_size>512*1024**2:
        raise ValueError("Unsafe collection index.")
    with path.open("rb") as stream:
        if not os.path.samestat(info,os.fstat(stream.fileno())):
            raise ValueError("Index changed.")
        return hashlib.file_digest(stream,"sha256").hexdigest()


def records(root,project,query="",source=None,*,exact=False):
    home=root.parent
    selected=[]
    mounts_by_name={}
    for entry in mounts(home,project):
        mounts_by_name.setdefault(entry["name"],[]).append(entry)
    terms=sorted(lexical.topic_terms(query) | set(brain.terms(query)))[:96]
    if not terms and not source and not exact:
        return []
    for label,entries in mounts_by_name.items():
        if source and not source.startswith("Library/"+label+"/"):
            continue
        try:
            base=_root(brain.check(home/"Libraries")/_name(label))
            path=base/"lookup.sqlite3"
            pin=index_hash(path)
        except (ValueError, OSError):
            continue
        roots=[e["section"] for e in entries if e["index"]==pin]
        if not roots:
            continue
        params=[]
        filters=[]
        for part in roots:
            if not part:
                filters=["1"]
                params=[]
                break
            filters.append("substr(d.path,1,?)=?")
            params.extend([len(part)+1,part+"/"])
        where=" OR ".join(filters)
        if source:
            sql="SELECT 1,d.source,d.title,d.body,d.stamp FROM docs d WHERE d.source=? AND ("+where+")"
            params=[source.rsplit("/",1)[-1].removesuffix(".md"),*params]
        elif exact:
            sql="SELECT 1,d.source,d.title,d.body,d.stamp FROM docs d WHERE ("+where+")"
        else:
            marks=",".join("?" for _ in terms)
            # Compute frequency only among rows visible to this project. The
            # scoped CTE also works with older indexes that have no alias table.
            sql = f"""WITH scoped AS (
                SELECT t.term,d.id FROM terms t JOIN docs d ON d.id=t.id
                WHERE t.term IN ({marks}) AND ({where})
            ), weights AS (
                SELECT term,1.0/(1+count(*)) AS weight FROM scoped GROUP BY term
            )
            SELECT sum(weight) AS hits,d.source,d.title,d.body,d.stamp
            FROM scoped JOIN weights USING(term) JOIN docs d ON d.id=scoped.id
            GROUP BY d.id ORDER BY hits DESC,d.stamp DESC,d.id LIMIT 48"""
            params=[*terms,*params]
        try:
            with closing(sqlite3.connect(path.as_uri()+"?mode=ro&immutable=1",uri=True)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                has_labels = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='headings'").fetchone()
                for score,key,title,body,stamp in db.execute(sql,params):
                    name="Library/"+label+"/"+key+".md"
                    if source and source!=name:
                        continue
                    # The generated source identifier is intentionally opaque. Screen
                    # content separately so paths cannot look like bearer credentials.
                    if (recall.private_term(recall._fold(name)) or recall.private_text(title)
                            or recall.private_text(body)):
                        continue
                    labels = ()
                    if has_labels and not source and not exact:
                        record = db.execute("SELECT labels FROM headings JOIN docs USING(id) WHERE docs.source=?", (key,)).fetchone()
                        if record:
                            labels = tuple(_aliases({"aliases": json.loads(record[0])}))
                    selected.append((score,brain.Note(name,"Archive · "+title,"note",stamp,body,
                                                     search_aliases=labels)))
        except sqlite3.Error:
            continue
    return [n for _,n in sorted(selected,key=lambda r:(-r[0],-r[1].created))[:None if exact else 48]]


def register(commands):
    p=commands.add_parser("library",help="Preview, copy or verify an offline Markdown library.")
    p.add_argument("action",choices=("import","verify"))
    p.add_argument("name",type=_name)
    p.add_argument("--source",type=Path)
    p.add_argument("--apply",metavar="PREVIEW_ID")


def run(root,args):
    if args.action=="verify":
        result=verify(root.parent,args.name)
    elif not args.source:
        raise ValueError("Provide --source.")
    else:
        result=inventory(root.parent,args.name,args.source,args.apply)
    print(json.dumps(result,indent=2))
