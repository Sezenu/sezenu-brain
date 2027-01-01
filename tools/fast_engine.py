"""Run engine commands inside the test process instead of starting Python for each one.

Tests start the installed engine through subprocess. Starting Python and importing the engine takes
most of the suite's time. This replaces only those calls and gives each one fresh engine modules,
arguments, streams, environment and working folder. Timeouts, compiled files, interpreter flags, exit handlers and
the console encoding are not reproduced, so a release still needs a run with real processes. A script
that reads interpreter flags always runs for real. Two further gaps: under -I a module can still
resolve from the repository root, and using a submodule that was never imported can still work.
"""

import compileall
import contextlib
import gc
import hashlib
import importlib.machinery
import io
import os
import sqlite3
import traceback
from pathlib import Path
import subprocess
import sys
import threading

ENGINE = {p.stem for p in (Path(__file__).resolve().parents[1] / "app").glob("*.py")}
REAL = {name: getattr(subprocess, name) for name in ("run", "check_output", "check_call")}
CONNECT = sqlite3.connect
CODE = {}


class Stream(io.TextIOWrapper):
    def __init__(self, data=b""):
        super().__init__(io.BytesIO(data), encoding="utf-8", errors="surrogateescape", newline="", write_through=True)

    def close(self):  # The engine may close its streams; the caller still reads them.
        pass


def compile_once(self, data, path, *args, _original=importlib.machinery.SourceFileLoader.source_to_code, **options):
    key = hashlib.sha256(bytes(data)).digest(), Path(path).name if isinstance(path, str) else str(path)
    if key not in CODE:
        CODE[key] = _original(self, data, path, *args, **options)
    return CODE[key]


def connect(*args, **options):
    """Test databases do not have to survive a power cut."""
    db = CONNECT(*args, **options)
    with contextlib.suppress(sqlite3.Error, UnicodeDecodeError):  # A damaged file is for the engine to notice.
        db.execute("PRAGMA synchronous=OFF")
    return db


class Untimed(threading.Timer):
    """A hook ends its whole process when its time is up. Here that would end the test run."""

    def start(self):
        pass


def script(command):
    """Return the engine script, its arguments and whether Python is isolated, or None."""
    if not isinstance(command, (list, tuple)) or not command or str(command[0]) != sys.executable:
        return None
    rest, isolated = [str(c) for c in command[1:]], False
    while rest and rest[0].startswith("-"):
        if rest[0] in ("-c", "-m"):
            return None
        isolated = isolated or rest[0] == "-I"
        rest = rest[2:] if rest[0] in ("-X", "-W") else rest[1:]
    if not rest or Path(rest[0]).suffix != ".py" or Path(rest[0]).stem not in ENGINE:
        return None
    return rest, isolated


def reads_flags(path):
    """Some entry points refuse to run unless sys.flags shows isolation. Only a new process can."""
    try:
        return b"sys.flags" in path.read_bytes()
    except OSError:
        return False


def execute(argv, isolated, data, cwd, env):
    here = os.getcwd()
    path = Path(cwd or here, argv[0]).resolve()
    own = {k: sys.modules.pop(k) for k in list(sys.modules) if k in ENGINE or k == "__main__"}
    before = sys.argv, sys.path[:], sys.stdin, sys.stdout, sys.stderr, dict(os.environ)
    out, err, code = Stream(), Stream(), 0
    try:
        os.chdir(cwd or here)
        if env is not None:
            os.environ.clear()
            os.environ.update({str(k): str(v) for k, v in env.items()})
        sys.argv, sys.stdin, sys.stdout, sys.stderr = [str(argv[0]), *argv[1:]], Stream(data), out, err
        sys.path[:] = [p for p in sys.path if not (Path(p or ".") / "integrations.py").is_file()]
        if not isolated:
            sys.path.insert(0, str(path.parent))
        loader = importlib.machinery.SourceFileLoader("__main__", str(path))
        module = type(sys)("__main__")
        module.__file__, module.__loader__ = str(path), loader
        sys.modules["__main__"] = module
        importlib.invalidate_caches()  # A new process would see files written a moment ago.
        try:
            exec(loader.source_to_code(path.read_bytes(), str(path)), vars(module))
        except SystemExit as stop:
            if isinstance(stop.code, str):
                err.write(stop.code + "\n")
            code = stop.code if isinstance(stop.code, int) else 0 if stop.code is None else 1
        except KeyboardInterrupt:
            raise
        except BaseException:
            traceback.print_exc(file=err)
            code = 1
    finally:
        for name in [k for k in sys.modules if k in ENGINE or k == "__main__"]:
            del sys.modules[name]
        sys.modules.update(own)
        sys.argv, sys.path[:], sys.stdin, sys.stdout, sys.stderr = before[:5]
        os.environ.clear()
        os.environ.update(before[5])
        os.chdir(here)
        module = None
        gc.collect()  # Close databases that a finished process would have released.
    return code, out.buffer.getvalue(), err.buffer.getvalue()


def run(command, *, input=None, capture_output=False, timeout=None, check=False, stdin=None, stdout=None,
        stderr=None, cwd=None, env=None, text=None, encoding=None, errors=None, universal_newlines=None, **other):
    engine = script(command)
    redirected = any(s not in (None, subprocess.PIPE, subprocess.DEVNULL, subprocess.STDOUT) for s in (stdin, stdout, stderr))
    if (engine is None or redirected or set(other) - {"creationflags"}
            or reads_flags(Path(cwd or os.getcwd(), engine[0][0]))):
        options = dict(input=input, capture_output=capture_output, timeout=timeout, check=check, cwd=cwd, env=env,
                       text=text, encoding=encoding, errors=errors, universal_newlines=universal_newlines, **other)
        options.update({k: v for k, v in dict(stdin=stdin, stdout=stdout, stderr=stderr).items() if v is not None})
        if input is None:
            del options["input"]
        return REAL["run"](command, **options)
    decode = bool(text or encoding or errors or universal_newlines)
    data = input.encode(encoding or "utf-8", errors or "strict") if isinstance(input, str) else bytes(input or b"")
    code, out, err = execute(*engine, data, cwd, env)
    if stderr == subprocess.STDOUT:
        out, err = out + err, None
    keep_out, keep_err = capture_output or stdout == subprocess.PIPE, capture_output or stderr == subprocess.PIPE

    def shape(value, keep):
        if not keep or value is None:
            return None
        return value.decode(encoding or "utf-8", errors or "replace").replace("\r\n", "\n") if decode else value

    done = subprocess.CompletedProcess(command, code, shape(out, keep_out), shape(err, keep_err))
    if check:
        done.check_returncode()
    return done


def check_output(command, **options):
    return run(command, stdout=subprocess.PIPE, check=True, **options).stdout


def check_call(command, **options):
    run(command, check=True, **options)
    return 0


@contextlib.contextmanager
def installed():
    original = importlib.machinery.SourceFileLoader.source_to_code
    gc.collect()
    gc.freeze()  # Later collections skip what is already loaded.
    importlib.machinery.SourceFileLoader.source_to_code = compile_once
    subprocess.run, subprocess.check_output, subprocess.check_call = run, check_output, check_call
    sqlite3.connect = connect
    timer, threading.Timer = threading.Timer, Untimed
    compiler, compileall.compile_file = compileall.compile_file, lambda *args, **options: True
    try:
        yield
    finally:
        importlib.machinery.SourceFileLoader.source_to_code = original
        sqlite3.connect = CONNECT
        threading.Timer = timer
        compileall.compile_file = compiler
        gc.unfreeze()
        for name, function in REAL.items():
            setattr(subprocess, name, function)
