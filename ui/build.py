"""Build the offline viewer from local files with Python only."""
import base64
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent
MODULES = ("format", "core", "graph", "review", "studio", "sessions", "continuity", "navigation", "motion", "shared/choice", "shared/confirm", "boot")


def build():
    def read(name):
        return (ROOT / name).read_text(encoding="utf8").strip()

    template = read("shell.html")
    styles = read("layout.css") + "\n" + read("shared/controls.css")
    for name in ("Geist", "GeistMono"):
        data = (ROOT / (name + "-Variable.woff2")).read_bytes()
        styles = ("@font-face{font-family:" + name + ";font-weight:100 900;font-display:swap;"
                  "src:url(data:font/woff2;base64," + base64.b64encode(data).decode() + ") format('woff2')}\n" + styles)
    symbols = "".join(f'<symbol viewBox="0 0 24 24" id="i-{key}">{paths}</symbol>\n'
                      for key, paths in json.loads(read("icons.json")).items())
    scripts = "\n\n".join(f"// {name}.js\n{read(name + '.js')}" for name in MODULES)
    notices = "\n".join(read(n + "-LICENSE.txt") for n in ("geist", "lucide"))
    for token, value in (("STYLE", styles), ("SYMBOLS", symbols), ("LICENSES", notices),
                         ("CODE", scripts)):
        marker = "<!--" + token + "-->"
        if template.count(marker) != 1:
            raise ValueError(marker)
        template = template.replace(marker, value)
    return template + "\n"


if __name__ == "__main__":
    output = ROOT.parent / "Explorer.html"
    html = build()
    if "--check" in sys.argv:
        if output.read_text(encoding="utf8") != html:
            raise SystemExit("Rebuild Explorer.html with python ui/build.py")
    else:
        output.write_text(html, encoding="utf8", newline="\n")
