"""The owner's memory: quote checks, the owner block, built-in memory import, forget and known."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time

import automation
import brain

# Text a client or a paste put into the prompt. The owner did not type it.
_PUT_IN = re.compile(
    r"<(pasted[_-]content|task-notification|system-reminder|cross-session-message|teammate-message|agent-message|"
    r"local-command-stdout|local-command-caveat|bash-stdout|bash-stderr)\b[^>]*>(?:.*</\1>|.*\Z)", re.S | re.I)
KEPT_SECONDS = 48 * 3600
MAX_TAGS = 6000


def _runs(text):
    words = brain.normalize(text)[:2000]
    return [" ".join(words[i:i + 3]) for i in range(len(words) - 2)]


def _key(home):
    path = brain.check(automation.state(home) / "quote.key")
    if not path.is_file():
        path.parent.mkdir(mode=0o700, exist_ok=True)
        try:
            with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
                stream.write(secrets.token_bytes(32))
        except FileExistsError:
            pass
    return path.read_bytes()


def _tags(home, runs):
    key = _key(home)
    return [hmac.new(key, run.encode("utf-8", "surrogatepass"), hashlib.sha256).hexdigest()[:16] for run in runs]


def _marker(home, work):
    import worklog
    return worklog.marker(home, work, "quotes")


def _fresh(home, work):
    since = time.time() - KEPT_SECONDS
    return [row for row in automation.read(_marker(home, work), []) if row[0] > since]


def remember(home, work, prompt):
    """Keep keyed hashes of the three-word runs of one typed prompt. Never the text."""
    for path in automation.state(home).glob("*.quotes"):
        if path.stat().st_mtime < time.time() - KEPT_SECONDS:
            brain.check(path).unlink(missing_ok=True)
    runs = [run for part in _PUT_IN.split(prompt)[::2] for run in _runs(part)]
    if not runs:
        return
    tags = sorted(set(_tags(home, runs)))
    rows = [row for row in _fresh(home, work) if row[1] != tags] + [[time.time(), tags]]
    while len(rows) > 1 and sum(len(row[1]) for row in rows) > MAX_TAGS:
        rows.pop(0)
    automation.write(_marker(home, work), rows)


def verify(home, work, quote):
    """True when every run of a quote of three words or more is in one prompt of this session."""
    runs = _runs(quote)
    if not runs:
        return False
    wanted = set(_tags(home, runs))
    return any(wanted <= set(tags) for _, tags in _fresh(home, work))


def drop(home, work):
    _marker(home, work).unlink(missing_ok=True)
