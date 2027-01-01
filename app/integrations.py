"""Local recall and source-only checkpoints for Claude Code and Codex."""

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # -I leaves the script folder off the path.
    sys.path.insert(0, str(HERE))
try:
    from recall import Filter, MEMORY_OPT_OUT, NO_NOTES, opted_out
except Exception:
    if __name__ != "__main__":
        raise
    raise SystemExit(0)  # A hook must never fail the client.
EVENTS = ("SessionStart", "UserPromptSubmit", "SubagentStart", "PostToolUse", "PreCompact", "Stop", "SessionEnd")
# No client waits longer than this for a hook, so a younger start stamp may still be running.
RUNNING_SECONDS = 30
MAX_PAYLOAD = 128 * 1024
MAX_ENVELOPE = 8 * 1024 * 1024
# Defense in depth only. A notebook must never be used for storing secrets.
SENSITIVE = Filter(
    r"password|passwd|passphrase|secret|credential|api[ _-]?key|private[ _-]?key|"
    r"access[ _-]?key|token|authorization|bearer\s|cookie\s*[:=]|"
    r"\b(?:pwd|key|auth|pin)\s*[:=]|://[^/\s]+@|"
    r"(?<![a-z0-9])sk-[a-z0-9_-]{8,}|gh[pousr]_|github_pat_|AKIA[A-Z0-9]{16}|"
    r"xox[baprs]-"
)


def completion_notice(prompt):
    """True only when the whole prompt is one background-task notice from Claude Code."""
    text = prompt.strip()
    start, end = "<task-notification>", "</task-notification>"
    if not (text.startswith(start) and text.endswith(end)):
        return False
    body = text[len(start):-len(end)].strip()
    closed = body.find(end)
    if not body.startswith("<task-id>") or (closed >= 0 and start in body[closed:]):
        return False
    at = 0
    tags = re.compile(r"\s*<(task-id|task-type|tool-use-id|output-file|status|summary|event|note|result|usage|worktree)>")
    while at < len(body):
        tag = tags.match(body, at)
        if not tag:
            return False
        close = "</" + tag[1] + ">"
        # A result is free text and may quote its own closing tag.
        at = (body.rfind if tag[1] == "result" else body.find)(close, tag.end())
        if at < 0:
            return False
        at += len(close)
    return True


# Claude Code hands over a helper's report as a prompt. It may quote an opt-out or the owner, and is neither.
_PEER = re.compile(r"\s*(?:Another Claude session sent a message(?: while you were working)?[:.]\s*)?<agent-message from=\"[^\"\n]{1,200}\"[^>\n]{0,200}>")
_PEER_END = "</agent-message>"
_PEER_NOTE = 'That "other Claude session" is '


def helper_report(prompt):
    """True only when the whole prompt is one report. Words that the owner adds behind it still count."""
    if not _PEER.match(prompt) or _PEER_END not in prompt or prompt.count("<agent-message") != 1:
        return False
    after = prompt[prompt.rindex(_PEER_END) + len(_PEER_END):].strip()
    return not after or after.startswith(_PEER_NOTE) and "\n" not in after


# Codex Desktop sends this to an unsaved fork that drafts the next message.
SUGGESTION = "This is an app-generated request for a suggested next user message."


def automated(prompt, argv):
    """Prompts a client writes itself. They are not the user speaking."""
    codex = "--client=codex" in argv or ("--client", "codex") in zip(argv, argv[1:])
    return completion_notice(prompt) or helper_report(prompt) or bool(codex and prompt.startswith(SUGGESTION)
                                             and not opted_out(prompt))


def checkpoint_name(project):
    return hashlib.sha256(project.casefold().encode()).hexdigest()[:24] + ".json"


def began(event):
    """A start stamp that stays behind if the client stops this hook before it ends."""
    state = HERE / ".sezenu-state"
    if event not in EVENTS or state.is_symlink() or not (HERE / "Brain" / "Brain.md").is_file():
        return None
    try:
        folder = state / "hook-runs"
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        for old in sorted(os.listdir(folder))[:-60]:
            (folder / old).unlink(missing_ok=True)
        stamp = folder / f"{time.time_ns():020d}-{os.getpid()}-{event}"
        stamp.touch()
        return stamp
    except OSError:
        return None


