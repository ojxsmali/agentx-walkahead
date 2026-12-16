"""WalkAhead Studio: turn ANY store's catalogue into a checked, anticipatory shopping agent.

    python studio.py stores/kesar-and-co.csv        builds the agent, writes a test set, certifies it

1. build      read the catalogue (same columns as the starter kit) and build the vocabulary from it
2. generate   write test requests from the store's own products: plain, changes of mind, late
              details, Hindi-English, typos. The gold product is known for each one.
3. certify    run the agent word by word with the official scoring rules (evaluate.score_one),
              sweep the commit wait, and report wrong commits. "Safe" means 0 wrong commits.
Standard library only.
"""
import csv
import io
import json
import random
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KIT = ROOT / "starter_kit" / "ps1-anticipatory-commerce"
sys.path[:0] = [str(KIT), str(ROOT)]

from evaluate import score_one, summarise  # noqa: E402
from agent import Agent, CATEGORY_PHRASES, COLOUR_PHRASES, LETTER_SIZES  # noqa: E402

COLUMNS = ["product_id", "title", "brand", "category", "colour", "size", "price"]

# A small built-in dictionary of Indian retail words. A store can add its own synonyms on top.
INDIA_SYNONYMS = {
    "sarees": ["saree", "sari", "saris", "saadi"],
    "lehengas": ["lehenga", "lehnga", "ghagra", "lehenga choli", "chaniya choli"],
    "sherwanis": ["sherwani", "achkan"],
    "kurta sets": ["kurta set", "kurta pajama", "kurta pyjama", "kurta sets"],
    "mojaris": ["mojari", "jutti", "juttis", "juti", "nagra"],
    "dupattas": ["dupatta", "chunni", "odhni"],
    "nehru jackets": ["nehru jacket", "modi jacket", "bandhgala", "waistcoat"],
}
COLOUR_SYNONYMS = {"teal": ["teal", "peacock blue"], "peach": ["peach"], "magenta": ["magenta", "rani pink", "rani"],
                   "ivory": ["ivory", "off white"], "rust": ["rust", "burnt orange"]}


# ------------------------------------------------------------------ 1. build
def load_rows(text):
    """Parse a catalogue CSV. Returns (rows, problems)."""
    reader = csv.DictReader(io.StringIO(text.lstrip("﻿")))
    cols = [c.strip().lower() for c in (reader.fieldnames or [])]
    missing = [c for c in COLUMNS if c not in cols]
    if missing:
        return [], [f"missing column: {c}" for c in missing]
    rows, problems, seen = [], [], set()
    for i, r in enumerate(reader, 2):
        r = {k.strip().lower(): (v or "").strip() for k, v in r.items() if k}
        try:
            r["price"] = int(float(r["price"].replace(",", "")))
        except ValueError:
            problems.append(f"line {i}: price '{r['price']}' is not a number")
            continue
        if not r["product_id"] or r["product_id"] in seen:
            problems.append(f"line {i}: missing or repeated product_id")
            continue
        seen.add(r["product_id"])
        r["category"] = r["category"].lower()
        r["colour"] = r["colour"].lower()
        r.setdefault("description", "")
        rows.append(r)
    return rows, problems


class StoreTools:
    """The store's own search: exact filters plus keyword ranking, like the starter kit's search.py.
    Every call counts as one search."""
    def __init__(self, rows):
        self.rows = rows
        self.searches = 0

    def search(self, query="", filters=None, k=10):
        self.searches += 1
        f = {key: v for key, v in (filters or {}).items() if v is not None}
        want = {key: str(f[key]).lower() for key in ("category", "colour", "size", "brand") if key in f}
        hits = [p for p in self.rows
                if all(str(p[key]).lower() == v for key, v in want.items())
                and ("max_price" not in f or p["price"] <= f["max_price"])
                and ("min_price" not in f or p["price"] >= f["min_price"])]
        q = set(re.findall(r"[a-z0-9]+", (query or "").lower()))
        if q:
            hits.sort(key=lambda p: -len(q & set(re.findall(r"[a-z0-9]+", f"{p['title']} {p['description']}".lower()))))
        return [dict(p) for p in hits[:k]]

    def record_search(self, n=1):
        self.searches += n


