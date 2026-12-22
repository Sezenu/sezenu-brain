"""Nonblocking work reminders. Marker names contain opaque keys, never prompts or tool payloads."""
import hashlib
import json
import os
import re
import stat
import time
from pathlib import Path

import automation
import brain
import continuity

WRITERS = {"edit", "write", "multiedit", "notebookedit", "apply_patch"}
SHELLS = {"bash", "powershell", "shell", "shell_command", "exec_command"}


SKIPPED = {".git", ".hg", "__pycache__", ".sezenu-state", "node_modules", ".venv", "target", "build", "dist", "coverage",
           ".next", ".gradle", ".dart_tool", ".pytest_cache", ".mypy_cache", ".ruff_cache", ".turbo", ".cache"}
SCAN_ENTRIES, SCAN_SECONDS = 4000, 1.


def tree_stamp(home, root):
    """Bounded, metadata-only. Never compare partial scans or follow links.

    Names are listed first, so a folder too large to compare gives up before any
    file is read. This runs around every shell command.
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


def drop_shell(home, work):
    state = automation.state(home)
    for path in state.glob(work + ".shell-" + "[0-9a-f]" * 32):
        brain.check(path).unlink(missing_ok=True)


def shell_change(home, root, work, payload):
    # Pair concurrent invocations by opaque tool ID. Never persist input or output.
    key = payload.get("tool_use_id")
    if not isinstance(key, str) or not key:
        return False
    path = marker(home, work, "shell-" + hashlib.sha256(key.encode()).hexdigest()[:32])
    if payload["hook_event_name"] == "PreToolUse":
        path.unlink(missing_ok=True)
        stamp = tree_stamp(home, root)
        if stamp:
            automation.write(path, stamp)
        return False
    before = automation.read(path, None)
    if not before:
        return False
    path.unlink(missing_ok=True)
    after = tree_stamp(home, root)
    return bool(after and before != after)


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
    drop_shell(home, work)
    clear_focus(home, work)
    if suppressed and not preserve_window:
        continuity.suppress(home, project, work)
        clear(home, work)


def muted(home, work):
    return bool(work and marker(home, work, "muted").is_file())


def end(home, project, work):
    if work:
        drop_shell(home, work)
        clear_focus(home, work)
        continuity.end(home, project, work)
        clear(home, work)
        toggle(marker(home, work, "muted"), False)


def observe(home, project, work, payload, client="legacy", retry=False, root=None, quiet=False):
    event = payload["hook_event_name"]
    if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        tool = str(payload.get("tool_name", "")).lower()
        shell = tool in SHELLS
        failed = (event == "PostToolUseFailure" or payload.get("tool_error")
                  or payload.get("is_error") or payload.get("exit_code"))
        if shell:
            if root is None or not shell_change(home, root, work, payload):
                return
        elif event != "PostToolUse" or tool not in WRITERS or failed:
            return
        first = continuity.edit(home, project, work, client)
        if first and not quiet and not continuity.just_saved(home, project, work):
            intro = "Sezenu Brain detected an edit."
            if shell:
                intro = ("Project metadata changed during a " + ("failed " if failed else "") +
                         "shell operation. Verify ownership before claiming any changes.")
            message = (intro + " Before finishing meaningful work, save a short "
                       "handoff or a source-linked receipt for " + json.dumps(project)
                       + " with --work-id " + work + ". Respect no-memory requests. Never save raw chats.")
            print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                                     "additionalContext": message}}))
    elif not payload.get("stop_hook_active"):
        block = continuity.notify(home, project, work, retry)
        if block:
            print(json.dumps({"decision": "block", "reason": "Sezenu save retry " + work +
                              ". Edits remain without a matching handoff. If authorized and meaningful, "
                              "save one short handoff or receipt with --work-id " + work +
                              ". Respect privacy and any denial. Do not repeat the task."}))
        elif block is False:
            print(json.dumps({"systemMessage": "Sezenu Brain: edits were detected without a matching handoff. "
                              "If useful, ask to save the result with --work-id " + work + "."}))
