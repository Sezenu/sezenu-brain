"""Synthetic project boundaries for startup, prompt and delegated recall."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

import brain
import learning
import recall


class ProjectScopeTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        with redirect_stdout(StringIO()):
            self.root = brain.open_vault(self.home / "Brain", True)
        (self.home / "extensions.py").touch()

    def save(self, title, body, project="Atlas", kind="preference"):
        return brain.save_note(self.root, project=project, title=title, body=body, kind=kind)["source"]

    def build(self, event="SessionStart", prompt="", project="Atlas", **options):
        return recall.build(brain, project, event, {"prompt": prompt}, workspace=self.home, **options)

    def test_project_preference_excludes_notebook_and_sibling_even_with_focus(self):
        local = self.save("Palette", "Amber palette uses blue")
        other = self.save("Palette", "Amber palette uses red", "Atlas Beta")
        loose = self.save("Palette", "Amber palette uses green", None)
        with patch.object(brain, "notes", wraps=brain.notes) as scan:
            startup = self.build()
            self.assertEqual([c.args[1] for c in scan.call_args_list], [self.root / "Projects" / "Atlas"])
        for text in (startup, self.build("UserPromptSubmit", "Amber palette"),
                     self.build("SubagentStart", focus=[recall.source_id(s) for s in (other, loose)])):
            self.assertIn(local, text)
            self.assertNotIn("uses red", text)
            self.assertNotIn("uses green", text)

    def test_conflicting_project_decisions_remain_visible(self):
        self.save("Policy", "Allow amber release", kind="decision")
        self.save("Alternative", "Never allow amber release", kind="decision")
        stats = {}
        text = self.build("UserPromptSubmit", "amber release", stats=stats)
        self.assertIn("Allow amber release", text)
        self.assertIn("Never allow amber release", text)
        self.assertTrue(stats["conflicts"])
        self.assertFalse(stats["strong"])

    def test_pending_learning_stays_out_until_approved(self):
        text = "I prefer concise answers."
        key = learning.proposal_key("Atlas", text)
        with learning.inbox(self.home, "Atlas", True) as db:
            db.execute("INSERT INTO proposals VALUES (?,?,2,?,'pending')", (key, text, int(time.time())))
        for event in ("SessionStart", "UserPromptSubmit", "SubagentStart"):
            self.assertNotIn(text, self.build(event, "concise answers"))
        learning.decide(self.root, "Atlas", key, "approve")
        self.assertIn(text, self.build())
        self.assertNotIn(text, self.build(project="Atlas Beta"))

    def test_profile_approval_is_exact_and_startup_only(self):
        data = {"projects": ["Atlas"], "entries": [
            {"section": "Style", "text": "Use compact legends"},
            {"section": "People", "text": "Excluded entry"},
            {"section": "Style", "text": "[no-memory] Hidden entry"}]}
        (self.root / ".personal.json").write_text(json.dumps(data), encoding="utf8")
        startup = self.build()
        self.assertIn("Use compact legends", startup)
        self.assertNotIn("Excluded entry", startup)
        self.assertNotIn("Hidden entry", startup)
        child = recall.build(brain, "Atlas", "SessionStart", {"agent_id": "child"}, workspace=self.home)
        for text in (child, self.build(project="Atlas Beta"), self.build("SubagentStart", "compact legends"),
                     self.build("UserPromptSubmit", "compact legends")):
            self.assertNotIn("Use compact legends", text)

    def test_archive_query_uses_project_and_opt_out_precedes_lookup(self):
        note = brain.Note("Library/Manual/entry.md", "Archive", "note", 1, "Amber palette reference")
        with patch.object(brain, "library_notes", return_value=[note]) as lookup:
            self.assertNotIn(note.source, self.build())
            for event in ("SessionStart", "UserPromptSubmit", "SubagentStart"):
                self.assertFalse(self.build(event, "[no-memory] amber palette"))
            lookup.assert_not_called()
            self.assertIn(note.source, self.build("UserPromptSubmit", "amber palette"))
            lookup.assert_called_once_with(self.root, "Atlas", "amber palette")

    def test_path_separators_do_not_merge_safe_components(self):
        project = "long-project-name"
        source = self.save("Handoff", "Checked print proof", project, "handoff")
        self.assertFalse(recall.private_text(source))
        self.assertIn(source, self.build(project=project))
        with patch.object(recall, "_PRIVATE_TERMS", ("name/handoff",)):
            self.assertNotIn(source, self.build(project=project))
        for name in ("password", "x" * 32, "no-memory"):
            path = self.root / "Projects" / project / (name + ".md")
            path.write_text("# Ordinary heading\n\nHidden filename", encoding="utf8")
        self.save("Safe label", "a" * 16 + "/" + "b" * 16, project)
        result = self.build(project=project)
        self.assertNotIn("Hidden filename", result)
        self.assertNotIn("Safe label", result)
