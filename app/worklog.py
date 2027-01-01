"""Nonblocking work reminders. Marker names contain opaque keys, never prompts or tool payloads."""
import hashlib
import json
import os
import re
import stat
import subprocess
import time
from pathlib import Path

import automation
import brain
import continuity
import owner

WRITERS = {"edit", "write", "multiedit", "notebookedit", "apply_patch"}
def closing(client):
    """How to end a turn that a Stop hook continued. Codex folds the messages before the last one."""
    return (" Then end with your complete answer, because the earlier message is folded away." if client == "codex" else
            " Your answer above stays visible: do not repeat it, end with one short line.")


OWNERSHIP = "Project files changed without a recorded edit. Verify ownership before claiming any changes."


SKIPPED = {".git", ".hg", "__pycache__", ".sezenu-state", "node_modules", ".venv", "target", "build", "dist", "coverage",
           ".next", ".gradle", ".dart_tool", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".turbo", ".cache"}
SCAN_ENTRIES, SCAN_SECONDS = 4000, 1.
GIT_SECONDS = 2.


def tree_stamp(home, root):
    """Bounded, metadata-only. Never compare partial scans or follow links.

    Names are listed first, so a folder too large to compare gives up before any
    file is read.
    """
    files, todo = [], [(str(root), "")]
    remaining = SCAN_ENTRIES
    deadline = time.monotonic() + SCAN_SECONDS
    mapped = automation.routes(home)
    vault = os.path.normcase(str(home / "Brain"))
    digest = hashlib.sha256()
    digest.update(str(root).encode("utf8", "surrogatepass"))
    try:
        while todo:
            folder, prefix = todo.pop()
            if prefix and os.path.normcase(folder) in mapped:
                continue
            entries = []
            with os.scandir(folder) as listing:
                for entry in listing:
                    if prefix and entry.name in (".git", ".hg"):
                        entries = None  # A nested repository owns its files and its share of the limit.
                        break
                    entries.append(entry)
                    if len(entries) > remaining or time.monotonic() > deadline:
                        return None
            if entries is None:
                continue
            remaining -= len(entries)
            for entry in entries:
                if entry.name in SKIPPED:
                    continue
                info = entry.stat(follow_symlinks=False)
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & (
                        stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_HIDDEN):
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if os.path.normcase(entry.path) != vault:
                        todo.append((entry.path, prefix + entry.name + "/"))
                elif stat.S_ISREG(info.st_mode):
                    files.append((prefix + entry.name, entry.path))
        for name, path in sorted(files):
            if time.monotonic() > deadline:
                return None
            # Windows listings can hold stale metadata for open or hard-linked files.
            info = os.stat(path, follow_symlinks=False)
            digest.update(name.encode("utf8", "surrogatepass"))
            digest.update(f"\0{info.st_size}:{info.st_mtime_ns}:{info.st_mode}:{info.st_ino}\0".encode())
    except OSError:
        return None  # An unreadable or vanished file cannot be compared. Never fail the hook.
    return digest.hexdigest()


def git_stamp(home, root):
    """HEAD, the status list and the size and time of each listed file."""
    command = ["git", "-C", str(root), "--no-optional-locks", "-c", "core.fsmonitor=false"]
    paths = ["."]
    if home.is_relative_to(root):
        # Saving a note or running a hook is not work on the project.
        inside = home.relative_to(root)
        paths += [":(exclude)" + (inside / name).as_posix() for name in ("Brain", ".sezenu-state")]
    deadline = time.monotonic() + GIT_SECONDS

    def git(*args):
        return subprocess.run([*command, *args], capture_output=True, stdin=subprocess.DEVNULL,
                              timeout=max(.05, deadline - time.monotonic()))
    try:
        status = git("status", "--porcelain=v1", "-z", "--", *paths)
        if status.returncode:
            return None
        head = git("rev-parse", "--show-toplevel", "HEAD").stdout  # HEAD stays unresolved before a first commit.
        top = Path(os.fsdecode(head.split(b"\n")[0]))
        digest = hashlib.sha256(head + b"\0" + status.stdout)
        # A file that was already listed can change again without changing the list.
        for item in status.stdout.split(b"\0")[:SCAN_ENTRIES]:
            name = item[3:] if item[2:3] == b" " else item
            if name and time.monotonic() < deadline:
                try:
                    info = os.stat(top / os.fsdecode(name), follow_symlinks=False)
                    digest.update(f"{info.st_size}:{info.st_mtime_ns}\0".encode())
                except OSError:
                    digest.update(b"-\0")
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None
    return digest.hexdigest()


def project_stamp(home, root):
    """What the project's files look like now. None when that cannot be told."""
    for folder in (root, *root.parents):
        if folder == Path.home() and folder != root:
            break  # A repository around the whole profile says nothing about one project.
        if (folder / ".git").exists():
            return git_stamp(home, root)
    return tree_stamp(home, root)


def restamp(home, root, work):
    """Renew the session's stamp. True only when both are known and differ."""
    try:
        path = marker(home, work, "stamp")
        before = automation.read(path, None)
        after = project_stamp(home, root)
        if after:
            automation.write(path, after)
        return bool(before and after and before != after)
    except (OSError, ValueError):
        return False


