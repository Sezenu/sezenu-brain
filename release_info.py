"""Opt-in version notices. The only request is for public release metadata."""
from datetime import date
import json
from pathlib import Path
import tempfile
import urllib.request

from brain import VERSION, check


def version(value):
    parts = value.split(".")
    if len(parts) != 3 or not all(p.isascii() and p.isdigit() for p in parts):
        raise ValueError("Expected a stable release number.")
    return tuple(map(int, parts))


def latest(timeout):
    url = "https://api.github.com/repos/Sezenu/sezenu-brain/releases/latest"
    with urllib.request.urlopen(url, timeout=timeout) as response:
        tag = json.loads(response.read(262144))["tag_name"].removeprefix("v")
    current = version(VERSION.split("-")[0])
    return tag, version(tag) > current or (version(tag) == current and "-" in VERSION)


def setting(home, enabled):
    state = check(home / ".sezenu-state")
    state.mkdir(exist_ok=True, mode=0o700)
    target = check(state / "release-notices.json")
    with tempfile.TemporaryDirectory(dir=state) as tmp:
        staged = Path(tmp) / "setting"
        staged.write_text(json.dumps({"enabled": enabled}), encoding="ascii")
        staged.replace(target)


def notice(home):
    try:
        state = check(home / ".sezenu-state")
        setting_file = check(state / "release-notices.json")
        if not setting_file.is_file() or json.loads(setting_file.read_text("ascii")).get("enabled") is not True:
            return ""
        day = str(date.today())
        stamp = check(state / "last-release-check")
        if stamp.is_file() and stamp.read_text("ascii") == day:
            return ""
        with tempfile.TemporaryDirectory(dir=state) as tmp:
            staged = Path(tmp) / "stamp"
            staged.write_text(day, encoding="ascii")
            staged.replace(stamp)
        tag, newer = latest(0.65)
        if newer:
            return f"\nSezenu Brain {tag} is available. Ask before updating."
    except Exception:
        # Offline, rate limited or unrecognized metadata. Never block memory recall.
        pass
    return ""
