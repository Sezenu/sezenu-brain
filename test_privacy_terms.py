import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recall
import vault_library


class LocalTerms(unittest.TestCase):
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
