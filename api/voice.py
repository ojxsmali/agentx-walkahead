"""Vercel serverless function: GET /api/voice?alts=a||b||c&store= picks the speech guess the store understands best."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from web_demo import engine  # noqa: E402
import voicefix  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        out = voicefix.pick_best(q.get("alts", "")[:2000].split("||"), engine(q.get("store")).agent.reader)
        body = json.dumps(out).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
