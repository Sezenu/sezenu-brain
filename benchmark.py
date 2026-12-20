"""Local Balanced replay. Only fixed counters cross the reporting boundary."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import agent_lookup
import brain
import recall
import worklog


def fixture(home):
    root = brain.open_vault(home / "Brain", True)
    def save(title, body, kind="decision", day=1):
        return brain.save_note(root, project="Atlas", title=title, kind=kind, body=body,
                               now=datetime(2025, 1, day, tzinfo=timezone.utc))["source"]
    route = save("Tram", "The last tram leaves at seven without a connection. Route AB-102.")
    save("Tram early", "Route AB-103 leaves at six with a connection.")
    save("Earlier", "Dock lanterns were orange.", "handoff")
    dock = save("Current", "Dock lanterns are now violet.", "handoff", 2)
    return [
        dict(query="Tram?", expected=route),
        dict(query="Dernier tram à sept heures ?", translation="last tram at seven", expected=route),
        dict(query="AB-102 without a connection?", expected=route),
        dict(query="Quelle couleur au quai ?", translation="dock lanterns", expected=dock),
        dict(query="Dock lanterns?", expected=dock),
        dict(query="Lunar geology?", expected=None),
        dict(query="[no-memory] tram AB-102", translation="tram AB-102", expected=None),
    ]


def replay(home, scratch, project, case, lane, index, budget):
    query = case["query"]
    if not isinstance(query, str) or not query.strip():
        raise ValueError()
    if recall.suppressed(query):
        return [], 0, False, False, False, True, 0
    stats, snapshot = {}, hashlib.sha256()
    raw = recall.build(brain, project, "UserPromptSubmit", {"prompt": query}, workspace=home,
                       budget=budget, stats=stats, snapshot=snapshot)
    session = worklog.session(project, "codex", str(index))
    context = agent_lookup.plan(scratch, project, session, "codex", query, raw, budget,
                                "balanced", snapshot.hexdigest(), "retry", stats)
    sources = [json.loads(line)[-1] for line in context.split("\n") if line.startswith("[")]
    first_count = len(sources)
    size = len(context.encode())
    with agent_lookup.ledger(scratch) as db:
        ticket = db and db.execute("SELECT ticket FROM lookups WHERE session=?", (session,)).fetchone()
    executed = rejected = False
    if ticket and lane != "original":
        try:
            with redirect_stdout(StringIO()) as output:
                agent_lookup.execute(scratch, home / "Brain", argparse.Namespace(
                    english=case[lane], ticket=ticket[0], project=project))
        except ValueError:
            rejected = True
        else:
            executed = True
            payload = output.getvalue().strip()
            size += len(payload.encode())
            sources.extend(note["source"] for note in json.loads(payload)["results"])
    return sources, first_count, bool(ticket), executed, rejected, False, size


def evaluate(home, project, cases, budget=350):
    if not isinstance(cases, list) or not cases or not 100 <= budget <= 5000:
        raise ValueError()
    root = brain.open_vault(home / "Brain", False)
    if not brain.project_folder(root, project).is_dir():
        raise ValueError()
    results = {}
    with TemporaryDirectory() as tmp, patch.object(brain, "library_notes", return_value=[]):
        scratch = Path(tmp).resolve()
        for lane in ("original", "translation", "host_rewrite"):
            row = dict(cases=0, suppressed=0, returned=0, requests=0, executed=0, rejected=0,
                       unanswered_requests=0, bytes_used=0, bytes_available=0, over_budget=0)
            scores = dict(positive=0, negative=0, top1=0, top2=0, missed=0,
                          false_injections=0, unnecessary_requests=0, missed_requests=0)
            for i, case in enumerate(cases):
                if not isinstance(case, dict):
                    raise ValueError()
                if lane != "original" and lane not in case:
                    continue
                if lane != "original" and not isinstance(case[lane], str):
                    raise ValueError()
                sources, count, ask, ran, rejected, muted, size = replay(
                    home, scratch, project, case, lane, (lane, i), budget)
                row["cases"] += 1
                row["suppressed"] += muted
                row["returned"] += bool(sources)
                row["requests"] += ask
                row["executed"] += ran
                row["rejected"] += rejected
                row["unanswered_requests"] += ask and not ran
                row["bytes_used"] += size
                row["bytes_available"] += budget * 3
                row["over_budget"] += size > budget * 3
                if "expected" not in case or muted:
                    if muted and case.get("expected") is None and "expected" in case:
                        scores["negative"] += 1
                    continue
                target = case["expected"]
                if target is None:
                    scores["negative"] += 1
                    scores["false_injections"] += bool(sources)
                    scores["unnecessary_requests"] += ask
                elif isinstance(target, str) and target:
                    scores["positive"] += 1
                    scores["top1"] += target in sources[:1]
                    scores["top2"] += target in sources[:2]
                    scores["missed"] += target not in sources[:2]
                    scores["unnecessary_requests"] += ask and target in sources[:count]
                    scores["missed_requests"] += not ask and target not in sources[:count]
                else:
                    raise ValueError()
            if scores["positive"] or scores["negative"]:
                row.update(scores)
            results[lane] = row
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("workspace", "project", "cases", "export"):
        parser.add_argument("--" + option)
    parser.add_argument("--reviewed", action="store_true")
    parser.add_argument("--budget", type=int, default=350)
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()), TemporaryDirectory() as tmp:
            args = parser.parse_args(argv)
            if bool(args.export) != args.reviewed:
                raise ValueError()
            if any((args.workspace, args.project, args.cases)):
                if not all((args.workspace, args.project, args.cases)):
                    raise ValueError()
                home, project = Path(args.workspace).absolute(), args.project
                cases = json.loads(Path(args.cases).read_text(encoding="utf-8-sig"))
            else:
                home, project = Path(tmp).resolve(), "Atlas"
                cases = fixture(home)
            report = json.dumps(evaluate(home, project, cases, args.budget), indent=2)
            if args.export:
                with Path(args.export).open("x", encoding="utf8") as stream:
                    stream.write(report + "\n")
    except (Exception, SystemExit) as exc:
        if isinstance(exc, SystemExit) and exc.code == 0:
            parser.print_help()
            return 0
        print("Benchmark unavailable. Check local inputs and export options.", file=sys.stderr)
        return 1
    print(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
