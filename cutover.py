"""Preview and switch one exact local hook set between trusted workspaces."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

import automation
import brain
import clients
import integrations
from start import location


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate settings key.")
    return result


def read(path):
    path = location(path)
    if not path.exists():
        return None
    if not path.is_file() or path.stat().st_size > 1024 * 1024:
        raise ValueError("Expected a small ordinary file.")
    return path.read_bytes()


def decode(data):
    obj = json.loads(data.decode("utf-8-sig"), object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise ValueError("Expected a settings object.")
    return obj


def inspect_hooks(data, patterns, allowed, selected=False):
    """Match whole generated groups, including event, matcher, shell and timeout."""
    config = decode(data)
    counts = dict.fromkeys(patterns["source"], 0)
    rows = []
    hooks = config.get("hooks", {})
    for event, groups in hooks.items():
        if not isinstance(groups, list):
            raise ValueError("Invalid hook groups.")
        for index, group in enumerate(groups):
            owner = "unknown"
            for name, expected in patterns.items():
                if [group] == expected.get(event):
                    owner = name
                    break
            if owner == "unknown" and isinstance(group, dict):
                # Only an explicitly reviewed bare executable may coexist.
                for exe in allowed:
                    if group == {"hooks": [{"type": "command", "command": exe}]}:
                        owner = "unrelated"
            if selected and owner == "source":
                counts[event] += 1
                groups[index] = patterns["destination"][event][0]
            rows.append([event, index, owner])
    problems = [event for event, n in counts.items() if n != 1] if selected else []
    if not selected:
        generated = [row[0] for row in rows if row[2] in patterns]
        if len(set(generated)) != len(generated):
            problems.append("duplicate global handlers")
    if any(row[2] == "unknown" or (selected and row[2] == "destination") for row in rows):
        problems.append("ambiguous ownership")
    return rows, problems, config


def plan(source, destination, target, client, config_home, unrelated=(), boundaries=()):
    source, destination, target, config_home = map(location, (source, destination, target, config_home))
    if source == destination or not target.is_dir() or not config_home.is_dir():
        raise ValueError("Choose distinct installations and existing directories.")
    if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", exe) for exe in unrelated):
        raise ValueError("Only reviewed bare utility names are supported.")
    filename = clients.CLIENTS[client][1]
    path = target / filename
    global_path = config_home / ("hooks.json" if client == "codex" else "settings.json")
    if path == global_path:
        raise ValueError("Local and global settings overlap.")
    inputs = {}

    def snapshot(file):
        data = read(file)
        inputs[str(file)] = digest(data) if data is not None else None
        return data

    homes = {"source": source, "destination": destination}
    key = os.path.normcase(str(target))
    routes = {}
    report = dict(client=client, target=str(target), routes=routes, boundaries=[], collisions=[])
    issues = report["collisions"]
    registries = {}
    for name, home in homes.items():
        brain.open_vault(home / "Brain", False)
        state = automation.state(home)
        raw = snapshot(state / "routes.json")
        routes[name] = decode(raw if raw is not None else b"{}")
        raw = snapshot(state / "workspaces.json")
        registries[name] = decode(raw if raw is not None else b"{}")
        if snapshot(home / "integrations.py") != Path(integrations.__file__).read_bytes():
            issues.append(name + " runtime mismatch")
    project = brain.component(routes["destination"].get(key, ""))
    report["project"] = project
    if routes["source"].get(key, project) != project:
        issues.append("conflicting selected mapping")
    for name, home in homes.items():
        status = registries[name].get(project.casefold(), {}).get("status", "active")
        mode = snapshot(automation.state(home) / ("mode-" + integrations.checkpoint_name(project)))
        if status != "active" or mode not in (None, b"normal", b"balanced", b"economy", b"thorough"):
            issues.append(name + " inactive")
    nested = {Path(p) for table in routes.values() for p in table
              if target in Path(p).parents}
    explicit = set(map(location, boundaries))
    for folder in explicit | nested:
        if target not in folder.parents:
            raise ValueError("A boundary must be inside the target.")
        # Never walk a tree or open paths inferred from unrelated registry entries.
        markers = []
        if folder in explicit:
            markers = [m for m in (".git", ".hg") if (folder / m).exists()]
        k = os.path.normcase(str(folder))
        mapped = [table.get(k) for table in routes.values()]
        report["boundaries"].append([str(folder), markers, mapped])
        if not markers and (not all(mapped) or mapped[0] != mapped[1]):
            issues.append("nested ownership differs")
    report["boundaries"].sort()
    for scope, file, root in (("global", global_path, None), ("local", path, target)):
        patterns = {name: decode(clients.config(home, root, project, client))["hooks"]
                    for name, home in homes.items()}
        original = snapshot(file)
        rows, problems, config = inspect_hooks(original if original is not None else b"{}",
                                               patterns, unrelated, scope == "local")
        report[scope] = rows
        issues.extend(problems)
    after = (json.dumps(config, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    if len(after) > 1024 * 1024:
        issues.append("local file too large")
    if not issues:
        report["plan"] = digest(json.dumps([report, inputs, digest(after)], sort_keys=True).encode())
    return report, path, original, after


def replace(path, expected, data):
    with tempfile.TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / "settings"
        staged.write_bytes(data)
        staged.chmod(0o600)
        if read(path) != expected:
            raise ValueError("Settings changed. Refusing to overwrite.")
        staged.replace(path)


def receipt(path, before, after):
    return digest(json.dumps([str(path), digest(before), digest(after)]).encode())


def apply(options, token):
    report, path, before, after = plan(**options)
    if not token or token != report.get("plan"):
        raise ValueError("Blocked or stale plan.")
    code = receipt(path, before, after)
    backup = automation.state(location(options["destination"])) / ("cutover-" + code)
    if read(backup) is None:
        with backup.open("xb") as stream:
            backup.chmod(0o600)
            stream.write(before)
    if read(backup) != before or plan(**options)[0].get("plan") != token:
        raise ValueError("Backup or plan changed.")
    replace(path, before, after)
    return code


def rollback(destination, target, client, code):
    if not re.fullmatch("[0-9a-f]{64}", code):
        raise ValueError("Invalid rollback receipt.")
    path = location(target) / clients.CLIENTS[client][1]
    before = read(automation.state(location(destination)) / ("cutover-" + code))
    current = read(path)
    if before is None or current is None or receipt(path, before, current) != code:
        raise ValueError("Settings or backup changed.")
    replace(path, current, before)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for option in ("source", "destination", "target", "config-home"):
        parser.add_argument("--" + option, type=Path, required=True)
    parser.add_argument("--client", choices=clients.CLIENTS, required=True)
    parser.add_argument("--unrelated", action="append", default=[])
    parser.add_argument("--boundary", dest="boundaries", action="append", type=Path, default=[])
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--apply")
    actions.add_argument("--rollback")
    options = vars(parser.parse_args())
    token, code = options.pop("apply"), options.pop("rollback")
    try:
        if code is not None:
            rollback(options["destination"], options["target"], options["client"], code)
            print("Restored local hook settings.")
        elif token is not None:
            print("Rollback receipt", apply(options, token))
        else:
            print(json.dumps(plan(**options)[0], indent=2))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        parser.error("Check paths, mappings, settings and receipt. Preview again before applying.")


if __name__ == "__main__":
    main()
