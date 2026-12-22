"""Private routing table, per-project budgets and optional global hook setup."""
import hashlib
import json
import os
from pathlib import Path
import re

import brain

DEFAULTS = dict(builtin_memory="off", owner=4500, start=900, prompt=350, agent=450, hints={}, reminders=True, save_retry=True,
                agent_search="retry", translator=None)


def state(home):
    return brain.check(home / ".sezenu-state")


def read(path, default):
    if not brain.check(path).exists():
        return default
    if not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > 256 * 1024:
        raise ValueError("Invalid local automation setting.")
    return json.loads(path.read_text(encoding="utf8"))


def write(path, value):
    brain.check(path.parent).mkdir(mode=0o700, exist_ok=True)
    before = read(path, None)
    data = (json.dumps(value, indent=2, ensure_ascii=False) + "\n").encode()
    if len(data) > 256 * 1024:
        raise ValueError("Automation settings exceed the local limit.")
    brain.publish(path, data, lambda: read(path, None) == before)


def key(project):
    return hashlib.sha256(project.casefold().encode()).hexdigest()[:24]


def preferences(home, project):
    data = read(state(home) / ("policy-" + key(project) + ".json"), {})
    return {**DEFAULTS, **data}  # Keys that an earlier release wrote are kept and ignored.


def routes(home):
    return read(state(home) / "routes.json", {})


def main_checkout(folder, registered):
    """The registered checkout that owns a linked Git worktree. Both of Git's pointers must agree."""
    pointer = folder / ".git"
    try:
        if not pointer.is_file() or pointer.stat().st_size > 4096:
            return None
        match = re.fullmatch(r"gitdir: ([^\r\n]+)\s*", pointer.read_text(encoding="utf8"))
        private = Path(match[1]) if match else None
        if (not private or not private.is_absolute() or private.parent.name != "worktrees"
                or private.parent.parent.name != ".git"
                # Look at the name first. A crafted pointer must not reach another drive or a network share.
                or os.path.normcase(str(private.parents[2])) not in registered or (private / "gitdir").stat().st_size > 4096):
            return None
        back = Path((private / "gitdir").read_text(encoding="utf8").strip())
        return private.parents[2].resolve(strict=True) if os.path.samefile(back, pointer) else None
    except (OSError, ValueError):
        return None


def identify(home, cwd):
    """Return an exact registered ancestor. Stop at nested repository boundaries."""
    mapping = routes(home)
    for candidate in [cwd, *cwd.parents]:
        entry = mapping.get(os.path.normcase(str(candidate)))
        if not entry and (owner := main_checkout(candidate, mapping)):
            entry = mapping.get(os.path.normcase(str(owner)))
        if entry:
            return candidate, brain.component(entry)
        if (candidate / ".git").exists() or (candidate / ".hg").exists():
            break
    return None


def register_parsers(actions):
    for action in ("link", "unlink", "routes", "policy", "global-hooks"):
        p = actions.add_parser(action, help={
            "link": "Map an existing folder to a project for the global bridge.",
            "unlink": "Forget one global bridge mapping.",
            "routes": "List registered folders and project names.",
            "policy": "Set per-event budgets, role hints or reminders.",
            "global-hooks": "Preview, enable or remove one client-wide bridge.",
        }[action])
        p.add_argument("workspace", type=Path)
        if action in ("link", "unlink"):
            p.add_argument("--target", type=Path, required=True)
        if action == "link":
            p.add_argument("--project", type=brain.component)
        if action == "policy":
            p.add_argument("--project", type=brain.component, required=True)
            for name in ("start", "prompt", "agent"):
                p.add_argument("--" + name, type=int, help="Approximate token allowance (128–4000).")
            p.add_argument("--owner", type=int, help="Bytes for the notes about you at session start (0 to 8000).")
            p.add_argument("--builtin-memory", choices=("off", "import"), help="Copy Claude's feedback and user memory files.")
            p.add_argument("--agent-search", choices=("retry", "warn", "off"), help="English lookup verification in Balanced and Thorough.")
            p.add_argument("--save-retry", choices=("on", "off"), help="Request a single continuation for an unrecorded edit.")
            p.add_argument("--reminders", choices=("on", "off"))
            p.add_argument("--hint", action="append", metavar="ROLE=TOPIC")
            p.add_argument("--translator", help="Trusted local GGUF file for query rewriting, or off.")
        if action == "global-hooks":
            p.add_argument("--client", choices=("claude", "codex"), required=True)
            p.add_argument("--config-home", type=Path, help="Explicit client config directory.")
            p.add_argument("--remove", action="store_true")
            p.add_argument("--apply", action="store_true")


