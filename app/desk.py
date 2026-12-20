"""Narrow local dashboard actions. Project and model access come from startup flags."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import tempfile

import brain
from integrations import MODES, SENSITIVE


def request(root, payload, editable=None, encoder=None, ollama=None):
    if not isinstance(payload, dict) or any(not isinstance(v, str) for v in payload.values()):
        raise ValueError("Invalid form.")
    op = payload.get("action")
    project = brain.component(payload.get("project", ""))
    folder = brain.project_folder(root, project)
    if op in ("semantic", "duplicates", "smart-links", "serendipity", "chat"):
        import semantic
        query = payload.get("query", "").strip()
        if not folder.is_dir() or len(query) > 1000:
            raise ValueError("Choose an existing project and a short query.")
        if op == "chat":
            if not ollama or not query:
                raise ValueError("Enable an installed local model at startup.")
            from extensions import answer
            return answer(root, project, query, ollama, encoder)
        return semantic.discover(root, op, query, project=project, model=encoder)
    if not editable or editable != project or (folder.exists() and folder.name != editable):
        raise ValueError("Choose the project enabled for editing.")
    if op in ("continuity", "skip-work", "learning", "approve", "dismiss", "learning-policy"):
        import automation
        import continuity
        import learning
        import sqlite3
        home = root.parent
        if home != Path(__file__).resolve().parent or root.name != "Brain":
            raise ValueError("Open the installed workspace to manage session settings.")
        try:
            if op == "continuity":
                return continuity.report(home, project)
            if op == "skip-work":
                continuity.skip(home, project, payload.get("id", ""))
                return {"result": "Skipped"}
            if op == "learning-policy":
                if payload.get("enabled") not in ("on", "off"):
                    raise ValueError("Invalid learning setting.")
                prefs = automation.preferences(home, project)
                prefs["learning"] = payload["enabled"] == "on"
                automation.write(automation.state(home) / ("policy-" + automation.key(project) + ".json"), prefs)
            if op in ("approve", "dismiss"):
                return learning.decide(root, project, payload.get("id"), op)
            return learning.review(root, project)
        except sqlite3.Error as exc:
            raise ValueError("Cannot open local review data.") from exc
    if op == "inspector":
        import agent_lookup
        return {"records": agent_lookup.audit(root.parent, project, 5, include_local=True)}
    if op == "mode":
        from workspace_tools import run
        level = payload.get("level")
        if level not in MODES:
            raise ValueError("Invalid recall mode.")
        with redirect_stdout(StringIO()):
            run(root, Namespace(command="mode", project=project, level=level))
        return {"result": "Recall mode: " + level}
    title = payload.get("title", "").strip()
    body = payload.get("body", "").strip()
    if len(title) > 160 or len(title.splitlines()) > 1 or SENSITIVE.search(title + " " + body):
        raise ValueError("Review the title and remove any private credentials.")
    if op == "edit":
        # Only ordinary generated notes in the explicitly selected project.
        note = next((n for n in brain.notes(root, folder)
                     if n.source == payload.get("source") and n.kind == "note"), None)
        if not note or not body or note.title.startswith("Inbox - "):
            raise ValueError("Select an ordinary project note.")
        path = brain.check(root / note.source)
        if path.parent != folder or path.stat().st_nlink != 1:
            raise ValueError("Use a direct project note.")
        original = path.read_bytes()
        text = original.decode("utf8").replace("\r\n", "\n")
        header, separator, content = text.partition("\n\n")
        meta, separator2, old = content.partition("\n\n")
        if not (header.startswith("# ") and meta.startswith("Kind: note  \nCreated: ") and
                "\nProject: [[" in meta and separator and separator2):
            raise ValueError("This note has a custom format. Use your Markdown editor.")
        with tempfile.TemporaryDirectory(dir=folder, prefix=".edit-") as temp:
            staged = Path(temp) / "revision"
            brain.create(staged, header + separator + meta + separator2 + body + "\n")
            if brain.check(path).read_bytes() != original:
                raise ValueError("Concurrent edit. Refresh the note first.")
            staged.replace(path)
        return {"result": "Note updated."}
    if op in ("note", "inbox", "decision") and title and body:
        if op == "inbox":
            title = "Inbox - " + title
        saved = brain.save_note(root, project=project, title=title, body=body,
                                kind="decision" if op == "decision" else "note")
        return {"result": f"Saved: {saved['source']}"}
    if op == "task" and title:
        rows = brain.task_rows(root, "add", project=project, title=title, body=body)
    elif op in ("open", "doing", "waiting", "done") and re.fullmatch("[a-f0-9]{12}", payload.get("id", "")):
        rows = brain.task_rows(root, "done" if op == "done" else "move",
                               status=op, project=project, selected_id=payload["id"])
    else:
        raise ValueError("Check the action, title and body.")
    return {"result": brain.format_task(rows[0])}
