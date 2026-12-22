from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import brain
import recall
import vault_library


class LocalTerms(unittest.TestCase):
    def test_commands_and_phone_questions_honor_the_list(self):
        from connectors import receive
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder).resolve()
            with redirect_stdout(StringIO()):
                root = brain.open_vault(home / "Brain", True)
            brain.save_note(root, project="Harbor", title="Crane plan", kind="note", body="Copied from the private ledger.")
            brain.save_note(root, project="Harbor", title="Crane paint", kind="note", body="Yellow crane paint.")
            policy = home / "policy.json"
            policy.write_text('["private ledger"]', encoding="utf8")
            with patch.dict(os.environ, SEZENU_PRIVATE_TERMS=str(policy)), \
                    patch.object(recall, "_PRIVATE_TERMS", ("private ledger",)):
                for command in (["search", "crane"], ["context"], ["recent"]):
                    out, err = StringIO(), StringIO()
                    argv = ["brain.py", "--vault", str(root), *command, "--project", "Harbor"]
                    with patch.object(sys, "argv", argv), redirect_stdout(out), redirect_stderr(err):
                        brain.main()
                    self.assertNotIn("ledger", out.getvalue())
                    self.assertIn("private terms: 1", err.getvalue())
                answer = receive.reader(root, "Harbor")("crane")
                self.assertIn("Yellow", answer)
                self.assertNotIn("ledger", answer)

    def test_local_policy(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "policy.json"
            with patch.dict(os.environ, SEZENU_PRIVATE_TERMS=str(path)):
                self.assertEqual(recall._privacy_terms(), ("",))
                path.write_text('["Private word", "café"]', encoding="utf8")
                with patch.object(recall, "_PRIVATE_TERMS", recall._privacy_terms()):
                    self.assertTrue(recall.suppressed("A PRIVATE   word here"))
                    self.assertTrue(recall.private_text("CAFE"))
                    self.assertTrue(vault_library.sensitive_section("Private word:\\nvalue"))
                    self.assertFalse(recall.suppressed("A normal question"))
                for value in ("{}", "[]", "[null]", "0" * 9000):
                    path.write_text(value)
                    self.assertEqual(recall._privacy_terms(), ("",))
