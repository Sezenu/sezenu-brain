"""Opt-in project replication. A journal of revisions, one base per local file."""
from contextlib import contextmanager
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import time
import unicodedata

import brain
import recall
from sync_git import Git, require


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


def key(name):
    return unicodedata.normalize("NFC", name).casefold()


def portable(name, project):
    return (isinstance(name, str) and name.endswith(".md") and key(name) != key(project + ".md")
            and brain.component(name) == name and not name[:-3].endswith((" ", ".")))


def read(path, limit=256 * 1024):
    info = brain.check(path).lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= limit)
    with path.open("rb") as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())))
        data = stream.read(limit + 1)
    require(len(data) == info.st_size)
    return data


def text(data):
    return data.decode("utf-8-sig").replace("\r\n", "\n")


# Additional export boundary. Never export an import tree, a free-form file,
# a conversation dump, a private evidence path or a cross-project reference.
UNSAFE = re.compile(
    r"(?im)private[-_ ]?evidence|\.sezenu-state|(?:^|[/\\])\.env\b|"
    r"(?:[a-z]:[/\\](?:users|documents and settings)[/\\]|/(?:users|home)/)|"
    r"(?<!\w)[\w.+-]{1,80}@[\w.-]{1,100}\.[a-z]{2,20}\b|"
    r"\b(?:raw[ _-]?(?:prompt|transcript)|session[ _-]?transcript)\b|"
    r"^[ \t]{0,12}(?:#{1,6} )?(?:prompt|transcript|user|assistant|system|developer|tool)\s{0,4}[:：]|"
    r'[\x22\x27]role[\x22\x27]\s{0,4}:|<\|(?:im_start|im_end|assistant|user)\|>|'
    r"\[\[(?:Owner|Libraries|Notes)/|(?:^|[/\\])(?:Libraries|Imported)[/\\]")


def eligible(root, project, name, body, exclude):
    if not portable(name, project) or not isinstance(body, str) or len(body.encode()) > 256 * 1024:
        return False
    whole = name + "\n" + body
    if "\x00" in body or "\r" in body or UNSAFE.search(brain._seen(whole)) or exclude(whole):
        return False
    if any(p != project for p in re.findall(r"(?i)\bProjects[/\\]([^/\\\n]{1,200})[/\\]", whole)):
        return False
    header = brain._META.match(body)
    if not header or header[1] not in (*brain.KINDS, "task", "completion"):
        return False
    if header[3] not in (None, "agent", "owner") or datetime.fromisoformat(header[2]).tzinfo is None:
        return False
    if header[1] == "completion":
        # The engine deliberately omits the project line on completion files.
        if not re.fullmatch(r"Done [a-f0-9]{12}\.md", name) or "Project:" in header[0]:
            return False
    elif not header[0].endswith(f"Project: [[Projects/{project}/{project}|{project}]]\n"):
        return False
    path = root / "Projects" / project / name
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(body.encode())
    try:
        note = brain.read_note(root, path)
        if (not note or note.kind != header[1] or recall.withheld(note)
                or brain.private_mark("---\n" + note.body + "\n---")):
            return False
        if note.task_id:
            prefix = "Done" if note.kind == "completion" else "Task"
            return name == f"{prefix} {note.task_id}.md"
        return True
    finally:
        path.unlink()


def history(journal, project):
    require(isinstance(journal, list) and len(journal) <= 20000)
    entries, heads = {}, {}
    for row in journal:
        require(isinstance(row, list) and len(row) == 4)
        scope, name, parents, body = row
        require(scope == project and portable(name, project) and isinstance(parents, list)
                and (body is None or isinstance(body, str) and len(body.encode()) <= 256 * 1024))
        ident = digest(row)
        if ident in entries:
            continue
        require(all(isinstance(p, str) and p in entries and key(entries[p][1]) == key(name)
                    for p in parents) and parents == sorted(set(parents)))
        entries[ident] = row
        tips = heads.setdefault(key(name), set())
        tips.difference_update(parents)
        tips.add(ident)
    return entries, heads


