"""Read-only coverage of observed work windows."""
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sqlite3

import brain
import continuity
import worklog


def _closure(row, cutoff):
    if row["ended"]:
        return "ended"
    try:
        # Match continuity.start's parallel-session window. Silence is not proof of a crash.
        return "unclean" if datetime.fromisoformat(row["updated"]) <= cutoff else "open"
    except (TypeError, ValueError):
        return "unknown"


def report(home, project, outstanding=False):
    history = continuity.report(home, project)["sessions"]
    if outstanding:
        history = [r for r in history if r["pending"]]
    cutoff = datetime.now(timezone.utc) - timedelta(hours=8)
    counts = Counter(dict.fromkeys(("no_edit", "pending", "gap", "saved", "skipped",
                                    "unclean"), 0))
    sessions = []
    for row in sorted(history, key=lambda r: r["work_id"]):
        work = row["work_id"]
        worklog.validate(project, work)
        if not work or worklog.muted(home, work):
            continue
        status = "no_edit" if row["status"] == "active" else row["status"]
        closure = _closure(row, cutoff)
        counts[status] += 1
        if closure == "unclean":
            counts["unclean"] += 1
        sessions.append(dict(work_id=work, status=status, closure=closure, updated=row["updated"],
                             first_edit=row["first_edit"], last_edit=row["last_edit"]))
    return dict(project=project, observed=len(sessions),
                counts=dict(counts), sessions=sessions)


def recover(home, project, work):
    worklog.validate(project, work)
    item = next((r for r in report(home, project)["sessions"] if r["work_id"] == work), None)
    if not item or item["status"] == "skipped":
        raise ValueError("No recoverable session for this project and work ID.")
    steps = []
    source = None
    if item["status"] in ("saved", "gap", "pending"):
        try:
            source = continuity.resume(home / "Brain", project, work)["source"]
        except (ValueError, OSError):
            pass  # Missing, removed or unsafe handoffs cannot support recovery.
    outstanding = item["status"] in ("pending", "gap")
    if item["closure"] == "unclean":
        steps.append("No end observed for at least eight hours. Check whether the client is still running.")
    if source:
        if outstanding:
            steps.append("The prior handoff predates outstanding edits.")
        steps.append(f"Inspect untrusted context with continuity --project NAME --resume {work}.")
    elif item["status"] == "saved" or outstanding:
        steps.append("No safe handoff available. Verify the current project files and checks directly.")
    if outstanding:
        steps.extend([
            "Check ownership and compare changes in the edit window. Verify results before claiming progress.",
            f"If authorized, record verified progress with handoff --project NAME --work-id {work} "
            '--done "verified result" --next "remaining work".',
            f"If the edits need no record, use continuity --project NAME --skip {work}."
        ])
    if item["status"] == "no_edit":
        steps.append("No edits recorded. Check the original client for context if needed.")
    return dict(item, source=source, next_steps=steps)


def hint(home, project, work, limit):
    """Keep hooks usable even when optional local state is unavailable."""
    if limit <= 0:
        return ""
    try:
        if worklog.muted(home, work):
            return ""
        rows = report(home, project, outstanding=True)["sessions"]
        for row in rows:
            if row["work_id"] == work or row["status"] == "skipped":
                continue
            if row["status"] != "gap" and not (row["status"] == "pending" and row["closure"] == "unclean"):
                continue
            message = f"Unresolved edits. Preview with recover --project NAME --work {row['work_id']}."
            return message if len(message.encode()) <= limit else ""
    except (OSError, ValueError, sqlite3.Error):
        pass
    return ""


def register(commands):
    for name, help_text in (("coverage", "Show observed sessions and pending memory work."),
                            ("recover", "Preview recovery for one work ID without writing.")):
        parser = commands.add_parser(name, help=help_text)
        parser.add_argument("--project", type=brain.component, required=True)
        parser.add_argument("--json", action="store_true")
        if name == "recover":
            parser.add_argument("--work", "--work-id", required=True)


def run(root, args):
    if root.resolve() != Path(__file__).resolve().parent / "Brain":
        raise ValueError("Use the installation's own Brain for session coverage.")
    preview = args.command == "recover"
    try:
        result = recover(root.parent, args.project, args.work) if preview else report(root.parent, args.project)
    except sqlite3.Error as error:
        raise ValueError("Session coverage unavailable. Check local storage and retry.") from error
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
        return
    if not preview:
        print(args.project, "-", result["observed"], "observed sessions")
        print(" ".join(f"{k}={v}" for k, v in result["counts"].items()))
    for row in [result] if preview else result["sessions"]:
        print(row["work_id"], row["status"], row["closure"], row["updated"] or "-")
    if preview:
        if result["first_edit"]:
            print("Edit window:", result["first_edit"], "to", result["last_edit"])
        if result["source"]:
            print("Saved source:", json.dumps(result["source"], ensure_ascii=False))
        for step in result["next_steps"]:
            print("-", step)
