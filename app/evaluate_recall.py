"""Replay the installed Balanced logic locally with synthetic questions and fixed rewrites."""
from argparse import Namespace
from contextlib import redirect_stdout
import hashlib
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import agent_lookup
import brain
import recall
import worklog


def replay(home, case, index):
    query = case["query"]
    session = worklog.session("Example", "codex", str(index))
    stats, snapshot = {}, hashlib.sha256()
    text = recall.build(brain, "Example", "UserPromptSubmit", {"prompt": query}, workspace=home,
                        budget=350, stats=stats, snapshot=snapshot)
    context = agent_lookup.plan(home, "Example", session, "codex", query, text, 350,
                                "balanced", snapshot.hexdigest(), "retry", stats)
    titles = [json.loads(line)[1] for line in context.splitlines() if line.startswith("[")]
    total = len(context.encode())
    status = "local"
    if "agent-search" in context:
        with agent_lookup.ledger(home) as db:
            ticket = db.execute("SELECT ticket FROM lookups WHERE session=?", (session,)).fetchone()[0]
        result = StringIO()
        try:
            with redirect_stdout(result):
                agent_lookup.execute(home, home / "Brain", Namespace(
                    english=case["english"], ticket=ticket, project="Example"))
        except ValueError as exc:
            status = str(exc)
        else:
            status = "searched"
            titles.extend(n["title"] for n in json.loads(result.getvalue())["results"])
            total += len(result.getvalue().strip().encode())
    return dict(query=query, titles=titles, status=status, size=total)


def evaluate():
    data = json.loads(Path(__file__).with_name("languages.json").read_text(encoding="utf8"))
    rows = []
    with TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        with redirect_stdout(StringIO()):
            root = brain.open_vault(home / "Brain", True)
        folder = root / "Projects" / "Example"
        folder.mkdir()
        for name, text in data["notes"]:
            (folder / (name + ".md")).write_text("# " + name + "\n\n" + text + "\n", encoding="utf8")
        for index, case in enumerate(data["cases"]):
            target = case["target"]
            expected = data["notes"][target][0] if target is not None else None
            rows.append(dict(replay(home, case, index), kind=case["kind"], expected=expected))
    positive = [r for r in rows if r["kind"] == "match"]
    negative = [r for r in rows if r["kind"] == "unrelated"]
    totals = dict(questions=len(rows), positive=len(positive), unrelated=len(negative),
                  top1=sum(r["titles"][:1] == [r["expected"]] for r in positive),
                  top2=sum(r["expected"] in r["titles"][:2] for r in positive),
                  false_injections=sum(bool(r["titles"]) for r in negative),
                  rejected=sum(r["status"] not in ("searched", "local") for r in rows),
                  over_budget=sum(r["size"] > 1050 or len(r["titles"]) > 2 for r in rows))
    return {"totals": totals, "cases": rows}


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))
