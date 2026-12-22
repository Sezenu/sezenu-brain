"""Opt-in client config previews, selective hook merging and local installation checks."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import automation
import brain
import clients

PLATFORMS = ("opencode", "hermes", "kiro", "antigravity", "openbot", "pi")


def register(actions):
    setup = actions.add_parser("onboard", help="Preview a project setup and test a fresh session.")
    setup.add_argument("workspace", type=Path)
    setup.add_argument("--project", type=brain.component, required=True)
    setup.add_argument("--client", choices=tuple(clients.CLIENTS), required=True)
    setup.add_argument("--preference", type=brain.line)
    setup.add_argument("--inherit-access", action="store_true")
    setup.add_argument("--apply", action="store_true")
    setup.add_argument("--target", type=Path)
    for name in ("adapter", "merge-hooks", "verify-setup"):
        p = actions.add_parser(name)
        p.add_argument("workspace", type=Path)
        p.add_argument("--project", required=True, type=brain.component)
        if name == "adapter":
            p.add_argument("--client", choices=PLATFORMS, required=True)
            p.add_argument("--output", type=Path)
        else:
            p.add_argument("--client", choices=tuple(clients.CLIENTS), required=True)
            p.add_argument("--target", type=Path)
            if name == "merge-hooks":
                p.add_argument("--global-home", type=Path)
                p.add_argument("--remove", action="store_true")
                p.add_argument("--apply", metavar="PREVIEW_ID")


def adapter(home, project, client):
    folder = brain.project_folder(home / "Brain", project)
    if not folder.is_dir() or folder.name != project:
        raise ValueError("Choose an existing project by its exact name.")
    if any(x in str(home) + project + sys.executable for x in ("{", "}", "$", "\r", "\n")):
        raise ValueError("Avoid environment or template expressions in paths and names.")
    server = dict(command=sys.executable, args=["-I", "-B", str(home / "memory_server.py"), "--project="+project])
    if client == "pi":
        # A read-only, named slash command. No prompt monitor or automatic session capture.
        prefix = [sys.executable, "-I", "-B", str(home / "brain.py"), "--vault", str(home / "Brain"),
                  "search", "--project="+project, "--limit", "3", "--json", "--"]
        return """import { execFile } from "node:child_process";