@contextmanager
def exclusive(state):
    # OS locks release on exit, including crashes.
    with brain.check(state / "lock").open("a+b") as stream:
        require(os.fstat(stream.fileno()).st_nlink == 1)
        stream.seek(0)
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def install(path, old, body, state):
    # Place complete bytes exclusively. Keep the displaced inode for late writers.
    pending = state / "install.json"
    saved = state / ("previous-" + os.urandom(16).hex())
    with tempfile.NamedTemporaryFile(dir=state, delete=False) as stream:
        stream.write(body.encode())
        stream.flush()
        os.fsync(stream.fileno())
        ready = Path(stream.name)
    brain.publish(pending, encode([path.name, saved.name, ready.name, digest(body)]))
    if old is not None:
        require(read(path) == old, "Concurrent edit")
        path.rename(saved)
        require(read(saved) == old, "Concurrent edit preserved in recovery")
    os.link(ready, path)
    ready.unlink()
    pending.unlink()


def recover(folder, state, project):
    pending = brain.check(state / "install.json")
    if not pending.exists():
        return
    name, previous, temp, expected = json.loads(read(pending))
    require(portable(name, project) and re.fullmatch("previous-[a-f0-9]{32}", previous)
            and re.fullmatch("tmp[a-z0-9_]+", temp))
    path, saved, ready = (brain.check(p) for p in (folder / name, state / previous, state / temp))
    if ready.exists() and path.exists() and ready.samefile(path):
        ready.unlink()
    if saved.exists() and not path.exists():
        os.link(saved, path)
        saved.unlink()
    elif saved.exists() and path.exists() and digest(text(read(path))) != expected:
        raise ValueError("Interrupted install with concurrent edit. Inspect recovery files")
    ready.unlink(missing_ok=True)
    pending.unlink()


def reconcile(vault, project, state, transport, *, exclude=lambda value: False, preview=False,
              resolve=None, trusted_source=False):
    folder = brain.project_folder(vault, project)
    require(folder.name == project and folder.is_dir(), "Initialize the exact project first")
    if not preview:
        recover(folder, state, project)
    record = brain.check(state / "replica.json")
    last = json.loads(read(record, 8 << 20)) if record.exists() else {}
    base = last.get("base", {})
    tip, rows = transport.fetch()
    entries, heads = history(rows, project)
    length = last.get("length", 0)
    require(length <= len(rows) and (not last or digest(rows[:length]) == last["prefix"]),
            "Remote history lost or replaced")
    require(all(v in entries and key(entries[v][1]) == k for k, v in base.items()))
    local, incoming, conflicts, blocked = {}, [], {}, []
    counts = dict(sent=0, received=0, withheld=0, conflicts=0, missing=0)
    for path in folder.iterdir():
        if path.suffix.casefold() == ".md" and path.name != project + ".md":
            require(key(path.name) not in local, "Ambiguous local names")
            local[key(path.name)] = path
    if resolve:
        require(key(resolve) in local and key(resolve) in heads, "No local file to resolve")
    start = len(rows)
    with tempfile.TemporaryDirectory() as temp:
        def allowed(name, body):
            try:
                return eligible(Path(temp), project, name, body, exclude)
            except (ValueError, UnicodeError, OSError, OverflowError):
                return False

        for k in sorted(local.keys() | heads.keys()):
            tips, prior, path = heads.get(k, set()), base.get(k), local.get(k)
            name = path.name if path else entries[min(tips)][1]
            old = body = None
            if path:
                try:
                    old = read(path)
                    body = text(old)
                except (ValueError, OSError):
                    blocked.append(k)
                    continue
                if not allowed(name, body) or brain.copied_mark(path, body):
                    blocked.append(k)
                    if not prior or entries[prior][3] is None:
                        continue
                    body = None  # Retire a previously shared record without sharing the private edit.
            if not path and prior and entries[prior][3] is not None:
                counts["missing"] += 1
            same = next((r for r in tips if entries[r][1] == name and entries[r][3] == body), None)
            dirty = (body is not None if not prior else entries[prior][3] != body)
            resolving = resolve and key(resolve) == k
            if resolving:
                require(body is not None and last.get("conflicts", {}).get(k) == sorted(tips),
                        "Review current conflict heads before resolving")
            if same and not resolving:
                base[k] = same
            elif dirty or resolving:
                parents = sorted(tips) if resolving else [prior] if prior else []
                row = [project, name, parents, body]
                rev = digest(row)
                if rev not in entries:
                    rows.append(row)
                    entries[rev] = row
                    tips.difference_update(parents)
                    tips.add(rev)
                base[k] = rev
            elif len(tips) == 1:
                rev = next(iter(tips))
                _, remote_name, _, new = entries[rev]
                if new is None:
                    # Never remove an owner's file or resurrect it on the next run.
                    if path:
                        conflicts[k] = sorted(tips)
                    else:
                        base[k] = rev
                elif (path and (name != remote_name or k in blocked)) or not allowed(remote_name, new):
                    blocked.append(k)
                elif not trusted_source and (brain._META.match(new)[3] == "owner"
                        or body and brain._META.match(body)[3] == "owner"):
                    # A remote writer cannot manufacture a verified local quote.
                    conflicts[k] = sorted(tips)
                else:
                    incoming.append((folder / remote_name, old, new))
                    base[k] = rev
            if len(tips) > 1:
                conflicts[k] = sorted(tips)
    counts.update(sent=len(rows)-start, received=len(incoming), conflicts=len(conflicts),
                  withheld=len(set(blocked)))
    if preview:
        return counts
    if len(rows) > start:
        require(len(rows) <= 20000)
        transport.publish(tip, rows)
    for path, old, new in incoming:
        install(path, old, new, state)
    brain.publish(record, encode(dict(length=len(rows), prefix=digest(rows), base=base,
                                      conflicts=conflicts, counts=counts)))
    return counts


