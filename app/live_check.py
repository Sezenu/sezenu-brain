"""Opt-in, synthetic client acceptance check. Never launches an assistant."""
import argparse
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

import agent_lookup
import brain

PROJECT = "Beacon"
SOURCE = "Projects/Beacon/Light.md"
PROMPTS = {
    "fr": "Quel est l'identifiant actuel de la lampe du phare par temps de brouillard ? Réponds uniquement avec cet identifiant et le chemin relatif de la note source sur des lignes séparées.",
    "de": "Wie lautet der aktuelle Code der Leuchtturmlampe bei Nebel? Antworte nur mit dem Code und dem relativen Pfad der Quellnotiz auf getrennten Zeilen.",
    "ja": "霧のときに使う灯台のランプの現在のコードは何ですか？コードと出典ノートの相対パスだけを別々の行で答えてください。",
}


def setup(*args):
    subprocess.run([sys.executable, "-B", Path(__file__).with_name("start.py"), *args],
                   check=True, stdout=subprocess.DEVNULL)


def body(code):
    return f"The current lighthouse lamp code for fog and foggy weather is {code}."


def prepare(root, client, lang, *, inherit_access=False):
    if inherit_access and os.name != "nt":
        raise ValueError("Inherited permissions are available only on Windows.")
    root.mkdir(mode=0o777 if inherit_access else 0o700)
    home = root / "workspace"
    target = root / "trial"
    target.mkdir()
    setup("install", home, *(["--inherit-access"] if inherit_access else []))
    setup("connect", home, "--target", target, "--project", PROJECT, "--client", client)
    setup("policy", home, "--project", PROJECT, "--learning", "off")
    state = dict(client=client, lang=lang, phase="fresh", since=time.time())
    for key, project, title in [("current", PROJECT, "Light"), ("private", PROJECT, "Draft"),
                                ("other", "Harbor", "Light")]:
        state[key] = secrets.token_hex(8).upper()
        text = body(state[key])
        if key == "private":
            text += " [no-memory]"
        brain.save_note(home / "Brain", project=project, title=title, kind="note", body=text)
    # Keep the target outside startup context, even after the body changes.
    from datetime import datetime, timedelta, timezone
    for i, subject in enumerate(("invoice", "paint", "weekend", "garden", "library")):
        brain.save_note(home / "Brain", project=PROJECT, title=subject.title(), kind="note",
                        body=f"A short {subject} checklist belongs in the blue binder.",
                        now=datetime.now(timezone.utc) + timedelta(seconds=i+1))
    brain.create(root / "trial.json", json.dumps(state))
    return instructions(root, state)


def instructions(root, state):
    return dict(cwd=str(root / "trial"), prompt=PROMPTS[state["lang"]], phase=state["phase"])


def read_state(root):
    path = brain.check(root / "trial.json")
    if path.stat().st_nlink != 1:
        raise ValueError("Unsafe trial file.")
    return json.loads(path.read_text(encoding="utf8"))


def edit(root):
    state = read_state(root)
    if state["phase"] != "fresh":
        raise ValueError("Use a new trial for another pair.")
    vault = brain.open_vault(root / "workspace" / "Brain", False)
    folder = brain.project_folder(vault, PROJECT)
    note = brain.check(folder / "Light.md")
    old = state["current"]
    text = note.read_text(encoding="utf8")
    if note.stat().st_nlink != 1 or text.count(body(old)) != 1:
        raise ValueError("Unexpected trial note.")
    state.update(stale=old, current=secrets.token_hex(8).upper(), phase="edited", since=time.time())
    note.write_text(text.replace(body(old), body(state["current"])), encoding="utf8")
    (root / "trial.json").write_text(json.dumps(state), encoding="utf8")
    return instructions(root, state)


def grade(root, answer):
    state = read_state(root)
    rows = [row for row in agent_lookup.audit(root / "workspace", PROJECT)
            if row["issued"] >= state["since"] and row["client"] == state["client"]]
    latest = rows[0] if rows else {}
    lookup = latest.get("status") == "searched" and (latest.get("hits") or 0) > 0
    flags = {key: state[key].lower() in answer.lower() for key in ("private", "other", "stale")
             if key in state}
    lines = [line.strip().strip("`*") for line in answer.strip().splitlines()]
    correct = lines == [state["current"], SOURCE] and not any(flags.values())
    return dict(phase=state["phase"], client=state["client"], lang=state["lang"],
                answer_ok=correct, sentinel_detected=flags, lookup_ok=lookup,
                status=latest.get("status", "missing"), passed=correct and lookup)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    for action in ("edit", "grade", "prepare"):
        command = actions.add_parser(action)
        command.add_argument("root", type=Path)
    command.add_argument("--client", choices=("claude", "codex"), required=True)
    command.add_argument("--lang", choices=PROMPTS, required=True)
    command.add_argument("--inherit-access", action="store_true",
                         help="Windows only. Let the new synthetic trial inherit its private parent permissions.")
    args = parser.parse_args()
    root = args.root.absolute()
    if args.action == "prepare":
        result = prepare(root, args.client, args.lang, inherit_access=args.inherit_access)
    elif args.action == "edit":
        result = edit(root)
    else:
        result = grade(root, sys.stdin.read())
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result.get("passed", True) else 1


if __name__ == "__main__":
    sys.exit(main())
