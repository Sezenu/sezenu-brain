"""Reproducible local recall checks. Never reads an existing notebook."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

SCRIPT = Path(__file__).with_name("brain.py")


def evaluate():
    with TemporaryDirectory() as folder:
        root = Path(folder) / "Fixture"

        def cli(*args):
            return subprocess.check_output([sys.executable, "-B", str(SCRIPT), "--vault", str(root),
                                            *args], encoding="utf8")

        cli("init")
        project = ("--project", "Atlas")
        cli("decide", "Storage", "--body", "PostgreSQL for the hosted service.", *project)
        cli("decide", "Storage", "--body", "SQLite because search must work offline.",
            "--replaces", "Projects/Atlas/Storage.md", *project)
        cli("add", "Storage", "--body", "Unrelated platinum sample", "--project", "Elsewhere")
        cli("add", "Draft", "--body", "Juniper marker", *project)
        cli("index")
        (root / "Projects/Atlas/Draft.md").unlink()
        rows = json.loads(cli("search", "Storage", "--json", *project))
        source = "Projects/Atlas/Storage (2).md"
        return {
            "current decision and citation": len(rows) == 1 and rows[0]["source"] == source
                and "SQLite" in rows[0]["text"],
            "previous value available in history": "PostgreSQL" in cli("timeline", *project),
            "unknown topic": "No supported match" in cli("ask", "violet telescope", *project),
            "project separation": "platinum" not in cli("search", "platinum", *project),
            "deleted source absent from indexed results": not json.loads(cli("search", "juniper", "--json", *project)),
        }


if __name__ == "__main__":
    results = evaluate()
    for case, passed in results.items():
        print("PASS" if passed else "FAIL", case)
    sys.exit(0 if all(results.values()) else 1)
