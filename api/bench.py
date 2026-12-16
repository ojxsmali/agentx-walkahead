"""Vercel serverless function: GET /api/bench?set=dev|stress&delay=&max_searches= runs the official
scorer (evaluate.run + summarise) on the public dev set or our stress set, live."""
import json
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from web_demo import bench  # noqa: E402


class handler(BaseHTTPRequestHandler):
    def do_GET(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
        body = json.dumps(bench(q.get("set", "dev"), q.get("delay"), q.get("max_searches"))).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
