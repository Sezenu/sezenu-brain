"""Local working views. No model calls and no writes during review."""
from argparse import Namespace
from datetime import datetime, timezone
import re
from pathlib import Path

import brain
from integrations import SENSITIVE

REPORTS = ("brief", "weekly", "timeline", "activity", "health", "suggest", "ask")


def register(commands):
    for name in REPORTS:
        action = commands.add_parser(name, help=f"Read the local {name} view.")
        action.add_argument("--project", type=brain.component, required=True)
        if name in ("suggest", "ask"):
            action.add_argument("query", type=brain.line)
            if name == "ask":
                action.add_argument("--english", type=brain.line)
                action.add_argument("--model", type=Path)
    dump = commands.add_parser("dump", help="Preview a short text file as tasks, decisions and notes.")
    dump.add_argument("file", type=Path)
    dump.add_argument("--apply", action="store_true")
    dump.add_argument("--project", type=brain.component, required=True)
    decide = commands.add_parser("decide", help="Create a decision or replace a previous one by path.")
    decide.add_argument("title", type=brain.line)
    decide.add_argument("--body", type=brain.required, required=True)
    decide.add_argument("--replaces", help="Exact project-relative vault path of the previous decision.")
    decide.add_argument("--project", type=brain.component, required=True)


def dump(root, args):
    from workspace_tools import source_text
    text = source_text(args.file)
    if len(text) > 16000 or len(text.splitlines()) > 100:
        raise ValueError("Use a short dump of up to 100 lines and 16,000 characters.")
    items = []
    for line in text.splitlines():
        raw = re.sub(r"^\s*[-*]\s+", "", line).strip()
        if not raw:
            continue
        match = re.match(r"^(task:|todo:|\[ \]|decision:|decided:|note:|preference:)\s*(.*)", raw, re.I)
        prefix, body = (match[1].lower(), match[2]) if match else ("note:", raw)
        kind = {"todo:": "task", "[ ]": "task", "decided:": "decision"}.get(prefix, prefix.rstrip(":"))
        if not body.strip():
            raise ValueError("Remove empty entries before applying.")
        items.append((kind, body.strip()))
    for kind, body in items:
        print(f"[{kind}] {body}")
    if not args.apply:
        print("Preview only. Review the list and add --apply once to save it.")
        return
    for kind, body in items:
        if kind == "task":
            brain.task_command(root, Namespace(action="add", project=args.project, title=body, body=None, json=False))
        else:
            brain.save(root, Namespace(command="add", title=body[:72], project=args.project,
                                       body=body, kind=kind, link=[]))


def recent(pool, kind):
    return [n for n in pool if n.kind == kind]


def evidence(note, query=None):
    print(f"{brain.timestamp(note)[:10]}  {note.title}  [{note.source}]")
    print("  " + brain.clipped(brain.excerpt(note, query or []), 320))


def candidates(pool, query):
    words = list(dict.fromkeys(brain.terms(query)))
    if not words:
        return []
    hits = []
    for _, note in brain.rank(brain.current_notes(pool), words):
        overlap = set(words).intersection(brain.terms(note.title + " " + note.body))
        if len(overlap) >= min(2, len(words)) and len(overlap) * 2 >= len(words):
            hits.append(note)
    return hits


def run(root, args):
    if args.command == "dump":
        return dump(root, args)
    folder = brain.project_folder(root, args.project)
    pool = sorted(brain.notes(root, folder), key=lambda n: n.created, reverse=True)
    active = brain.current_notes(pool)
    decisions = recent(active, "decision")
    if args.command == "decide":
        body = args.body
        if SENSITIVE.search(args.title + " " + body) or re.search(r"^Supersedes:", body, re.M):
            raise ValueError("Remove sensitive text or reserved metadata.")
        if args.replaces:
            prior = next((n for n in decisions if n.source == args.replaces), None)
            if not prior:
                raise ValueError("Select a current decision in this project.")
            body = f"Supersedes: [[{prior.source[:-3]}]]\n\n" + body
        return brain.save(root, Namespace(command="add", kind="decision", title=args.title,
                                          project=args.project, body=body, link=[]))
    if args.command == "ask":
        import retrieval
        matches = retrieval.search(active, args.query, root=root, project=args.project, strict=True,
                                   english=args.english, model=args.model, limit=3)
        if not matches:
            print("No supported match. Knowledge gap: check the project or add a source.")
        for _, note, passage, reason in matches:
            print(f"{note.title}  [{note.source}]  {reason}")
            print("  " + passage)
        return
    if args.command == "timeline":
        for n in recent(pool, "decision"):
            print("Current" if n in active else "Superseded")
            evidence(n)
        return
    if args.command == "suggest":
        note = next((n for n in active if n.source == args.query), None)
        if not note:
            raise ValueError("Use an exact current source path.")
        words = set(brain.terms(note.title + " " + note.body.split("## Related")[0]))
        results = []
        for other in active:
            if other == note or "[[" + Path(other.source).stem + "]]" in note.body:
                continue
            common = words.intersection(brain.terms(other.title + " " + other.body.split("## Related")[0]))
            if len(common) >= 2:
                results.append((len(common), other.source, sorted(common)[:5]))
        for _, source, common in sorted(results, reverse=True)[:5]:
            print(f"{source}  /  shared terms: {', '.join(common)}")
        if not results:
            print("No strong lexical suggestions.")
        return
    now = datetime.now(timezone.utc).timestamp()
    if args.command == "health":
        known = {k.casefold() for n in pool for k in (n.source[:-3], Path(n.source).stem)}
        known.update(("brain", folder.name.casefold(), f"projects/{folder.name}/{folder.name}".casefold()))
        missing, linked, seen = set(), set(), {}
        for n in pool:
            for target in re.findall(r"\[\[([^|\]#]+)", n.body):
                key = target.strip().casefold().removesuffix(".md")
                if key not in known:
                    missing.add((n.source, target))
                linked.update((key, n.source[:-3].casefold()))
        for source, target in sorted(missing):
            print(f"Unresolved within project: {source} -> {target}")
        for n in active:
            if n.kind in ("note", "decision") and not {n.source[:-3].casefold(), Path(n.source).stem.casefold()} & linked:
                print("No content links:", n.source)
            if n.kind == "decision":
                if now - n.created > 90 * 86400:
                    print("Review age (>90 days):", n.source)
                key = n.title.casefold()
                if key in seen and seen[key].body != n.body:
                    print("Check competing decisions:", n.source, "/", seen[key].source)
                seen[key] = n
        print(f"Reviewed {len(pool)} files. Findings are suggestions only.")
        return
    if args.command == "activity":
        records = recent(pool, "handoff")
        if not records:
            print("No recorded handoffs.")
        for n in records[:25]:
            evidence(n)
        return
    if args.command == "weekly":
        window = [n for n in pool if 0 <= now - n.created < 7 * 86400]
        print(f"Last seven days / {len(window)} entries")
        for n in window:
            print(f"{brain.timestamp(n)[:10]}  {n.kind}  {n.title}  [{n.source}]")
    else:
        print("Latest handoff and decisions")
        for n in recent(active, "handoff")[:1] + decisions[:3]:
            evidence(n)
    tasks = [n for n in brain.tasks(pool) if n.status == "open"]
    print(f"Still open / {len(tasks)}")
    for task in tasks:
        print(f"{task.task_id}  {task.title}  [{task.source}]")