def finished(stamp):
    if stamp:
        try:
            stamp.replace(stamp.with_name(stamp.name + ".done"))
        except OSError:
            pass


def unfinished(home):
    """Which of the last twenty hooks did not finish, counted by event."""
    try:
        names = sorted(os.listdir(home / ".sezenu-state" / "hook-runs"))
    except OSError:
        return Counter()
    old = time.time_ns() - RUNNING_SECONDS * 10**9
    settled = [n.split("-") for n in names if n.endswith(".done") or n[:20].isdigit() and int(n[:20]) < old]
    return Counter(parts[2] for parts in settled[-20:] if len(parts) == 3 and not parts[2].endswith(".done"))


# Claude Code replaces a longer hook text with a file path that nobody opens.
START_LIMIT = 9498
MODES = ("balanced", "economy", "thorough", "manual", "normal")


def recall_mode(home, project):
    import brain
    import automation
    if (automation.state(home)/"workspaces.json").is_file():
        import workspaces
        if not workspaces.enabled(home, project):
            return "manual"
    path = brain.check(automation.state(home) / ("mode-" + checkpoint_name(project)))
    mode = path.read_text(encoding="ascii") if path.is_file() else "balanced"
    return "balanced" if mode == "normal" else mode


def checkpoint(brain, project, event, work):
    """Record pointers to work already saved. Never consume a transcript or prompt."""
    vault = brain.open_vault(HERE / "Brain", False)
    folder = brain.project_folder(vault, project)
    if not folder.is_dir():
        return
    pool = sorted(brain.notes(vault, folder), key=lambda n: n.created, reverse=True)
    import continuity
    ref = continuity.source(HERE, project, work)
    last = next((n for n in pool if n.kind == "handoff" and n.source == ref), None)
    pending = [n.task_id for n in brain.tasks(pool) if n.status == "open"]
    state = brain.check(HERE / ".sezenu-state")
    state.mkdir(mode=0o700, exist_ok=True)
    record = {"work_id": work, "event": event, "at": datetime.now(timezone.utc).isoformat(),
              "handoff": last.source if last else None, "open_tasks": pending[:20]}
    destination = brain.check(state / checkpoint_name(project))
    brain.publish(destination, json.dumps(record, indent=2).encode())


def context_result(event, result):
    if result:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": event, "additionalContext": result}}))


def local_owner(brain, cwd, root, client):
    """A closer local connection owns the subtree, even outside a nested Git repo."""
    folder, filename = (".codex", "hooks.json") if client == "codex" else (".claude", "settings.local.json")
    for parent in (cwd, *cwd.parents):
        config = parent / folder
        local = config / filename
        if brain.blocked(config) or brain.blocked(local):
            return parent  # Never follow a link or risk applying a broader global route.
        if local.is_file():
            info = local.stat()
            if info.st_nlink != 1 or info.st_size > 1024 * 1024:
                return parent
            data = local.read_bytes()
            if b"integrations.py" in data and b"--project=" in data:
                return parent
        if parent == root:
            break
    return None