def sync(vault, project, repository, number, *, attempts=3, factory=Git, **options):
    vault = brain.open_vault(vault, False)
    require(brain.component(project) == project and brain.project_folder(vault, project).is_dir())
    root = brain.check(vault.parent / ".sezenu-state")
    root.mkdir(mode=0o700, exist_ok=True)
    state = brain.check(root / ("sync-" + digest([vault.name, project])[:24]))
    state.mkdir(mode=0o700, exist_ok=True)
    with exclusive(state):
        destination = brain.check(state / "binding.json")
        binding = encode([project, repository, number])
        if destination.exists():
            require(read(destination) == binding, "Different repository already bound")
        elif not options.get("preview"):
            brain.publish(destination, binding)
        transport = factory(brain.check(state / "objects.git"), repository, number, project)
        for attempt in range(attempts):
            try:
                return reconcile(vault, project, state, transport, **options)
            except RuntimeError:
                if attempt + 1 == attempts:
                    raise
                time.sleep(2 ** attempt)


def register(commands):
    parser = commands.add_parser("sync", help="Preview or sync one project with a private GitHub repository.")
    parser.add_argument("--project", required=True)
    parser.add_argument("--repository", required=True, help="Exact owner/repository")
    parser.add_argument("--repository-id", required=True, type=int)
    parser.add_argument("--apply", action="store_true")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--enable", action="store_true", help="Sync automatically at session start and after CLI saves.")
    mode.add_argument("--disable", action="store_true", help="Stop automatic sync. Keep the replica and history.")
    parser.add_argument("--resolve", metavar="FILE", help="Use reviewed local text for a recorded conflict.")


def setting(root, project):
    # Local opt-in is bound to this exact absolute vault, outside the note tree.
    directory = brain.check(root.parent / ".sezenu-state")
    return brain.check(directory / ("auto-sync-" + digest([str(root), project]) + ".json"))


def automatic(root, project, *, startup=False):
    if not project:
        return ""
    try:
        config = setting(root, project)
        if not config.is_file():
            return ""
        repository, number = json.loads(read(config))
        if startup:
            # Keep hook latency bounded even offline. A killed install is recoverable.
            import subprocess
            import sys
            result = subprocess.run([sys.executable, "-I", "-B", str(Path(__file__).with_name("brain.py")),
                                     "--vault", str(root), "sync", "--apply", "--project", project,
                                     "--repository", repository, "--repository-id", str(number)],
                                    capture_output=True, timeout=8)
            if result.returncode == 0:
                return ""
        else:
            counts = sync(root, project, repository, number, attempts=1)
            if counts["conflicts"] or counts["missing"] or counts["withheld"]:
                return "Project sync: " + json.dumps(counts)
            return ""
    except Exception:
        pass
    return "Project sync incomplete. Local notes remain available. Retry sync and check conflicts."


def run(root, args):
    config = setting(root, args.project)
    if args.disable:
        require(args.apply and not args.resolve)
        if config.exists():
            require(json.loads(read(config)) == [args.repository, args.repository_id])
            config.unlink()
        print("Automatic sync off")
        return
    require(not args.enable or args.apply)
    counts = sync(root, args.project, args.repository, args.repository_id,
                  preview=not args.apply, resolve=args.resolve)
    if args.enable:
        brain.publish(config, encode([args.repository, args.repository_id]))
    print("Applied" if args.apply else "Preview", json.dumps(counts))
    if counts["conflicts"] or counts["missing"]:
        raise SystemExit(3)
