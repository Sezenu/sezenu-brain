"""Fixture-only project routing and vault compatibility."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import automation
import brain
import clients
import start
import vault_library
import workspaces


class ProjectScope(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.home = self.tmp / "Workspace"
        self.root = self.home / "Brain"
        self.repo = self.tmp / "Channel"
        self.repo.mkdir()
        self.enterContext(redirect_stdout(StringIO()))
        start.install(self.home)

    def cli(self, *args, ok=True):
        proc = subprocess.run([sys.executable,"-I","-B",self.home/"brain.py",*args],
                              cwd=self.home,capture_output=True,encoding="utf8")
        self.assertEqual(proc.returncode==0,ok,proc.stderr)
        return proc.stdout

    def hook(self, prompt, folder=None, event="UserPromptSubmit"):
        payload=dict(hook_event_name=event,session_id="session",cwd=str(folder or self.repo),prompt=prompt)
        output=subprocess.check_output([sys.executable,"-B",self.home/"integrations.py","--global-bridge","--client","codex"],
                   input=json.dumps(payload),cwd=self.home,encoding="utf8")
        return json.loads(output or "{}").get("hookSpecificOutput",{}).get("additionalContext","")

    def test_guides_and_routes(self):
        self.assertEqual(len(clients.SKILLS),7)
        for folder in clients.CLIENTS.values():
            base=self.home/folder[0]/"skills"
            self.assertEqual(len(list(base.rglob("SKILL.md"))),7)
            self.assertEqual(len(list(base.glob("*/references/*.md"))),20)
        automation.write(automation.state(self.home)/"routes.json",{str(self.repo).lower() if sys.platform=="win32" else str(self.repo):"Channel"})
        self.cli("workspace","set","--project","Channel","--kind","channel")
        self.cli("engine","init","video")
        engine=self.home/"Engines/video"
        (engine/"engine.json").write_text(json.dumps(dict(version=1,items=[
            dict(path="script.md",kind="skill",keywords=["scénario","storyboard"]),
            dict(path="cover.md",kind="workflow",keywords=["thumbnail"])])),encoding="utf8")
        for doc in ("script","cover"):
            (engine/(doc+".md")).write_text("Pinned material "+doc,encoding="utf8")
        for args in (("register","video","--approve"),("bind","video","--project","Channel")):
            self.cli("engine",*args)
        a=self.hook("Préparons un scénario")
        self.assertIn("script.md",a)
        self.assertNotIn("cover.md",a)
        self.assertNotIn("Pinned material",a)
        self.assertNotIn("script.md",self.hook("thumbnail"))
        self.assertIn("cover.md",self.hook("thumbnail"))
        self.assertFalse(self.hook("[no-memory] scénario"))
        (engine/"cover.md").write_text("Changed material")
        self.assertNotIn("cover.md",self.hook("thumbnail"))
        self.cli("workspace","set","--project","Channel","--status","paused")
        self.assertFalse(self.hook("storyboard"))

    def test_rules_are_rechecked(self):
        from os.path import normcase
        nested = self.repo/"movie"
        nested.mkdir()
        guide=nested/"guide.md"
        guide.write_text("The approved guide")
        cfg=automation.state(self.home)/"routes.json"
        mapping={normcase(str(self.repo)):"Channel"}
        automation.write(cfg,mapping)
        self.cli("workspace","set","--project","Channel","--rules",guide,"--approve")
        self.assertEqual(workspaces.rules(self.home,"Channel"),guide.read_text())
        automation.write(cfg,{**mapping,normcase(str(nested)):"Other"})
        self.assertRaises(ValueError,workspaces.rules,self.home,"Channel")

    def test_import_privacy_and_exact_search(self):
        src=self.tmp/"Copy"
        sub=src/"knowledge"
        sub.mkdir(parents=True)
        (sub/"old.md").write_text("A unique amber orchard guide")
        for i in range(130):
            (sub/f"n{i}.md").write_text("guide unique orchard amber")
        for i,text in enumerate(("---\nprivate: yes\n---\nWithheld passage","---\nvisibility: [private]\n---\nWithheld passage",
                                "password:\n  Withheld passage","[no-memory] Withheld passage")):
            (sub/f"p{i}.md").write_text(text)
        (src/"private.md").write_text("Hidden out of scope.")
        scan=vault_library.inventory(self.home,"snapshot",src)
        self.assertFalse((self.home/"Libraries").exists())
        (sub/"changed.md").write_text("Changed after preview")
        with self.assertRaises(ValueError):
            vault_library.inventory(self.home,"snapshot",src,scan["preview"])
        token=vault_library.inventory(self.home,"snapshot",src)["preview"]
        result=vault_library.inventory(self.home,"snapshot",src,token)
        self.assertEqual(result["withheld"],4)
        self.cli("workspace","mount","--project","Channel","--library","snapshot","--path","knowledge","--approve")
        def query(q,proj="Channel"):
            return json.loads(self.cli("search",q,"--project",proj,"--exact","--json"))
        self.assertEqual(len(query("unique amber orchard")),1)
        from unittest.mock import patch
        with patch("recall._PRIVATE_TERMS", ("orchard",)):
            visible = vault_library.records(self.home/"Brain", "Channel", "orchard", exact=True)
            self.assertEqual([n.body for n in visible], ["Changed after preview"])
        self.cli("workspace","unmount","--project","Channel","--library","snapshot","--path","Knowledge",ok=False)
        self.cli("workspace","mount","--project","Channel","--library","snapshot","--path","Knowledge","--approve",ok=False)
        self.assertFalse(query("Hidden out of scope"))
        self.assertFalse(query("Withheld passage"))
        self.assertFalse(query("unique amber orchard","Other"))
        ref=query("unique amber orchard")[0]["source"]
        self.assertIn("unique amber orchard",self.cli("read",ref,"--project","Channel"))
        self.cli("read",ref,"--project","Other",ok=False)
        self.cli("add","Native","--body","Ordinary local record","--project","Channel")
        (self.home/"Libraries/snapshot/lookup.sqlite3").unlink()
        self.assertEqual(len(query("Ordinary local record")),1)
        self.assertFalse(query("unique amber orchard"))

    def test_filtered_sentences_preserve_context(self):
        def project(body):
            result = vault_library.project_text(body.encode(), "receipt.md", 0)
            return result[1] if result else ""
        self.assertIn("First cut approved", project("First cut approved. Check authorization separately."))
        self.assertIn("Keep the subtitle track", project("Review the token. Keep the subtitle track."))
        self.assertIn("4000", project("The token budget was 4000."))
        for secret in ("token: one. two. three", "Authorization: Bearer abcd. efgh.",
                       "**Password:**\n  short value", "token is alpha. apricot phrase.",
                       "-----BEGIN PRIVATE KEY-----\nshort value\n-----END PRIVATE KEY-----"):
            self.assertNotIn("apricot", project(secret))
            self.assertFalse(project(secret), secret)
        self.assertNotIn("9637", project("A pin is 9637."))
        self.assertNotIn("9637", project("The PIN\nis 9637."))
        parts = project("# Plan\nKeep the first decision.\n# Credentials\n- token:\n   sensitivevalue\n\nextra value\n# Later\nKeep the next decision.")
        self.assertIn("first decision", parts)
        self.assertIn("next decision", parts)
        self.assertNotIn("value", parts)
        for marker in ("private: yes", "status: archived", "status: superseded", "visibility: private"):
            self.assertFalse(project("---\n"+marker+"\n---\nFirst cut approved. Token count high."))
        self.assertFalse(project("First cut approved. [no-memory] Do not save."))

    def test_long_note_and_credential_continuations(self):
        source=self.tmp/"Big"
        source.mkdir()
        text="Morning notes about rendering.\n"*2700 + "Distinct late lighthouse passage."
        (source/"full.md").write_text(text,encoding="utf8")
        scan=vault_library.inventory(self.home,"big",source)
        vault_library.inventory(self.home,"big",source,scan["preview"])
        self.cli("workspace","mount","--project","Archive","--library","big","--path",".","--approve")
        result=json.loads(self.cli("search","late lighthouse","--project","Archive","--json"))
        self.assertTrue(result and "-p2.md" in result[0]["source"])
        self.assertIn("late lighthouse",self.cli("read",result[0]["source"],"--project","Archive"))
        entry=vault_library.project_text(b"- Keep this original plan.\n- Password:\n- hidden value\n\nsecond hidden value","plan.md",0)
        self.assertIn("original plan",entry[1])
        self.assertNotIn("hidden",entry[1])

    def test_credential_markers(self):
        for label in ("- password:", "**Password:**", "token:", "pwd:", "auth:", "access_key:", "cookie:", "senha:", "> api_key:", "1. **Access token**:"):
            self.assertIsNone(vault_library.project_text((label+"\n   samplevalue123").encode(),"item.md",0))

    def test_backup_keeps_authority_inactive(self):
        self.cli("engine","init","demo")
        self.cli("workspace","set","--project","Atlas")
        archive=self.home/"Libraries"/"snapshot"
        archive.mkdir(parents=True)
        (archive/"file.md").write_text("Example")
        backup=self.tmp/"backup"
        restored=self.tmp/"restored"
        start.backup(self.home,backup)
        start.restore(backup,restored)
        self.assertTrue((restored/"Engines/demo/engine.json").exists())
        self.assertTrue((restored/"Libraries/snapshot/file.md").exists())
        self.assertTrue((restored/".recovered-state/workspaces.json").exists())
        self.assertFalse((restored/".sezenu-state/workspaces.json").exists())
