"""Build a stress set with wording that is NOT in dev.jsonl, to check the agent generalises.

    python stress.py            -> writes stress.jsonl (same format as dev.jsonl)
    then: cd starter_kit/ps1-anticipatory-commerce
          python evaluate.py --agent ../../agent.py --data ../../stress.jsonl --no-baseline
"""
import csv
import json
import random
from pathlib import Path

KIT = Path(__file__).resolve().parent / "starter_kit" / "ps1-anticipatory-commerce"
rng = random.Random(7)
cat = list(csv.DictReader(open(KIT / "catalogue.csv", encoding="utf-8")))
for p in cat:
    p["price"] = int(p["price"])

CAT_WORDS = {"running shoes": ["running shoes", "runners", "jogging shoes"],
             "sneakers": ["sneakers", "casual shoes", "kicks"],
             "sandals": ["sandals", "slides", "flip flops", "chappals"],
             "backpacks": ["backpack", "rucksack", "laptop bag"],
             "caps": ["cap", "baseball cap"], "dresses": ["dress", "frock"],
             "headphones": ["headphones", "headset"], "hoodies": ["hoodie", "sweatshirt"],
             "jackets": ["jacket", "windcheater"], "jeans": ["jeans", "denims"],
             "kurtas": ["kurta"], "shirts": ["shirt", "formal shirt"],
             "t-shirts": ["tee", "t-shirt", "tshirt"], "track pants": ["joggers", "track pants", "trackpants"],
             "wallets": ["wallet"], "watches": ["watch", "wristwatch"]}
COL_WORDS = {"navy": ["navy", "navy blue", "dark blue"], "grey": ["grey", "gray", "charcoal"],
             "maroon": ["maroon", "burgundy"], "olive": ["olive", "olive green"], "red": ["red", "laal"],
             "black": ["black", "kaala"], "white": ["white", "off-white"], "beige": ["beige", "cream"],
             "gold": ["gold", "golden"], "pink": ["pink"], "blue": ["blue"], "green": ["green"],
             "yellow": ["yellow", "mustard"], "brown": ["brown"], "tan": ["tan"], "silver": ["silver"]}
LETTER = {"XS": ["XS", "extra small"], "S": ["S", "small"], "M": ["M", "medium"], "L": ["L", "large"],
          "XL": ["XL", "extra large"], "XXL": ["XXL", "2XL", "double XL"]}
NUM = {6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven"}


def size_words(p):
    s = p["size"]
    if not s:
        return None
    if s in LETTER:
        w = rng.choice(LETTER[s])
        return rng.choice([f"size {w}", f"{w} size", f"in {w}"]) if len(w) <= 3 else w
    n = int(s)
    if n >= 28:
        return rng.choice([f"waist {n}", f"{n} waist", f"size {n}"])
    return rng.choice([f"size {n}", f"UK {n}", f"size {NUM[n]}", f"UK{n}", f"{NUM[n]} number"])


def price_words(v):
    forms = [f"under {v}", f"below ₹{v:,}", f"budget {v/1000:g}k", f"max Rs {v}", f"under {v}/-",
             f"no more than {v}", f"upto INR {v}", f"within {v} rupees", f"{v} tak", f"below {v/1000:g}k"]
    if v % 1000 == 0 and v <= 9000:
        forms += [f"under {NUM.get(v // 1000, str(v // 1000))} thousand"]
    if v in (1500, 2500, 3500):
        forms += [{1500: "dedh hazaar tak", 2500: "dhai hazaar tak", 3500: "saadhe teen hazaar tak"}[v]]
    return rng.choice(forms)


def unique_filters(p):
    f = {"category": p["category"], "colour": p["colour"], "size": p["size"] or None}
    def hits(f):
        return [q for q in cat if all(f.get(k) is None or (q["price"] <= f[k] if k == "max_price" else q[k] == f[k]) for k in f)]
    for extra in (["brand"], ["max_price"], ["brand", "max_price"]):
        g = dict(f)
        for e in extra:
            g[e] = p["brand"] if e == "brand" else ((p["price"] // 500) + 1) * 500
        h = hits(g)
        if len(h) == 1 and h[0]["product_id"] == p["product_id"]:
            return g
    return None


OPEN = ["could you get me", "I'm hunting for", "need", "pls show", "find me a", "want to buy",
        "searching for", "bhai mujhe", "can I see", "looking to get"]
TAIL = ["for my sister", "for a trip", "for college", "asap", "thanks a lot", "cheers", "if in stock", ""]
CORR = ["on second thought,", "hold on,", "no sorry,", "scratch that,", "actually no,", "I mean", "oops,"]


def phrase(field, p, f):
    if field == "category":
        return rng.choice(CAT_WORDS[p["category"]])
    if field == "colour":
        return rng.choice(COL_WORDS[p["colour"]])
    if field == "brand":
        b = p["brand"]
        if rng.random() < 0.15 and " " not in b:
            b = b + b[-1]                      # a typo
        return rng.choice([f"from {b}", f"by {b}", b, f"{b} brand"])
    if field == "size":
        return size_words(p)
    if field == "max_price":
        return price_words(f["max_price"])


def wrong_value(field, f):
    if field == "colour":
        return rng.choice([c for c in COL_WORDS if c != f["colour"]])
    if field == "size" and f["size"] in LETTER:
        return "size " + rng.choice([s for s in LETTER if s != f["size"]])
    if field == "brand":
        return "from " + rng.choice(sorted({q["brand"] for q in cat} - {f["brand"]}))
    return None


rows = []
while len(rows) < 300:
    p = rng.choice(cat)
    f = unique_filters(p)
    if not f:
        continue
    fields = [k for k, v in f.items() if v is not None]
    rng.shuffle(fields)
    fields.remove("category")
    fields.insert(rng.randint(0, min(1, len(fields))), "category")
    kind = rng.choice(["plain", "plain", "correction", "late_constraint"])
    parts = [phrase(k, p, f) for k in fields]
    tags = []
    if kind == "correction":
        k = rng.choice([x for x in fields if x in ("colour", "size", "brand")])
        bad = wrong_value(k, f)
        if bad is None:
            continue
        i = fields.index(k)
        if rng.random() < 0.5:
            parts[i] = f"{bad}, {rng.choice(CORR)} {parts[i]}"
        else:
            parts = [x for j, x in enumerate(parts) if j != i] + [bad + ".", rng.choice(CORR), parts[i]]
        tags = ["correction"]
    elif kind == "late_constraint" and len(parts) > 2:
        last = parts.pop(rng.randrange(1, len(parts)))
        parts += [rng.choice(["oh and", "also,", "one more thing,", "and it should be"]), last]
        tags = ["late_constraint"]
    text = " ".join([rng.choice(OPEN)] + parts + [rng.choice(TAIL)]).replace("  ", " ").strip()
    full = dict(category=f["category"], colour=f["colour"], size=f.get("size"),
                brand=f.get("brand"), max_price=f.get("max_price"))
    rows.append({"id": f"stress-{len(rows):04d}", "text": text, "words": text.split(),
                 "filters": full, "target": p["product_id"], "earliest": len(text.split()), "tags": tags})

with open(Path(__file__).with_name("stress.jsonl"), "w", encoding="utf-8") as fh:
    for r in rows:
        fh.write(json.dumps(r, ensure_ascii=False) + "\n")
print(len(rows), "requests written to stress.jsonl")
