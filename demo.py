"""Live terminal demo: watch the agent read a request word by word.

    python demo.py "black Pacevo running shoes size nine, under four thousand, for my dad"
    python demo.py --dev 12          # replay request #12 from dev.jsonl
    python demo.py                   # type your own requests
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KIT = ROOT / "starter_kit" / "ps1-anticipatory-commerce"
sys.path[:0] = [str(KIT), str(ROOT)]

from evaluate import Tools  # noqa: E402
from agent import Agent, matches  # noqa: E402

G, Y, C, R, B, D, X = "\033[92m", "\033[93m", "\033[96m", "\033[91m", "\033[1m", "\033[2m", "\033[0m"


def show(text, pause):
    tools = Tools()
    agent = Agent(tools)
    agent.start("demo")
    words = text.split()
    committed_at = None
    print(f"\n{B}Shopper:{X} {D}{text}{X}\n")
    for t, w in enumerate(words, 1):
        out = agent.observe(w) or {}
        f = out.get("filters", {})
        left = [p for p in agent.shelf if matches(p, f)] if f.get("category") else []
        reading = "  ".join(f"{k}={v}" for k, v in f.items()) or "-"
        if out.get("commit"):
            committed_at = t
            p = next(p for p in agent.shelf if p["product_id"] == out["commit"])
            state = f"{G}{B}COMMIT {p['product_id']}{X} {G}{p['title']} (size {p['size'] or '-'}, Rs {p['price']}){X}"
        elif agent.committed:
            state = f"{G}showing {agent.committed}{X}"
        elif len(left) == 1:
            state = f"{Y}1 left - waiting to be sure (confidence {out.get('confidence', 0):.2f}){X}"
        elif left:
            state = f"{C}{len(left)} products left on the shelf{X}"
        else:
            state = f"{D}listening{X}"
        print(f"{B}{t:2d}{X} {w:<14} {D}{reading:<62}{X} {state}")
        time.sleep(pause)
    final = agent.finish()
    print(f"\n{B}Final answer:{X} {final}   searches used: {tools.searches}")
    if committed_at:
        print(f"{G}Committed {len(words) - committed_at} words before the shopper finished.{X}")
    return final


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text", nargs="?")
    ap.add_argument("--dev", type=int, help="replay this line of dev.jsonl")
    ap.add_argument("--pause", type=float, default=0.35, help="seconds per word")
    a = ap.parse_args()
    if a.dev is not None:
        req = [json.loads(l) for l in open(KIT / "dev.jsonl", encoding="utf-8")][a.dev]
        final = show(req["text"], a.pause)
        print(f"Correct product: {req['target']}  ->  {G + 'RIGHT' if final == req['target'] else R + 'WRONG'}{X}")
    elif a.text:
        show(a.text, a.pause)
    else:
        while True:
            try:
                text = input(f"\n{B}Type a request (empty to quit):{X} ").strip()
            except EOFError:
                break
            if not text:
                break
            show(text, a.pause)


if __name__ == "__main__":
    main()
