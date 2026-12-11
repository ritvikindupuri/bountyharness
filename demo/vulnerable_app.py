"""
Deliberately vulnerable local demo app — FOR AUTHORIZED LOCAL TESTING ONLY.
Run: python -m demo.vulnerable_app --port 8765
"""

from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

USERS = {
    "1": {"id": "1", "email": "alice@demo.local", "secret": "alice-flag-TOKEN"},
    "2": {"id": "2", "email": "bob@demo.local", "secret": "bob-private-data"},
}


class Handler(BaseHTTPRequestHandler):
    server_version = "BountyHarnessDemo/1.0"

    def log_message(self, format: str, *args) -> None:
        pass

    def _send(self, code: int, body: str, ctype: str = "text/html") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Server", self.server_version)
        if "secret" in body.lower():
            self.send_header("Set-Cookie", "session=demo; Path=/")
        self.end_headers()
        self.wfile.write(body.encode())

    def do_GET(self) -> None:
        path = urlparse(self.path)
        if path.path == "/health":
            self._send(200, json.dumps({"ok": True}), "application/json")
            return
        if path.path.startswith("/api/users/"):
            uid = path.path.rstrip("/").split("/")[-1]
            user = USERS.get(uid)
            if user:
                self._send(200, json.dumps(user), "application/json")
            else:
                self._send(404, json.dumps({"error": "not found"}), "application/json")
            return
        if path.path == "/search":
            q = parse_qs(path.query).get("q", [""])[0]
            self._send(200, f"<html><body>Search results for: {q}</body></html>")
            return
        if path.path == "/redirect-test":
            self.send_response(302)
            self.send_header("Location", "https://evil.example.com/capture")
            self.end_headers()
            return
        if path.path == "/":
            body = """<html><head><script src="/static/app.js"></script></head>
            <body><a href="/api/users/1">user 1</a> <a href="/search?q=test">search</a>
            <a href="/admin">admin</a></body></html>"""
            self._send(200, body)
            return
        if path.path == "/admin":
            self._send(200, "<html><body>Admin panel (demo)</body></html>")
            return
        if path.path == "/static/app.js":
            self._send(200, "const API='/api/users/1'; fetch(API);")
            return
        self._send(404, "not found")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    args = p.parse_args()
    httpd = HTTPServer((args.host, args.port), Handler)
    print(f"Demo app listening on http://{args.host}:{args.port}")
    httpd.serve_forever()


if __name__ == "__main__":
    main()