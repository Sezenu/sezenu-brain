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
SKILL_GUIDES = {'brain': ('resume', 'brief', 'welcome'), 'brain-recall': ('search', 'discover', 'history'), 'brain-save': ('save', 'handoff', 'receipt', 'organize', 'profile'), 'brain-tasks': ('tasks',), 'brain-audit': ('audit', 'weekly', 'synthesis'), 'brain-import': ('import', 'capture', 'inbox'), 'brain-doctor': ('diagnose', 'maintenance')}
SKILLS = tuple(SKILL_GUIDES)
RETIRED = ('brain-brief', 'brain-welcome', 'brain-discover', 'brain-history', 'brain-handoff', 'brain-receipt', 'brain-dump', 'brain-profile', 'brain-review', 'brain-synthesis', 'brain-capture', 'brain-inbox', 'brain-update')
CLIENTS = {
    "claude": (".claude", ".claude/settings.local.json"),
    "codex": (".agents", ".codex/hooks.json"),
}
ORIGINAL_EVENTS = ("SessionStart", "UserPromptSubmit", "PreCompact", "SessionEnd")
EDITOR_EVENTS = ORIGINAL_EVENTS + ("SubagentStart", "PostToolUse", "Stop")
EVENTS = EDITOR_EVENTS + ("PreToolUse",)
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


def events_for(client):
    return EVENTS + ("PostToolUseFailure",) if client == "claude" else EVENTS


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
    for filename in ("update.py", "global_memory.py", "lesson_review.py", "distill.py", "coverage_report.py", "wiki_bridge.py", "shared_lessons.py",
                     "integrations.py", "welcome.py", "memory_server.py", "engines.py", "workspaces.py", "vault_library.py", "workspace_tools.py", "index_store.py",
                     "Explorer.html", "capture.py", "release_info.py", "insights.py",
                     "dashboard.py", "evaluate.py", "automation.py", "worklog.py", "continuity.py", "learning.py", "autonomy.py", "maintenance.py", "memory_review.py", "devices.py", "safe_write.py", "agent_lookup.py", "session_import.py", "session_sources.py", "evidence.py", "recall.py",
                     "lexical.py", "retrieval.py", "vector_index.py", "warm_encoder.py", "evaluate_languages.py", "evaluate_recall.py", "languages.json", "sezenu.ico", "collect.py", "semantic.py", "extensions.py", "desk.py"):
        yield filename, ((HERE.parent if filename == "Explorer.html" else HERE) / filename).read_bytes()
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


def command(workspace, target, project, client, legacy=False, previous=False):
    args = [sys.executable, "-I", "-B", "-X", "utf8", str(workspace / "integrations.py")]
    if target is None:
        args.append("--global-bridge")
    else:
        args.extend(["--project=" + project, "--root=" + str(target)])
    if not legacy:
        args.append("--client=" + client)
    if any(any(ord(c) < 32 for c in value) for value in args):
        raise ValueError("Control characters in a hook command are unsupported.")
    if os.name != "nt":
        return shlex.join(args)
    if client == "claude":
        # PowerShell also ends a quoted string at typographic single quotes.
        return "& " + " ".join("'" + re.sub("(['\u2018-\u201b])", r"\1\1", a) + "'" for a in args)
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


def config(workspace, target, project, client, legacy=False, previous=False, editor_only=False):
    cmd = command(workspace, target, project, client, legacy, previous)
    events = {}
    names = EDITOR_EVENTS if previous or editor_only else events_for(client)
    for event in ORIGINAL_EVENTS if legacy else names:
        handler = {"type": "command", "command": cmd, "timeout": 3 if event == "SessionEnd" else 5}
        if os.name == "nt" and client == "claude":
            handler["shell"] = "powershell"
        if not legacy and event in ("UserPromptSubmit", "SubagentStart"):
            handler["timeout"] = 15
        group = {"hooks": [handler]}
        if event in ("PreToolUse", "PostToolUseFailure"):
            group["matcher"] = "^(" + SHELL_MATCHER + ")$"
        elif event == "PostToolUse":
            extra = "" if previous or editor_only else "|" + SHELL_MATCHER
            group["matcher"] = "^(Edit|Write|MultiEdit|NotebookEdit|apply_patch" + extra + ")$"
        events[event] = [group]
    return (json.dumps({"hooks": events}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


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
        historical = (config(root, target, name, client, True),
                      config(root, target, name, client, previous=True))
        try:
            data = config(root, target, name, client)
            historical += (config(root, target, name, client, editor_only=True),)
        except ValueError:
            if args.action not in ("status", "disconnect") or prior not in historical:
                raise
            data = None
        matches = data is not None and prior == data
        legacy = not matches and prior in historical
        if legacy and args.action == "disconnect":
            matches, data = True, prior
        if legacy and args.action == "connect":
            raise ValueError("Old Sezenu hook definition. Disconnect it first, then connect again.")
        if args.action == "status":
            skills = sum(checked(root, f"{folder}/skills/{key}/SKILL.md").is_file() for key in SKILLS)
            state = "configured" if matches else "legacy hooks" if legacy else "different settings" if exists else "off"
            print(f"{client}: {skills}/{len(SKILLS)} workspace skills, hooks {state}")
            if client == "codex" and exists:
                codex_review()
            continue
        if exists and not matches:
            raise ValueError(f"Refusing to change existing or edited settings at {path}. "
                             "Select the other client or use another dedicated folder.")
        if args.action == "connect" and not exists:
            actions.append((path, data, False))
        elif args.action == "disconnect" and matches:
            actions.append((path, data, True))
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
        for path, data, remove in actions:
            if remove:
                if path.read_bytes() != data:
                    raise ValueError("Settings changed during disconnect.")
                path.unlink()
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
        if root != target:
            print("Keep the generated settings private. They contain local paths. Skills stay in the workspace.")
