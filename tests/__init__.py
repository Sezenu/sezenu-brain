"""Allow unittest discovery from the source checkout."""
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))

# Updates look for earlier hooks in user settings. Tests must never read the real ones.
for name in ("CLAUDE_CONFIG_DIR", "CODEX_HOME"):
    os.environ[name] = str(Path(tempfile.gettempdir()) / "sezenu-tests-no-user-settings" / name)