def extra_synonyms(rows):
    cats = {p["category"] for p in rows}
    cols = {p["colour"] for p in rows}
    return {"category": {c: v for c, v in INDIA_SYNONYMS.items() if c in cats},
            "colour": {c: v for c, v in COLOUR_SYNONYMS.items() if c in cols}}


def agent_class(rows, delay=None):
    attrs = {"CATALOGUE": rows, "EXTRA": extra_synonyms(rows)}
    if delay is not None:
        attrs["COMMIT_DELAY"] = delay
    return type("StoreAgent", (Agent,), attrs)


def vocabulary(rows):
    """What the agent will understand for this store, field by field."""
    a = agent_class(rows)(StoreTools(rows))
    by = {}
    for ph, field, value in a.reader.phrases:
        if field == "size_letter":
            continue
        if field == "category" and value not in {p["category"] for p in rows}:
            continue
        if field == "colour" and value not in {p["colour"] for p in rows}:
            continue
        by.setdefault(field, {}).setdefault(value, set()).add(" ".join(ph))
    sizes = sorted({p["size"] for p in rows if p["size"]}, key=lambda s: (not s.isdigit(), int(s) if s.isdigit() else 0, s))
    known_cats = {c for c in by.get("category", {}) if c in CATEGORY_PHRASES or c in INDIA_SYNONYMS}
    return {
        "products": len(rows),
        "categories": [{"value": c, "forms": sorted(v), "count": sum(p["category"] == c for p in rows),
                        "known": c in known_cats} for c, v in sorted(by.get("category", {}).items())],
        "colours": [{"value": c, "forms": sorted(v)} for c, v in sorted(by.get("colour", {}).items())],
        "brands": sorted({p["brand"] for p in rows}),
        "sizes": sizes,
        "price": [min(p["price"] for p in rows), max(p["price"] for p in rows)],
        "phrases": len(a.reader.phrases),
    }


# ------------------------------------------------------------------ 2. generate
NUM = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}
LETTER = {"XS": ["XS", "extra small"], "S": ["S", "small"], "M": ["M", "medium"], "L": ["L", "large"],
          "XL": ["XL", "extra large"], "XXL": ["XXL", "double XL"]}
OPEN = ["I need", "show me", "looking for", "can I get", "do you have", "bhai mujhe", "please find", "I want to buy"]
TAIL = ["for my sister", "for a wedding", "for Diwali", "please", "asap", "thanks", "for my dad", ""]
CORR = ["no wait,", "sorry,", "I mean", "actually,", "on second thought,", "scratch that,"]
HING_OPEN = ["mujhe", "bhaiya ek", "dikhao na", "humko"]
HING_TAIL = ["chahiye", "dikhao", "mil jayega?", "hai kya?"]


