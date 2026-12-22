"""Private routing table, per-project budgets and optional global hook setup."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re

import brain

DEFAULTS = dict(start=900, prompt=350, agent=450, hints={}, reminders=True, learning=True, save_retry=True,
                autonomy="autonomous", review_limit=3, night_hour=3, context_budget=6000, agent_search="retry", model=None, translator=None)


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
    settings = {**DEFAULTS, **data}
    if settings["autonomy"] != "autonomous":
        settings["autonomy"] = "assisted"
        settings["learning"] = data.get("learning") is True
        settings["save_retry"] = data.get("save_retry") is True
    for option, low, high in (("review_limit", 0, 20), ("night_hour", 0, 23), ("context_budget", 512, 100000)):
        if type(settings[option]) is not int or not low <= settings[option] <= high:
            raise ValueError("Invalid autonomy policy.")
    return settings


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
    for action in ("link", "unlink", "routes", "policy", "global-hooks", "shortcut"):
        p = actions.add_parser(action, help={
            "link": "Map an existing folder to a project for the global bridge.",
            "unlink": "Forget one global bridge mapping.",
            "routes": "List registered folders and project names.",
            "policy": "Set per-event budgets, role hints, local model or reminders.",
            "global-hooks": "Preview, enable or remove one client-wide bridge.",
            "shortcut": "Create a dashboard shortcut without changing AI settings.",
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
            p.add_argument("--agent-search", choices=("retry", "warn", "off"), help="English lookup verification in Balanced and Thorough.")
            p.add_argument("--autonomy", choices=("autonomous", "assisted"))
            p.add_argument("--review-limit", type=int, help="Maximum independent claims per project per UTC day, 0–20.")
            p.add_argument("--night-hour", type=int, help="Local maintenance hour, 0–23.")
            p.add_argument("--context-budget", type=int, help="Soft estimate for cumulative memory output, 512–100000 units.")
            p.add_argument("--learning", choices=("on", "off"), help="Queue filtered correction excerpts for review.")
            p.add_argument("--save-retry", choices=("on", "off"), help="Request a single continuation for an unrecorded edit.")
            p.add_argument("--reminders", choices=("on", "off"))
            p.add_argument("--hint", action="append", metavar="ROLE=TOPIC")
            p.add_argument("--translator", help="Trusted local GGUF file for query rewriting, or off.")
            p.add_argument("--model", help="Local model folder, or off.")
        if action == "global-hooks":
            p.add_argument("--client", choices=("claude", "codex"), required=True)
            p.add_argument("--config-home", type=Path, help="Explicit client config directory.")
            p.add_argument("--remove", action="store_true")
            p.add_argument("--apply", action="store_true")
        if action == "shortcut":
            p.add_argument("--desktop", type=Path)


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
    if getattr(args, "autonomy", None) and settings["autonomy"] != args.autonomy:
        settings["autonomy"] = args.autonomy
        settings["save_retry"] = settings["learning"] = args.autonomy == "autonomous"
    for option, low, high in (("review_limit", 0, 20), ("night_hour", 0, 23), ("context_budget", 512, 100000)):
        value = getattr(args, option, None)
        if value is not None:
            if not low <= value <= high:
                raise ValueError(f"{option} must be between {low} and {high}.")
            settings[option] = value
    if args.agent_search:
        settings["agent_search"] = args.agent_search
    for flag in ("learning", "save_retry"):
        value = getattr(args, flag, None)
        if value is not None:
            settings[flag] = value == "on"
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
    if args.model:
        if args.model == "off":
            settings["model"] = None
        else:
            from start import location
            model = location(Path(args.model))
            if not model.is_dir():
                raise ValueError("Choose an existing local model folder.")
            settings["model"] = str(model)
    for hint in args.hint or []:
        from recall import suppressed
        role, sep, topic = hint.partition("=")
        if not sep or not re.fullmatch(r"[\w.:-]{1,96}", role) or len(topic) > 180 or suppressed(topic):
            raise ValueError("Use --hint role=topic with a short, non-sensitive topic.")
        if topic.strip():
            settings["hints"][role.casefold()] = topic.strip()
        else:
            settings["hints"].pop(role.casefold(), None)
    if any(getattr(args, k, None) is not None for k in ("start", "prompt", "agent", "reminders", "agent_search", "model", "translator", "hint", "save_retry", "learning", "autonomy", "review_limit", "night_hour", "context_budget")):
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
    if args.action == "shortcut":
        from desktop import create
        return create(home, args.desktop)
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
        import wiki_bridge
        wiki_bridge.revoke(home, mapping[name], target)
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
