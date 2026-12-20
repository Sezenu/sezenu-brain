"""Optional local query encoder, explicitly started for one project. No note access APIs."""
import argparse
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import secrets
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import automation
import brain


def marker(root, project):
    return brain.check(automation.state(root.parent) / ("encoder-" + automation.key(project) + ".json"))


def request(root, project, revision, queries):
    if root.resolve() != Path(__file__).resolve().parent / "Brain":
        return None
    try:
        data = automation.read(marker(root, project), {})
        if data.get("revision") != revision:
            return None
        # Authenticate the server before sending any query material.
        import hashlib
        import hmac
        key = bytes.fromhex(data["secret"])
        challenge = secrets.token_hex(24)
        conn = HTTPConnection("127.0.0.1", int(data["port"]), timeout=1.4)
        try:
            conn.request("GET", "/" + challenge)
            response = conn.getresponse()
            proof = response.read(128)
            if response.status != 200 or not hmac.compare_digest(proof, hmac.digest(key, challenge.encode(), hashlib.sha256)):
                return None
            raw = json.dumps(queries).encode()
            conn.request("POST", "/encode", raw, {"X-Query": hmac.digest(key, raw, "sha256").hex()})
            response = conn.getresponse()
            if response.status == 200:
                return json.loads(response.read(256000))
        finally:
            conn.close()
    except (HTTPException, ValueError, KeyError, TypeError, OSError):
        return None


def serve(root, project, model):
    import hmac
    import re
    import semantic
    from vector_index import identity
    revision, profile, _ = identity(model)
    prefix = "query: " if profile == "e5" else ""
    secret = secrets.token_bytes(32)
    semantic._encode(model, [prefix + "ready"])
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def setup(self):
            self.request.settimeout(3)
            super().setup()

        def log_message(self, *args):
            pass

        def reply(self, raw):
            self.send_response(200)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def valid(self):
            return (self.headers.get("Host") == f"127.0.0.1:{self.server.server_port}"
                    and not self.headers.get("Origin"))

        def do_GET(self):
            if not self.valid() or not re.fullmatch("/[a-f0-9]{48}", self.path):
                return self.send_error(403)
            self.reply(hmac.digest(secret, self.path[1:].encode(), "sha256"))

        def do_POST(self):
            self.close_connection = True
            if not self.valid() or self.path != "/encode":
                return self.send_error(403)
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if not 0 < size <= 65536:
                    return self.send_error(413)
                raw = self.rfile.read(size)
                if not hmac.compare_digest(hmac.digest(secret, raw, "sha256").hex(), self.headers.get("X-Query", "")):
                    return self.send_error(403)
                values = json.loads(raw)
                if not isinstance(values, list) or not 1 <= len(values) <= 2 or any(
                        not isinstance(q, str) or len(q) > 4096 for q in values):
                    return self.send_error(400)
                vectors = semantic._encode(model, [prefix + q for q in values])
                self.server.last = time.monotonic()
                self.reply(json.dumps(vectors.tolist()).encode())
            except (TypeError, ValueError):
                self.send_error(400)

    class Server(HTTPServer):
        def handle_error(self, request, client_address):
            pass
    path = marker(root, project)
    with Server(("127.0.0.1", 0), Handler) as server:
        server.timeout = 1
        server.last = time.monotonic()
        automation.write(path, dict(revision=revision, port=server.server_port, secret=secret.hex()))
        print("Encoder ready. Local queries only. Stops after 15 idle minutes.", flush=True)
        try:
            while time.monotonic() - server.last < 900:
                server.handle_request()
        finally:
            if automation.read(path, {}).get("secret") == secret.hex():
                path.unlink()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True, type=brain.component)
    parser.add_argument("--model", required=True, type=Path)
    args = parser.parse_args()
    try:
        serve(brain.open_vault(Path(__file__).resolve().parent / "Brain", False), args.project, args.model)
    except KeyboardInterrupt:
        pass
