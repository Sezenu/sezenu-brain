"""Run developer tests in parallel, longest first. Run from the repository root.

    python tools/run_tests.py             tests related to uncommitted changes
    python tools/run_tests.py test_recall named test files
    python tools/run_tests.py --all       the complete suite
    python tools/run_tests.py --release   the complete suite with real processes, required before a release

Other modes run engine commands inside the test process (fast_engine.py). A test that fails there is
repeated alone with real processes, and that result counts.
"""

import argparse
import contextlib
from concurrent.futures import ProcessPoolExecutor, as_completed
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, encoding="utf-8", check=True).stdout


def related():
    """Test files that changed, share a changed module's name or mention that module."""
    changed = {line[3:].strip('"').split(" -> ")[-1] for line in git("status", "--porcelain", "-uall").splitlines()}
    modules = {Path(name).stem for name in changed if name.startswith("app/")}
    picked = set()
    for path in sorted((ROOT / "tests").glob("test_*.py")):
        text = path.read_text(encoding="utf-8")
        if path.relative_to(ROOT).as_posix() in changed or any(
                path.stem == "test_" + m or re.search(rf"\b{re.escape(m)}(?:\.py)?\b", text) for m in modules):
            picked.add(path.stem)
    return picked


def tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from tests(item)
        else:
            yield item


def units(names):
    """One unit per test. A class with shared fixtures stays together."""
    found = {}
    for name in sorted(names):
        for case in tests(unittest.defaultTestLoader.loadTestsFromName("tests." + name)):
            kind = type(case)
            shared = "setUpClass" in vars(kind) or hasattr(sys.modules[kind.__module__], "setUpModule")
            found[kind.__module__ + "." + kind.__qualname__ if shared else case.id()] = None
    return list(found)


def patient_cleanup():
    """Retry removing a test's temporary folder.

    Windows can keep a just-deleted file for a moment, and the folder is then "not empty".
    """
    remove = tempfile.TemporaryDirectory._rmtree

    def retried(*args, **options):
        for wait in (.2, 1., 3.):
            try:
                return remove(*args, **options)
            except OSError:
                time.sleep(wait)
        return remove(*args, **options)
    tempfile.TemporaryDirectory._rmtree = staticmethod(retried)


def run(unit, fast=False):
    os.chdir(ROOT)
    sys.path[:0] = [p for p in (str(ROOT), str(ROOT / "tools")) if p not in sys.path]
    import fast_engine
    if not getattr(patient_cleanup, "done", False):
        patient_cleanup()
        patient_cleanup.done = True
    stream, start = io.StringIO(), time.perf_counter()
    with fast_engine.installed() if fast else contextlib.nullcontext():
        result = unittest.TextTestRunner(stream=stream).run(unittest.defaultTestLoader.loadTestsFromName(unit))
    return unit, result.wasSuccessful(), result.testsRun, len(result.skipped), time.perf_counter() - start, stream.getvalue()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("names", nargs="*", help="test files, such as test_recall")
    parser.add_argument("--all", action="store_true", help="run the complete suite")
    parser.add_argument("--release", action="store_true", help="run the complete suite with real processes")
    parser.add_argument("--workers", type=int, default=max(2, (os.cpu_count() or 2) // 3))
    args = parser.parse_args()
    sys.stdout.reconfigure(errors="backslashreplace")  # Test names and output can exceed a console's code page.
    sys.path.insert(0, str(ROOT))
    names = {p.stem for p in (ROOT / "tests").glob("test_*.py")} if args.all or args.release else set(args.names) or related()
    if not names:
        print("No changed module has a related test. Use --all for the complete suite.")
        return 0
    history = ROOT / git("rev-parse", "--git-path", "test-times" + ("-release" if args.release else "") + ".json").strip()
    try:
        times = json.loads(history.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        times = {}
    # Unknown tests start first, so a slow newcomer cannot finish the run alone.
    queue = sorted(units(names), key=lambda u: -times.get(u, 1e9))
    start, count, skipped, failed = time.perf_counter(), 0, 0, []
    with ProcessPoolExecutor(max_workers=max(1, args.workers)) as pool:
        for job in as_completed([pool.submit(run, unit, not args.release) for unit in queue]):
            unit, passed, ran, skips, seconds, output = job.result()
            count, skipped, times[unit] = count + ran, skipped + skips, round(seconds, 2)
            if not passed:
                failed.append((unit, output))
                print("failed:", unit, flush=True)
    history.write_text(json.dumps(times, indent=0, sort_keys=True), encoding="utf-8")
    # Fast mode and a busy computer can both fail a sound test, so each failure runs once more alone.
    broken = []
    for unit, output in failed:
        if run(unit)[1]:
            print("passed alone with real processes:", unit)
        else:
            broken.append(unit)
            print(output)
    print(f"{count} tests in {len(names)} files, {skipped} skipped, {len(broken)} broken, "
          f"{len(failed) - len(broken)} passed only alone, {time.perf_counter() - start:.0f} s")
    for unit in sorted(queue, key=lambda u: -times.get(u, 0))[:5]:
        print(f"{times.get(unit, 0):7.1f} s  {unit}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
