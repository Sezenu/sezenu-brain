"""Install project skills and manage opt-in, local command hooks."""

import json
import os
from pathlib import Path
import shlex
import sys

from brain import component
from integrations import checkpoint_name

HERE = Path(__file__).resolve().parent
SKILLS = ("brain", "brain-recall", "brain-save", "brain-handoff", "brain-tasks",
          "brain-audit", "brain-doctor", "brain-update", "brain-welcome",
          "brain-import", "brain-inbox", "brain-receipt", "brain-brief",
          "brain-dump", "brain-review", "brain-history", "brain-discover", "brain-profile", "brain-capture", "brain-synthesis")
CLIENTS = {
    "claude": (".claude", ".claude/settings.local.json"),
    "codex": (".agents", ".codex/hooks.json"),
}
EVENTS = ("SessionStart", "UserPromptSubmit", "PreCompact", "SessionEnd")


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
    for filename in ("integrations.py", "memory_server.py", "workspace_tools.py", "index_store.py",
                     "Explorer.html", "capture.py", "release_info.py", "insights.py",
                     "dashboard.py", "evaluate.py", "collect.py", "semantic.py", "extensions.py", "desk.py"):
        yield filename, (HERE / filename).read_bytes()
    for name in SKILLS:
        raw = (HERE / "skills" / name / "SKILL.md").read_bytes()
        for folder, _ in CLIENTS.values():
            yield f"{folder}/skills/{name}/SKILL.md", raw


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


def command(workspace, target, project, client):
    args = [sys.executable, "-I", "-B", "-X", "utf8", str(workspace / "integrations.py"),
            "--project=" + project, "--root=" + str(target)]
    if any(any(ord(c) < 32 for c in value) for value in args):
        raise ValueError("Control characters in a hook command are unsupported.")
    if os.name != "nt":
        return shlex.join(args)
    if client == "claude":
        return "& " + " ".join("'" + a.replace("'", "''") + "'" for a in args)
    # Codex uses cmd.exe for the default Windows command shell.
    if any(any(c in a for c in '"%!') for a in args):
        raise ValueError('Windows hook paths and project names cannot contain double quotes, % or !.')
    return " ".join('"' + a + '"' for a in args)


def config(workspace, target, project, client):
    cmd = command(workspace, target, project, client)
    events = {}
    for event in EVENTS:
        handler = {"type": "command", "command": cmd, "timeout": 3 if event == "SessionEnd" else 5}
        if os.name == "nt" and client == "claude":
            handler["shell"] = "powershell"
        events[event] = [{"hooks": [handler]}]
    return (json.dumps({"hooks": events}, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def manage(args):
    from start import workspace, location, digest, ENGINE
    root = location(args.workspace)
    workspace(root)
    target = location(args.target) if args.target else root
    name = component(args.project)
    if (not target.is_dir() or target == Path.home().resolve() or target == Path(target.anchor)
            or target.is_relative_to(root / "Brain") or target == HERE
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
        data = config(root, target, name, client)
        exists = path.exists()
        matches = exists and path.is_file() and path.read_bytes() == data
        if args.action == "status":
            skills = sum(checked(root, f"{folder}/skills/{key}/SKILL.md").is_file() for key in SKILLS)
            state = "configured" if matches else "different settings" if exists else "off"
            print(f"{client}: {skills}/{len(SKILLS)} workspace skills, hooks {state}")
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
        print("Inspect the commands and approve project hooks in your client. Start a new session.")
        if root != target:
            print("Keep the generated settings private. They contain local paths. Skills stay in the workspace.")
