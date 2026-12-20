"""Check a workspace, preview an update or recover into a new folder offline."""

import argparse
import json
from pathlib import Path

import brain
import start


def inspect_workspace(root):
    start.workspace(root)
    issues = brain.doctor(root / "Brain")
    if issues:
        print("Review skipped entries and link counts before relying on recall.")
    return issues


def show_changes(root, changes):
    print(f"Managed files to change: {len(changes)}")
    for path, old, new in changes:
        action = "retire" if new is None else "add" if old is None else "replace"
        print(f"  {action} {path.relative_to(root).as_posix()}")


def maintain(root, apply):
    root = start.location(root)
    issues = inspect_workspace(root)
    changes = start.plan_update(root)
    show_changes(root, changes)
    if not changes:
        print("Managed files are current for this package.")
        return issues
    print("The updater will create a private sibling backup before changing files.")
    if not apply:
        print("Preview only. Close writers and use update with --apply when authorized.")
        return 1
    start.update(root)
    if start.plan_update(root):
        raise ValueError("Runtime still differs. Keep the backup and review before retrying.")
    print("Managed files verified against this package.")
    return inspect_workspace(root)


def recover(source, destination, apply):
    source = start.location(source)
    destination = start.location(destination)
    start.separate(source, destination)
    if not destination.parent.is_dir():
        raise ValueError("Choose a new folder in an existing private directory.")
    for parent in destination.parents:
        if (parent / "Brain" / "Brain.md").exists() or (parent / "Brain.md").exists():
            raise ValueError("Choose a recovery folder outside existing notebooks.")
    saved = source / "workspace"
    start.plain(saved)
    start.workspace(saved)
    marker = source / "backup-v1.json"
    contents = start.inventory(saved)
    if start.plain(marker) or marker.read_text(encoding="ascii") != contents:
        raise ValueError("Backup is incomplete or changed. Choose an intact backup.")
    list(start.runtime_files())
    print("Backup inventory matches. Recovery will use this package's runtime.")
    print("Machine state stays inactive. Review paths and hooks before reconnecting.")
    if not apply:
        print("Preview only. Repeat recover with --apply to create the new workspace.")
        return 0
    start.restore(source, destination)
    restored = json.loads(start.inventory(destination))
    for name, digest in json.loads(contents).items():
        if name in ("brain.py", "AGENTS.md", "CLAUDE.md"):
            continue
        if name.split("/", 1)[0] in (".sezenu-state", ".recovered-state"):
            continue
        if name not in restored or restored[name] != digest:
            raise ValueError("Recovered data differs. Keep the backup and inspect the new copy.")
    print("Recovered notebook data verified. Check a known decision before switching.")
    return inspect_workspace(destination)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    actions = parser.add_subparsers(required=True, dest="action")
    for name in ("health", "update", "recover"):
        command = actions.add_parser(name, allow_abbrev=False)
        if name == "recover":
            command.add_argument("backup", type=Path)
        command.add_argument("workspace", type=Path)
        if name != "health":
            command.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    print(f"Local release {brain.VERSION}. No online check.")
    try:
        if args.action == "recover":
            return recover(args.backup, args.workspace, args.apply)
        return maintain(args.workspace, getattr(args, "apply", False))
    except (OSError, ValueError) as error:
        parser.error("\n".join([str(error), *getattr(error, "__notes__", ())]))


if __name__ == "__main__":
    raise SystemExit(main())
