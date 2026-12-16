"""Builds stores/kesar-and-co.csv: a second, made-up store (Indian ethnic wear) in the starter kit's
column format, to show WalkAhead Studio on a catalogue the agent has never seen.
All brands and products are fictional.    python stores/make_ethnic.py"""
import csv
import random
from pathlib import Path

rng = random.Random(11)
CATS = {
    "sarees":        (["Banarasi Silk", "Chanderi", "Kanjeevaram", "Organza", "Georgette"], None, (1499, 12999)),
    "lehengas":      (["Bridal", "Mirror Work", "Sequin", "Floral"], ["XS", "S", "M", "L", "XL"], (2999, 18999)),
    "sherwanis":     (["Classic", "Jacquard", "Embroidered"], ["S", "M", "L", "XL", "XXL"], (4999, 15999)),
    "kurta sets":    (["Chikankari", "Cotton", "Silk Blend"], ["S", "M", "L", "XL"], (999, 4999)),
    "mojaris":       (["Leather", "Embroidered", "Velvet"], ["6", "7", "8", "9", "10"], (699, 2499)),
    "dupattas":      (["Bandhani", "Phulkari", "Net"], None, (399, 1999)),
    "nehru jackets": (["Linen", "Brocade", "Khadi"], ["S", "M", "L", "XL"], (1299, 3999)),
}
BRANDS = {"sarees": ["Rangrez", "Taana", "Noorani"], "lehengas": ["Banno", "Noorani", "Chandni"],
          "sherwanis": ["Shahi", "Chandni"], "kurta sets": ["Taana", "Rangrez", "Shahi"],
          "mojaris": ["Jootiwala", "Shahi"], "dupattas": ["Rangrez", "Banno"], "nehru jackets": ["Shahi", "Taana"]}
COLOURS = ["maroon", "red", "pink", "gold", "teal", "peach", "magenta", "navy", "green", "ivory", "black", "rust"]

rows, n = [], 1
for cat, (styles, sizes, (lo, hi)) in CATS.items():
    for brand in BRANDS[cat]:
        for style in rng.sample(styles, min(3, len(styles))):
            for colour in rng.sample(COLOURS, 3):
                price = rng.randrange(lo, hi, 100) - 1
                name = cat[:-1].title() if cat.endswith("s") else cat.title()
                title = f"{brand} {style} {name}, {colour.title()}"
                desc = f"{style} {name.lower()} by {brand} in {colour}."
                for size in (sizes or [""]):
                    rows.append({"product_id": f"K{n:04d}", "title": title, "brand": brand, "category": cat,
                                 "colour": colour, "size": size, "price": price, "description": desc})
                    n += 1
out = Path(__file__).with_name("kesar-and-co.csv")
with open(out, "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(len(rows), "products ->", out.name)
