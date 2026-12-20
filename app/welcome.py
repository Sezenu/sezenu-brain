"""Preview a personal starting plan for Sezenu Brain. Nothing is applied."""

import argparse
from itertools import islice
import os
from pathlib import Path
import re
import stat
import sys

from brain import component

ENTRY_LIMIT = 200
RESULT_LIMIT = 12
GOALS = {
    "decisions": (
        "Record one choice and the reason behind it.",
        'add "Decision title" --kind decision --body "We chose this because ..."',
        'search "Decision title"',
    ),
    "resume": (
        "Leave a handoff where the next session can pick it up.",
        'handoff --done "Last completed step" --next "First unfinished step"',
        "context",
    ),
    "tasks": (
        "Start with one concrete action you can finish.",
        'task add "First action"',
        "task list",
    ),
}
CLIENTS = {
    "terminal": "Run the last command in a fresh terminal and check the result.",
    "files": "Open Brain/Projects in your Markdown reader and check the saved note.",
    "agent": "Ask your assistant to run only the last command in a fresh session "
             "and cite the source. Review provider privacy before sharing output. See docs/CONNECTIONS.md.",
}


def project_label(value):
    label = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_. -]{0,63}", label):
        raise ValueError("Use a short project label starting with a letter or digit. "
                         "Use ASCII letters, digits, spaces, dots, underscores or hyphens.")
    return component(label)


def plain_mode(path):
    info = path.lstat()
    if getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        return 0
    return info.st_mode


def discover(folder):
    """Return candidate labels and whether a preview cap was reached."""
    root = Path(folder).absolute()
    if ".." in root.parts or not root.name or root.anchor.startswith("\\\\"):
        raise ValueError("Choose a specific local folder without parent traversal.")
    for part in (*reversed(root.parents), root):
        if not stat.S_ISDIR(plain_mode(part)):
            raise ValueError("Choose a local folder without links or junctions.")
    names = []
    with os.scandir(root) as entries:
        count = 0
        for count, entry in enumerate(islice(entries, ENTRY_LIMIT), 1):
            try:
                label = project_label(entry.name)
                if label != entry.name or not stat.S_ISDIR(plain_mode(Path(entry.path))):
                    continue
                mode = plain_mode(Path(entry.path) / ".git")
                if stat.S_ISREG(mode) or stat.S_ISDIR(mode):
                    names.append(label)
                    if len(names) == RESULT_LIMIT:
                        return sorted(names, key=str.casefold), True
            except (OSError, ValueError):
                continue
    return sorted(names, key=str.casefold), count == ENTRY_LIMIT


def plan(goal, client, project):
    label = project_label(project)
    advice, save, check = GOALS[goal]
    return "\n".join((
        f"First project: {label}. {advice}",
        "In your private workspace, review these commands and replace sample text first.",
        "Skip init if Brain is already initialized. The first two commands write locally.",
        "python brain.py init",
        f'python brain.py {save} --project "{label}"',
        f'python brain.py {check} --project "{label}"',
        CLIENTS[client],
        "No repository was linked. See docs/WORKSPACES.md in the release if you want to connect one later.",
    ))


def choose(prompt, options):
    default = next(iter(options))
    while True:
        answer = input(f"{prompt} ({' / '.join(options)}) [{default}] ").strip().lower()
        if not answer or answer in options:
            return answer or default
        print("Choose one of the listed options.")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--goal", choices=GOALS)
    parser.add_argument("--client", choices=CLIENTS)
    parser.add_argument("--project", help="Short project label for the command preview")
    parser.add_argument("--discover", type=Path, help="Opt in to preview immediate repositories in FOLDER",
                        metavar="FOLDER")
    args = parser.parse_args(argv)
    interactive = all(value is None for value in vars(args).values())
    print("Local preview only. No answers are saved or commands run.")
    try:
        if interactive:
            args.goal = choose("What would you like help with?", GOALS)
            args.client = choose("How will you read your work?", CLIENTS)
            folder = input("Optional: enter a local parent folder to list immediate Git project "
                           "names on screen, or press Enter to skip. ").strip()
            if folder:
                args.discover = Path(folder)
        if args.discover:
            names, capped = discover(args.discover)
            print("Suggested labels:", ", ".join(names) or "No eligible repositories found.")
            if capped:
                print("Preview limit reached. Other repositories may exist.")
        if interactive:
            args.project = input("Project label (type a suggestion or your own) [Atlas] ").strip() or "Atlas"
        print(plan(args.goal or "decisions", args.client or "terminal",
                   "Atlas" if args.project is None else args.project))
    except (EOFError, KeyboardInterrupt):
        print("\nPreview cancelled.")
        return 1
    except OSError:
        parser.error("Could not preview that folder. Check access or skip discovery.")
    except ValueError as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
