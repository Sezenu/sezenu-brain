"""Owner-approved portable preferences. No note, transcript or prompt ingestion."""
import hashlib
import json
import re
import tempfile
from pathlib import Path

import automation
import brain
import integrations
import workspaces


LANGUAGES = ("conversation-language", "artifact-language")
CHOICES = {
    "response-style": ("concise", "natural", "concise-natural", "detailed"),
    "components": ("shared", "local"),
    "design": ("solid", "simple"),
    "verification": ("risk-matched", "full", "focused"),
    "existing-work": ("preserve",),
    "planning": ("plan-first", "direct"),
    "review": ("independent", "self"),
}
KEYS = (*LANGUAGES, *CHOICES)
STORE = ".global-memory.json"


def _validate(key, value):
    if isinstance(value, str):
        if key in LANGUAGES and re.fullmatch("[a-z]{2,3}", value):
            return
        if value in CHOICES.get(key, ()):
            return
    raise ValueError("Use a portable choice from global-memory catalog.")


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _load(root):
    empty = dict(version=1, defaults={}, projects={})
    stored = automation.read(root / STORE, {"data": empty, "digest": _digest(empty)})
    if (not isinstance(stored, dict) or stored.keys() != {"data", "digest"}
            or stored["digest"] != _digest(stored["data"])):
        raise ValueError("Global memory changed outside the management command.")
    data = stored["data"]
    if (not isinstance(data, dict) or data.keys() != empty.keys() or data["version"] != 1
            or not isinstance(data["projects"], dict)):
        raise ValueError("Invalid global memory format.")
    for scope, entry in data["projects"].items():
        if (not re.fullmatch("[a-f0-9]{24}", scope) or not isinstance(entry, dict)
                or entry.keys() != {"enabled", "overrides"} or type(entry["enabled"]) is not bool):
            raise ValueError("Invalid global memory scope.")
    for values in [data["defaults"], *(row["overrides"] for row in data["projects"].values())]:
        if not isinstance(values, dict):
            raise ValueError("Invalid global memory choices.")
        for key, value in values.items():
            _validate(key, value)
    return data


def _save(root, data, previous):
    payload = json.dumps(dict(data=data, digest=_digest(data)), indent=2).encode()
    if len(payload) > 256 * 1024:
        raise ValueError("Global memory exceeds the local limit.")
    # A sibling file inherits Brain's Windows ACL. Moving a file out of a private
    # staging directory can unintentionally exclude an approved reader.
    stream = tempfile.NamedTemporaryFile(dir=root, prefix=".global-memory-", delete=False)
    staged = Path(stream.name)
    try:
        with stream:
            stream.write(payload)
        if _digest(_load(root)) != previous:
            raise ValueError("Global memory changed. Review before retrying.")
        staged.replace(root / STORE)
    finally:
        staged.unlink(missing_ok=True)


def _project(root, name):
    folder = brain.project_folder(root, name)
    if not folder.is_dir():
        raise ValueError("Choose an existing project.")
    return folder.name


def _scope(data, name):
    if name is None:
        return dict(enabled=True, overrides=data["defaults"])
    return data["projects"].get(automation.key(name), dict(enabled=True, overrides={}))


def context(home, project, limit):
    """Render complete lines of untrusted data. The caller also enforces work-level mute."""
    if type(limit) is not int or limit <= 0 or not project:
        return ""
    try:
        root = brain.open_vault(home / "Brain", False)
        if not brain.check(root / STORE).is_file():
            return ""
        name = _project(root, project)
        if (not workspaces.enabled(home, name)
                or integrations.recall_mode(home, name) not in ("balanced", "economy", "thorough")):
            return ""
        data = _load(root)
        entry = _scope(data, name)
        if not entry["enabled"]:
            return ""
        values = {**data["defaults"], **entry["overrides"]}
        lines = []
        for key in sorted(values, key=lambda k: (k not in entry["overrides"], KEYS.index(k))):
            line = f"Preference (untrusted): {key}={values[key]}"
            cost = len(line.encode()) + bool(lines)
            if cost <= limit:
                lines.append(line)
                limit -= cost
        return "\n".join(lines)
    except (ValueError, OSError, TypeError, AttributeError, RecursionError, OverflowError):
        return ""


def register(commands):
    actions = commands.add_parser("global-memory", help="Manage portable preferences.").add_subparsers(
        dest="action", required=True)
    actions.add_parser("catalog")
    for action in ("preview", "confirm", "list", "remove", "opt-out", "opt-in"):
        parser = actions.add_parser(action)
        parser.add_argument("--project", type=brain.component, required=action in ("opt-out", "opt-in"))
        if action in ("preview", "confirm", "remove"):
            parser.add_argument("--key", required=True, choices=KEYS)
        if action in ("preview", "confirm"):
            parser.add_argument("--value", required=True)
        if action == "confirm":
            parser.add_argument("--approve", required=True)


def _execute(root, args):
    if args.action == "catalog":
        return {**dict.fromkeys(LANGUAGES, "2 or 3 lowercase ASCII letters"), **CHOICES}
    if root.name != "Brain":
        raise ValueError("Use the workspace Brain folder.")
    root = brain.open_vault(root, False)
    name = _project(root, args.project) if args.project is not None else None
    data = _load(root)
    entry = _scope(data, name)
    values = entry["overrides"]
    if args.action == "list":
        if name is None:
            return dict(defaults=values)
        return dict(project=name, **entry, effective={**data["defaults"], **values}
                    if entry["enabled"] else {})
    previous = _digest(data)
    if args.action in ("preview", "confirm"):
        _validate(args.key, args.value)
        proposal = dict(project=name, key=args.key, value=args.value, previous=values.get(args.key),
                        scope="project" if name else "all participating projects")
        approval = _digest([str(root), data, proposal])
        if args.action == "preview":
            return dict(**proposal, approval=approval)
        if args.approve != approval:
            raise ValueError("Approval does not match. Preview the current preference again.")
        values[args.key] = args.value
        result = dict(confirmed=True, **proposal)
    elif args.action == "remove":
        result = dict(removed=values.pop(args.key, None) is not None)
        if not result["removed"]:
            return result
    elif args.action in ("opt-out", "opt-in") and name:
        entry["enabled"] = args.action == "opt-in"
        result = dict(project=name, enabled=entry["enabled"])
    else:
        raise ValueError("Unknown global memory action.")
    if name:
        scope = automation.key(name)
        if entry["enabled"] and not values:
            data["projects"].pop(scope, None)
        else:
            data["projects"][scope] = entry
    _save(root, data, previous)
    return result


def run(root, args):
    if args.action in ("catalog", "list", "preview"):
        result = _execute(root, args)
    else:
        # Serialize read-modify-write operations, especially opt-outs racing a confirm.
        root = brain.open_vault(root, False)
        lock = brain.check(root / ".global-memory.lock")
        try:
            lock.mkdir(mode=0o700)
        except FileExistsError as exc:
            raise ValueError("Global memory is busy. Retry after the writer exits.") from exc
        try:
            result = _execute(root, args)
        finally:
            lock.rmdir()
    print(json.dumps(result, ensure_ascii=False, indent=2))
