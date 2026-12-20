"""Explicit project-only exchange with an existing user-controlled sync directory."""
import hashlib
import json
import stat
from pathlib import Path

import automation
import brain
import recall


def register(commands):
    p = commands.add_parser("devices", help="Preview a project exchange. No network or deletions.")
    p.add_argument("--project", required=True, type=brain.component)
    p.add_argument("--folder", type=Path, required=True)
    p.add_argument("--apply", metavar="PREVIEW_ID")


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def inspect(folder):
    result, total, keys = {}, 0, set()
    if not brain.check(folder).exists():
        return result
    if not folder.is_dir():
        raise ValueError("Expected a project directory.")
    for path in sorted(folder.iterdir()):
        if path.name.startswith("."):
            continue
        brain.check(path)
        if path.is_dir():
            raise ValueError("Nested folders need manual review. Exchange supports flat projects only.")
        if path.suffix.lower() != ".md":
            continue
        if not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > brain.MAX_BYTES:
            raise ValueError("Unsafe Markdown file.")
        name = brain.component(path.name)
        if name.casefold() in keys:
            raise ValueError("Ambiguous file names.")
        keys.add(name.casefold())
        data = path.read_bytes()
        total += len(data)
        if total > 32*1024**2 or len(result) >= 1000:
            raise ValueError("Choose a smaller project.")
        body = data.decode("utf-8-sig")
        if "\x00" in body or recall.private_text(name + " " + body):
            raise ValueError("Possible private content. Review the project before exchanging files.")
        result[name] = fingerprint(data)
    return result


def exchange(root, project, folder, approval=None):
    project = brain.component(project)
    local = brain.project_folder(root, project)
    folder = folder.expanduser().absolute()
    if ".." in folder.parts or folder.drive.startswith("\\\\"):
        raise ValueError("Use a local sync directory.")
    for part in reversed(folder.parents):
        if part.is_symlink() or getattr(part.lstat(), "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError("Linked sync directory.")
    brain.check(folder)
    if (not folder.is_dir() or folder == Path(folder.anchor) or folder == Path.home()
            or root.parent.is_relative_to(folder) or folder.is_relative_to(root.parent)
            or local.name != project):
        raise ValueError("Choose a separate existing private directory and the exact project name.")
    remote = brain.check(folder / ("Sezenu-" + project))
    state = automation.state(root.parent)
    key = fingerprint(json.dumps([project, str(folder)]).encode())[:24]
    marker = brain.check(state / ("devices-" + key + ".json"))
    old = automation.read(marker, {})
    left, right = inspect(local), inspect(remote)
    names = sorted(set(left) | set(right))
    if len({name.casefold() for name in names}) != len(names):
        raise ValueError("Resolve filename case differences first.")
    plan, baseline = [], {}
    for name in names:
        a, b, prior = left.get(name), right.get(name), old.get(name)
        if a == b:
            baseline[name] = a
            continue
        if prior and (not a or not b):
            op = "missing"
        elif not a or (prior and a == prior):
            op = "pull"
        elif not b or (prior and b == prior):
            op = "push"
        else:
            op = "conflict"
        plan.append(dict(file=name, action=op))
    token = fingerprint(json.dumps([key, old, left, right], sort_keys=True).encode())[:24]
    result = dict(preview=token, changes=plan, applied=False, identical=len(baseline))
    if approval is None:
        return result
    if not approval or token != approval or any(p["action"] in ("conflict", "missing") for p in plan):
        raise ValueError("Stale or conflicting preview. Compare both sides manually. No changes applied.")
    if not names:
        raise ValueError("Neither side has notes.")
    projected = dict(baseline)
    for item in plan:
        name = item["file"]
        projected[name] = (left if item["action"] == "push" else right)[name]
    sizes = {n: (local / n if left.get(n) == value else remote / n).stat().st_size for n, value in projected.items()}
    if (len(names) > 1000 or sum(sizes.values()) > 32*1024**2 or
            len((json.dumps(projected, indent=2, ensure_ascii=False)+"\n").encode()) > 256*1024):
        raise ValueError("Combined project exceeds exchange limits.")
    local.mkdir(exist_ok=True)
    remote.mkdir(exist_ok=True)
    for item in plan:
        name = item["file"]
        src, dst, before, after = ((local, remote, right, left) if item["action"] == "push"
                                   else (remote, local, left, right))
        source, target = brain.check(brain.check(src) / name), brain.check(brain.check(dst) / name)
        data = source.read_bytes()
        if fingerprint(data) != after[name] or source.stat().st_nlink != 1:
            raise ValueError("Source changed. Preview again.")
        if name not in before:
            with target.open("xb") as f:
                f.write(data)
        else:
            if target.stat().st_nlink != 1 or fingerprint(target.read_bytes()) != before[name]:
                raise ValueError("Destination changed. Preview again.")
            backup = brain.check(state / ("device-backup-" + token))
            backup.mkdir(mode=0o700, parents=True, exist_ok=True)
            original = target.read_bytes()
            if fingerprint(original) != before[name]:
                raise ValueError("Destination changed. Preview again.")
            with brain.check(backup / name).open("xb") as f:
                f.write(original)
            import safe_write
            item["recovery"] = str(safe_write.replace(target, original, data))
        baseline[name] = after[name]
    if inspect(local) != baseline or inspect(remote) != baseline:
        raise ValueError("Concurrent changes. Review both copies before another exchange.")
    automation.write(marker, baseline)
    result["applied"] = True
    return result


def run(root, args):
    if root.resolve() != Path(__file__).resolve().parent / "Brain":
        raise ValueError("Use the installed workspace's Brain folder.")
    print(json.dumps(exchange(root, args.project, args.folder, args.apply), indent=2))
