"""Install project skills and manage opt-in, local command hooks."""

import json
import os
import re
from pathlib import Path
import shlex
import sys

from brain import component
from integrations import checkpoint_name

HERE = Path(__file__).resolve().parent
SKILL_GUIDES = {'brain': ('resume', 'welcome'), 'brain-recall': ('search', 'history'), 'brain-save': ('save', 'handoff', 'receipt'), 'brain-tasks': ('tasks',), 'brain-audit': ('audit',), 'brain-import': ('import', 'inbox'), 'brain-doctor': ('diagnose', 'maintenance')}
SKILLS = tuple(SKILL_GUIDES)
RETIRED = ('brain-brief', 'brain-welcome', 'brain-discover', 'brain-history', 'brain-handoff', 'brain-receipt', 'brain-dump', 'brain-profile', 'brain-review', 'brain-synthesis', 'brain-capture', 'brain-inbox', 'brain-update')
# Installed by an earlier release and no longer used. An update removes unchanged copies only.
RETIRED_FILES = (
    'evaluate.py', 'evaluate_languages.py', 'evaluate_recall.py',
    'Explorer.html', 'capture.py', 'dashboard.py', 'desk.py', 'sezenu.ico',
    'autonomy.py', 'distill.py', 'learning.py', 'lesson_review.py', 'maintenance.py', 'memory_review.py',
    'shared_lessons.py',
    'collect.py', 'devices.py', 'engines.py', 'extensions.py', 'insights.py', 'semantic.py', 'vector_index.py',
    'warm_encoder.py', 'wiki_bridge.py',
    'skills/brain/references/brief.md', 'skills/brain-audit/references/synthesis.md',
    'skills/brain-audit/references/weekly.md', 'skills/brain-import/references/capture.md',
    'skills/brain-recall/references/discover.md', 'skills/brain-save/references/organize.md',
    'skills/brain-save/references/profile.md',
)
CLIENTS = {
    "claude": (".claude", ".claude/settings.local.json"),
    "codex": (".agents", ".codex/hooks.json"),
}
ORIGINAL_EVENTS = ("SessionStart", "UserPromptSubmit", "PreCompact", "SessionEnd")
EVENTS = ORIGINAL_EVENTS + ("SubagentStart", "PostToolUse", "Stop")
SHELL_MATCHER = "Bash|PowerShell|Powershell|shell|shell_command|exec_command"


CODEX_REVIEW = (
    "Codex: open the connected folder, review project trust, then inspect new or changed "
    "Sezenu commands in /hooks (Desktop: Settings > Hooks). Approve only commands you trust. "
    "Start a fresh session and verify recall. Configuration alone cannot confirm delivery."
)


def codex_review():
    print(CODEX_REVIEW)
    if os.name == "nt":
        print("Windows: check that the client sandbox can run the same Python and read the "
              "workspace. See docs/HOOKS.md in the release.")


def checked(root, relative):
    """Use a fixed path inside an ordinary directory. Reject links, including dangling ones."""
    from start import plain
    path = root
    for part in Path(relative).parts:
        path = path / part
        try:
            plain(path)
        except FileNotFoundError:
            pass
    return path


def runtime_files():
    yield "bootstrap.py", (HERE.parent / "bootstrap.py").read_bytes()
    for filename in ("update.py", "global_memory.py", "coverage_report.py", "integrations.py", "welcome.py",
                     "memory_server.py", "workspaces.py", "vault_library.py", "workspace_tools.py",
                     "index_store.py", "word_index.py", "release_info.py", "automation.py", "worklog.py", "continuity.py",
                     "safe_write.py", "project_sync.py", "sync_git.py", "agent_lookup.py", "session_import.py", "session_sources.py",
                     "evidence.py", "owner.py", "recall.py", "lexical.py", "retrieval.py", "languages.json"):
        yield filename, (HERE / filename).read_bytes()
    for name, guides in SKILL_GUIDES.items():
        for relative in ("SKILL.md", *(f"references/{guide}.md" for guide in guides)):
            raw = checked(HERE.parent, f"skills/{name}/{relative}").read_bytes()
            for folder, _ in CLIENTS.values():
                yield f"{folder}/skills/{name}/{relative}", raw


