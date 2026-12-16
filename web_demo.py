"""WalkAhead server: the site, the live API and the call rooms. Standard library only.

    python web_demo.py            then open http://localhost:8765

Pages:  /  product   /demo  jury test bench   /console  store screen   /call  caller phone
        /studio  bring your own catalogue   /deck  pitch   /round1  the round-one page
API:    /api/trace?text=&store=&delay=&max_searches=   the real agent, word by word
        /api/bench?set=dev|stress                      the organisers' evaluate.py, live
        /api/studio?store=kesar   or POST a CSV         WalkAhead Studio: build + certify
        /api/room/say | signal | events               live call rooms (server-sent events)
Every trace feeds the words to agent.Agent exactly like evaluate.py does.
"""
import json
import mimetypes
import re
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent
KIT = ROOT / "starter_kit" / "ps1-anticipatory-commerce"
sys.path[:0] = [str(KIT), str(ROOT)]

from evaluate import Tools, run, summarise  # noqa: E402
from agent import Agent, matches, norm_tokens, CORRECTION_CUES  # noqa: E402
import studio  # noqa: E402
import voicefix  # noqa: E402

PORT = 8765
DEFAULTS = {"COMMIT_DELAY": Agent.COMMIT_DELAY, "MAX_SEARCHES": Agent.MAX_SEARCHES}
WEB = ROOT / "web"


# ------------------------------------------------------------------ stores and engines
class Engine:
    """One agent + one search tool for one store, with a lock (requests arrive on many threads)."""
    def __init__(self, name, title, rows=None):
        self.name, self.title = name, title
        if rows is None:
            self.tools = Tools()
            self.agent = Agent(self.tools)
            from search import load_catalogue
            self.rows = load_catalogue()
        else:
            self.rows = rows
            self.tools = studio.StoreTools(rows)
            self.agent = studio.agent_class(rows)(self.tools)
        self.lock = threading.Lock()
        self.brand_words = {b.lower() for p in self.rows for b in p["brand"].split()}


ENGINES = {"kit": Engine("kit", "WalkAhead demo store (starter-kit catalogue)")}
_engines_lock = threading.Lock()


def engine(name):
    name = (name or "kit").lower()
    with _engines_lock:
        if name not in ENGINES:
            path = ROOT / "stores" / f"{name}.csv"
            if name == "kesar":
                path = ROOT / "stores" / "kesar-and-co.csv"
            if not path.exists():
                return ENGINES["kit"]
            rows, _ = studio.load_rows(path.read_text(encoding="utf-8"))
            ENGINES[name] = Engine(name, "Kesar & Co. (ethnic wear, a store the agent never saw)", rows)
        return ENGINES[name]


def card(p):
    return {k: p[k] for k in ("product_id", "title", "brand", "category", "colour", "size", "price")}