import { promisify } from "node:util";
const [exe, ...args] = """ + json.dumps(prefix) + """;
export default function (pi) {
  pi.registerCommand("sezenu", {
    description: "Read project notes using /sezenu topic",
    handler: async (topic, ctx) => {
      if (!topic.trim()) return ctx.ui.notify("Provide search terms.", "warning");
      try {
        const { stdout } = await promisify(execFile)(exe, [...args, topic], {timeout: 10000, maxBuffer: 65536});
        ctx.ui.notify(JSON.parse(stdout).map(row => row.title + " · " + row.source).join("\\n") || "No matches", "info");
      } catch { ctx.ui.notify("Project search unavailable", "error"); }
    }
  });
}
"""
    if client == "opencode":
        settings = {"mcp": {"servers": {"sezenu": dict(type="local", command=[server["command"], *server["args"]])}}}
    elif client == "hermes":
        settings = {"mcp_servers": {"sezenu": server}}
    else:
        settings = {"mcpServers": {"sezenu": server}}
        if client == "openbot":
            settings = {"tools": settings}
    return json.dumps(settings, indent=2) + "\n"


def strict_object(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate settings keys. Resolve manually.")
    return dict(pairs)


def shown(events):
    """The SessionStart program as one line a person can read."""
    handler = events["SessionStart"][0]["hooks"][0]
    if "args" not in handler:
        return handler["command"]
    return " ".join(f'"{word}"' if " " in word else word for word in (handler["command"], *handler["args"]))


def merge(home, target, project, client, global_home=None, remove=False, apply=None):
    from start import location
    directory = location(global_home or target)
    if not directory.is_dir() or directory.is_relative_to(home / "Brain") or directory == Path(directory.anchor):
        raise ValueError("Choose a dedicated client settings directory.")
    if global_home:
        if not remove and project not in automation.routes(home).values():
            raise ValueError("Link the project first. The global bridge covers all linked projects.")
        relative = "hooks.json" if client == "codex" else "settings.json"
    else:
        if directory == Path.home() or (directory != home and home.is_relative_to(directory)):
            raise ValueError("Choose a dedicated project directory.")
        relative = clients.CLIENTS[client][1]
    path = clients.checked(directory, relative)
    scope = (None, None) if global_home else (directory, project)
    generated = clients.config(home, *scope, client)
    expected = json.loads(generated)["hooks"]
    if path.exists() and (not path.is_file() or path.stat().st_size > 2**20):
        raise ValueError("Invalid or oversized settings.")
    before = path.read_bytes() if path.exists() else None
    doc = json.loads((before if before is not None else b"{}").decode("utf-8-sig"), object_pairs_hook=strict_object)
    if not isinstance(doc, dict) or not isinstance(doc.setdefault("hooks", {}), dict):
        raise ValueError("Expected an object with a hooks object.")
    for event, existing in doc["hooks"].items():
        if not isinstance(existing, list) or not all(isinstance(group, dict) for group in existing):
            raise ValueError("Incompatible hook layout. Integrate manually.")
        ours = 0
        for group in existing:
            found = clients.owned(home, client, event, group)
            if found and found[:2] == scope:
                ours += found[2]
                continue
            encoded = json.dumps(group).casefold()
            if not remove and "integrations.py" in encoded and ("--global-bridge" in encoded or "--project" in encoded):
                raise ValueError("Another Sezenu connection exists. Review before merging.")
        if ours > 1 and not remove:
            raise ValueError("Repeated Sezenu hook. Review manually.")
    changed, edited, _ = clients.refresh(doc, home, client, ensure=None if remove else scope,
                                         remove=scope if remove else None)
    data = (json.dumps(doc, indent=2, ensure_ascii=False, allow_nan=False)+"\n").encode()
    if len(data) > 2**20:
        raise ValueError("Merged settings are too large.")
    token = hashlib.sha256(str(path).encode() + (before or b"") + data + generated).hexdigest()[:24]
    info = dict(path=str(path), preview=token, changed=changed, action="remove" if remove else "add",
                command=shown(expected), applied=False)
    if edited:
        info["edited_left_unchanged"] = edited
    if apply is None or not changed:
        return info
    if token != apply:
        raise ValueError("Settings or plan changed. Preview again.")
    path.parent.mkdir(exist_ok=True)
    path = clients.checked(directory, relative)
    if before is None:
        with path.open("xb") as stream:
            stream.write(data)
    else:
        import safe_write
        info["recovery"] = str(safe_write.replace(path, before, data))
    info["applied"] = True
    return info


def codex_diagnostics(home, project, configured):
    """Read historical project evidence without creating a database or invoking a client."""
    from contextlib import closing
    import sqlite3
    import agent_lookup

    report = dict(trust="unverified", review=clients.CODEX_REVIEW, last_lookup=None)
    if configured:
        report["runtime_check_argv"] = [sys.executable, "-I", "-B", str(home / "brain.py"), "--version"]
    else:
        report["settings"] = "Local hooks differ or are absent. Check the target, installer Python and global routing."
    path = brain.check(automation.state(home) / "lookups.sqlite3")
    try:
        if path.is_file() and path.stat().st_nlink == 1:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=.3)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                row = db.execute("SELECT status, issued, hits FROM lookups WHERE project=? AND client='codex' "
                                 "ORDER BY rowid DESC LIMIT 1", (agent_lookup.scope(project),)).fetchone()
                if row:
                    status, issued, hits = row
                    if status in agent_lookup.PENDING:
                        import time
                        if time.time() - issued >= agent_lookup.LIFETIME:
                            status = "expired"
                    report["last_lookup"] = dict(status=status, issued=issued, hits=hits)
    except (sqlite3.Error, OSError, TypeError, ValueError):
        report["lookup_history"] = "unavailable"
    last = report["last_lookup"]
    if last is None:
        report["next"] = "No recorded Codex lookup here. Check /hooks and recall mode. Balanced may skip a lookup."
    elif last["status"] in (*agent_lookup.PENDING, "expired", "missed"):
        report["next"] = ("A request was recorded. Check Python and workspace access inside the sandbox, "
                          "then check whether agent-search was allowed to write its local result.")
    else:
        report["next"] = "Historical only. Confirm the current answer and its source in a new session."
    return report


def hooks_configured(home, project, client, target):
    local = clients.checked(target, clients.CLIENTS[client][1])
    expected = json.loads(clients.config(home, target, project, client))["hooks"]
    if not local.is_file():
        return False
    hooks = json.loads(local.read_text(encoding="utf-8-sig")).get("hooks", {})
    return all(g[0] in hooks.get(k, []) for k, g in expected.items())


def fresh_session(client):
    """Return True, False or a plain note when the computer could not finish the check."""
    # Exercise a separate disposable notebook. Never run an existing user's configured command.
    import start
    from contextlib import redirect_stdout
    from io import StringIO
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as temp:
        demo = Path(temp).resolve()/"Fresh workspace"
        with redirect_stdout(StringIO()):
            start.install(demo)
        marker = os.urandom(6).hex()
        try:
            subprocess.run([sys.executable, "-I", "-B", demo/"brain.py", "handoff", "--project", "Trial",
                            "--done", "Calibration "+marker, "--next", "Confirm receipt"], cwd=demo, check=True,
                           capture_output=True, timeout=60)
            event = json.dumps(dict(hook_event_name="SessionStart", session_id="fresh-"+marker, cwd=str(demo)))
            proc = subprocess.run([sys.executable, "-I", "-B", demo/"integrations.py", "--project=Trial",
                                   "--root="+str(demo), "--client="+client], cwd=demo, input=event.encode(),
                                  capture_output=True, timeout=60)
            return marker.encode() in proc.stdout
        except subprocess.CalledProcessError:
            return False
        except (subprocess.TimeoutExpired, OSError):
            return "timed out, run verify-setup again"


def claude_version():
    """The command-line client, when one is on PATH. Desktop apps carry their own copy."""
    import shutil
    found = shutil.which("claude")
    report = dict(required=clients.MINIMUM_CLAUDE, found=None)
    if found:
        try:
            out = subprocess.run([found, "--version"], capture_output=True, text=True, timeout=60).stdout
        except (subprocess.TimeoutExpired, OSError):
            return report
        if match := re.match(r"(\d+)\.(\d+)\.(\d+)", out.strip()):
            report["found"] = ".".join(match.groups())
            report["supported"] = tuple(map(int, match.groups())) >= tuple(map(int, clients.MINIMUM_CLAUDE.split(".")))
    return report


def verify(home, project, client, target):
    from start import location
    target = location(target or home)
    configured = hooks_configured(home, project, client, target)
    passed = fresh_session(client)
    import continuity
    report = continuity.report(home, project)
    matches = all(clients.checked(home, name).is_file() and (home/name).read_bytes() == data
                  for name, data in clients.runtime_files())
    result = dict(runtime_matches=matches, local_hooks=configured, synthetic_fresh_session=passed,
                observed_client=report["hooks"].get(client), outstanding=len(report["gaps"]))
    if client == "codex":
        result["codex"] = codex_diagnostics(home, project, configured)
    else:
        result["claude_code"] = claude_version()
    return result


def target_plan(home, target, project, client):
    """Refuse an unsafe or conflicting project folder before anything is written."""
    from start import location
    folder = location(target)
    if (not folder.is_dir() or folder.is_relative_to(home) or home.is_relative_to(folder)
            or folder in (clients.HERE, clients.HERE.parent)):
        raise ValueError("Choose an existing project folder separate from the workspace.")
    settings = clients.checked(folder, clients.CLIENTS[client][1])
    if settings.parent.exists() and not settings.parent.is_dir():
        raise ValueError(f"Expected a folder at {settings.parent}. Review it first.")
    return folder, merge(home, folder, project, client)


def onboard(args):
    """Install a private, project-scoped workspace or update stock files in place."""
    from start import location, install, update, workspace
    from argparse import Namespace
    home = location(args.workspace)
    existing = home.exists() and home.is_dir() and any(home.iterdir())
    if existing:
        workspace(home)
        if args.inherit_access:
            raise ValueError("Existing folder permissions are never changed.")
    if args.preference:
        from session_import import filter_message
        parts = filter_message(args.preference)
        if len(parts) != 1 or parts[0][1] != args.preference.strip():
            raise ValueError("Use one short non-sensitive preference statement.")
    if home == Path.home() or home == Path(home.anchor) or home in (clients.HERE, clients.HERE.parent):
        raise ValueError("Choose a dedicated workspace.")
    expected = clients.config(home, home, args.project, args.client)
    file = clients.checked(home, clients.CLIENTS[args.client][1])
    if file.exists() and (not file.is_file() or file.read_bytes() != expected and json.loads(
            file.read_text(encoding="utf-8-sig")) not in [
            {"hooks": shape} for shape in clients.earlier(home, home, args.project, args.client)]):
        raise ValueError("Settings already exist. Use update and preview merge-hooks separately.")
    target, plan = target_plan(home, args.target, args.project, args.client) if args.target else (None, None)
    print("Update managed files" if existing else "New workspace", home)
    print("Project", args.project, "Client", args.client, "Profile note", bool(args.preference))
    print("Local hooks", file)
    print(shown(json.loads(expected)["hooks"]))
    if target is None:
        print('Only the notebook folder is connected. Add --target "PROJECT_FOLDER" to connect your project folder too.')
    else:
        settings, others = Path(plan["path"]), False
        if settings.is_file():
            owned = json.loads(clients.config(home, target, args.project, args.client))["hooks"]
            current = json.loads(settings.read_text(encoding="utf-8-sig")).get("hooks", {})
            others = any(group not in owned.get(event, []) and not clients.owned(home, args.client, event, group)
                         for event, groups in current.items() for group in groups)
        print("Project folder hooks", settings)
        print(plan["command"])
        print("Events to add:", ", ".join(plan["changed"]) or "none, already connected")
        print("Settings file:", ("exists with other handlers, which stay" if others else "exists, no other handlers")
              if settings.is_file() else "new file")
    if not args.apply:
        if args.client == "codex":
            clients.codex_review()
        print("Preview only. Review the path and command before adding --apply.")
        return
    if existing:
        update(home)
    else:
        install(home, inherit_access=args.inherit_access)
    vault = home/"Brain"
    brain.ensure_project(vault, args.project)
    if args.preference:
        pool = brain.notes(vault, brain.project_folder(vault, args.project))
        if not any(n.kind == "preference" and n.body == args.preference for n in pool):
            brain.save_note(vault, project=args.project, title="Working preference", kind="preference", body=args.preference)
    clients.manage(Namespace(action="connect", workspace=home, target=None, project=args.project, client=args.client))
    if target:
        # Preview again so a change made during installation is checked before writing.
        plan = merge(home, target, args.project, args.client)
        merged = merge(home, target, args.project, args.client, apply=plan["preview"])
        if "recovery" in merged:
            print("Recovery copy of the earlier settings (keep private):", merged["recovery"])
        print("Keep the project folder settings private. They contain local paths.")
    print("Installed and connected.")
    result = verify(home, args.project, args.client, home)
    if target:
        result["target_hooks"] = hooks_configured(home, args.project, args.client, target)
    print(json.dumps(result, indent=2))
    keys = ("local_hooks", "runtime_matches", "synthetic_fresh_session", *(["target_hooks"] if target else []))
    failed = [key for key in keys if result[key] is not True]
    if failed:
        again = f'python start.py verify-setup "{home}" --project "{args.project}" --client {args.client}'
        if target:
            again += f' --target "{target}"'
        print(f"Check not passed: {', '.join(failed)}, so run {again} to repeat it.")
        raise SystemExit(1)
    where = f"the project folder {target}" if target else "the workspace"
    print(f"Open {where} in a fresh client session. Review hook trust and verify actual recall.")


def run(args):
    from start import location, workspace, digest, ENGINE
    home = location(args.workspace)
    workspace(home)
    if digest(home/"brain.py") != digest(ENGINE) and not getattr(args, "remove", False):
        raise ValueError("Update this workspace first.")
    if args.action == "adapter":
        text = adapter(home, args.project, args.client)
        if args.output:
            path = location(args.output)
            if path.is_relative_to(home/"Brain"):
                raise ValueError("Keep client configuration outside the vault.")
            with path.open("x", encoding="utf8") as stream:
                stream.write(text)
        else:
            print(text)
        return
    if args.action == "verify-setup":
        result = verify(home, args.project, args.client, args.target)
    else:
        if args.target and args.global_home:
            raise ValueError("Choose one scope.")
        result = merge(home, args.target or home, args.project, args.client, args.global_home, args.remove, args.apply)
        if args.client == "codex" and not args.remove:
            result["review"] = clients.CODEX_REVIEW
    print(json.dumps(result, indent=2))