def install_runtime(root):
    """Add absent bundled files only. Never replace a customized skill or hook."""
    pending = []
    for name, data in runtime_files():
        path = checked(root, name)
        if path.exists():
            if not path.is_file() or path.read_bytes() != data:
                raise ValueError(f"Local integration differs: {name}. Compare before upgrading.")
        else:
            pending.append((path, data))
    for path, data in pending:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(data)
    print(f"Workspace skills: {len(SKILLS)} each for Claude Code and Codex.")


def compile_runtime(root):
    """Hooks start often and never write bytecode. Python checks each file's hash and ignores a stale one."""
    import compileall
    import py_compile
    for name in ("brain.py", *(name for name, _ in runtime_files() if name.endswith(".py") and "/" not in name)):
        try:
            compileall.compile_file(root / name, quiet=2, invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
        except (OSError, ValueError):
            return  # Only speed is lost.


# Claude Code starts a hook program directly when it has "args". No shell, no quoting.
MINIMUM_CLAUDE = "2.1.139"
LIMITS = {"SessionEnd": 3, "PostToolUse": 10}
LIMIT = 20
EDIT_MATCHER = "Edit|Write|MultiEdit|NotebookEdit|apply_patch"


def arguments(workspace, target, project, client, python=None):
    """The hook program and its arguments. A missing client is the form before 2.1."""
    args = [python or sys.executable, "-I", "-B", "-X", "utf8", str(workspace / "integrations.py")]
    if target is None:
        args.append("--global-bridge")
    else:
        args.extend(["--project=" + project, "--root=" + str(target)])
    if client:
        args.append("--client=" + client)
    if any(any(ord(c) < 32 for c in value) for value in args):
        raise ValueError("Control characters in a hook command are unsupported.")
    return args


def command(workspace, target, project, client, legacy=False, previous=False, python=None, typographic=True):
    """One shell line: Codex today, and both clients up to 2.x."""
    args = arguments(workspace, target, project, None if legacy else client, python)
    if os.name != "nt":
        return shlex.join(args)
    if client == "claude":
        # PowerShell also ends a quoted string at typographic single quotes.
        quote = "(['\u2018-\u201b])" if typographic else "(')"
        return "& " + " ".join("'" + re.sub(quote, r"\1\1", a) + "'" for a in args)
    # Codex uses cmd.exe for the default Windows command shell.
    if any(any(c in a for c in '"%!') for a in args):
        raise ValueError('Windows hook paths and project names cannot contain double quotes, % or !.')
    quoted = " ".join('"' + a + '"' for a in args)
    if legacy or previous:
        return quoted
    # A leading quote is stripped by some Windows command hosts. Leave only
    # a shell-safe absolute interpreter bare, or launch via an explicit cmd.
    if re.fullmatch(r"[A-Za-z]:[\\/a-zA-Z0-9_.-]+", args[0]):
        return args[0] + " " + quoted[len(args[0])+3:]
    if any(c in a for a in args for c in "&|<>^()"):
        raise ValueError("Choose a Python and workspace path without shell operators.")
    return 'cmd.exe /d /s /c "' + quoted + '"'


def config(workspace, target, project, client, legacy=False, previous=False, editor_only=False,
           shell_events=False, python=None, typographic=True):
    """Today's definition, or with one of the flags the one an earlier release wrote."""
    old = legacy or previous or editor_only or shell_events
    if old or client == "codex":
        program = dict(command=command(workspace, target, project, client, legacy, previous, python, typographic))
    else:
        args = arguments(workspace, target, project, client, python)
        program = dict(command=args[0], args=args[1:])
    events = {}
    names = ORIGINAL_EVENTS if legacy else EVENTS
    if shell_events:
        names = EVENTS + ("PreToolUse",) + (("PostToolUseFailure",) if client == "claude" else ())
    for event in names:
        handler = {"type": "command", **program, "timeout": LIMITS.get(event, LIMIT)}
        if old:
            slow = not legacy and event in ("UserPromptSubmit", "SubagentStart")
            handler["timeout"] = 3 if event == "SessionEnd" else 15 if slow else 5
            if os.name == "nt" and client == "claude":
                handler["shell"] = "powershell"
        group = {"hooks": [handler]}
        if event in ("PreToolUse", "PostToolUseFailure"):
            group["matcher"] = "^(" + SHELL_MATCHER + ")$"
        elif event == "PostToolUse":
            extra = "|" + SHELL_MATCHER if shell_events else ""
            group["matcher"] = "^(" + EDIT_MATCHER + extra + ")$"
        events[event] = [group]
    return (json.dumps({"hooks": events}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def earlier(workspace, target, project, client, python=None):
    """Every definition an earlier release generated, as parsed event maps."""
    found = []
    for flags in (dict(legacy=True), dict(previous=True), dict(editor_only=True), dict(shell_events=True)):
        for typographic in (True, False):
            try:
                data = config(workspace, target, project, client, python=python, typographic=typographic, **flags)
            except ValueError:
                continue  # This form could never have been written for these paths.
            found.append(json.loads(data)["hooks"])
    return found


def _words(handler):
    """The program and arguments of a handler, in any form a release wrote."""
    line = handler.get("command")
    if not isinstance(line, str):
        return []
    if "args" in handler:
        args = handler["args"]
        return [line, *args] if isinstance(args, list) and all(isinstance(a, str) for a in args) else []
    if line.startswith("& '"):
        return [re.sub("(['\u2018-\u201b])\\1", r"\1", w) for w in re.findall(r"'((?:[^']|'')*)'", line)]
    if line.startswith('cmd.exe /d /s /c "'):
        line = line[len('cmd.exe /d /s /c "'):-1]
    if os.name == "nt":
        return [a or b for a, b in re.findall(r'"([^"]*)"|([^\s"]+)', line)]
    try:
        return shlex.split(line)
    except ValueError:
        return []


def _spelled(value):
    """For finding a path inside a command someone may have edited."""
    return os.path.normcase(re.sub("[\"'\u2018-\u201b]", "", value))


def owned(workspace, client, event, group):
    """None for other people's hooks. Otherwise (target, project, the group is exactly as generated).

    Only hooks that start this workspace's runtime count. The target and project are None for the
    global bridge, and False when an edited command no longer shows them.
    """
    handlers = group.get("hooks") if isinstance(group, dict) else None
    if not isinstance(handlers, list):
        return None
    script = workspace / "integrations.py"
    for handler in handlers:
        if not isinstance(handler, dict):
            continue
        words = _words(handler)
        text = " ".join(str(w) for w in (handler.get("command"), *(handler.get("args") or ())))
        if _spelled(str(script)) not in _spelled(text):
            continue
        options = dict(w[2:].split("=", 1) for w in words if w.startswith(("--project=", "--root=")))
        if "--global-bridge" in words:
            target = project = None
        elif {"project", "root"} <= options.keys():
            target, project = Path(options["root"]), options["project"]
        else:
            return False, False, False
        exact = False
        if re.fullmatch(r"python[\w.]*", Path(words[0]).name, re.I):
            try:
                known = earlier(workspace, target, project, client, words[0])
                known.append(json.loads(config(workspace, target, project, client, python=words[0]))["hooks"])
                exact = any(group in shape.get(event, []) for shape in known)
            except ValueError:
                pass
        return target, project, exact
    return None


def refresh(doc, workspace, client, ensure=None, remove=None):
    """Replace earlier Sezenu groups in parsed settings. Other hooks and edited groups stay as they are.

    ensure=(target, project) also adds that connection's missing events. Without it, events are added only
    to a file whose Sezenu events are exactly those of one release. remove=(target, project) takes that
    connection out instead. Returns the changed events, the events with an edited group and the
    connections seen.
    """
    hooks = doc["hooks"]
    changed, edited, scopes = [], [], {}
    for event, groups in list(hooks.items()):
        if not isinstance(groups, list):
            continue
        kept = []
        for group in groups:
            found = owned(workspace, client, event, group)
            if found is None:
                kept.append(group)
                continue
            target, project, exact = found
            scope = (target, project)
            if not exact:
                edited.append(event)
                kept.append(group)
                if target is not False:
                    scopes.setdefault(scope, set()).add(event)
                continue
            scopes.setdefault(scope, set()).add(event)
            if remove is not None:
                new = None if scope == remove else group
            else:
                new = json.loads(config(workspace, target, project, client))["hooks"].get(event, [None])[0]
            if new != group:
                changed.append(event)
            if new is not None and new not in kept:
                kept.append(new)
        if kept:
            hooks[event] = kept
        elif groups:
            del hooks[event]
    if remove is None:
        full = [set(ORIGINAL_EVENTS), set(EVENTS), set(EVENTS) | {"PreToolUse"},
                set(EVENTS) | {"PreToolUse", "PostToolUseFailure"}]
        wanted = [ensure] if ensure else [s for s, events in scopes.items() if events in full]
        for target, project in wanted:
            current = json.loads(config(workspace, target, project, client))["hooks"]
            for event, groups in current.items():
                existing = hooks.get(event, [])
                if event in edited or not isinstance(existing, list):
                    continue
                if not any((owned(workspace, client, event, g) or ())[:2] == (target, project) for g in existing):
                    hooks[event] = [*existing, groups[0]]
                    changed.append(event)
    return list(dict.fromkeys(changed)), list(dict.fromkeys(edited)), list(scopes)


def encode(doc):
    return (json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def report_edited(path, edited):
    if edited:
        print(f"Edited Sezenu hook left as it is in {path}: {', '.join(edited)}. Review it by hand.")


def migrate(workspace):
    """Move connections that can be found without searching: the workspace, linked folders and user settings."""
    import automation
    import safe_write
    from brain import blocked
    try:
        linked = [Path(folder) for folder in automation.routes(workspace)]
    except (OSError, ValueError):
        linked = []
    files = [(folder / name, client) for folder in dict.fromkeys([workspace, *linked])
             for client, (_, name) in CLIENTS.items()]
    for client, variable, default, name in (("claude", "CLAUDE_CONFIG_DIR", ".claude", "settings.json"),
                                             ("codex", "CODEX_HOME", ".codex", "hooks.json")):
        files.append((Path(os.environ.get(variable) or Path.home() / default) / name, client))
    moved = []
    for path, client in dict.fromkeys(files):
        try:
            if not path.is_file():
                continue
            if blocked(path) or blocked(path.parent) or path.stat().st_nlink != 1:
                print(f"Skipped a hidden or linked settings file, check its hooks by hand: {path}")
                continue
            if path.stat().st_size > 2**20:
                continue
            before = path.read_bytes()
            if b"integrations.py" not in before:
                continue
            doc = json.loads(before.decode("utf-8-sig"))
            if not isinstance(doc, dict) or not isinstance(doc.get("hooks"), dict):
                continue
            changed, edited, _ = refresh(doc, workspace, client)
            report_edited(path, edited)
            if changed:
                recovery = safe_write.replace(path, before, encode(doc))
                print(f"Moved Sezenu hooks in {path}. Earlier file (keep private): {recovery}")
                moved.append(path)
        except (OSError, ValueError, RecursionError) as error:
            print(f"Could not check hooks in {path}: {error}")
    return moved


def manage(args):
    from start import workspace, location, digest, ENGINE
    root = location(args.workspace)
    workspace(root)
    target = location(args.target) if args.target else root
    name = component(args.project)
    if (not target.is_dir() or target == Path.home().resolve() or target == Path(target.anchor)
            or target.is_relative_to(root / "Brain") or target in (HERE, HERE.parent)
            or (target != root and root.is_relative_to(target))):
        raise ValueError("Choose a dedicated project folder outside the vault and release.")
    clients = list(CLIENTS) if args.client == "both" else [args.client]
    if args.action == "connect":
        if digest(root / "brain.py") != digest(ENGINE):
            raise ValueError("Update the workspace from this release before connecting.")
        if checked(root, "integrations.py").read_bytes() != (HERE / "integrations.py").read_bytes():
            raise ValueError("The installed hook runtime differs. Review the workspace first.")
    actions = []
    for client in clients:
        folder, filename = CLIENTS[client]
        path = checked(target, filename)
        exists = path.exists()
        prior = path.read_bytes() if exists and path.is_file() else None
        data = config(root, target, name, client)
        current = prior == data
        doc, changed, edited, scopes = None, [], [], []
        if prior is not None and len(prior) <= 2**20:
            try:
                doc = json.loads(prior.decode("utf-8-sig"))
            except (ValueError, RecursionError):
                pass
        if isinstance(doc, dict) and isinstance(doc.get("hooks"), dict):
            changed, edited, scopes = refresh(doc, root, client)
        else:
            doc = None
        # A whole file written by an earlier release.
        legacy = bool(doc) and not current and json.loads(prior.decode("utf-8-sig")) in [
            {"hooks": shape} for shape in earlier(root, target, name, client)]
        if args.action == "status":
            skills = sum(checked(root, f"{folder}/skills/{key}/SKILL.md").is_file() for key in SKILLS)
            state = ("configured" if current else "legacy hooks" if legacy else "different settings" if exists else "off")
            print(f"{client}: {skills}/{len(SKILLS)} workspace skills, hooks {state}")
            report_edited(path, edited)
            if client == "codex" and exists:
                codex_review()
            continue
        if not exists:
            if args.action == "connect":
                actions.append((path, data, prior))
        elif args.action == "disconnect" and (current or legacy):
            actions.append((path, None, prior))
        elif args.action == "connect" and current:
            pass
        elif args.action == "connect" and scopes == [(target, name)]:
            # Our connection from an earlier release, possibly beside other hooks.
            changed += refresh(doc, root, client, ensure=(target, name))[0]
            report_edited(path, edited)
            if changed:
                actions.append((path, encode(doc), prior))
        else:
            raise ValueError(f"Refusing to change existing or edited settings at {path}. "
                             "Select the other client or use another dedicated folder.")
    if args.action == "status":
        runtime = checked(root, "integrations.py")
        print("Runtime:", "matches release" if runtime.is_file() and
              runtime.read_bytes() == (HERE / "integrations.py").read_bytes() else "missing or changed")
        saved = checked(root, ".sezenu-state/" + checkpoint_name(name))
        if saved.is_file():
            state = json.loads(saved.read_text(encoding="utf-8"))
            print(f"Latest checkpoint: {state['event']} at {state['at']}")
            print("Handoff:", state["handoff"] or "none")
            print("Open task IDs:", ", ".join(state["open_tasks"]) or "none")
        else:
            print("No checkpoint yet.")
        return
    written = []
    try:
        for path, data, prior in actions:
            if data is None:
                if path.read_bytes() != prior:
                    raise ValueError("Settings changed during disconnect.")
                path.unlink()
            elif prior is not None:
                import safe_write
                recovery = safe_write.replace(path, prior, data)
                print(f"Replaced earlier Sezenu hooks. Earlier file (keep private): {recovery}")
            else:
                path.parent.mkdir(exist_ok=True)
                with path.open("xb") as stream:
                    written.append(path)
                    stream.write(data)
    except Exception:
        for path in written:
            path.unlink(missing_ok=True)
        raise
    print(f"{args.action}: {len(actions)} settings files changed for {name}.")
    if args.action == "connect":
        if "codex" in clients:
            codex_review()
        if "claude" in clients:
            print("Inspect the commands and approve project hooks in Claude Code. Start a new session.")
            print(f"These hooks need Claude Code {MINIMUM_CLAUDE} or later.")
        if root != target:
            print("Keep the generated settings private. They contain local paths. Skills stay in the workspace.")
