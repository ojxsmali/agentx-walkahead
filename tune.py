"""Sweep the commit delay on dev.jsonl and print score / wrong commits / earliness.

    python tune.py            (run from this folder)
"""
import json
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent / "starter_kit" / "ps1-anticipatory-commerce"
sys.path.insert(0, str(KIT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from evaluate import run, summarise  # noqa: E402
from agent import Agent  # noqa: E402

reqs = [json.loads(l) for l in open(KIT / "dev.jsonl", encoding="utf-8")]
halves = {"all": reqs, "first150": reqs[:150], "last150": reqs[150:]}

for delay in [int(a) for a in sys.argv[1:]] or [0, 1, 2, 3, 99]:
    cls = type("A", (Agent,), {"COMMIT_DELAY": delay})
    row = []
    for name, rs in halves.items():
        s = summarise(run(cls, rs)[0])
        row.append(f"{name}: score {s['score']:5.1f} acc {s['accuracy']:.3f} wrong {s['wrong_commits']:2d} early {s['early_share']:.1%}")
    print(f"delay {delay:2d} | " + " | ".join(row))
