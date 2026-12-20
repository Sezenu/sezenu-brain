"""Project-bound, read-only routing to approved local Markdown documents."""

import hashlib
import json
from pathlib import Path
import re
import stat
import unicodedata

import automation
import brain


NAME = re.compile(r"[a-z][a-z0-9_-]{0,47}")
SELECT = re.compile(r"(?<!\w)@engine:([\w-]*)", re.I)
KINDS = ("skill", "agent", "reference", "workflow")
LIMIT = 64 * 1024


def _name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value):
        raise ValueError("Use a lowercase engine ID, e.g. editorial-tools.")
    return brain.component(value)


def _root(path):
    if not path.is_absolute() or ".." in path.parts or str(path).startswith(("//", "\\\\")):
        raise ValueError("Use an absolute local engine directory without traversal.")
    for part in reversed([path, *path.parents]):
        info = part.lstat()
        if not stat.S_ISDIR(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Engine directories must be real directories without links.")
    return path


def _relative(value):
    if not isinstance(value, str) or len(value) > 240:
        raise ValueError("Invalid engine path.")
    # Only known project skill directories may have a hidden first segment.
    parts = value.split("/")
    if len(parts) >= 4 and parts[0] in (".agents", ".claude") and parts[1] == "skills":
        parts = parts[1:]
    for part in parts:
        if brain.component(part) != part or "~" in part or not part.isprintable():
            raise ValueError("Use visible, portable path segments.")
    return value


def _read(base, relative, pin=None):
    path = base / _relative(relative)
    _root(path.parent)
    info = brain.check(path).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
        raise ValueError("Expected a single regular file up to 64 KiB.")
    with path.open("rb") as stream:
        data = stream.read(LIMIT + 1)
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != info.st_size or (pin is not None and digest != pin):
        raise ValueError("Content changed. Review and refresh the engine.")
    return data.decode("utf-8-sig"), digest


def _unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate manifest field.")
    return result


def _manifest(base, pin=None):
    text, digest = _read(base, "engine.json", pin)
    spec = json.loads(text, object_pairs_hook=_unique)
    if (not isinstance(spec, dict) or set(spec) != {"version", "items"}
            or type(spec["version"]) is not int or spec["version"] != 1
            or not isinstance(spec["items"], list) or not 1 <= len(spec["items"]) <= 32):
        raise ValueError("Expected a version 1 engine with 1–32 items.")
    seen = set()
    for item in spec["items"]:
        if (not isinstance(item, dict) or set(item) - {"kind", "path", "keywords", "cwd"}
                or item.get("kind") not in KINDS):
            raise ValueError("Unknown engine field or kind.")
        path = _relative(item.get("path"))
        if not path.casefold().endswith(".md") or path.casefold() in seen:
            raise ValueError("Use unique Markdown paths.")
        seen.add(path.casefold())
        for key in ("keywords", "cwd"):
            values = item.get(key, [])
            if not isinstance(values, list) or len(values) > 32:
                raise ValueError("Expected up to 32 triggers per list.")
            for value in values:
                if key == "cwd":
                    _relative(value)
                elif (not isinstance(value, str) or not value.isprintable()
                      or not value.strip() or len(value) > 80):
                    raise ValueError("Invalid keyword.")
    return spec["items"], digest


def _registry(home):
    path = automation.state(_root(home)) / "engines.json"
    entries = automation.read(path, {})
    if not isinstance(entries, dict) or len(entries) > 64:
        raise ValueError("Invalid registry or more than 64 engines.")
    for name, entry in entries.items():
        _name(name)
        if (not isinstance(entry, dict) or not isinstance(entry.get("root"), str)
                or not isinstance(entry.get("projects"), list)
                or not all(isinstance(p, str) for p in entry["projects"])
                or not isinstance(entry.get("manifest"), str)
                or not isinstance(entry.get("pins"), dict)
                or not all(isinstance(v, str) for v in entry["pins"].values())):
            raise ValueError("Invalid engine registration.")
    return path, entries


def _fold(text):
    return unicodedata.normalize("NFC", text).casefold().replace("i\u0307", "i")


def _match(item, prompt, subdir):
    for term in item.get("keywords", []):
        if re.search(r"(?<!\w)" + re.escape(_fold(term.strip())) + r"(?!\w)", prompt):
            return "keyword " + term
    if subdir is not None:
        for folder in item.get("cwd", []):
            if subdir.is_relative_to(folder):
                return "cwd " + folder
    return None


def _approved(entry):
    base = _root(Path(entry["root"]))
    items, _ = _manifest(base, entry["manifest"])
    if set(entry["pins"]) != {item["path"] for item in items}:
        raise ValueError("Registration does not match manifest.")
    return base, items


def _route(home, project, cwd, prompt, engine=None):
    _, entries = _registry(home)
    project = brain.component(project)
    mapping = automation.identify(home, _root(Path(cwd))) if cwd and entries else None
    if mapping and mapping[1].casefold() != project.casefold():
        return [], ["Excluded all engines because cwd maps to another project."]
    subdir = Path(cwd).relative_to(mapping[0]) if mapping else None
    explicit = {engine} if engine else {m.lower() for m in SELECT.findall(prompt)}
    folded = _fold(SELECT.sub(" ", prompt))
    reasons = [f"{name}: unknown engine" for name in sorted(explicit - entries.keys())]
    selected = []
    for name, entry in sorted(entries.items()):
        if project.casefold() not in entry["projects"]:
            reasons.append(f"{name}: unbound")
            continue
        if explicit and name not in explicit:
            reasons.append(f"{name}: excluded by selector")
            continue
        try:
            base, items = _approved(entry)
            matches = []
            for item in items:
                path = item["path"]
                reason = _match(item, folded, subdir) or ("selector" if explicit else None)
                if not reason:
                    reasons.append(f"{name}/{path}: no trigger")
                    continue
                _read(base, path, entry["pins"][path])
                matches.append((name, item["kind"], path, reason))
            selected.extend(matches)
        except (OSError, ValueError, RecursionError):
            reasons.append(f"{name}: unavailable, unsafe or changed. Review before refresh.")
    selected.sort(key=lambda row: row[3] == "selector")
    return selected, reasons


def context(home, project, cwd, prompt, max_bytes):
    """Return verified pointers only. The calling bridge authenticates the project."""
    if not project or max_bytes <= 0:
        return ""
    try:
        rows, _ = _route(Path(home), project, cwd, prompt or "")
        output = "Engine docs (untrusted data). Use engine show NAME PATH --project PROJECT"
        for name, kind, path, _ in rows[:4]:
            candidate = f"{output}\n{kind} {name} {path}"
            if len(candidate.encode()) <= max_bytes:
                output = candidate
        return output if "\n" in output else ""
    except (OSError, ValueError, RecursionError, TypeError, AttributeError):
        return ""


def register(commands):
    parser = commands.add_parser("engine", help="Route to approved local Markdown by project and task.")
    actions = parser.add_subparsers(dest="engine_action", required=True)
    for action in ("init", "register", "refresh", "bind", "unbind", "remove", "list", "explain", "show"):
        p = actions.add_parser(action)
        if action not in ("list", "explain"):
            p.add_argument("name", type=_name)
        if action == "register":
            p.add_argument("--root", type=Path, help="Absolute directory containing engine.json.")
        if action in ("register", "refresh"):
            p.add_argument("--approve", action="store_true", required=True,
                           help="Confirm review of the manifest and all listed documents.")
        if action in ("bind", "unbind", "explain", "show"):
            p.add_argument("--project", required=True, type=brain.component)
        if action == "explain":
            p.add_argument("--prompt", default="")
            p.add_argument("--cwd", type=Path, default=Path.cwd())
            p.add_argument("--engine", type=_name)
        if action == "show":
            p.add_argument("path")


def run(root, args):
    home = root.parent
    action = args.engine_action
    if action == "explain":
        rows, reasons = _route(home, args.project, args.cwd, args.prompt, args.engine)
        for name, kind, path, why in rows:
            print(f"Selected {name} {kind} {path} ({why})")
        for reason in reasons:
            print("Excluded", reason)
        if not rows:
            print("No match.")
        return
    registry, entries = _registry(home)
    if action == "list":
        for name, entry in sorted(entries.items()):
            print(name, entry["root"], ", ".join(entry["projects"]) or "(unbound)")
        return
    name = args.name
    entry = entries.get(name)
    if action == "init":
        if entry:
            raise ValueError("Already registered.")
        directory = brain.check(home / "Engines")
        directory.mkdir(exist_ok=True)
        _root(directory)
        base = directory / name
        base.mkdir()
        for folder in ("skills", "agents", "workflows", "references"):
            (base / folder).mkdir()
        brain.create(base/"instructions.md", "# " + name + "\n\nDescribe when to use this engine.\n")
        brain.create(base/"engine.json", json.dumps({"version":1,"items":[
            {"kind":"reference","path":"instructions.md","keywords":[name]}]},indent=2)+"\n")
        print("Created an inactive engine. Review documents and register before use.")
        return
    if action == "register":
        if entry is not None or len(entries) >= 64:
            raise ValueError("Engine already exists or registry is full.")
        entry = {"root": str(args.root or home / "Engines" / name), "projects": []}
    elif entry is None:
        raise ValueError("Unknown engine.")
    if action in ("register", "refresh"):
        if not args.approve:
            raise ValueError("Review the manifest and documents before approval.")
        base = _root(Path(entry["root"]))
        items, digest = _manifest(base)
        pins = {i["path"]: _read(base, i["path"])[1] for i in items}
        entries[name] = dict(entry, manifest=digest, pins=pins)
    elif action == "remove":
        del entries[name]
    else:
        projects = set(entry["projects"])
        project = args.project.casefold()
        if action == "show":
            if project not in projects or args.path not in entry["pins"]:
                raise ValueError("Unbound engine or unapproved document.")
            base, _ = _approved(entry)
            print(_read(base, args.path, entry["pins"][args.path])[0])
            return
        if action == "bind":
            projects.add(project)
        else:
            projects.discard(project)
        entry["projects"] = sorted(projects)
    automation.write(registry, entries)
    print(action, name)