def generate(rows, n=150, seed=7):
    rng = random.Random(seed)

    def hits(f):
        return [q for q in rows if all(v is None or (q["price"] <= v if k == "max_price" else q[k] == v) for k, v in f.items())]

    def unique(p):
        base = {"category": p["category"], "colour": p["colour"] or None, "size": p["size"] or None}
        for extra in ([], ["brand"], ["max_price"], ["brand", "max_price"]):
            g = dict(base)
            for e in extra:
                g[e] = p["brand"] if e == "brand" else ((p["price"] // 500) + 1) * 500
            h = hits(g)
            if len(h) == 1 and h[0]["product_id"] == p["product_id"]:
                return g
        return None

    syn = extra_synonyms(rows)

    def cat_word(c):
        forms = CATEGORY_PHRASES.get(c, []) + syn["category"].get(c, []) + [c]
        return rng.choice([f for f in forms if " " not in f or rng.random() < .6] or [c])

    def col_word(c):
        forms = COLOUR_PHRASES.get(c, []) + syn["colour"].get(c, []) + [c]
        return rng.choice(forms[:4])

    def size_word(s):
        if s in LETTER:
            w = rng.choice(LETTER[s])
            return rng.choice([f"size {w}", f"{w} size"]) if len(w) <= 3 else w
        if s.isdigit():
            v = int(s)
            if v >= 26:
                return rng.choice([f"waist {v}", f"size {v}"])
            return rng.choice([f"size {v}", f"UK {v}", f"size {NUM.get(v, v)}", f"{NUM.get(v, v)} number"])
        return f"size {s}"

    def price_word(v):
        forms = [f"under {v}", f"below ₹{v:,}", f"budget {v / 1000:g}k", f"max Rs {v}", f"under {v}/-", f"{v} tak"]
        if v % 1000 == 0 and v // 1000 in NUM:
            forms.append(f"under {NUM[v // 1000]} thousand")
        if v in (1500, 2500, 3500):
            forms.append({1500: "dedh hazaar tak", 2500: "dhai hazaar tak", 3500: "saadhe teen hazaar tak"}[v])
        return rng.choice(forms)

    def phrase(k, p, f):
        if k == "category":
            return cat_word(p["category"])
        if k == "colour":
            return col_word(p["colour"])
        if k == "brand":
            b = p["brand"]
            if rng.random() < .15 and " " not in b and len(b) >= 5:
                b += b[-1]
            return rng.choice([f"from {b}", f"by {b}", b])
        if k == "size":
            return size_word(p["size"])
        return price_word(f["max_price"])

    colours = sorted({p["colour"] for p in rows if p["colour"]})
    brands = sorted({p["brand"] for p in rows})
    out, tries = [], 0
    while len(out) < n and tries < n * 40:
        tries += 1
        p = rng.choice(rows)
        f = unique(p)
        if not f:
            continue
        fields = [k for k, v in f.items() if v is not None]
        rng.shuffle(fields)
        fields.remove("category")
        fields.insert(rng.randint(0, min(1, len(fields))), "category")
        kind = rng.choice(["plain", "plain", "correction", "late_constraint", "code_mixed"])
        parts = [phrase(k, p, f) for k in fields]
        tags = []
        if kind == "correction":
            opts = [k for k in fields if k in ("colour", "brand") or (k == "size" and f["size"] in LETTER)]
            if not opts:
                continue
            k = rng.choice(opts)
            if k == "colour":
                bad = rng.choice([c for c in colours if c != f["colour"]] or [None])
            elif k == "brand":
                bad = "from " + rng.choice([b for b in brands if b != f["brand"]] or [""])
            else:
                bad = "size " + rng.choice([s for s in LETTER if s != f["size"]])
            if not bad:
                continue
            i = fields.index(k)
            parts[i] = f"{bad}, {rng.choice(CORR)} {parts[i]}"
            tags = ["correction"]
        elif kind == "late_constraint" and len(parts) > 2:
            last = parts.pop(rng.randrange(1, len(parts)))
            parts += [rng.choice(["oh and", "also,", "one more thing,"]), last]
            tags = ["late_constraint"]
        if kind == "code_mixed":
            text = " ".join([rng.choice(HING_OPEN)] + parts + [rng.choice(HING_TAIL)])
            tags = ["code_mixed"]
        else:
            text = " ".join([rng.choice(OPEN)] + parts + [rng.choice(TAIL)])
        text = re.sub(r"\s+", " ", text).strip()
        out.append({"id": f"gen-{len(out):04d}", "text": text, "words": text.split(), "target": p["product_id"],
                    "filters": {k: f.get(k) for k in ("category", "colour", "size", "brand", "max_price")},
                    "tags": tags})
    return out


# ------------------------------------------------------------------ 3. certify
def run_store(rows, requests, delay=None):
    """evaluate.run, but on the store's own search. Same scoring function as the organisers'."""
    tools = StoreTools(rows)
    agent = agent_class(rows, delay)(tools)
    results, per_word = [], []
    for req in requests:
        tools.searches = 0
        agent.start(req["id"])
        commits, current, reported = [], None, None
        for t, word in enumerate(req["words"], 1):
            t0 = time.perf_counter()
            out = agent.observe(word)
            per_word.append(time.perf_counter() - t0)
            if not out:
                continue
            if out.get("commit") and out["commit"] != current:
                current = out["commit"]
                commits.append((t, current))
            if out.get("filters") is not None:
                reported = out["filters"]
        final = agent.finish() or current
        results.append(score_one(req, commits, final, tools.searches, reported))
    return results, per_word


def baseline_store(rows, requests):
    """The organisers' baseline idea: wait for the whole request, then one keyword search."""
    tools = StoreTools(rows)
    right = sum(1 for r in requests if (tools.search(r["text"], None, 1) or [{}])[0].get("product_id") == r["target"])
    return right / max(1, len(requests))


def certify(rows, n=150, seed=7):
    t0 = time.perf_counter()
    reqs = generate(rows, n, seed)
    results, per_word = run_store(rows, reqs)
    s = summarise(results)
    tags = {}
    for tag in ("plain", "correction", "late_constraint", "code_mixed"):
        rs = [r for r in results if (tag in r["tags"]) or (tag == "plain" and not r["tags"])]
        if rs:
            ts = summarise(rs)
            tags[tag] = {"n": len(rs), "accuracy": ts["accuracy"], "wrong": ts["wrong_commits"],
                         "early": ts["early_share"], "score": ts["score"]}
    sweep = []
    for d in (0, 1, 2):
        rs, _ = run_store(rows, reqs, delay=d)
        ss = summarise(rs)
        sweep.append({"delay": d, "score": ss["score"], "wrong": ss["wrong_commits"], "early": ss["early_share"]})
    safe = [x for x in sweep if x["wrong"] == 0]
    best = max(safe, key=lambda x: x["score"])["delay"] if safe else None
    fails = [{"text": next(q["text"] for q in reqs if q["id"] == r["id"]), "target": r["target"], "final": r["final"],
              "wrong": r["wrong_commits"], "tags": r["tags"]}
             for r in results if not r["correct"] or r["wrong_commits"]][:12]
    samples = []
    for r in results[:8]:
        q = next(x for x in reqs if x["id"] == r["id"])
        samples.append({"text": q["text"], "tags": q["tags"], "correct": r["correct"],
                        "commit_at": r["commits"][0][0] if r["commits"] else None, "words": r["words"]})
    per_word.sort()
    return {"requests": s["requests"], "score": s["score"], "accuracy": s["accuracy"], "wrong_commits": s["wrong_commits"],
            "early_share": s["early_share"], "baseline_accuracy": baseline_store(rows, reqs), "tags": tags, "sweep": sweep,
            "recommended_delay": best, "certified": bool(safe) and s["wrong_commits"] == 0,
            "fails": fails, "samples": samples, "seconds": round(time.perf_counter() - t0, 2),
            "ms_per_word": round(1000 * sum(per_word) / max(1, len(per_word)), 3)}


if __name__ == "__main__":
    path = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "stores" / "kesar-and-co.csv")
    rows, problems = load_rows(path.read_text(encoding="utf-8"))
    v = vocabulary(rows)
    print(f"{path.name}: {v['products']} products, {len(v['categories'])} categories, {len(v['brands'])} brands,"
          f" {len(v['colours'])} colours, sizes {', '.join(v['sizes'])}, {v['phrases']} phrases")
    for p in problems[:5]:
        print("  problem:", p)
    rep = certify(rows)
    print(json.dumps({k: rep[k] for k in ("requests", "score", "accuracy", "wrong_commits", "early_share",
                                          "baseline_accuracy", "sweep", "recommended_delay", "certified", "seconds")}, indent=1))
    for f in rep["fails"]:
        print("  FAIL", f)