def drop_stamp(home, work):
    marker(home, work, "stamp").unlink(missing_ok=True)


def unrecorded(home, project, work, client):
    """Count a change that no edit tool reported as an edit of this session."""
    if work in continuity.report(home, project)["gaps"] or continuity.just_saved(home, project, work):
        return False
    continuity.edit(home, project, work, client)
    return True


def session(project, client, session_id):
    if client not in ("claude", "codex", "legacy") or not isinstance(session_id, str) or not session_id:
        return None
    data = json.dumps([client, session_id, project], ensure_ascii=False)
    return automation.key(project)[:8] + hashlib.sha256(data.encode()).hexdigest()[:16]


def marker(home, work, suffix):
    if not re.fullmatch("[0-9a-f]{24}", work):
        raise ValueError("Invalid work ID.")
    return brain.check(automation.state(home) / (work + "." + suffix))


def validate(project, work):
    if work is not None and (not re.fullmatch("[0-9a-f]{24}", work)
                             or not work.startswith(automation.key(project)[:8])):
        raise ValueError("Use the work ID from the current project session.")


def holder(home, project, work):
    """The project whose session this work ID belongs to: this one, or a hub that reads it."""
    try:
        validate(project, work)
        return project
    except ValueError:
        import workspaces
        for hub in workspaces.hubs(home, project):
            if re.fullmatch("[0-9a-f]{24}", work) and work.startswith(automation.key(hub)[:8]):
                return hub
        raise


def toggle(path, enabled):
    if enabled:
        path.parent.mkdir(exist_ok=True, mode=0o700)
        try:
            with path.open("xb"):
                pass
        except FileExistsError:
            pass
    elif path.is_file() and path.stat().st_size == 0:
        path.unlink(missing_ok=True)


def clear(home, work):
    if work:
        for suffix in ("pending", "notified"):
            toggle(marker(home, work, suffix), False)


def acknowledge(vault, project, work, source):
    if not work:
        return
    validate(project, work)
    if vault.resolve() == Path(__file__).resolve().parent / "Brain":
        continuity.save(vault.parent, project, work, source)
        clear(vault.parent, work)
        drop_stamp(vault.parent, work)  # The handoff covers what changed so far.


def clear_focus(home, work):
    path = marker(home, work, "focus")
    if path.is_file() and path.stat().st_nlink == 1 and path.stat().st_size < 1024:
        path.unlink(missing_ok=True)


def remember_matches(home, work, context):
    # Carry source identifiers across processes, never user prompts or note text.
    from recall import source_id
    ids = [source_id(json.loads(line)[-1]) for line in context.splitlines() if line.startswith("[")]
    if ids:
        automation.write(marker(home, work, "focus"), ids)


def privacy(home, project, work, suppressed, *, preserve_window=False):
    toggle(marker(home, work, "muted"), suppressed)
    if suppressed:
        drop_stamp(home, work)  # Changes made now are never brought up later.
        if not preserve_window:
            owner.drop(home, work)  # A request that names memory, not a passing "not yet".
    clear_focus(home, work)
    if suppressed and not preserve_window:
        continuity.suppress(home, project, work)
        clear(home, work)


def muted(home, work):
    return bool(work and marker(home, work, "muted").is_file())


def end(home, project, work):
    if work:
        drop_stamp(home, work)
        owner.drop(home, work)
        clear_focus(home, work)
        continuity.end(home, project, work)
        clear(home, work)
        toggle(marker(home, work, "muted"), False)


def observe(home, project, work, payload, client="legacy", retry=False, quiet=False, changed=False):
    event = payload["hook_event_name"]
    if event == "PostToolUse":
        tool = str(payload.get("tool_name", "")).lower()
        if tool not in WRITERS or payload.get("tool_error") or payload.get("is_error"):
            return
        first = continuity.edit(home, project, work, client)
        if first and not quiet and not continuity.just_saved(home, project, work):
            message = ("Sezenu Brain detected an edit. Before finishing meaningful work, save a short "
                       "handoff or a source-linked receipt for " + json.dumps(project)
                       + " with --work-id " + work + ". Respect no-memory requests. Never save raw chats.")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                                     "additionalContext": message}}))
    elif not payload.get("stop_hook_active"):
        block = continuity.notify(home, project, work, retry)
        note = (" If the owner corrected you or chose otherwise, also save a choice with their exact words "
                "(add --owner when it holds for every project).")
        note += " " + OWNERSHIP if changed else ""
        if block:
            print(json.dumps({"decision": "block", "reason": "Sezenu save retry " + work +
                              ". Edits remain without a matching handoff. If authorized and meaningful, "
                              "save one short handoff or receipt with --work-id " + work +
                              ". Respect privacy and any denial. Do not repeat the task." + closing(client) + note}))
        elif block is False:
            print(json.dumps({"systemMessage": "Sezenu Brain: edits were detected without a matching handoff. "
                              "If useful, ask to save the result with --work-id " + work + "." + note}))
