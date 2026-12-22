"""Links between files in this repository lead to a file, and to a heading when they name one."""
from pathlib import Path
import re
import unittest
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
RAW = re.compile(r"https://(?:raw\.githubusercontent\.com/Sezenu/sezenu-brain|github\.com/Sezenu/sezenu-brain/blob)/main/")
LINK = re.compile(r"\]\(([^)\s]+)\)|(?:href|src)=\"([^\"$]+)\"")
FENCE = re.compile(r"^(```|~~~).*?^\1", re.M | re.S)


def anchors(text):
    """Heading names the way GitHub spells them in a link."""
    return {re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")
            for heading in re.findall(r"^#{1,6} +(.+)$", FENCE.sub("", text), re.M)}


def dead():
    found = []
    for path in (p for kind in ("*.md", "*.html") for p in ROOT.rglob(kind)):
        if any(part.startswith(".") and part != ".github" for part in path.relative_to(ROOT).parts):
            continue
        text = path.read_text(encoding="utf-8")
        if path.name == "CHANGELOG.md":
            continue  # Older entries describe files of their own release.
        for match in LINK.finditer(FENCE.sub("", text)):
            link = match[1] or match[2]
            absolute = RAW.match(link)
            if absolute:
                link = link[absolute.end():]
            elif re.match(r"[a-z]+:|#$", link):
                if "/releases/latest/download/" not in link or link.endswith(("sezenu-brain.zip", ".sha256")):
                    continue
            name, _, part = link.partition("#")
            target = path if not name else (ROOT if absolute else path.parent) / unquote(name)
            if not target.exists() or part and target.suffix == ".md" and part not in anchors(
                    target.read_text(encoding="utf-8")):
                found.append(f"{path.relative_to(ROOT).as_posix()}: {match[1] or match[2]}")
    return sorted(found)


class Links(unittest.TestCase):
    def test_no_dead_links(self):
        self.assertEqual(dead(), [])


if __name__ == "__main__":
    unittest.main()