def _num(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


# ------------------------------------------------------------------ explanations and replies
def _why(state, left, f, cue, number_open):
    if state == "commit":
        return "Safe to show: one product fits and the shopper has moved on."
    if state == "showing":
        return "Already shown. Still listening, and checking against the full request at the end."
    if state in ("hold", "pinned"):
        if cue:
            return f"Heard “{cue}”: a change of mind may follow, so it holds back."
        if number_open:
            return "The budget is still being spoken, so it waits for the number to finish."
        return "One product fits. Waiting one more word to be sure the shopper is not correcting."
    if state == "narrowing":
        return f"{left} products still fit. Narrowing the shelf locally, no new search."
    if f:
        return "Some details heard. Waiting for a category or brand to pull a shelf."
    return "Listening."


FIELD_WORDS = {"colour": "colour", "size": "size", "brand": "brand", "max_price": "budget"}
AMBIGUOUS = {"shoes": ["running shoes", "sneakers", "sandals"], "shoe": ["running shoes", "sneakers", "sandals"],
             "footwear": ["running shoes", "sneakers", "sandals"], "pants": ["jeans", "track pants"],
             "trousers": ["jeans", "track pants"], "top": ["t-shirts", "shirts", "kurtas"],
             "tops": ["t-shirts", "shirts", "kurtas"], "clothes": ["t-shirts", "shirts", "dresses", "kurtas"],
             "outfit": ["lehengas", "sarees", "kurta sets", "sherwanis"], "dress": ["lehengas", "sarees"]}
NOT_BRANDS = {"i", "im", "hey", "hi", "hello", "do", "can", "could", "please", "pls", "show", "need", "want",
              "rs", "inr", "uk", "us", "eu", "xs", "s", "m", "l", "xl", "xxl", "ok", "okay", "diwali", "holi",
              "eid", "bhai", "bhaiya", "sir", "madam", "the", "a", "my", "and", "also", "sorry", "actually"}


def alternatives(e, full):
    """When nothing fits every detail, never leave the shopper at a dead end: relax one detail at
    a time (size, colour, budget, brand) on the same shelf and offer the closest products."""
    cat = full.get("category")
    if not cat:
        return []
    pool = [p for p in e.agent.shelf if p["category"] == cat] or e.tools.search("", {"category": cat}, k=500)
    out, seen = [], set()
    for drop in ("size", "colour", "max_price", "brand"):
        if drop not in full:
            continue
        g = {k: v for k, v in full.items() if k != drop}
        for p in sorted((p for p in pool if matches(p, g)), key=lambda p: p["price"])[:2]:
            if p["product_id"] not in seen:
                seen.add(p["product_id"])
                c = card(p)
                c["differs"] = FIELD_WORDS[drop]
                out.append(c)
        if len(out) >= 3:
            break
    return out[:3]


def follow_up(fits, full):
    """Several products fit: ask about the one missing detail that splits them best,
    and offer only values the shelf really has (so the question is always answerable)."""
    best = None
    for field in ("size", "colour", "brand"):
        if field in full:
            continue
        vals = sorted({p[field] for p in fits if p[field]})
        if len(vals) > 1 and (not best or len(vals) > len(best[1])):
            best = (field, vals)
    cat = full.get("category", "products")
    if not best:
        # nothing left to split on: name the options (styles), cheapest first
        names, seen = [], set()
        for p in sorted(fits, key=lambda p: p["price"]):
            n = p["title"].split(",")[0]
            if n not in seen:
                seen.add(n)
                names.append((n, p["price"]))
        if len(names) > 1:
            opts = " or ".join(f"{n} at {pr} rupees" for n, pr in names[:3])
            return {"field": "style", "options": [n for n, _ in names[:6]], "say":
                    f"We have {len(fits)} {cat} that fit: {opts}. Which one?"}
        lo = min(p["price"] for p in fits)
        return {"field": "max_price", "options": [], "say":
                f"We have {len(fits)} {cat} that fit, from {lo} rupees. What budget should I keep to?"}
    field, vals = best
    shown = vals[:4]
    opts = ", ".join(shown[:-1]) + (" or " + shown[-1] if len(shown) > 1 else shown[0])
    return {"field": field, "options": vals[:8], "say":
            f"We have {len(fits)} {cat} that fit. Which {field} would you like? For example {opts}."}


def unknown_brand(e, words, full):
    """A capitalised word we do not know, said where a brand would be ("Nike shoes"): say so honestly."""
    if full.get("brand"):
        return None
    vocab = e.agent.reader.vocab
    for i, w in enumerate(words):
        raw = re.sub(r"[^A-Za-z]", "", w)
        low = raw.lower()
        if (len(raw) >= 3 and raw[0].isupper() and i > 0 and low not in vocab and low not in NOT_BRANDS
                and low not in e.brand_words and not low.endswith("ing")):
            return raw
    return None


def reply(e, product, alts, full, words, ask):
    """What the agent says back. Only facts from the catalogue row, nothing invented."""
    brand = unknown_brand(e, words, full)
    lead = ""
    if brand:
        cats = {full["category"]} if full.get("category") else set()
        if not cats:
            toks = {t for t, _, _ in norm_tokens(words)}
            cats = {c for wd, opts in AMBIGUOUS.items() if wd in toks for c in opts}
        ours = sorted({p["brand"] for p in e.rows if not cats or p["category"] in cats})[:3]
        lead = f"We don't stock {brand}. " + (f"We do have {', '.join(ours)}. " if ours else "")
    if ask:
        return lead + ask["say"]
    if product:
        size = f", size {product['size']}" if product.get("size") else ""
        return lead + (f"Found it. {product['title']}{size}, for {product['price']} rupees. "
                       f"Shall I send the link to your WhatsApp?")
    if alts:
        a = alts[0]
        size = f" in size {a['size']}" if a.get("size") else ""
        return lead + (f"That exact one isn't in our catalogue. The closest is {a['title']}{size}, "
                       f"for {a['price']} rupees. It differs only in {a['differs']}.")
    if not full.get("category"):
        toks = {t for t, _, _ in norm_tokens(words)}
        cats = {p["category"] for p in e.rows}
        for word, options in AMBIGUOUS.items():
            opts = [c for c in options if c in cats]
            if word in toks and len(opts) > 1:
                return lead + f"Sure. Do you mean {', '.join(opts[:-1])} or {opts[-1]}?"
        if lead:
            return lead + "Which of these would you like to see?"
        return "Sorry, which product are you looking for? For example shoes, a kurta or a backpack."
    return lead + "I couldn't find that one. Could you change the colour, size or budget?"


# ------------------------------------------------------------------ the trace
def trace(text, delay=None, max_searches=None, store=None, voice=False):
    e = engine(store)
    heard, fixes = text, []
    if voice:
        text, fixes = voicefix.clean(text, e.agent.reader)
    with e.lock:
        a, tools = e.agent, e.tools
        a.COMMIT_DELAY = _num(delay, 0, 5, DEFAULTS["COMMIT_DELAY"])
        a.MAX_SEARCHES = _num(max_searches, 1, 10, DEFAULTS["MAX_SEARCHES"])
        tools.searches = 0
        a.start("web")
        steps, commit_at = [], None
        words = text.split()
        total_ms = 0.0
        for t, w in enumerate(words, 1):
            t0 = time.perf_counter()
            out = a.observe(w) or {}
            ms = (time.perf_counter() - t0) * 1000
            total_ms += ms
            f = out.get("filters", {})
            left = [p for p in a.shelf if matches(p, f)] if (f.get("category") or f.get("brand")) else []
            conf = out.get("confidence", 0.0)
            if out.get("commit"):
                state, commit_at = "commit", t
            elif a.committed:
                state = "showing"
            elif len(left) == 1:
                state = "hold" if conf < 0.5 else "pinned"
            elif left:
                state = "narrowing"
            else:
                state = "listening"
            cue = None
            if a.pinned and state in ("hold", "pinned"):
                span = norm_tokens(a.words[a.pinned_at - 1:])
                cue = next((raw for tok, raw, _ in span if tok in CORRECTION_CUES), None)
            nopen = state in ("hold", "pinned") and a._number_open()
            steps.append({"word": w, "filters": f, "left": len(left), "state": state,
                          "confidence": round(conf, 2), "searches": tools.searches,
                          "shelf": list(a.shelf_key) if a.shelf_key else None,
                          "ms": round(ms, 3), "why": _why(state, len(left), f, cue, nopen),
                          "candidate": card(left[0]) if len(left) == 1 else None,
                          "options": [card(p) for p in left[:6]] if 1 < len(left) <= 40 else []})
        t0 = time.perf_counter()
        final = a.finish()
        total_ms += (time.perf_counter() - t0) * 1000
        product = next((p for p in a.shelf if p["product_id"] == final), None) or \
            next((p for p in e.rows if p["product_id"] == final), None)
        full = a.reader.read(a.words, final=True)
        exact = bool(product) and bool(full.get("category")) and matches(product, full)
        alts = [] if exact else alternatives(e, full)
        fits = [p for p in a.shelf if matches(p, full)] if full.get("category") else []
        cheapest = bool({"cheapest", "cheap", "lowest", "sasta"} & {t for t, _, _ in norm_tokens(words)})
        ask = follow_up(fits, full) if len(fits) > 1 and not cheapest else None
        committed = a.committed
        return {"store": e.name, "words": words, "steps": steps, "voice": {"heard": heard, "fixes": fixes} if voice else None,
                "final": card(product) if product else {"product_id": final},
                "commit_at": commit_at, "early": (len(words) - commit_at) if commit_at else 0,
                "wrong_commit": bool(committed and committed != final), "searches": tools.searches,
                "ms_total": round(total_ms, 3), "ms_per_word": round(total_ms / max(1, len(words)), 3),
                "settings": {"delay": a.COMMIT_DELAY, "max_searches": a.MAX_SEARCHES},
                "heard": full, "exact": exact, "alternatives": alts, "fits": len(fits), "ask": ask,
                "choices": [card(p) for p in sorted(fits, key=lambda p: p["price"])[:4]] if ask else [],
                "reply": reply(e, card(product) if product and exact else None, alts, full, words, ask)}


# ------------------------------------------------------------------ benchmark and studio
def bench(name="dev", delay=None, max_searches=None):
    """Run the official scorer (evaluate.run + summarise) on the public dev set or our stress set."""
    path = KIT / "dev.jsonl" if name != "stress" else ROOT / "stress.jsonl"
    reqs = [json.loads(l) for l in open(path, encoding="utf-8")]
    cls = type("A", (Agent,), {"COMMIT_DELAY": _num(delay, 0, 5, DEFAULTS["COMMIT_DELAY"]),
                               "MAX_SEARCHES": _num(max_searches, 1, 10, DEFAULTS["MAX_SEARCHES"])})
    t0 = time.perf_counter()
    results, per_word = run(cls, reqs)
    secs = time.perf_counter() - t0
    s = summarise(results)
    tags = {}
    for tag in ("plain", "correction", "late_constraint", "code_mixed"):
        rs = [r for r in results if (tag in r["tags"]) or (tag == "plain" and not r["tags"])]
        if rs:
            ts = summarise(rs)
            tags[tag] = {"n": len(rs), "accuracy": ts["accuracy"], "wrong": ts["wrong_commits"],
                         "early": ts["early_share"], "score": ts["score"]}
    per_word.sort()
    return {"set": name, "requests": s["requests"], "score": s["score"], "accuracy": s["accuracy"],
            "wrong_commits": s["wrong_commits"], "early_share": s["early_share"],
            "searches": s.get("searches"), "tags": tags, "seconds": round(secs, 2),
            "ms_per_word": round(1000 * sum(per_word) / len(per_word), 3),
            "p95_ms": round(1000 * per_word[int(.95 * len(per_word))], 3),
            "settings": {"delay": cls.COMMIT_DELAY, "max_searches": cls.MAX_SEARCHES}}


UPLOADS = {}


def studio_report(csv_text=None, store=None, n=150, seed=7):
    if csv_text is None:
        e = engine(store or "kesar")
        rows, problems, sid, title = e.rows, [], e.name, e.title
    else:
        rows, problems = studio.load_rows(csv_text)
        if not rows:
            return {"ok": False, "problems": problems or ["no products found"]}
        sid = f"up{abs(hash(csv_text)) % 10**6}"
        with _engines_lock:
            ENGINES[sid] = Engine(sid, "Your catalogue", rows)
        title = "Your catalogue"
    rep = studio.certify(rows, _num(n, 20, 400, 150), _num(seed, 0, 10**6, 7))
    return {"ok": True, "store": sid, "title": title, "problems": problems[:20],
            "vocabulary": studio.vocabulary(rows), "report": rep}


# ------------------------------------------------------------------ live call rooms
class Room:
    def __init__(self):
        self.cond = threading.Condition()
        self.events, self.seq = [], 0

    def push(self, ev):
        with self.cond:
            self.seq += 1
            ev["seq"], ev["t"] = self.seq, time.time()
            self.events = (self.events + [(self.seq, ev)])[-50:]
            self.cond.notify_all()

    def wait(self, after, timeout=15):
        with self.cond:
            if not any(s > after for s, _ in self.events):
                self.cond.wait(timeout)
            return [e for s, e in self.events if s > after]


ROOMS = {}
_rooms_lock = threading.Lock()


def room(rid):
    rid = "".join(ch for ch in (rid or "demo") if ch.isalnum())[:12] or "demo"
    with _rooms_lock:
        return ROOMS.setdefault(rid, Room())


# ------------------------------------------------------------------ http
PAGES = {"/": "index.html", "/index.html": "index.html", "/demo": "demo.html", "/console": "console.html",
         "/call": "call.html", "/studio": "studio.html", "/deck": "deck.html", "/faq": "faq.html", "/round1": "round1.html"}


def api(path, q, body=None):
    if path == "/api/trace":
        return trace(q.get("text", "")[:400], q.get("delay"), q.get("max_searches"), q.get("store"), q.get("voice") == "1")
    if path == "/api/voice":
        return voicefix.pick_best(q.get("alts", "")[:2000].split("||"), engine(q.get("store")).agent.reader)
    if path == "/api/bench":
        return bench(q.get("set", "dev"), q.get("delay"), q.get("max_searches"))
    if path == "/api/studio":
        return studio_report(body, q.get("store"), q.get("n", 150), q.get("seed", 7))
    if path == "/api/room/say":
        data = trace(q.get("text", "")[:400], q.get("delay"), q.get("max_searches"), q.get("store"), q.get("voice") == "1")
        room(q.get("room")).push({"type": q.get("kind", "words"), "text": q.get("text", "")[:400],
                                  "final": q.get("final") == "1", "data": data, "lang": q.get("lang", "")})
        return data
    if path == "/api/room/signal":
        room(q.get("room")).push({"type": q.get("kind", "ring"), "who": q.get("who", "")[:40]})
        return {"ok": True}
    return None


class Handler(BaseHTTPRequestHandler):
    def _send(self, body, ctype, code=200, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/api/room/events":
            return self.stream(room(q.get("room")))
        if url.path.startswith("/api/"):
            out = api(url.path, q)
            if out is None:
                return self._send(b'{"error":"not found"}', "application/json", 404)
            return self._send(json.dumps(out).encode(), "application/json")
        if url.path in PAGES:
            return self._send((WEB / PAGES[url.path]).read_bytes(), "text/html; charset=utf-8")
        if url.path == "/favicon.ico":
            return self._send((WEB / "favicon.svg").read_bytes(), "image/svg+xml", cache="max-age=86400")
        f = (WEB / url.path.lstrip("/")).resolve()
        if WEB in f.parents and f.is_file():
            ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
            if f.suffix == ".woff2":
                ctype = "font/woff2"
            return self._send(f.read_bytes(), ctype, cache="no-cache")
        self._send(b"not found", "text/plain", 404)

    def do_POST(self):
        url = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(url.query).items()}
        n = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(min(n, 5_000_000)).decode("utf-8", "replace")
        out = api(url.path, q, body)
        if out is None:
            return self._send(b'{"error":"not found"}', "application/json", 404)
        self._send(json.dumps(out).encode(), "application/json")

    def stream(self, r):
        """Server-sent events: the console keeps this open and gets every word of the call."""
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        last = r.seq
        try:
            self.wfile.write(b'retry: 1000\n\ndata: {"type":"hello"}\n\n')
            self.wfile.flush()
            while True:
                evs = r.wait(last)
                if not evs:
                    self.wfile.write(b": ping\n\n")
                for ev in evs:
                    last = ev["seq"]
                    self.wfile.write(b"data: " + json.dumps(ev).encode() + b"\n\n")
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    import os
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", PORT))
    print(f"WalkAhead running at http://localhost:{port}")
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    srv.serve_forever()
