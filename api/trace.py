"""Vercel serverless function: GET /api/trace?text=...&delay=&max_searches= runs the real agent
(same code path as web_demo.py and evaluate.py)."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from web_demo import trace  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        body = json.dumps(trace(q.get("text", "")[:400], q.get("delay"), q.get("max_searches"), q.get("store"), q.get("voice") == "1")).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
