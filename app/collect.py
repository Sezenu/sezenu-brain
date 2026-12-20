"""Explicit, review-first source adapters. No model installation or background fetching."""
import argparse
from datetime import datetime, timezone
import http.client
from html.parser import HTMLParser
import ipaddress
import json
from pathlib import Path
import re
import shutil
import socket
import ssl
import subprocess
import tempfile
from urllib.parse import urlsplit, parse_qs, urlunsplit
from zipfile import ZipFile, BadZipFile
from xml.etree import ElementTree as ET

import brain
from integrations import SENSITIVE
from workspace_tools import validate_source, source_text

LIMIT = 4 * 1024 * 1024


def register_capture(commands):
    p = commands.add_parser("collect", help="Preview an article, repo, slide deck, image, chat, video or recording.")
    p.add_argument("type", choices=["article", "github", "youtube", "audio", "image", "slides", "chat", "document"])
    p.add_argument("source", help="Public URL or local path.")
    p.add_argument("--project", type=brain.component, required=True)
    p.add_argument("--title", type=brain.line)
    p.add_argument("--language", help="OCR language or YouTube captions language.")
    p.add_argument("--checkpoint", type=Path, help="Existing trusted Whisper .pt weights for local media.")
    p.add_argument("--online", action="store_true", help="Permit a public request for this URL only.")
    p.add_argument("--apply", action="store_true", help="Append the reviewed material to this project's inbox.")


class Article(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "svg", "nav", "footer", "noscript", "form"):
            self.skip += 1
        if not self.skip and tag in ("p", "h1", "h2", "li", "article", "br"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "svg", "nav", "footer", "noscript", "form"):
            self.skip = max(0, self.skip - 1)

    def handle_data(self, value):
        if not self.skip:
            self.parts.append(value)


def public_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.port not in (None, 443) or not url.isascii() or re.search(r"[\s\\]", url)
            or SENSITIVE.search(url)):
        raise ValueError("Use a public HTTPS URL without private arguments.")
    return parsed


def fetch(url, accept):
    parsed = public_url(url)
    host = parsed.hostname
    addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global or
                            ipaddress.ip_address(a[4][0]).is_multicast for a in addresses):
        raise ValueError("Only public addresses are allowed.")
    conn = http.client.HTTPSConnection(host, timeout=15)
    try:
        with socket.create_connection((addresses[0][4][0], 443), timeout=15) as sock:
            conn.sock = ssl.create_default_context().wrap_socket(sock, server_hostname=host)
            conn.request("GET", urlunsplit(("", "", parsed.path or "/", parsed.query, "")),
                         headers={"Accept": accept, "User-Agent": "Sezenu-Brain/0.6"})
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError(f"HTTP {response.status}. Use the final public URL, or a local export.")
            data = response.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise ValueError("Response exceeds 4 MiB.")
            return data.decode("utf-8-sig")
    except http.client.HTTPException as exc:
        raise ValueError("Remote response could not be read.") from exc
    finally:
        conn.close()


def tool(name, args, cwd):
    executable = shutil.which(name)
    if not executable:
        raise ValueError(f"Optional tool {name} was not found. See CAPTURE.md.")
    try:
        result = subprocess.run([executable, *map(str, args)], cwd=cwd, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=1800, check=True)
    except subprocess.SubprocessError as exc:
        raise ValueError(f"{name} could not extract this source. Check installed tools and language data.") from exc
    return result.stdout.decode("utf8", errors="replace")


def youtube(url, language, temp):
    parsed = public_url(url)
    if parsed.hostname == "youtu.be":
        video = parsed.path[1:]
    elif parsed.hostname in ("www.youtube.com", "youtube.com", "m.youtube.com") and parsed.path == "/watch":
        video = parse_qs(parsed.query).get("v", [""])[0]
    else:
        video = ""
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video):
        raise ValueError("Use one public YouTube watch or youtu.be link.")
    tool("yt-dlp", ["--ignore-config", "--no-playlist", "--no-cookies", "--no-cookies-from-browser",
                    "--skip-download", "--write-subs", "--write-auto-subs", "--sub-langs", language,
                    "--sub-format", "vtt", "-o", "source.%(ext)s",
                    "https://www.youtube.com/watch?v=" + video], temp)
    files = list(temp.glob("*.vtt"))
    if not files:
        raise ValueError("No captions found. Provide authorized local media to the audio adapter.")
    return source_text(files[0])


