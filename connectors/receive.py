"""Short-lived loopback service. Use a trusted authenticated TLS proxy for phone access."""
import argparse
from contextlib import suppress
from http.server import BaseHTTPRequestHandler, HTTPServer
import hmac
from pathlib import Path
import secrets
from socket import SHUT_WR
import sys
import time

if __package__:
    from .staging import LIMIT, clean, private_folder, stage
else:
    from staging import LIMIT, clean, private_folder, stage

ASSETS = {"/mobile.css": ("mobile.css", "text/css"),
          "/": ("index.html", "text/html; charset=utf-8"),
          "/app.js": ("app.js", "text/javascript"),
          "/worker.js": ("worker.js", "text/javascript"),
          "/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
          "/icon.svg": ("icon.svg", "image/svg+xml")}


def reader(vault, project):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
    import brain
    import insights
    root = brain.open_vault(Path(vault), False)
    name = brain.component(project)
    folder = brain.project_folder(root, name)
    if not folder.is_dir():
        raise ValueError("Missing project.")

    def answer(query):
        if len(query) > 240 or len(query.splitlines()) != 1:
            raise ValueError("Use a short single-line query.")
        if brain.open_vault(root, False) != root or brain.project_folder(root, name) != folder:
            raise ValueError("Project changed.")
        pool, _ = brain.without_private_terms(list(brain.notes(root, folder)))
        hits = insights.candidates(pool, query)
        return "\n\n".join(
            f"{note.title[:160]} [{note.source[:500]}]\n{brain.clipped(brain.excerpt(note, brain.terms(query)), 320)}"
            for note in hits[:3]) or "No supported match."
    return answer


class Local(HTTPServer):
    def handle_error(self, request, client_address):
        # Never log request details, keys, queries or notes.
        pass


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(5)
        super().setup()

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

    def send_error(self, code, *args):
        self.reply(code)

    def reply(self, code, body=b"", mime="text/plain; charset=utf-8"):
        self.close_connection = True
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def valid(self):
        return (self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]
                and time.monotonic() < self.server.deadline)

    def do_GET(self):
        if not self.valid() or self.server.mode != "capture" or self.path not in ASSETS:
            return self.reply(404)
        name, mime = ASSETS[self.path]
        self.reply(200, (Path(__file__).parent / "mobile" / name).read_bytes(), mime)

    def do_POST(self):
        if not self.valid() or self.path != "/" + self.server.mode:
            return self.reply(403)
        auth = self.headers.get_all("Authorization", [])
        if (len(auth) != 1 or not auth[0].isascii() or
                not hmac.compare_digest(auth[0], "Bearer " + self.server.key)):
            return self.reply(403)
        lengths = self.headers.get_all("Content-Length", [])
        if ("Transfer-Encoding" in self.headers or "Content-Encoding" in self.headers or
                len(lengths) != 1 or len(lengths[0]) > 5 or not lengths[0].isascii() or
                not lengths[0].isdigit() or not 0 < int(lengths[0]) <= LIMIT):
            return self.reply(413)
        if len(self.headers.get_all("Content-Type", [])) != 1 or self.headers.get_content_type() != "text/plain":
            return self.reply(415)
        now = time.monotonic()
        recent = [t for t in getattr(self.server, "recent", []) if now - t < 60]
        if len(recent) >= 30:
            return self.reply(429)
        self.server.recent = recent + [now]
        raw = self.rfile.read(int(lengths[0]))
        if len(raw) != int(lengths[0]) or not self.valid():
            return self.reply(400)
        try:
            result = self.server.action(clean(raw.decode("utf-8")))
        except (ValueError, OSError):
            return self.reply(400)
        self.reply(200, result.encode())


def serve(args):
    if args.mode == "capture":
        inbox = private_folder(args.inbox)

        def action(text):
            stage(inbox, "mobile", text)
            return "Received for review."
        port = 8766
    else:
        action = reader(args.vault, args.project)
        port = 8767
    with Local(("127.0.0.1", port), Handler) as server:
        server.mode, server.action = args.mode, action
        server.deadline = time.monotonic() + 900
        server.key = secrets.token_urlsafe(32)
        server.timeout = 1
        print(f"{args.mode} on 127.0.0.1:{port} for 15 minutes. Keep this key private:", server.key, flush=True)
        while time.monotonic() < server.deadline:
            server.handle_request()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("capture").add_argument("--inbox", required=True)
    ask = modes.add_parser("ask")
    ask.add_argument("--vault", required=True)
    ask.add_argument("--project", required=True)
    try:
        serve(parser.parse_args())
    except (ValueError, OSError):
        parser.error("Check the local port, paths and selected scope.")
    except KeyboardInterrupt:
        pass
