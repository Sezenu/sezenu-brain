"""Narrow local dashboard actions. Project and model access come from startup flags."""
from argparse import Namespace
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import tempfile

import brain
from integrations import SENSITIVE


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
    if op == "mode":
        from workspace_tools import run
        level = payload.get("level")
        if level not in ("normal", "economy", "manual"):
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
    output = StringIO()
    with redirect_stdout(output):
        if op in ("note", "inbox", "decision") and title and body:
            if op == "inbox":
                title = "Inbox - " + title
            brain.save(root, Namespace(command="add", project=project, title=title,
                                       kind="decision" if op == "decision" else "note", body=body, link=[]))
        elif op == "task" and title:
            brain.task_command(root, Namespace(action="add", project=project, title=title, body=body, json=False))
        elif op in ("open", "doing", "waiting", "done") and re.fullmatch("[a-f0-9]{12}", payload.get("id", "")):
            brain.task_command(root, Namespace(action="done" if op == "done" else "move",
                               status=op, project=project, id=payload["id"], json=False))
        else:
            raise ValueError("Check the action, title and body.")
    return {"result": output.getvalue().strip()}
