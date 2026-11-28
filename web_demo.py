"""Visual demo: a web page that runs the REAL agent word by word.

    python web_demo.py            then open http://localhost:8765

Standard library only. The page calls /api/trace?text=... which feeds the words to agent.Agent
exactly like evaluate.py does, and returns what the agent knew after every word.
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
KIT = ROOT / "starter_kit" / "ps1-anticipatory-commerce"
sys.path[:0] = [str(KIT), str(ROOT)]

from evaluate import Tools  # noqa: E402
from agent import Agent, matches  # noqa: E402

PORT = 8765
_tools = Tools()
_agent = Agent(_tools)


def card(p):
    return {k: p[k] for k in ("product_id", "title", "brand", "category", "colour", "size", "price")}


def trace(text):
    _tools.searches = 0
    _agent.start("web")
    steps, commit_at = [], None
    words = text.split()
    for t, w in enumerate(words, 1):
        out = _agent.observe(w) or {}
        f = out.get("filters", {})
        left = [p for p in _agent.shelf if matches(p, f)] if f.get("category") else []
        conf = out.get("confidence", 0.0)
        if out.get("commit"):
            state, commit_at = "commit", t
        elif _agent.committed:
            state = "showing"
        elif len(left) == 1:
            state = "hold" if conf < 0.5 else "pinned"
        elif left:
            state = "narrowing"
        else:
            state = "listening"
        steps.append({"word": w, "filters": f, "left": len(left), "state": state,
                      "confidence": round(conf, 2), "searches": _tools.searches,
                      "candidate": card(left[0]) if len(left) == 1 else None})
    final = _agent.finish()
    product = next((p for p in _agent.shelf if p["product_id"] == final), None)
    return {"words": words, "steps": steps, "final": card(product) if product else {"product_id": final},
            "commit_at": commit_at, "early": (len(words) - commit_at) if commit_at else 0,
            "searches": _tools.searches}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/api/trace":
            text = parse_qs(url.query).get("text", [""])[0][:400]
            body, ctype = json.dumps(trace(text)).encode(), "application/json"
        elif url.path in ("/", "/index.html"):
            body, ctype = (ROOT / "web" / "index.html").read_bytes(), "text/html; charset=utf-8"
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print(f"WalkAhead demo running at http://localhost:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
