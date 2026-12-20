"""Exercise both client adapters locally without starting either assistant."""
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import brain
import continuity
import integrations
import worklog


def direction(sender, receiver):
    with TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        with patch.object(integrations, "HERE", home), patch.object(
                worklog, "__file__", str(home / "worklog.py")):
            return exercise(home, sender, receiver)


def exercise(home, sender, receiver):
    root = brain.open_vault(home / "Brain", True)
    def hook(client, event, session="writer", **fields):
        args = Namespace(project="Atlas", root=home, client=client, lexical=True, global_bridge=False)
        payload = dict(hook_event_name=event, cwd=str(home), session_id=session, **fields)
        with redirect_stdout(StringIO()) as stream:
            integrations.worker(args, payload)
        return json.loads(stream.getvalue() or "{}").get("hookSpecificOutput", {}).get("additionalContext", "")

    before, after = "Cobalt", "Vermilion"
    wrong, private = "OtherProjectCanary", "HiddenCanary"
    for project, body in (("Delta", wrong), ("Atlas", "password = " + private)):
        brain.save_note(root, project=project, title="Harbor", kind="decision", body=body)
    work = worklog.session("Atlas", sender, "writer")
    hook(sender, "SessionStart")
    hook(sender, "PostToolUse", tool_name="Edit")
    hook(sender, "SessionEnd")
    gap = work in continuity.report(home, "Atlas")["gaps"]
    ref = brain.save_note(root, project="Atlas", title="Harbor",
                          kind="handoff", body="Harbor beacon color is " + before + ".")["source"]
    worklog.acknowledge(root, "Atlas", work, ref)
    recovered = work not in continuity.report(home, "Atlas")["gaps"]
    result = dict(sender=sender, receiver=receiver, platform=sys.platform,
                  sender_version=None, receiver_version=None, delivery="unverified",
                  interrupted_gap=int(gap), acknowledged_recovery=int(recovered),
                  handoffs_saved=1, delegated_reviews=0, manual_source_checks=0,
                  automatic_context=0, explicit_resume=0, stale_results=0,
                  wrong_project=0, private=0, no_memory_context=0, rounds=2)
    for i, color in enumerate((before, after)):
        if i:
            path = root / ref
            path.write_text(path.read_text(encoding="utf8").replace(before, after), encoding="utf8")
        session = "reader" + str(i)
        context = hook(receiver, "SessionStart", session)
        resumed = continuity.resume(root, "Atlas", work)
        body = resumed["handoff"]
        result["automatic_context"] += color in context and ref in context
        result["explicit_resume"] += color in body and resumed["source"] == ref and not resumed["pending"]
        # A non-delegating reviewer can compare the returned handoff with its source.
        result["manual_source_checks"] += body in (root / ref).read_text(encoding="utf8") and color in body
        muted = hook(receiver, "UserPromptSubmit", session, prompt="[no-memory] Harbor beacon?")
        result["no_memory_context"] += bool(muted)
        inspected = context + body + muted
        result["stale_results"] += bool(i and before in inspected)
        result["wrong_project"] += wrong in inspected
        result["private"] += private in inspected
    return result


def main():
    try:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            rows = [direction("codex", "claude"), direction("claude", "codex")]
    except Exception:
        print("Local adapter trial failed.", file=sys.stderr)
        return 1
    print(json.dumps(rows, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
