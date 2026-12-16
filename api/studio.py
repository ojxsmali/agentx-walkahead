"""Vercel serverless function: WalkAhead Studio. GET /api/studio?store=kesar|kit or POST a catalogue CSV."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from web_demo import studio_report  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def _reply(self, out):
        body = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        self._reply(studio_report(None, q.get("store", "kesar"), q.get("n", 150), q.get("seed", 7)))

    def do_POST(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(min(n, 5_000_000)).decode("utf-8", "replace")
        self._reply(studio_report(body, None, q.get("n", 150), q.get("seed", 7)))