def configure(home, args):
    project = args.project
    settings = preferences(home, project)
    settings["hints"] = dict(settings["hints"])
    for name in ("start", "prompt", "agent"):
        value = getattr(args, name)
        if value is not None:
            if not 128 <= value <= 4000:
                raise ValueError("Budget must be 128 to 4000.")
            settings[name] = value
    if args.owner is not None:
        if not 0 <= args.owner <= 8000:
            raise ValueError("The owner allowance is 0 to 8000 bytes.")
        settings["owner"] = args.owner
    if args.builtin_memory:
        settings["builtin_memory"] = args.builtin_memory
    if args.agent_search:
        settings["agent_search"] = args.agent_search
    if args.save_retry:
        settings["save_retry"] = args.save_retry == "on"
    if args.reminders:
        settings["reminders"] = args.reminders == "on"
    if args.translator:
        if args.translator == "off":
            settings["translator"] = None
        else:
            from start import location
            source = location(Path(args.translator))
            if not source.is_file() or source.suffix.lower() != ".gguf" or str(source).startswith(("//", chr(92))):
                raise ValueError("Select a trusted local GGUF file.")
            settings["translator"] = str(source)
    for hint in args.hint or []:
        from recall import suppressed
        role, sep, topic = hint.partition("=")
        if not sep or not re.fullmatch(r"[\w.:-]{1,96}", role) or len(topic) > 180 or suppressed(topic):
            raise ValueError("Use --hint role=topic with a short, non-sensitive topic.")
        if topic.strip():
            settings["hints"][role.casefold()] = topic.strip()
        else:
            settings["hints"].pop(role.casefold(), None)
    if any(getattr(args, k, None) is not None for k in ("builtin_memory", "start", "owner", "prompt", "agent", "reminders", "agent_search", "translator", "hint", "save_retry")):
        write(state(home) / ("policy-" + key(project) + ".json"), settings)
    print(json.dumps(settings, ensure_ascii=False, indent=2))


def global_hooks(home, args):
    from clients import config, checked, earlier, encode, refresh, report_edited
    from start import location
    codex = args.client == "codex"
    env = "CODEX_HOME" if codex else "CLAUDE_CONFIG_DIR"
    directory = location(args.config_home or Path(os.environ.get(env) or Path.home() / (".codex" if codex else ".claude")))
    path = checked(directory, "hooks.json" if codex else "settings.json")
    data = config(home, None, None, args.client)
    old = [{"hooks": shape} for shape in earlier(home, None, None, args.client)]
    prior = path.read_bytes() if path.is_file() and path.stat().st_size <= 2**20 else None
    try:
        doc = json.loads(prior.decode("utf-8-sig")) if prior is not None else None
    except (ValueError, RecursionError):
        doc = None
    if args.remove and doc in old:
        data = prior
    replacement = None
    if not args.remove and prior not in (None, data) and isinstance(doc, dict) and isinstance(doc.get("hooks"), dict):
        _, edited, scopes = refresh(doc, home, args.client)
        if scopes == [(None, None)]:
            refresh(doc, home, args.client, ensure=(None, None))
            report_edited(path, edited)
            replacement = encode(doc)
    print("Target:", path)
    if not args.apply:
        print("Preview only. This registers commands for every session. Only mapped projects receive context.")
        print(data.decode())
        return
    if path.exists():
        existing = path.read_bytes()
        if replacement is not None:
            if replacement != existing:
                import safe_write
                print("Earlier file (keep private):", safe_write.replace(path, prior, replacement))
                if codex:
                    from clients import codex_review
                    codex_review()
            else:
                print("Already registered.")
            return
        if existing != data:
            raise ValueError("Existing settings preserved. Review the preview and integrate its hooks manually.")
        if args.remove:
            if path.read_bytes() != existing:
                raise ValueError("Settings changed during removal.")
            path.unlink()
            print("Removed the unchanged Sezenu definition.")
        else:
            print("Already registered.")
    elif not args.remove:
        if not routes(home):
            raise ValueError("Register a project folder with link first.")
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
        if codex:
            from clients import codex_review
            codex_review()
        else:
            print("Review the commands in your client. Open a fresh session.")


def manage(args):
    from start import location, workspace
    home = location(args.workspace)
    workspace(home)
    if args.action == "global-hooks":
        return global_hooks(home, args)
    if args.action == "policy":
        return configure(home, args)
    mapping = routes(home)
    if args.action == "routes":
        print(json.dumps(mapping, indent=2, ensure_ascii=False))
        return
    target = location(args.target)
    name = os.path.normcase(str(target))
    if args.action == "unlink":
        if name not in mapping:
            raise ValueError("This folder is not registered.")
        del mapping[name]
    else:
        if (not target.is_dir() or target == Path.home().resolve() or target == Path(target.anchor)
                or target.is_relative_to(home / "Brain") or (target != home and home.is_relative_to(target))):
            raise ValueError("Choose a dedicated existing project directory.")
        project = args.project or brain.component(target.name)
        if name in mapping and mapping[name] != project:
            raise ValueError("Unlink the current mapping before changing the project.")
        mapping[name] = project
        print("Registered:", target, "->", project)
    write(state(home) / "routes.json", mapping)
