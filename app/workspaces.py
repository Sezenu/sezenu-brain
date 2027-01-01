"""Local workspaces. Folder routes, approved project guides and library scope are independent."""
import hashlib
import json
from pathlib import Path
import stat

import automation
import brain
import vault_library
from vault_library import _name, _relative, _root

GUIDE_BYTES = 64 * 1024


def _read(base, relative, pin=None):
    """A reviewed guide and its digest. A changed file is not delivered."""
    path = base / _relative(relative)
    _root(path.parent)
    info = brain.check(path).lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > GUIDE_BYTES:
        raise ValueError("Expected a single regular file up to 64 KiB.")
    with path.open("rb") as stream:
        data = stream.read(GUIDE_BYTES + 1)
    digest = hashlib.sha256(data).hexdigest()
    if len(data) != info.st_size or (pin is not None and digest != pin):
        raise ValueError("Content changed. Review the guide again.")
    return data.decode("utf-8-sig"), digest


def path(home):
    return automation.state(home)/"workspaces.json"


def settings(home, project):
    return automation.read(path(home),{}).get(project.casefold(),{})


def enabled(home,project):
    return settings(home,project).get("status","active") == "active"


def _rows(home, project):
    """This project's row and the other active ones. Hooks share through this, so damage means nothing is shared."""
    try:
        data = automation.read(path(home), {})
        key = project.casefold()
        rows = {k: v for k, v in data.items() if isinstance(v, dict) and isinstance(v.get("project"), str)}
        # A linked folder is a project too, with nothing set yet.
        for name in automation.routes(home).values():
            if isinstance(name, str) and name.casefold() not in data:
                rows[name.casefold()] = {"project": name}
    except (OSError, ValueError, AttributeError, RecursionError):
        return {}, []
    return rows.get(key, {}), [v for k, v in rows.items() if k != key and v.get("status", "active") == "active"]


def siblings(home, project):
    """The projects whose notes this one reads: its group, and what a hub was told to read. Both sides must be active."""
    shared = partners(home, project)
    return shared + [name for name in reads(home, project) if name not in shared]


def partners(home, project):
    """The other projects of this project's group. They read each other."""
    own, others = _rows(home, project)
    group = own.get("group")
    if own.get("status", "active") != "active":
        return []
    return sorted((v["project"] for v in others if isinstance(group, str)
                   and str(v.get("group", "")).casefold() == group.casefold()), key=str.casefold)[:8]


def reads(home, project):
    """The projects that a hub reads. It works one way: they see neither the hub nor each other through it."""
    own, others = _rows(home, project)
    wanted = own.get("reads")
    if not isinstance(wanted, list) or own.get("status", "active") != "active":
        return []
    names = {str(name).casefold() for name in wanted}
    return sorted((v["project"] for v in others if "*" in names or v["project"].casefold() in names), key=str.casefold)[:256]


def hubs(home, project):
    """The hubs that read this project and may save a session's notes in it."""
    return [v["project"] for v in _rows(home, project)[1] if project.casefold() in map(str.casefold, reads(home, v["project"]))]


def open_titles(home, project):
    """Projects outside the group that let others learn the titles of their notes."""
    shared = {name.casefold() for name in siblings(home, project)}
    return sorted((v["project"] for v in _rows(home, project)[1]
                   if v.get("titles") == "shared" and v["project"].casefold() not in shared), key=str.casefold)


def titles_shared(home, project):
    own = _rows(home, project)[0]
    return own.get("titles") == "shared" and own.get("status", "active") == "active"


def roots(home, project):
    return [Path(k) for k, v in automation.routes(home).items() if v.casefold()==project.casefold()]


def rules(home,project):
    entry=settings(home,project)
    source=entry.get("rules")
    if not source or not enabled(home,project):
        raise ValueError("No active rules for this project.")
    base=_root(Path(source["root"]))
    current = automation.identify(home,_root((base/source["file"]).parent))
    if base not in roots(home,project) or not current or current[0]!=base or current[1].casefold()!=project.casefold():
        raise ValueError("Rules no longer belong to a linked folder.")
    return _read(base,source["file"],source["pin"])[0]


def catalog(home,project):
    if not settings(home,project).get("rules"):
        return []
    try:
        rules(home,project)
    except (OSError,ValueError):
        return ["Project guide changed or unavailable. Review before use."]
    return ["Project guide available. Read workspace rules --project="+json.dumps(project)]


