"""Privacy and scoring checks against disposable notes."""
from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import benchmark


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        with redirect_stdout(StringIO()):
            self.cases = benchmark.fixture(self.home)

    def test_scores_and_separate_observed_input(self):
        original = dict(query="Dernier tram à sept heures ?", expected=self.cases[0]["expected"],
                        translation="last tram at seven", host_rewrite="last tram at seven")
        rows = benchmark.evaluate(self.home, "Atlas", [original, self.cases[-1]])
        self.assertEqual(rows["original"]["executed"], 0)
        self.assertEqual(rows["translation"]["suppressed"], 1)
        self.assertEqual(rows["host_rewrite"]["cases"], 1)
        for name in ("translation", "host_rewrite"):
            self.assertEqual(rows[name]["top1"], 1)
            self.assertEqual(rows[name]["executed"], 1)
            self.assertEqual(rows[name]["over_budget"], 0)
        self.assertFalse((self.home / ".sezenu-state").exists())

    def test_neutral_and_negative(self):
        cases = [dict(query="Dock lanterns?")]
        neutral = benchmark.evaluate(self.home, "Atlas", cases)["original"]
        self.assertNotIn("top1", neutral)
        self.assertNotIn("false_injections", neutral)
        cases[0]["expected"] = None
        scored = benchmark.evaluate(self.home, "Atlas", cases)["original"]
        self.assertEqual(scored["false_injections"], 1)

    def test_export_and_failure_are_aggregate_only(self):
        labels = self.home / "private-cases.json"
        output = self.home / "aggregate.json"
        labels.write_text(json.dumps(self.cases), encoding="utf8")
        args = ["--workspace", str(self.home), "--project", "Atlas", "--cases", str(labels),
                "--export", str(output)]
        with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()) as err:
            self.assertEqual(benchmark.main(args), 1)
            self.assertFalse(output.exists())
            self.assertEqual(benchmark.main(args + ["--reviewed"]), 0)
            self.assertEqual(benchmark.main(args + ["--reviewed"]), 1)
            with patch.object(benchmark, "evaluate", side_effect=ValueError("RawErrorCanary")):
                self.assertEqual(benchmark.main(args[:-2]), 1)
        data = output.read_text(encoding="utf8")
        self.assertEqual(json.loads(data), json.loads(out.getvalue()))
        for row in json.loads(data).values():
            self.assertTrue(all(type(n) is int for n in row.values()))
        for value in (str(self.home), "private-cases", "Atlas", ".md", "AB-102",
                      "tram", "violet", "RawErrorCanary", self.cases[0]["expected"]):
            self.assertNotIn(value, data + out.getvalue() + err.getvalue())
