"""Replace a reviewed ordinary file without discarding a racing edit."""
import os
from pathlib import Path
import tempfile

import brain


def replace(path, expected, content):
    if brain.check(path).stat().st_nlink != 1 or path.read_bytes() != expected:
        raise ValueError("The file changed. Preview again.")
    stage = Path(tempfile.mkdtemp(dir=path.parent, prefix=".sezenu-recovery-"))
    previous, ready = stage / "previous", stage / "new"
    try:
        with ready.open("xb") as f:
            f.write(content)
        ready.chmod(0o600)
        # Do not displace anything if this filesystem cannot publish via hard links.
        probe = stage / "probe"
        os.link(ready, probe)
        probe.unlink()
        os.rename(path, previous)
        if (not brain.check(previous).is_file() or previous.stat().st_nlink != 1 or
                previous.read_bytes() != expected):
            raise ValueError("The file changed while saving.")
        # Install only into an absent name. If another writer won, preserve both versions.
        os.link(ready, path)
        ready.unlink()
        if previous.read_bytes() != expected:
            raise ValueError("Another writer changed the previous file during installation.")
        # An editor can still hold the displaced inode open on POSIX.
        # Retain that inode (not just a byte copy) so late saves remain recoverable.
        return previous
    except (ValueError, OSError) as exc:
        if previous.exists() or previous.is_symlink():
            try:
                if not path.exists() and not brain.blocked(previous) and previous.is_file():
                    os.link(previous, path)
                    previous.unlink()
            except OSError:
                pass
            if previous.exists() or previous.is_symlink():
                raise ValueError(f"Write interrupted. Check the current file and recover the prior copy at {previous}") from exc
        raise
    finally:
        ready.unlink(missing_ok=True)
        try:
            stage.rmdir()
        except OSError:
            pass