def register(commands):
    p=commands.add_parser("workspace",help="Manage scoped project metadata and approved knowledge roots.")
    p.add_argument("action",choices=("list","set","show","rules","mount","unmount","explain"))
    p.add_argument("--project",type=brain.component)
    p.add_argument("--kind",choices=("project","channel","research","software","personal","other"))
    p.add_argument("--status",choices=("active","paused","archived"))
    p.add_argument("--rules",type=Path)
    p.add_argument("--clear-rules",action="store_true")
    group=p.add_mutually_exclusive_group()
    group.add_argument("--group",type=_name,help="Share notes with the other projects of this group.")
    group.add_argument("--no-group",action="store_true")
    p.add_argument("--reads",action="append",metavar="PROJECT",
                   help="Make this project a hub that reads another project. Repeat it, or use all or none.")
    p.add_argument("--titles",choices=("shared","hidden"),help="Whether other projects may learn the titles of these notes.")
    p.add_argument("--library",type=_name)
    p.add_argument("--path",help="Explicit relative folder in the snapshot, or . for the entire collection.")
    p.add_argument("--cwd",type=Path,default=Path.cwd())
    p.add_argument("--approve",action="store_true")


def run(root,args):
    home=root.parent
    storage=path(home)
    registry=automation.read(storage,{})
    project=args.project
    if args.action=="list":
        print(json.dumps(dict(workspaces=registry,routes=automation.routes(home)),indent=2))
        return
    if args.action=="explain":
        mapping=automation.identify(home,_root(args.cwd.absolute()))
        if not mapping:
            print("No mapped project.")
            return
        project=mapping[1]
        if args.project and args.project.casefold()!=project.casefold():
            raise ValueError("The working directory is mapped to a different project.")
    if not project:
        raise ValueError("Choose --project.")
    key=project.casefold()
    row=registry.get(key,dict(project=project,kind="project",status="active",libraries=[]))
    if row["project"]!=project or brain.project_folder(root,project).name!=project:
        raise ValueError("Use the exact project name.")
    if args.action=="rules":
        print(rules(home,project))
        return
    if args.action=="set":
        if args.kind:
            row["kind"]=args.kind
        if args.status:
            row["status"]=args.status
        if args.clear_rules:
            row.pop("rules",None)
        if args.group:
            if not args.approve:
                raise ValueError("Review what the group will share before passing --approve.")
            row["group"]=args.group
        if args.no_group:
            row.pop("group",None)
        if args.reads:
            wanted=[name.strip() for name in args.reads]
            if wanted==["none"]:
                row.pop("reads",None)
            else:
                if not args.approve:
                    raise ValueError("Review which projects this hub will read before passing --approve.")
                known={v["project"].casefold():v["project"] for v in [*registry.values(),*_rows(home,project)[1]] if v.get("project")!=project}
                if unknown:=[name for name in wanted if name!="all" and name.casefold() not in known]:
                    raise ValueError("Not a known project: "+", ".join(unknown)+". Link its folder or run workspace set for it first.")
                row["reads"]=["*"] if "all" in wanted else sorted({known[name.casefold()] for name in wanted},key=str.casefold)
        if args.titles=="shared":
            if not args.approve:
                raise ValueError("Review which titles other projects may see before passing --approve.")
            row["titles"]="shared"
        if args.titles=="hidden":
            row.pop("titles",None)
        if args.rules:
            if not args.approve or args.rules.suffix.lower()!=".md":
                raise ValueError("Review and approve a Markdown guide with --approve.")
            file=args.rules.absolute()
            link=automation.identify(home,_root(file.parent))
            if not link or link[1]!=project:
                raise ValueError("Link the project containing the guide first.")
            relative=file.relative_to(link[0]).as_posix()
            _,pin=_read(link[0],relative)
            row["rules"]=dict(root=str(link[0]),file=relative,pin=pin)
    if args.action in ("mount","unmount"):
        if not args.library or not args.path:
            raise ValueError("Specify --library and an explicit --path.")
        target="" if args.path=="." else _relative(args.path)
        entries=[e for e in row["libraries"] if (e["name"],e["section"])!=(args.library,target)]
        if args.action=="unmount" and len(entries)==len(row["libraries"]):
            raise ValueError("Unknown mount. Use the exact name and path from workspace show.")
        if args.action=="mount":
            if not args.approve:
                raise ValueError("Review the library scope before passing --approve.")
            entries.append(vault_library.binding(home,args.library,args.path))
        if len(entries)>32:
            raise ValueError("At most 32 mounted roots per project.")
        row["libraries"]=entries
    if args.action in ("set","mount","unmount"):
        brain.ensure_project(root,project)
        registry[key]=row
        automation.write(storage,registry)
    result=dict(row,folders=[str(r) for r in roots(home,project)])
    if "group" in row:
        result["shares_with"]=partners(home,project)
    if "reads" in row:
        result["reads_now"]=reads(home,project)
    if enabled(home,project):
        result["catalog"]=catalog(home,project)
    print(json.dumps(result,indent=2))