def worker(args, payload):
    import automation
    import brain
    import worklog

    event = payload.get("hook_event_name")
    if event not in EVENTS:
        return  # Also the shell events that 2.x connections still send.
    cwd = Path(payload["cwd"])
    if not cwd.is_absolute() or not cwd.is_dir():
        return
    cwd = cwd.resolve(strict=True)
    if args.global_bridge:
        match = automation.identify(HERE, cwd)
        if not match:
            return
        root, project = match
        if local_owner(brain, cwd, root, args.client) is not None:
            return
    else:
        if not args.root or not args.root.is_absolute() or not args.project:
            return
        root = args.root.resolve(strict=True)
        import os
        checkout = next((p for p in (cwd, *cwd.parents) if (p / ".git").exists()), None)
        if checkout and checkout != root and automation.main_checkout(checkout, {os.path.normcase(str(root))}) == root:
            root = checkout
        if not cwd.is_relative_to(root):
            return
        project = brain.component(args.project)
        # Earlier local definitions lacked a client flag. Yield to a nested
        # connection from either client rather than disclose the parent project.
        clients = (args.client,) if args.client else ("codex", "claude")
        if any(local_owner(brain, cwd, root, client) not in (None, root) for client in clients):
            return
        registered = automation.identify(HERE, cwd)
        if registered and registered[0] != root and registered[0].is_relative_to(root):
            return
        for ancestor in (cwd, *cwd.parents):
            if ancestor == root:
                break
            if (ancestor / ".git").exists() or (ancestor / ".hg").exists():
                return
    mode = recall_mode(HERE, project)
    if mode not in ("balanced", "economy", "thorough"):
        return
    work = worklog.session(project, args.client or "legacy", payload.get("session_id"))
    if not work:
        return
    if event == "SessionEnd":
        import owner
        owner.drop(HERE, work)  # First: a busy computer can stop this hook before its other work.
    import continuity
    client = args.client or "legacy"
    if event == "PostToolUse" and worklog.muted(HERE, work):
        return
    try:
        handle(args, payload, event, root, project, mode, work, client)
    except Exception:
        continuity.health(HERE, project, client, event, error=True, fallback=args.lexical)
        raise
    if args.client:
        continuity.health(HERE, project, client, event, fallback=args.lexical)


READY = []  # What a timeout may still deliver: the save command, the work ID and the notes.


def pack(lines, limit):
    """Select whole blocks in priority order, including each separator."""
    chosen = []
    for line in lines:
        cost = len(line.encode()) + bool(chosen)
        if line and cost <= limit:
            chosen.append(line)
            limit -= cost
    return "\n".join(chosen)


def startup(root, vault, project, work, parallel, reminders, limit):
    lines = opening(root, vault, project, work, parallel, reminders, limit)
    ask = ("If the owner corrects you or picks something else, in any language, save it with their exact words "
           "(add --owner when it holds for every project): choice --situation S --proposed A --chosen B --quote WORDS --alias WORDS --project=" + json.dumps(project, ensure_ascii=False)
           + " --work-id " + work)
    words = ("Give every saved note, the handoff too, two to four --alias: short phrases with the words the owner would ask with months later, "
             "in the language they type, naming this subject. None that fits many notes.")
    if len("\n".join([*lines, ask]).encode()) <= limit:
        lines.insert(1, ask)
    if len("\n".join([*lines, words]).encode()) <= limit:
        lines.insert(1, words)
    try:
        import workspaces
        read = workspaces.reads(HERE, project)
    except (ImportError, ValueError, OSError):
        read = []
    if read:
        hub = (f"This is a hub. It also reads: {', '.join(read)}. Save each note in the project that it is about, with "
               f"--project=NAME and the same --work-id. Use {json.dumps(project, ensure_ascii=False)} only for the rest.")
        if len("\n".join([*lines, hub]).encode()) <= limit:
            lines.insert(1, hub)
    return lines


def opening(root, vault, project, work, parallel, reminders, limit):
    name = json.dumps(project, ensure_ascii=False)
    scope = " --project=" + name + (" --work-id " + work if reminders else "")
    essential = "Once work is finished, save one handoff unless declined: handoff --done RESULT --next NEXT" + scope
    if parallel:
        essential += "\nAnother session active. Verify ownership."
    if root == HERE:
        return [essential]
    argv = [sys.executable, "-I", "-B", str(HERE / "brain.py"), "--vault", str(vault)]
    command = "Private local argv (no shell): " + json.dumps(argv, ensure_ascii=False)
    if len((essential + "\n" + command).encode()) <= limit:
        return [essential, command]
    guide = essential + "\nUse brain-save."
    return [guide if len(guide.encode()) <= limit else essential]