def slides(path):
    pages = []
    try:
        with ZipFile(path) as z:
            items = [(int(m[1]), info) for info in z.infolist()
                     if (m := re.fullmatch(r"ppt/slides/slide(\d+)\.xml", info.filename))]
            if len(items) > 200 or sum(f.file_size for _, f in items) > 16 * LIMIT:
                raise ValueError("Deck exceeds slide limits.")
            for number, file in sorted(items, key=lambda pair: pair[0]):
                xml = z.read(file)
                if b"<!DOCTYPE" in xml.upper():
                    raise ValueError("Unsupported slide format.")
                text = " ".join(el.text or "" for el in ET.fromstring(xml).findall(".//{*}t")).strip()
                if text:
                    pages.append(f"## Slide file {number}\n\n{text}")
    except (ET.ParseError, BadZipFile, RuntimeError) as exc:
        raise ValueError("Cannot read slide text.") from exc
    return "\n\n".join(pages)


def extract(args, temp):
    language = args.language or ("eng" if args.type == "image" else "en")
    if not re.fullmatch(r"[a-zA-Z][\w+-]{0,20}", language):
        raise ValueError("Use a language code.")
    if args.type in ("github", "article", "youtube"):
        if not args.online:
            raise ValueError("Review the public URL, then explicitly add --online.")
        url = public_url(args.source)
        if args.type == "youtube":
            return youtube(args.source, language, temp)
        if args.type == "github":
            if url.hostname != "github.com" or not re.fullmatch(r"/[\w.-]+/[\w.-]+/?", url.path):
                raise ValueError("Use https://github.com/OWNER/REPOSITORY")
            return fetch("https://api.github.com/repos" + url.path.rstrip("/") + "/readme",
                         "application/vnd.github.raw+json")
        page = Article()
        page.feed(fetch(args.source, "text/html"))
        return "\n".join(filter(None, (" ".join(line.split()) for line in "".join(page.parts).splitlines())))
    path = Path(args.source).absolute()
    validate_source(path)
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("Select a regular local file.")
    ext = path.suffix.lower()
    if args.type == "slides":
        if ext != ".pptx" or path.stat().st_size > 32 * LIMIT:
            raise ValueError("Select a PPTX up to 128 MiB.")
        return slides(path)
    if args.type == "audio":
        if ext not in (".mp4", ".mov", ".mkv", ".webm", ".m4a", ".wav", ".mp3", ".ogg", ".flac", ".opus"):
            raise ValueError("Choose a local audio, video or podcast file.")
        if not args.checkpoint or args.checkpoint.suffix != ".pt" or not args.checkpoint.is_file():
            raise ValueError("Supply a trusted local Whisper .pt checkpoint. No weights will be downloaded.")
        tool("whisper", [path, "--model", args.checkpoint.resolve(), "--output_format", "vtt",
                         "--output_dir", temp, "--verbose", "False"], temp)
        return source_text(temp / (path.stem + ".vtt"))
    if args.type == "image":
        if ext not in (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp"):
            raise ValueError("Choose a screenshot or photo.")
        return tool("tesseract", [path, "stdout", "-l", language], temp)
    if args.type == "chat":
        if path.stat().st_size > LIMIT:
            raise ValueError("Choose a small reviewed JSON excerpt.")
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        rows = data.get("messages") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            raise ValueError("Use a messages array.")
        return "\n\n".join(f"**{r['role']}**\n{r['content']}" for r in rows if isinstance(r, dict)
                           and r.get("role") in ("user", "assistant") and isinstance(r.get("content"), str))
    return source_text(path)


def collect(root, args):
    with tempfile.TemporaryDirectory() as directory:
        text = extract(args, Path(directory)).strip()
    ref = args.source if args.type in ("github", "article", "youtube") else Path(args.source).name
    title = "Inbox - " + brain.filename(args.title or ref)
    if not text or len(text.encode()) > LIMIT or SENSITIVE.search(title + " " + ref + " " + text):
        raise ValueError("Empty, too large, or potentially sensitive. Use a reviewed extract.")
    body = f"Source: {ref}\nCaptured: {datetime.now(timezone.utc).isoformat()}\nAdapter: {args.type}\n\n{text}"
    if not args.apply:
        print("Preview only. Review the content before --apply.\n" +
              "".join(c for c in body if c.isprintable() or c in '\n\t'))
        return
    brain.save(root, argparse.Namespace(command="add", project=args.project, title=title,
                                         body=body, kind="note", link=[]))
