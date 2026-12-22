"""Loopback notebook. Writes and model calls require explicit startup options."""
import argparse
from contextlib import suppress
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
from socket import SHUT_WR
import stat
import sys
import time
import webbrowser

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brain


def snapshot(root, *, usage=None):
    root = brain.open_vault(root, False)
    result = []
    size = 0

    def visit(folder):
        nonlocal size
        for path in sorted(folder.iterdir()):
            if path.name.startswith(".") or brain.blocked(path):
                continue
            info = path.lstat()
            if stat.S_ISDIR(info.st_mode):
                visit(path)
            elif (path.suffix.lower() == ".md" and stat.S_ISREG(info.st_mode)
                  and info.st_nlink == 1):
                size += info.st_size
                if info.st_size > brain.MAX_BYTES or size > brain.VIEW_BYTES or len(result) >= brain.VIEW_FILES:
                    raise ValueError("Vault exceeds viewer limits.")
                try:
                    result.append([path.relative_to(root).as_posix(), brain.decode(path.read_bytes())])
                except UnicodeError:
                    continue  # One unreadable file must not close the whole notebook. Doctor counts it.
    visit(root)
    if usage is not None:
        usage.extend([len(result), size])
    return json.dumps(result, ensure_ascii=False).encode()


def server_for(root, editable=None, encoder=None, ollama=None, session_plan=None):
    key = "/" + secrets.token_urlsafe(32) + "/"
    if editable:
        editable = brain.component(editable)
    if session_plan is not None and (not editable or session_plan["project"] != editable):
        raise ValueError("Session review requires the selected editable project.")
    import html
    options = {"live": True, "features": {"editable": editable, "encoder": bool(encoder), "chat": bool(ollama)}}
    page = HERE / "Explorer.html"
    if not page.exists() and (HERE / "start.py").is_file():
        page = HERE.parent / "Explorer.html"
    template = page.read_text(encoding="utf8")
    marker = '<meta name="sezenu-config" content="{}">'
    if template.count(marker) != 1 or template.count("connect-src 'none'") != 1:
        raise ValueError("Explorer and dashboard are incompatible. Install matching files.")
    def page():
        features = options["features"].copy()
        if editable:
            from integrations import recall_mode
            features["mode"] = recall_mode(root.parent, editable)
            features["sessionReview"] = session_plan is not None
        config = html.escape(json.dumps(dict(options, features=features)), quote=True)
        return template.replace(marker, f'<meta name="sezenu-config" content="{config}">').replace(
            "connect-src 'none'", "connect-src 'self'").encode()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def finish(self):
            super().finish()
            if getattr(self, "command", None) == "POST":
                # Closing over unread input resets the connection on Windows and can drop the reply.
                with suppress(OSError):
                    self.connection.shutdown(SHUT_WR)
                    self.connection.settimeout(.5)
                    for _ in range(16):
                        if not self.connection.recv(65536):
                            break

        def do_POST(self):
            address = f"127.0.0.1:{self.server.server_port}"
            if (self.path != key + "action" or self.headers.get("Host") != address
                    or self.headers.get("Origin") != "http://" + address
                    or self.headers.get("Content-Type") != "application/json"
                    or self.headers.get("X-Sezenu") != "local"
                    or self.headers.get("Transfer-Encoding") is not None):
                self.send_error(403)
                return
            try:
                from desk import request
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 65536:
                    raise ValueError("Form must fit within 64 KiB.")
                payload = json.loads(self.rfile.read(length))
                if not isinstance(payload, dict):
                    raise ValueError("Invalid form.")
                status = 200
                if payload.get("action") not in ("semantic", "duplicates", "smart-links", "serendipity", "chat"):
                    if not editable:
                        self.send_error(403)
                        return
                    usage = []
                    tag = '"' + hashlib.sha256(snapshot(root, usage=usage)).hexdigest() + '"'
                    if self.headers.get("If-Match") != tag:
                        self.send_error(409)
                        return
                if payload.get("action") in ("session-preview", "session-apply"):
                    import session_import
                    if session_plan is None or payload.get("project") != editable:
                        raise ValueError("Session review is not enabled for this project.")
                    if payload["action"] == "session-preview":
                        data = session_import.page(session_plan, payload.get("offset", 0), 12,
                                                   payload.get("category", ""))
                    else:
                        data = session_import.apply(root, session_plan, payload.get("selected"), viewer=usage)
                else:
                    data = request(root, payload, editable, encoder, ollama)
            except (ValueError, OSError, RecursionError, TypeError) as exc:
                status = 422
                data = {"error": str(exc) if isinstance(exc, ValueError) else "Cannot process this request."}
            content = json.dumps(data).encode()
            self.server.touched = time.monotonic()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            self.wfile.write(content)

        def do_GET(self):
            address = f"127.0.0.1:{self.server.server_port}"
            if (self.headers.get("Host") != address or self.path not in (key, key + "notes")
                    or self.headers.get("Origin", "http://" + address) != "http://" + address
                    or self.headers.get("Sec-Fetch-Site") == "cross-site"):
                self.send_error(404)
                return
            html = self.path == key
            try:
                content = page() if html else snapshot(root)
            except (OSError, ValueError, RecursionError):
                self.send_error(422, "Cannot load vault. Check folder, encoding and size limits.")
                return
            self.server.touched = time.monotonic()
            etag = '"' + hashlib.sha256(content).hexdigest() + '"'
            unchanged = not html and self.headers.get("If-None-Match") == etag
            self.send_response(304 if unchanged else 200)
            self.send_header("Content-Type", ("text/html" if html else "application/json") + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("ETag", etag)
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if not unchanged:
                self.send_header("Content-Length", str(len(content)))
            self.end_headers()
            if not unchanged:
                self.wfile.write(content)

    class LocalServer(HTTPServer):
        def get_request(self):
            conn, address = super().get_request()
            conn.settimeout(4)
            return conn, address

    server = LocalServer(("127.0.0.1", 0), Handler)
    server.timeout = 1
    server.touched = time.monotonic()
    server.url = f"http://127.0.0.1:{server.server_port}{key}"
    return server


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vault", type=Path, default=HERE / "Brain")
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--edit-project", type=brain.component, help="Allow local edits for this project only.")
    parser.add_argument("--model", type=Path, help="Trusted multilingual embedding model directory.")
    parser.add_argument("--ollama", help="Installed local-only Ollama model name for explicit Ask requests.")
    import session_import
    session_import.options(parser)
    args = parser.parse_args()
    plan = None
    vault = brain.open_vault(args.vault, False)
    if args.group or session_import.sources(args):
        if not args.edit_project or not args.group:
            parser.error("Select --edit-project and a --group from session-import before review.")
        try:
            plan = session_import.collect(session_import.sources(args), args.group, args.edit_project)
        except (ValueError, OSError) as error:
            parser.error(str(error))
    with server_for(vault, args.edit_project, args.model, args.ollama, plan) as server:
        print("Private local address (do not share):", server.url, flush=True)
        print("Close with Ctrl+C. Stops after 15 minutes without requests.", flush=True)
        if not args.no_browser:
            webbrowser.open(server.url)
        try:
            while time.monotonic() - server.touched < 900:
                server.handle_request()
        except KeyboardInterrupt:
            pass