def handle(args, payload, event, root, project, mode, work, client):
    import agent_lookup
    import automation
    import sqlite3
    import threading
    import brain
    import continuity
    import recall
    import worklog

    prompt = payload.get("prompt", "")
    if event == "SubagentStart" and any(recall.suppressed(payload.get(k, "")) for k in ("prompt","task","description","agent_type")):
        return
    suppressed = recall.suppressed(prompt)
    if event == "UserPromptSubmit":
        if not isinstance(prompt, str) or not prompt.strip():
            if suppressed:
                worklog.privacy(HERE, project, work, True)
            return
        if prompt.startswith(agent_lookup.RETRY):
            try:
                if agent_lookup.is_retry(HERE, work, prompt, project):
                    return
            except (ValueError, OSError, sqlite3.Error):
                pass
        if not suppressed and prompt.startswith("Sezenu save retry " + work + "."):
            return
        said = "" if payload.get("filtered_prompt") else prompt
        explicit = bool(payload.get("explicit_opt_out") is True or opted_out(said, MEMORY_OPT_OUT))
        # "Do not save it yet" pauses this turn. Only a phrase that names memory discards unsaved edits.
        # A word such as token skips the lookup below, and edits are still noticed.
        paused = bool(explicit or payload.get("opt_out") is True or opted_out(said) or opted_out(said, NO_NOTES))
        worklog.privacy(HERE, project, work, paused, preserve_window=not explicit)
    if event in ("SessionStart", "PreCompact", "SessionEnd") or (
            event == "UserPromptSubmit" and (suppressed or mode != "balanced")):
        try:
            agent_lookup.clear_cache(HERE, work)
        except (ValueError, OSError, sqlite3.Error):
            pass
    if suppressed or worklog.muted(HERE, work):
        if event in ("UserPromptSubmit", "SessionEnd"):
            try:
                agent_lookup.cancel(HERE, work)
            except (ValueError, OSError, sqlite3.Error):
                pass
        if event == "SessionEnd":
            worklog.end(HERE, project, work)
        return
    vault = brain.open_vault(HERE / "Brain", False)
    settings = automation.preferences(HERE, project)
    if (event == "UserPromptSubmit" and not payload.get("agent_id")
            and not prompt.startswith((agent_lookup.RETRY, "Sezenu save retry "))):
        try:
            import owner
            owner.remember(HERE, work, prompt)  # Lets a later save show that a quote is the owner's.
        except (ValueError, OSError):
            pass
    primary_prompt = args.client and event == "UserPromptSubmit" and not payload.get("agent_id")
    if primary_prompt and mode != "economy" and not args.lexical:
        try:
            with continuity.ledger(HERE) as db:
                continuity.touch(db, project, work, client)  # Other sessions see that this one is active.
        except (ValueError, OSError, sqlite3.Error):
            pass
    audit_mode = settings["agent_search"] if mode != "economy" and args.client else "off"
    check = None
    try:
        if event == "SessionEnd" or (event == "UserPromptSubmit" and audit_mode == "off"):
            agent_lookup.cancel(HERE, work)
        if event == "Stop" and audit_mode in ("retry", "warn") and not payload.get("agent_id"):
            check = agent_lookup.stop(HERE, project, work, audit_mode, payload.get("stop_hook_active"))
    except (ValueError, OSError, sqlite3.Error):
        pass
    changed = False
    if (event == "Stop" and settings["reminders"] and not payload.get("agent_id") and not payload.get("waiting")
            and not payload.get("stop_hook_active") and worklog.restamp(HERE, root, work)):
        try:
            changed = worklog.unrecorded(HERE, project, work, client)
        except (ValueError, OSError, sqlite3.Error):
            pass
    if event == "Stop":
        if check:
            if check.get("decision") == "block" and settings["reminders"] and not payload.get("waiting"):
                pending = continuity.notify(HERE, project, work, settings.get("save_retry") is True)
                if pending is not None:
                    check["reason"] += agent_lookup.save_hint(work) + (" " + worklog.OWNERSHIP if changed else "")
            print(json.dumps(check))
            return
    if event in ("PreCompact", "SessionEnd"):
        if event == "SessionEnd":
            worklog.end(HERE, project, work)
        checkpoint(brain, project, event, work)
        if event == "PreCompact" and args.client == "claude" and settings["reminders"]:
            # Claude Code reads plain output here as instructions for its summary.
            open_edits = work in continuity.report(HERE, project)["gaps"]
            print(json.dumps({"summary": "Keep in the summary: Sezenu work ID " + work + ", the goal, decisions made in "
                              "this session, checks already run and what is unfinished."
                              + (" Edits since the last handoff are not saved in memory yet." if open_edits else "")}))
        return
    if event in ("PostToolUse", "Stop"):
        # A subagent's edit belongs to the session that started it. Ask only that session, once its helpers are done.
        child = bool(payload.get("agent_id"))
        if settings["reminders"] and not (event == "Stop" and (child or payload.get("waiting"))):
            worklog.observe(HERE, project, work, payload, client,
                            bool(args.client and settings.get("save_retry") is True), quiet=child, changed=changed)
        return
    if mode == "economy" and event == "UserPromptSubmit":
        return
    key = {"SessionStart":"start", "UserPromptSubmit":"prompt", "SubagentStart":"agent"}[event]
    # Clients replace longer hook text with a file path that nobody opens.
    budget = max(128, min(3300, int(settings[key])))
    if key == "start":
        stamping = None
        # Compaction happens inside a turn. Its stamp must keep seeing what that turn changed.
        if settings["reminders"] and not payload.get("agent_id") and not (
                payload.get("source") == "compact" and worklog.marker(HERE, work, "stamp").is_file()):
            stamping = threading.Thread(target=worklog.restamp, args=(HERE, root, work))
            stamping.start()
        try:
            return open_session(args, payload, root, project, work, client, mode, vault, settings, budget)
        finally:
            if stamping:
                stamping.join()
    role = str(payload.get("agent_type", ""))[:96].casefold()
    # A role name alone is not a topic. Searching for it returned the same few notes to every helper.
    hint = settings["hints"].get(role, "") if key == "agent" else ""
    header = ""
    if key == "agent":
        header = pack(["Project evidence only. Respect your delegated scope. Do not write memory for the parent."], budget * 3)
    allowance = budget - ((len(header.encode()) + 3) // 3 if header else 0)
    focus = ()
    if key == "agent" and mode != "economy" and not any(payload.get(k) for k in ("task", "description", "prompt")):
        focus = automation.read(worklog.marker(HERE, work, "focus"), [])
    snapshot = hashlib.sha256() if key == "prompt" and mode == "balanced" else None
    stats = {} if key == "prompt" and args.client else None
    # "Thanks, looks good" has no topic. Any note would be there by chance, and reading them all takes time.
    text = "" if key == "prompt" and agent_lookup.routine(prompt) else recall.build(
        brain, project, event, payload, budget=allowance,
        hint=hint, workspace=HERE, focus=focus, snapshot=snapshot, stats=stats,
        translator=None if args.lexical or key != "prompt" else settings.get("translator"))
    if key == "prompt" and args.client and not payload.get("agent_id"):
        found = bool(text)
        try:
            text = agent_lookup.plan(HERE, project, work, args.client, prompt, text, allowance, mode,
                                     snapshot.hexdigest() if snapshot else "", audit_mode, stats)
        except (ValueError, OSError, sqlite3.Error) as error:
            set_aside("lookups.sqlite3", error)  # The notes were found. Show them without a ticket.
        else:
            # Only when nothing was found and no lookup follows, which would look in other projects itself.
            if not found and not text and agent_lookup.eligible(prompt) and not agent_lookup.routine(prompt):
                point_elsewhere(event, vault, project, work, prompt)
                return
        if text:
            try:
                worklog.remember_matches(HERE, work, text)
            except (ValueError, OSError):
                pass
    if not text:
        context_result(event, header)  # A helper gets its scope line even without notes.
        return
    if header:
        text = header + "\n" + text
    # A lookup request has its own allowance beside the notes.
    emitted = recall.fit(text, budget + ((stats or {}).get("request", 0) + 2) // 3)
    context_result(event, emitted)
    try:
        import owner
        owner.delivered(HERE, project, event, owner.rows_sources(emitted))
    except (ValueError, OSError):
        pass


def point_elsewhere(event, vault, project, work, prompt):
    """One line with paths only, once per session."""
    import sqlite3
    import agent_lookup
    paths = agent_lookup.pointers(HERE, vault, project, work, prompt, seconds=2)
    if not paths:
        return
    try:
        with agent_lookup.ledger(HERE, True) as db:
            agent_lookup.point(db, work, paths)
    except (OSError, ValueError, sqlite3.Error):
        return
    context_result(event, agent_lookup.POINTER + " " + json.dumps(paths, ensure_ascii=False))


def set_aside(name, error):
    """Bookkeeping that cannot be read must not silence the notes. Keep the file for inspection."""
    import automation
    if not any(sign in str(error) for sign in ("not a database", "malformed")):
        return ""  # Locked or busy. The next event tries again.
    path = automation.state(HERE) / name
    try:
        path.replace(path.with_name(name + datetime.now(timezone.utc).strftime(".damaged-%Y%m%d%H%M%S")))
    except OSError:
        return f"Local state {name} is damaged. Saved notes are not affected."
    return f"Local state {name} was damaged and set aside. Saved notes are not affected."


SYNC_STARTED = False


def open_session(args, payload, root, project, work, client, mode, vault, settings, budget):
    """Notes first. Everything after them uses only the space and time that is left."""
    import sqlite3
    import brain
    import continuity
    import recall
    child = bool(payload.get("agent_id"))
    limit = budget * 3
    parallel, own, notices = False, None, []
    if not child and (HERE / "project_sync.py").is_file():
        import project_sync
        global SYNC_STARTED
        try:
            SYNC_STARTED = project_sync.setting(HERE / "Brain", project).is_file()
            if SYNC_STARTED and (message := project_sync.automatic(HERE / "Brain", project, startup=True)):
                notices.append(message)
        except (ValueError, OSError):
            notices.append("Cannot inspect the local sync setting.")
    try:
        parallel = continuity.start(HERE, project, work, client)
        own = continuity.source(HERE, project, work)
    except (ValueError, OSError, sqlite3.Error) as error:
        notices.append(set_aside("continuity.sqlite3", error))
    prefix = startup(root, vault, project, work, parallel, settings["reminders"], limit)
    missed = 0 if child else sum(unfinished(HERE).values())
    if missed >= 3:
        line = f"{missed} of the last 20 memory hooks did not finish. Run brain.py doctor."
        if len("\n".join([*prefix, line]).encode()) <= limit:
            prefix.append(line)
    READY[:] = ["\n".join(prefix)]
    if args.client == "claude" and not child:
        def copy():
            import owner
            owner.import_builtin(HERE, args.root.resolve() if args.root else root, project)
        try:
            copy()
        except (ImportError, ValueError, OSError, sqlite3.Error):
            pass
    used = len("\n".join(prefix).encode()) + 1
    # Leave room for the owner's defaults and one or two notices.
    reserve = min(480, max(0, limit - used - 1200)) if args.client and not child else 0
    notes = recall.build(brain, project, "SessionStart", payload, budget=(limit - used - reserve) // 3,
                         workspace=HERE, own=own)
    room = limit - used - len(notes.encode()) - 2
    # The notes about the owner have their own allowance, on top of the start budget.
    sources = []
    about = "" if child else recall.owner_block(brain, vault, min(int(settings["owner"]), START_LIMIT - used - 600), sources)
    alone, notes = notes, recall.with_owner(notes, about)
    if about:
        budget += (len(about.encode()) + 3) // 3

    def ready():
        READY[:] = [recall.fit("\n".join([*prefix, notes] if notes else prefix), min(budget, START_LIMIT // 3))]
    ready()  # This project's notes are safe before another project is read.
    shared = [] if child else recall.shared_handoffs(brain, vault, project, own)
    extra = len("\n".join(shared).encode()) + 1
    # Without room under the client's limit the handoffs of the group stay out.
    if shared and used + len(notes.encode()) + extra <= START_LIMIT - 600:
        notes = recall.with_owner(recall.with_shared(alone, shared), about)
        budget += (extra + 3) // 3
        ready()
    budget = min(budget, START_LIMIT // 3)

    def add(line):
        nonlocal room
        cost = len(line.encode()) + 1
        if line and cost <= room:
            prefix.append(line)
            room -= cost
            return True

    def optional(step):
        try:
            step()
        except (ImportError, ValueError, OSError, sqlite3.Error):
            pass

    def coverage():
        import coverage_report
        add(coverage_report.hint(HERE, project, work, min(196, room)))

    def defaults():
        import global_memory
        add(global_memory.context(HERE, project, min(480, room)))

    def catalog():
        import workspaces
        for line in workspaces.catalog(HERE, project):
            add(line)

    for line in notices:
        add(line)
    if args.client and not child:
        if mode != "economy" and settings["reminders"]:
            optional(coverage)
        optional(defaults)
        optional(lambda: continuity.prune(HERE, project))  # Old sessions and markers only slow each start.
    if args.client:
        optional(catalog)
    text = "\n".join([*prefix, notes] if notes else prefix)
    if (HERE / "release_info.py").is_file():
        from release_info import notice
        text += notice(HERE)
    emitted = recall.fit(text, budget)
    context_result("SessionStart", emitted)
    import owner
    optional(lambda: owner.delivered(HERE, project, "SessionStart", sources + owner.rows_sources(emitted)))


def options(argv):
    parser = argparse.ArgumentParser()
    parser.add_argument("--project")
    parser.add_argument("--root", type=Path)
    parser.add_argument("--client", choices=("claude", "codex"))
    parser.add_argument("--global-bridge", action="store_true")
    parser.add_argument("--lexical", action="store_true")
    return parser.parse_args(argv)


def here(event, payload, limit, stamp=None):
    """Run an event that needs no model in this process, and never past its limit."""
    from contextlib import redirect_stderr, redirect_stdout
    from io import StringIO
    import threading
    turn = threading.Lock()

    def expire(extended=False):
        if not extended and event == "SessionStart" and SYNC_STARTED:
            threading.Timer(8, expire, args=(True,)).start()
            return
        if turn.acquire(blocking=False):
            try:
                if READY:
                    line = {"hookSpecificOutput": {"hookEventName": event, "additionalContext": READY[0]}}
                    os.write(1, json.dumps(line).encode() + b"\n")
                    finished(stamp)  # The notes arrived. Only housekeeping is cut.
            finally:
                os._exit(0)  # Also when the client has already closed the pipe.
    timer = threading.Timer(limit, expire)
    timer.daemon = True
    timer.start()
    shown = StringIO()
    with redirect_stdout(shown), redirect_stderr(StringIO()):  # Names of skipped files are for doctor.
        worker(options(sys.argv[1:]), payload)
    if not turn.acquire(blocking=False):
        return threading.Event().wait()  # The timer is already printing and ends this process.
    timer.cancel()
    lines = shown.getvalue().splitlines()
    if lines:
        result = json.loads(lines[-1])
        sys.stdout.buffer.write((result.get("summary") or lines[-1]).encode() + b"\n")
    finished(stamp)


def local_model():
    """Whether a project here rewrites prompts with a local model. An unreadable setting counts as yes."""
    for path in (HERE / ".sezenu-state").glob("policy-*.json"):
        try:
            if json.loads(path.read_text(encoding="utf8")).get("translator"):
                return True
        except (OSError, ValueError, AttributeError):
            return True
    return False


def main():
    if sys.argv[1:2] == ["--worker"]:
        sys.path.insert(0, str(HERE))
        try:
            worker(options(sys.argv[2:]), json.loads(sys.stdin.buffer.read(MAX_PAYLOAD + 1)))
        except Exception:
            raise SystemExit(1)
        return
    data = sys.stdin.buffer.read(MAX_ENVELOPE + 1)
    if len(data) > MAX_ENVELOPE:
        return
    payload = json.loads(data)
    event = payload.get("hook_event_name")
    # Leave the session's memory state as it is: no mute, unmute or lookup.
    if event == "UserPromptSubmit" and isinstance(payload.get("prompt"), str) and automated(payload["prompt"], sys.argv[1:]):
        return
    stamp = began(event)
    # Do not forward raw tool inputs, transcripts or execution output into a worker.
    allowed = ("hook_event_name", "cwd", "session_id", "agent_type", "agent_id",
               "tool_name", "tool_error", "is_error", "stop_hook_active")
    envelope = {k: payload[k] for k in allowed if k in payload}
    if event == "SessionStart" and payload.get("source") in ("startup", "resume", "clear", "compact", "fork"):
        envelope["source"] = payload["source"]
    if event == "Stop" and isinstance(payload.get("background_tasks"), list):
        # A dev server may run for hours. Wait only for work that can still edit.
        envelope["waiting"] = any(isinstance(t, dict) and t.get("type") in ("subagent", "workflow", "teammate", "cloud session")
                                  for t in payload["background_tasks"])
    if event == "PostToolUse":
        response = payload.get("tool_response")
        response = response if isinstance(response, dict) else {}
        code = payload.get("exit_code", response.get("exit_code", response.get("exitCode")))
        envelope["is_error"] = bool(envelope.get("is_error") or response.get("is_error")
                                    or (type(code) is int and code != 0))
    # Preserve explicit intent even when the bounded worker cannot receive
    # the prompt. Never accept an opt-out flag from the outside envelope.
    if event == "UserPromptSubmit" and isinstance(payload.get("prompt"), str):
        text = payload["prompt"]
        ends = text if len(data) <= MAX_PAYLOAD else text[:32768] + "\n" + text[-32768:]
        envelope["explicit_opt_out"] = "[no-memory]" in text.casefold() or bool(opted_out(ends, MEMORY_OPT_OUT))
        # A prompt too large to read in full keeps its pause.
        envelope["opt_out"] = len(data) > MAX_PAYLOAD or bool(opted_out(ends) or opted_out(ends, NO_NOTES))
    elif event == "UserPromptSubmit":
        envelope["opt_out"] = True
    if len(data) > MAX_PAYLOAD and event == "UserPromptSubmit":
        envelope["prompt"] = "[no-memory]"
        envelope["filtered_prompt"] = True
    elif event in ("SubagentStart", "UserPromptSubmit", "SessionStart"):
        for k in ("task", "description", "prompt"):
            if k in payload:
                value = payload[k]
                valid = isinstance(value, str) and len(value) <= 16000
                envelope[k] = value if valid else "[no-memory]"
                if not valid and k == "prompt":
                    envelope["filtered_prompt"] = True
    if "tool_error" in envelope:
        envelope["tool_error"] = bool(envelope["tool_error"])
    data = json.dumps(envelope, ensure_ascii=False).encode()
    if len(data) > MAX_PAYLOAD:
        return finished(stamp)
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(HERE / "integrations.py"),
               "--worker", *sys.argv[1:]]
    def invoke(cmd, timeout):
        return subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
    if event not in ("UserPromptSubmit", "SubagentStart"):
        # Stop may spend two seconds on the project stamp before it has anything to say.
        return here(event, json.loads(data), {"SessionEnd": 2.2, "Stop": 8}.get(event, 3.5), stamp)
    # An optional local model can hang or print noise, so it keeps its own process. A second start costs time.
    if not local_model():
        return here(event, json.loads(data), 10, stamp)
    try:
        child = invoke(command, 10)
    except subprocess.TimeoutExpired:
        child = invoke([*command, "--lexical"], 2)
    if child.returncode == 0 and child.stdout:
        # Discard diagnostics from third-party dependencies. Only emit our final JSON envelope.
        line = child.stdout.splitlines()[-1]
        if isinstance(json.loads(line), dict):
            sys.stdout.buffer.write(line + b"\n")
    finished(stamp)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        # A client reads exit code 2 as "block". An argument this version does not know must not do that.
        if sys.argv[1:2] == ["--worker"]:
            raise
    except Exception:
        # Missing notes, a broken optional model or a timeout must never block the client.
        pass
