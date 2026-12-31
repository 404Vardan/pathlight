"""python3 -m pathlight.app [FOLDER]: explore a computer in the browser.

Only this computer can reach the app, and only a page that was opened with the
secret key in the printed address can ask for a scan. It reads and never changes anything.
"""
import argparse
import hmac
import json
import os
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pathlight import system
from pathlight.explain import show
from pathlight.scan import ScanError
from pathlight.snapshot import take

SITE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".woff2": "font/woff2",
         ".webp": "image/webp", ".txt": "text/plain; charset=utf-8"}
LONGEST_REQUEST = 10_000
RULES = ("default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
         "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def site_files():
    """The only files we serve, listed once. A request can never name another one."""
    found = {}
    for folder, _, names in os.walk(SITE):
        for name in names:
            path = os.path.join(folder, name)
            kind = TYPES.get(os.path.splitext(name)[1])
            if kind and not os.path.islink(path):
                found["/" + os.path.relpath(path, SITE)] = (path, kind)
    found["/"] = found["/index.html"]
    return found


class App(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, folder, port=0):
        super().__init__(("127.0.0.1", port), Handler)
        self.folder, self.key, self.files = folder, secrets.token_urlsafe(24), site_files()
        self.lock, self.snapshot, self.number = threading.Lock(), None, 0

    @property
    def address(self):
        return f"http://127.0.0.1:{self.server_port}/app.html#key={self.key}"

    def scan(self, asked):
        folder = asked.get("folder") or self.folder
        if not isinstance(folder, str):
            raise ScanError("The folder must be a name.")
        with self.lock:
            snapshot = take(os.path.expanduser(folder), system)
            self.number += 1
            self.snapshot = snapshot
            return {**snapshot.data(), "scan": self.number}

    def findings(self, asked):
        with self.lock:
            person = asked.get("person")
            if self.snapshot is None or asked.get("scan") != self.number:
                raise ScanError("Another scan has replaced this one. Scan again.")
            if type(person) is not int or not 0 <= person < len(self.snapshot.people):
                raise ScanError("There is no such person in this scan.")
            return self.snapshot.findings(person)


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "Pathlight", ""
    timeout = 30

    def log_message(self, *_):
        pass   # keep the terminal quiet: the printed address must stay easy to find

    def from_here(self):
        """Refuse other host names, so that no website can point its own name at this app."""
        port = self.server.server_port
        return self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}")

    def do_GET(self):
        if not self.from_here():
            return self.send(403, b"Not allowed", "text/plain")
        path, kind = self.server.files.get(self.path.partition("?")[0], (None, None))
        if path is None:
            return self.send(404, b"Not found", "text/plain")
        with open(path, "rb") as f:
            self.send(200, f.read(), kind)

    def do_POST(self):
        actions = {"/api/scan": self.server.scan, "/api/findings": self.server.findings}
        given = self.headers.get("X-Pathlight-Key", "")
        if not self.from_here() or not hmac.compare_digest(given.encode(), self.server.key.encode()):
            return self.answer(403, {"error": "Open the app with the address that Pathlight printed."})
        if self.path not in actions:
            return self.answer(404, {"error": "Not found."})
        try:
            size = int(self.headers.get("Content-Length", ""))
            if not 0 <= size <= LONGEST_REQUEST:
                raise ValueError
            asked = json.loads(self.rfile.read(size))
            if not isinstance(asked, dict):
                raise ValueError
        except ValueError:
            return self.answer(400, {"error": "The request could not be read."})
        try:
            self.answer(200, actions[self.path](asked))
        except ScanError as error:
            self.answer(400, {"error": show(str(error))})
        except OSError as error:
            self.answer(400, {"error": f"The scan stopped: {error.strerror}."})

    def answer(self, code, data):
        self.send(code, json.dumps(data, separators=(",", ":")).encode(), "application/json")

    def send(self, code, body, kind):
        self.send_response(code)
        for name, value in (("Content-Type", kind), ("Content-Length", str(len(body))),
                            ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                            ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", RULES)):
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)


def main(arguments=None):
    parser = argparse.ArgumentParser(prog="python3 -m pathlight.app", description="Explore a folder in the browser.")
    parser.add_argument("folder", nargs="?", default="~", help="the folder to open first (default: your home folder)")
    parser.add_argument("--port", type=int, default=0, help="a fixed port instead of a free one")
    options = parser.parse_args(arguments)
    try:
        app = App(os.path.abspath(os.path.expanduser(options.folder)), options.port)
    except (OSError, OverflowError) as error:
        print(f"Pathlight could not start: {getattr(error, 'strerror', None) or error}", file=sys.stderr)
        return 2
    print(f"Pathlight is ready. Open this address:\n\n  {app.address}\n\nPress Ctrl+C to stop.", flush=True)
    try:
        app.serve_forever()
    except KeyboardInterrupt:
        print()
    finally:
        app.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
