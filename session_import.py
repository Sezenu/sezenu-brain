"""Explicit local session review. No source text or plan is persisted on preview."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import unicodedata

import brain
import recall
import session_sources

LIMIT = 25000
RULES = {
    "rejected": r"\b(?:rejected|abandoned|ruled out|do not use|never use|descartamos)\b",
    "fix": r"\b(?:fixed|resolved|solved|root cause|corrigé|resuelto)\b",
    "preference": r"\b(?:I prefer|my preference|always use|prefiero|je préfère)\b",
    "architecture": r"\b(?:architecture|architectural|dependency injection|service boundary|arquitectura)\b",
    "decision": r"\b(?:decided|agreed|chosen|we chose|decision|decidimos)\b",
    "open work": r"\b(?:todo|next step|still need|follow up|remaining|unfinished|pendiente)\b",
}
BLOCK = re.compile(
    r"https?://|www\.|[\w.+-]+@[\w.-]+|[a-z]:[\\/]|(?:^|\s)(?:[/~\\]|\.{1,2}/)|\b\d{9,}\b|"
    r"\b(?:ssh-rsa|authorization|bearer|password|private key|api[_ -]?key|passcode|iban|sessionid|"
    r"ignore (?:all |the )?(?:previous|prior)|system prompt|developer message|BEGIN [\w ]*KEY)\b|"
    r"(?:\+?\d[ .()\-]*){10,}|[<>\x60\[\]{}]|\b(?:aliases|supersedes|kind|created|project)\s*:", re.I)
QUESTION = re.compile(r"[?？؟]|\b(?:should we|did we|could you|can you)\b", re.I)


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:20]


def canonical(value):
    return " ".join(unicodedata.normalize("NFKC", value).split())


def filter_message(body):
    text = unicodedata.normalize("NFKC", body.strip())
    if (not 12 <= len(text) <= 1500 or recall.suppressed(text)
            or any(unicodedata.category(c) in ("Cf", "Cs", "Cc") and c not in "\r\n\t" for c in text)
            or text.startswith(("/", "#", "<", "[", "This session is being continued"))
            or BLOCK.search(text)):
        return []
    result = []
    for part in re.split(r"[\r\n]+|(?<=[.!?。！？])\s+", text):
        statement = canonical(part)
        if not 12 <= len(statement) <= 420 or QUESTION.search(statement):
            continue
        category = next((key for key, pattern in RULES.items() if re.search(pattern, statement, re.I)), "note")
        result.append((category, statement))
    return result


def group_key(cwd):
    value = cwd.removeprefix("\\\\?\\")
    if re.match(r"^[A-Za-z]:[\\/]", value):
        value = value.replace("\\", "/").casefold()
    return digest(value.rstrip("/") or "/")


def collect(sources, group=None, project=None):
    """Group by recorded working directory, without ever opening that directory."""
    counts, groups, found = Counter(), {}, {}
    if not sources:
        raise ValueError("Choose a Claude projects directory or Codex home explicitly.")
    for client, path in sources:
        for cwd, session, stamp, body in session_sources.scan(client, path, counts):
            key = group_key(cwd)
            if group and key != group:
                continue
            try:
                date = datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(timezone.utc)
            except (ValueError, OSError, OverflowError):
                counts["invalid_date"] += 1
                continue
            parts = filter_message(body)
            if not parts:
                counts["filtered"] += 1
                continue
            if key not in groups:
                if len(groups) >= 4096:
                    raise ValueError("Too many source groups. Use a smaller archive.")
                label = re.split(r"[\\/]", cwd.rstrip("\\/"))[-1][:64]
                label = re.sub(r"[^\w .-]", "_", label) if not recall.suppressed(label) else "Private"
                groups[key] = dict(group=key, folder=label or "Root", messages=0)
            groups[key]["messages"] += 1
            if not group:
                continue
            for category, line in parts:
                identity = digest(group, line)
                when = date.isoformat()
                if identity in found:
                    counts["duplicates"] += 1
                    if found[identity]["date"] >= when:
                        continue
                elif len(found) >= LIMIT:
                    raise ValueError("Over 25,000 candidates. Choose a smaller source archive.")
                found[identity] = dict(id=digest(project, identity, category, when, client),
                                       category=category, date=when, client=client, text=line)
    if group and group not in groups:
        raise ValueError("No eligible messages in that group. List available groups first.")
    return dict(groups=list(groups.values()), counts=dict(counts), project=project,
                rows=sorted(found.values(), key=lambda item: item["date"], reverse=True))


def page(plan, offset=0, size=25, category=""):
    if offset < 0 or not 1 <= size <= 100 or category not in ("", "note", *RULES):
        raise ValueError("Invalid session review page.")
    rows = [row for row in plan["rows"] if not category or row["category"] == category]
    return dict(plan, rows=rows[offset:offset+size], total=len(rows), offset=offset)


def apply(root, plan, selected, *, viewer=None):
    project = brain.component(plan["project"])
    choices = {row["id"]: row for row in plan["rows"]}
    if (not isinstance(selected, list) or not 1 <= len(selected) <= 100
            or any(not isinstance(key, str) or key not in choices for key in selected)):
        raise ValueError("Select 1 to 100 current candidate IDs. Review the latest preview.")
    folder = brain.project_folder(root, project)
    if folder.name != project:
        raise ValueError("Use the exact project spelling.")
    pending, saved, skipped = [], [], 0
    for key in dict.fromkeys(selected):
        row = choices[key]
        # Stable within the destination, including across clients and repeat scans.
        title = "Session " + row["category"] + " " + digest(row["text"])
        if title.casefold() == project.casefold():
            raise ValueError("Project name collides with a session note.")
        path = brain.check(folder / (title + ".md"))
        if path.exists():
            prior = brain.read_note(root, path, None) if path.is_file() else None
            if not prior or prior.body.splitlines()[:1] != [row["text"]]:
                raise ValueError("A session note was edited or replaced. Review the existing file.")
            skipped += 1
            continue
        link = f"Project: [[Projects/{project}/{project}|{project}]]\n"
        kind = row["category"] if row["category"] in ("decision", "preference") else "note"
        heading = row["category"].capitalize() + " · " + brain.clipped(row["text"], 72)
        content = (f"# {heading}\n\nKind: {kind}  \nCreated: {row['date']}  \n{link}\n"
                   + row["text"] + f"\n\nReviewed session excerpt · {row['client']} · {row['category']}\n")
        pending.append((path, content))
    if viewer is not None and pending:
        hub = folder / (project + ".md")
        count, size = viewer
        new_hub = not hub.exists()
        if (count + len(pending) + new_hub > brain.VIEW_FILES or
                size + sum(len(s.encode()) for _, s in pending) + 512 * new_hub > brain.VIEW_BYTES):
            raise ValueError("Selection exceeds the dashboard limit. Choose fewer entries.")
    if pending:
        brain.ensure_project(root, project)
    for path, content in pending:
        try:
            brain.create(path, content)
        except (ValueError, OSError) as error:
            raise ValueError(f"Saved {len(saved)} notes before a write failed. Reload and check the project.") from error
        saved.append(path.relative_to(root).as_posix())
    return dict(saved=saved, skipped=skipped)


def probe(plan, query, english, expected):
    """Score a manually labeled question over preview records, without writing notes."""
    import evidence
    import retrieval
    if not query.strip() or recall.suppressed(query) or (english and (
            recall.suppressed(english) or not evidence.compatible(query, english))):
        raise ValueError("Use a safe topic and preserve constraints in the optional English query.")
    if len(plan["rows"]) > 5000:
        raise ValueError("Narrow the archive to 5,000 candidates before scoring.")
    pool = [brain.Note(r["id"], "", r["category"] if r["category"] in ("decision", "preference") else "note",
                       datetime.fromisoformat(r["date"]).timestamp(), r["text"]) for r in plan["rows"]]
    if expected and expected != "none" and expected not in {n.source for n in pool}:
        raise ValueError("Unknown expected ID for this preview.")
    matches = retrieval.search(pool, query, root=None, strict=True, english=english, limit=12)
    picks, stats = evidence.select(pool, english or query, [row[:3] for row in matches], limit=2)
    ids = [note.source for _, note, _ in picks]
    result = dict(candidates=ids, conflicts=stats["conflicts"])
    if expected:
        result["correct_first"] = (not ids if expected == "none" else ids[:1] == [expected])
        result["correct_top_two"] = (not ids if expected == "none" else expected in ids)
    return result


def options(parser):
    parser.add_argument("--claude-projects", type=Path, help="Local Claude projects directory.")
    parser.add_argument("--codex-home", type=Path, help="Local Codex history directory.")
    parser.add_argument("--group", help="Exact source group ID from session-import.")


def sources(args):
    return [(name, path) for name, path in (("claude", args.claude_projects), ("codex", args.codex_home)) if path]


def register(commands):
    parser = commands.add_parser("session-import", help="Preview session groups, then review selected excerpts.")
    options(parser)
    parser.add_argument("--project", type=brain.component)
    parser.add_argument("--category", choices=["note", *RULES])
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--limit", type=int, default=25)
    parser.add_argument("--probe", help="Try a question against this group in memory.")
    parser.add_argument("--english", default="", help="Optional English paraphrase for the probe.")
    parser.add_argument("--expect", help="Expected candidate ID or none for a negative case.")
    parser.add_argument("--approve", nargs="+", metavar="ID", help="Save only these exact reviewed candidates.")


def run(root, args):
    if bool(args.group) != bool(args.project) or (args.approve and not args.group):
        raise ValueError("Supply both --group and --project for review or approval.")
    if ((args.english or args.expect) and not args.probe) or (args.probe is not None and (not args.group or args.approve)):
        raise ValueError("Use --probe only with a group and project and without approval.")
    plan = collect(sources(args), args.group, args.project)
    if args.probe is not None:
        print(json.dumps(probe(plan, args.probe, args.english, args.expect), indent=2))
        return
    result = apply(root, plan, args.approve) if args.approve else page(plan, args.offset, args.limit, args.category or "")
    print(json.dumps(result, ensure_ascii=False, indent=2))
