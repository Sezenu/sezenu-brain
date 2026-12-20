"""Replay fixed multilingual cases. Synthetic data only. No translator, account or network needed."""
import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parent))
import brain
import retrieval
import vector_index


def evaluate(model=None):
    data = json.loads(Path(__file__).with_name("languages.json").read_text(encoding="utf8"))
    with TemporaryDirectory() as temp:
        with redirect_stdout(StringIO()):
            root = brain.open_vault(Path(temp).resolve() / "Brain", True)
        folder = root / "Projects" / "Example"
        folder.mkdir()
        for name, text in data["notes"]:
            (folder / (name + ".md")).write_text("# " + name + "\n\n" + text + "\n", encoding="utf8")
        if model:
            vector_index.build(root, "Example", model)
        pool = list(brain.notes(root, folder))
        methods = [("original", None, False), ("english_supplement", None, True)]
        if model:
            methods.extend([("indexed", model, False), ("combined", model, True)])
        rows = []
        for case in data["cases"]:
            target = case["target"]
            expected = data["notes"][target][0] if target is not None else None
            row = dict(case, expected=expected)
            for key, encoder, use_english in methods:
                matches = retrieval.search(pool, case["query"], root=root, project="Example",
                                           model=encoder, strict=True, limit=3,
                                           english=case["english"] if use_english else "")
                row[key] = [n.title for _, n, _, _ in matches]
            rows.append(row)
    totals = {}
    for method, _, _ in methods:
        positives = [r for r in rows if r["kind"] == "match"]
        negatives = [r for r in rows if r["kind"] == "unrelated"]
        ambiguous = [r for r in rows if r["kind"] == "ambiguous"]
        totals[method] = dict(first=sum(r[method][:1] == [r["expected"]] for r in positives),
                              positives=len(positives),
                              first_three=sum(r["expected"] in r[method] for r in positives),
                              false_injections=sum(bool(r[method]) for r in negatives),
                              unrelated=len(negatives),
                              ambiguous_returned=sum(bool(r[method]) for r in ambiguous),
                              ambiguous=len(ambiguous))
    return {"scores": totals, "cases": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--details", action="store_true")
    args = parser.parse_args()
    report = evaluate(args.model)
    print(json.dumps(report if args.details else report["scores"], indent=2))
