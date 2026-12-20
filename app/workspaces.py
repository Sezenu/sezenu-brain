"""Local workspaces. Folder routes, approved engine guides and library scope are independent."""
import json
import os
from pathlib import Path

import automation
import brain
import engines
import vault_library


def path(home):
    return automation.state(home)/"workspaces.json"


def settings(home, project):
    return automation.read(path(home),{}).get(project.casefold(),{})


def enabled(home,project):
    return settings(home,project).get("status","active") == "active"


def roots(home, project):
    return [Path(k) for k, v in automation.routes(home).items() if v.casefold()==project.casefold()]


def rules(home,project):
    entry=settings(home,project)
    source=entry.get("rules")
    if not source or not enabled(home,project):
        raise ValueError("No active rules for this project.")
    base=engines._root(Path(source["root"]))
    current = automation.identify(home,engines._root((base/source["file"]).parent))
    if base not in roots(home,project) or not current or current[0]!=base or current[1].casefold()!=project.casefold():
        raise ValueError("Rules no longer belong to a linked folder.")
    return engines._read(base,source["file"],source["pin"])[0]


def catalog(home,project):
    _,entries=engines._registry(home)
    names=sorted(name for name,entry in entries.items() if project.casefold() in entry["projects"])
    row=settings(home,project)
    messages=[]
    if row.get("rules"):
        try:
            rules(home,project)
            messages.append("Project guide available. Read workspace rules --project="+json.dumps(project))
        except (OSError,ValueError):
            messages.append("Project guide changed or unavailable. Review before use.")
    if names:
        messages.append("Bound engines: "+", ".join(names[:8])+". Select with @engine:name.")
    return messages


def register(commands):
    p=commands.add_parser("workspace",help="Manage scoped project metadata and approved knowledge roots.")
    p.add_argument("action",choices=("list","set","show","rules","mount","unmount","explain"))
    p.add_argument("--project",type=brain.component)
    p.add_argument("--kind",choices=("project","channel","research","software","personal","other"))
    p.add_argument("--status",choices=("active","paused","archived"))
    p.add_argument("--rules",type=Path)
    p.add_argument("--clear-rules",action="store_true")
    p.add_argument("--library",type=engines._name)
    p.add_argument("--path",help="Explicit relative folder in the snapshot, or . for the entire collection.")
    p.add_argument("--cwd",type=Path,default=Path.cwd())
    p.add_argument("--prompt",default="")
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
        mapping=automation.identify(home,engines._root(args.cwd.absolute()))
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
        if args.rules:
            if not args.approve or args.rules.suffix.lower()!=".md":
                raise ValueError("Review and approve a Markdown guide with --approve.")
            file=args.rules.absolute()
            link=automation.identify(home,engines._root(file.parent))
            if not link or link[1]!=project:
                raise ValueError("Link the project containing the guide first.")
            relative=file.relative_to(link[0]).as_posix()
            _,pin=engines._read(link[0],relative)
            row["rules"]=dict(root=str(link[0]),file=relative,pin=pin)
    if args.action in ("mount","unmount"):
        if not args.library or not args.path:
            raise ValueError("Specify --library and an explicit --path.")
        target="" if args.path=="." else engines._relative(args.path)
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
    if enabled(home,project):
        result["catalog"]=catalog(home,project)
        if args.action=="explain":
            result["route"]=engines.context(home,project,args.cwd.absolute(),args.prompt,1024)
    print(json.dumps(result,indent=2))
