"""Local recall and source-only checkpoints for Claude Code and Codex."""

import argparse
from datetime import datetime, timezone
import hashlib
import tempfile
import json
from pathlib import Path
import re
import subprocess
import sys


HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:  # -I leaves the script folder off the path.
    sys.path.insert(0, str(HERE))
try:
    from recall import Filter, OPT_OUT, _clean, _fold
except Exception:
    if __name__ != "__main__":
        raise
    raise SystemExit(0)  # A hook must never fail the client.
MAX_PAYLOAD = 128 * 1024
MAX_ENVELOPE = 8 * 1024 * 1024
# Defense in depth only. A notebook must never be used for storing secrets.
SENSITIVE = Filter(
    r"password|passwd|passphrase|secret|credential|api[ _-]?key|private[ _-]?key|"
    r"access[ _-]?key|token|authorization|bearer\s|cookie\s*[:=]|"
    r"\b(?:pwd|key|auth|pin)\s*[:=]|://[^/\s]+@|"
    r"sk-[a-z0-9_-]{8,}|gh[pousr]_|github_pat_|AKIA[A-Z0-9]{16}|"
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


# Codex Desktop sends this to an unsaved fork that drafts the next message.
SUGGESTION = "This is an app-generated request for a suggested next user message."


def automated(prompt, argv):
    """Prompts a client writes itself. They are not the user speaking."""
    codex = "--client=codex" in argv or ("--client", "codex") in zip(argv, argv[1:])
    return completion_notice(prompt) or bool(codex and prompt.startswith(SUGGESTION)
                                             and not OPT_OUT.search(_fold(_clean(prompt))))


def checkpoint_name(project):
    return hashlib.sha256(project.casefold().encode()).hexdigest()[:24] + ".json"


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
    with tempfile.TemporaryDirectory(dir=state) as tmp:
        f = Path(tmp) / "checkpoint.json"
        f.write_text(json.dumps(record, indent=2), encoding="utf-8")
        f.replace(destination)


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
    if event not in ("SessionStart", "UserPromptSubmit", "SubagentStart", "PreToolUse", "PostToolUse", "PostToolUseFailure",
                     "PreCompact", "Stop", "SessionEnd"):
        return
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
    import continuity
    client = args.client or "legacy"
    if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure") and worklog.muted(HERE, work):
        return
    try:
        handle(args, payload, event, root, project, mode, work, client)
    except Exception:
        continuity.health(HERE, project, client, event, error=True, fallback=args.lexical)
        raise
    if args.client:
        continuity.health(HERE, project, client, event, fallback=args.lexical)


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
    name = json.dumps(project, ensure_ascii=False)
    scope = " --project=" + name + (" --work-id " + work if reminders else "")
    essential = "Save meaningful work unless memory declined: handoff --done RESULT --next NEXT" + scope
    if parallel:
        essential += "\nAnother session active. Verify ownership."
    if root == HERE:
        return [essential], True
    argv = [sys.executable, "-I", "-B", str(HERE / "brain.py"), "--vault", str(vault)]
    command = "Private local argv (no shell): " + json.dumps(argv, ensure_ascii=False)
    if len((essential + "\n" + command).encode()) <= limit:
        return [essential, command], True
    return [essential + "\nUse brain-save."], False


def project_context(home, project, cwd, prompt, room):
    """Budget approved auxiliary sources separately from the ticketed lookup."""
    import sqlite3
    import shared_lessons
    import lesson_review
    import wiki_bridge
    blocks = []
    for reader, args in ((wiki_bridge.context, (home, project, cwd, prompt)),
                         (shared_lessons.context, (home, project, prompt)),
                         (lesson_review.context, (home, project, prompt))):
        if room < 80:
            break
        try:
            block = reader(*args, min(300, room))
            if block and block not in blocks and len(block.encode()) <= room:
                blocks.append(block)
                room -= len(block.encode()) + 1
        except (ValueError, OSError, sqlite3.Error):
            continue
    return blocks


def handle(args, payload, event, root, project, mode, work, client):
    import agent_lookup
    import automation
    import autonomy
    import sqlite3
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
        if not suppressed and prompt.startswith(("Sezenu review " + work + ". ", "Sezenu save retry " + work + ".")):
            return
        explicit = (suppressed and (payload.get("explicit_opt_out") is True or (
            not payload.get("filtered_prompt") and recall.OPT_OUT.search(recall._fold(recall._clean(prompt))))))
        if args.client and not payload.get("agent_id") and (HERE / "distill.py").is_file():
            import distill
            try:
                if explicit or distill.pending_purge(HERE, work):
                    distill.forget(HERE, project, work)
            except (ValueError, OSError, sqlite3.Error):
                pass
        worklog.privacy(HERE, project, work, suppressed, preserve_window=not explicit)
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
            try:
                if args.client and (automation.state(HERE) / ("auto-" + automation.key(project) + ".sqlite3")).exists():
                    autonomy.reset(HERE, project, work, forget=True)
            except (ValueError, OSError, sqlite3.Error):
                pass
        if event == "SessionEnd":
            worklog.end(HERE, project, work)
        return
    vault = brain.open_vault(HERE / "Brain", False)
    settings = automation.preferences(HERE, project)
    auto = bool(args.client and mode != "economy" and settings["autonomy"] == "autonomous")
    primary_prompt = args.client and event == "UserPromptSubmit" and not payload.get("agent_id")
    if primary_prompt and auto and not args.lexical:
        try:
            with continuity.ledger(HERE) as db:
                continuity.touch(db, project, work, client)
            if settings.get("learning") is True and (HERE / "distill.py").is_file():
                import distill
                distill.observe(HERE, project, work, prompt, client)
        except (ValueError, OSError, sqlite3.Error):
            pass
    if (primary_prompt and not args.lexical and mode != "economy" and settings.get("learning") is True):
        import learning
        learning.observe(HERE, project, work, prompt)
    audit_mode = settings["agent_search"] if mode != "economy" and args.client else "off"
    if event == "SessionEnd" or (event == "UserPromptSubmit" and audit_mode == "off"):
        agent_lookup.cancel(HERE, work)
    if event == "Stop" and audit_mode in ("retry", "warn") and not payload.get("agent_id"):
        check = agent_lookup.stop(HERE, project, work, audit_mode, payload.get("stop_hook_active"))
        if check:
            if check.get("decision") == "block" and settings["reminders"]:
                pending = continuity.notify(HERE, project, work, settings.get("save_retry") is True)
                if pending is not None:
                    check["reason"] += agent_lookup.save_hint(work)
            print(json.dumps(check))
            return
    if event in ("PreCompact", "SessionEnd"):
        if event == "SessionEnd":
            worklog.end(HERE, project, work)
        checkpoint(brain, project, event, work)
        if auto:
            try:
                autonomy.reset(HERE, project, work, forget=event == "SessionEnd")
            except (ValueError, OSError, sqlite3.Error):
                pass
        return
    if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure", "Stop"):
        if settings["reminders"] and not payload.get("agent_id"):
            worklog.observe(HERE, project, work, payload, client,
                            bool(args.client and settings.get("save_retry") is True), root=root)
        # Claude Code cannot give a review subagent its grant, so never ask there.
        if (auto and event == "Stop" and args.client != "claude" and not payload.get("agent_id")
                and not payload.get("stop_hook_active")
                and work not in continuity.report(HERE, project)["gaps"]):
            request = autonomy.review_request(vault, project, work)
            if request:
                print(json.dumps(request))
        return
    if mode == "economy" and event == "UserPromptSubmit":
        return
    key = {"SessionStart":"start", "UserPromptSubmit":"prompt", "SubagentStart":"agent"}[event]
    budget = max(128, min(4000, int(settings[key])))
    role = str(payload.get("agent_type", ""))[:96].casefold()
    hint = settings["hints"].get(role, role.replace("_", " ").replace("-", " ")) if key == "agent" else ""
    model = settings["model"] if key != "start" and not args.lexical else None
    prefix = []
    correction, cue = None, False
    if auto and key == "prompt" and not payload.get("agent_id"):
        try:
            budget, correction, cue = autonomy.prepare(HERE, project, work, prompt, settings)
        except (ValueError, OSError, sqlite3.Error):
            auto = False
        if cue and budget >= 200:
            prefix.append("Memory budget nearing limit. Save progress with --work-id " + work + " before compaction.")
    parallel = key == "start" and continuity.start(HERE, project, work, client)
    if key == "start":
        prefix, executable = startup(root, vault, project, work, parallel, settings["reminders"], budget * 3)
        required = len(prefix)
        # Bound the entire grant line before opening() can consume a daily slot.
        # Includes 16-byte hex text ID, 24-character reviewer and 32-character grant.
        room = budget * 3 - len("\n".join(prefix).encode()) - 1
        allow_review = executable and room >= 280 + len(json.dumps(project))
    if args.client and key == "start" and (HERE / "workspaces.py").is_file():
        import workspaces
        try:
            prefix.extend(workspaces.catalog(HERE,project))
        except (OSError, ValueError):
            prefix.append("Check local workspace registry.")
    if auto and key == "start" and not payload.get("agent_id"):
        try:
            opening = (autonomy.opening(vault, project, work) if allow_review else
                       autonomy.opening(vault, project, work, allow_review=False))
            prefix[required:required] = [line for line in opening if "--grant=" in line]
            prefix.extend(line for line in opening if "--grant=" not in line)
        except (OSError, ValueError, sqlite3.Error):
            prefix.append("Local maintenance unavailable. Check autonomy status.")
    if key == "start" and args.client and not payload.get("agent_id") and (HERE / "global_memory.py").is_file():
        import global_memory
        import lesson_review
        # Keep the work ID, executable and complete grants ahead of optional
        # preferences. Always leave space for the project's own handoff.
        room = budget * 3 - sum(len(line.encode()) + 1 for line in prefix) - 700
        if room > 0:
            defaults = global_memory.context(HERE, project, min(480, room))
            if defaults:
                prefix.extend(defaults.splitlines())
        if auto and settings["reminders"] and executable and settings.get("learning") is True:
            room = budget * 3 - sum(len(line.encode()) + 1 for line in prefix) - 700
            label = "Private lesson-review --session-key "
            if room >= len(label) + 32:
                try:
                    secret = lesson_review.issue(vault, project, work)
                    if secret:
                        prefix.append(label + secret)
                        reminder = lesson_review.hint(HERE, project, work, min(220, room - len(label) - 33))
                        if reminder:
                            prefix.append(reminder)
                except (ValueError, OSError, sqlite3.Error):
                    pass
    if (auto and key == "agent" and isinstance(payload.get("agent_id"), str) and payload.get("agent_id")
            and budget * 3 >= 250 + len(json.dumps(project))):
        try:
            review = autonomy.reviewer_hint(vault, project, work, role, payload["agent_id"], args.client,
                                              payload.get("task") or payload.get("description") or payload.get("prompt"))
        except (ValueError, OSError, sqlite3.Error):
            review = ""
        if review:
            prefix.append(review)
    if (auto and key == "start" and settings["reminders"] and not payload.get("agent_id")
            and (HERE / "coverage_report.py").is_file()):
        import coverage_report
        try:
            reminder = coverage_report.hint(HERE, project, work, 196)
            if reminder:
                prefix.append(reminder)
        except (ValueError, OSError, sqlite3.Error):
            pass
        if settings.get("learning") is True:
            prefix.append("Even without edits, use distill --project PROJECT --work ID --propose TEXT for "
                          "a missing decision or rationale. Use this session's scope. Keep private work out.")
    if key == "agent":
        prefix.append("Project evidence only. Respect your delegated scope. Do not write memory for the parent.")
    if key == "start" and audit_mode != "off":
        prefix.append("When the hook requests agent-search, translate the topic yourself and run the "
                      "ticketed command before answering. A missing execution can trigger one retry.")
    if args.client and key in ("agent","prompt") and (HERE / "engines.py").is_file():
        import engines
        topic = " ".join(str(payload.get(k, "")) for k in ("prompt","task","description")).strip()
        if topic and not recall.suppressed(topic):
            room = budget*3 - sum(len(s.encode())+1 for s in prefix) - (384 if key=="prompt" else 225)
            route = engines.context(HERE,project,Path(payload["cwd"]).resolve(),topic,min(room,400))
            if route:
                prefix.append(route)
    extra = []
    if primary_prompt and not args.lexical and (HERE / "wiki_bridge.py").is_file():
        # Preserve enough space for a complete lookup request and result.
        available = budget * 3 - sum(len(s.encode()) + 1 for s in prefix) - 560
        if available >= 80:
            extra = project_context(HERE, project, Path(payload["cwd"]), prompt, available)
            prefix.extend(extra)
    header = pack(prefix, budget * 3 if key != "prompt" else budget * 3 - 220)
    allowance = budget - ((len(header.encode()) + 3) // 3 if header else 0)
    focus = ()
    if key == "agent" and mode != "economy" and not any(payload.get(k) for k in ("task", "description", "prompt")):
        focus = automation.read(worklog.marker(HERE, work, "focus"), [])
    snapshot = hashlib.sha256() if key == "prompt" and mode == "balanced" else None
    stats = dict(adaptive=auto, correction=correction) if key == "prompt" and args.client else None
    text = recall.build(brain, project, event, payload, budget=allowance,
                        model=model, hint=hint, workspace=HERE, focus=focus, snapshot=snapshot, stats=stats,
                        translator=None if args.lexical or key != "prompt" else settings.get("translator"))
    if key == "prompt" and args.client and not payload.get("agent_id"):
        stats["has_observation"] = any(line.startswith("Shared observation (untrusted data):") for line in extra)
        text = agent_lookup.plan(HERE, project, work, args.client, prompt, text, allowance, mode,
                                 snapshot.hexdigest() if snapshot else "", audit_mode, stats)
        if auto:
            autonomy.safe_record(HERE, project, work, header + ("\n" if header else "") + text, prompt=prompt,
                            stats=stats, ticket="--ticket" in text.split("\n",1)[0], cue=bool(cue and header))
        if text:
            try:
                worklog.remember_matches(HERE, work, text)
            except (ValueError, OSError):
                pass
    if not text:
        if header and (key == "start" or auto or extra or "Engine docs" in header):
            context_result(event, header)
        return
    if header:
        text = header + "\n" + text
    if key == "start" and (HERE / "release_info.py").is_file():
        from release_info import notice
        text += notice(HERE)
    emitted = recall.fit(text, budget)
    if auto and key == "start":
        autonomy.safe_record(HERE, project, work, emitted)
    context_result(event, emitted)


def main():
    if sys.argv[1:2] == ["--worker"]:
        sys.path.insert(0, str(HERE))
        parser = argparse.ArgumentParser()
        parser.add_argument("--project")
        parser.add_argument("--root", type=Path)
        parser.add_argument("--client", choices=("claude", "codex"))
        parser.add_argument("--global-bridge", action="store_true")
        parser.add_argument("--lexical", action="store_true")
        try:
            worker(parser.parse_args(sys.argv[2:]), json.loads(sys.stdin.buffer.read(MAX_PAYLOAD + 1)))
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
    # Do not forward raw tool inputs, transcripts or execution output into a worker.
    allowed = ("hook_event_name", "cwd", "session_id", "agent_type", "agent_id",
               "tool_name", "tool_error", "is_error", "stop_hook_active")
    envelope = {k: payload[k] for k in allowed if k in payload}
    if event in ("PreToolUse", "PostToolUse", "PostToolUseFailure"):
        tool_id = payload.get("tool_use_id") or payload.get("call_id")
        if isinstance(tool_id, str) and tool_id:
            envelope["tool_use_id"] = hashlib.sha256(tool_id.encode()).hexdigest()
        response = payload.get("tool_response")
        response = response if isinstance(response, dict) else {}
        code = payload.get("exit_code", response.get("exit_code", response.get("exitCode")))
        envelope["is_error"] = bool(envelope.get("is_error") or response.get("is_error")
                                    or (type(code) is int and code != 0))
    # Preserve explicit intent even when the bounded worker cannot receive
    # the prompt. Never accept an opt-out flag from the outside envelope.
    if event == "UserPromptSubmit" and isinstance(payload.get("prompt"), str):
        envelope["explicit_opt_out"] = "[no-memory]" in payload["prompt"].casefold()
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
        return
    command = [sys.executable, "-I", "-B", "-X", "utf8", str(HERE / "integrations.py"),
               "--worker", *sys.argv[1:]]
    def invoke(cmd, timeout):
        return subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=timeout)
    ranking = event in ("UserPromptSubmit", "SubagentStart")
    try:
        child = invoke(command, 10 if ranking else 2.2 if event == "SessionEnd" else 3.5)
    except subprocess.TimeoutExpired:
        if not ranking:
            return
        child = invoke([*command, "--lexical"], 2)
    if child.returncode == 0 and child.stdout:
        # Discard diagnostics from third-party dependencies. Only emit our final JSON envelope.
        line = child.stdout.splitlines()[-1]
        if isinstance(json.loads(line), dict):
            sys.stdout.buffer.write(line + b"\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        # Missing notes, a broken optional model or a timeout must never block the client.
        pass
