# WalkAhead: an anticipatory shopping agent

Techfest IIT Bombay 2026–27 · AgentX · **Challenge 1: Anticipatory Commerce**

A good sales assistant starts walking to the shelf halfway through *"black running shoes, size nine,
under two thousand…"*. WalkAhead does the same: it reads a request one word at a time, keeps a running
reading of the shopper's filters, pulls the right shelf with a single search, and shows the product
as soon as it is safe to, without ever showing the wrong one.

## Finals (16 Dec 2026): what is new

**Live:** https://walkaheadai.vercel.app · jury bench `/demo` · Studio `/studio` · store console `/console` · caller `/call` · deck `/deck` · FAQ `/faq`

| | |
|---|---|
| Official scorer, dev set | **45.4** (baseline 20.0), accuracy 1.000, **0 wrong commits**, 1.03 searches/request, 0.31 ms/word |
| Our stress set (new wording) | 45.6, accuracy 1.000, 0 wrong |
| Studio, 1,600 generated requests, 2 stores × 4 seeds | accuracy 1.000, 0 wrong at wait 1 (wait 0: 2–10 wrong every time) |

- `studio.py`: **WalkAhead Studio** turns any catalogue into a checked agent: builds the vocabulary from the store's own rows, writes tests from its products, scores them with the organisers' `score_one`, certifies only at 0 wrong. `python studio.py stores/kesar-and-co.csv`.
- `stores/kesar-and-co.csv`: a fictional second store (540 ethnic-wear products) the agent never saw while being built.
- `agent.py`: brand-first shelf, open-budget guard, Hindi colour forms, "any colour but X", "cheapest", "one piece", vocabulary built from any catalogue (store synonyms win). Round-1 agent kept as `agent_r1.py`.
- `voicefix.py`: speech clean-up, used only for voice input: Devanagari → Hinglish, snapping misheard brand names to the catalogue ("cuddle va" → Kudova), and picking the best of the browser's speech guesses.
- `web_demo.py`: the server for the site, the live API (`/api/trace`, `/api/bench`, `/api/studio`, `/api/voice`) and live call rooms.

## Results on the public dev set (`dev.jsonl`, 300 requests)

| | Baseline | **WalkAhead** |
|---|---|---|
| Score | 20.0 | **45.5** |
| Accuracy | 0.527 | **1.000** |
| Wrong commits | 0 | **0** |
| Earliness (share of request still to come) | 0.0% | **9.2%** (best possible 16.3%) |
| Searches per request | 1.53 | **1.00** (zero wasted) |
| Latency | – | **0.26 ms per word**, CPU only |

| Tag | n | Accuracy | Wrong commits | Score |
|---|---|---|---|---|
| plain | 177 | 1.000 | 0 | 46.2 |
| correction | 55 | 1.000 | 0 | 44.8 |
| late_constraint | 50 | 1.000 | 0 | 43.3 |
| code_mixed (Hindi–English) | 25 | 1.000 | 0 | 47.0 |

The hidden test set uses wording that isn't in `dev.jsonl`, so we also built our own **stress
set** (`stress.py`). It contains 300 requests with new phrasings: typos in brand names, "on second
thought", "₹2.5k", "2500/-", "UK10", "dhai hazaar tak", "frock", "kicks" and more. The agent scores
**45.5** on it, with accuracy 1.000 and 0 wrong commits. A second stress set built with a different
random seed scores 45.7, also with 0 wrong commits.

Full per-request logs: [`outputs/dev_results.jsonl`](outputs/dev_results.jsonl) and
[`outputs/stress_results.jsonl`](outputs/stress_results.jsonl). The printed summaries are in
`outputs/*_score.txt`.

## Run it

Python 3.9+ and the standard library only. Nothing to install, and no API keys.

**Live demo:** https://walkahead.vercel.app. To run it locally, run `python web_demo.py` and open http://localhost:8765. The page runs the real
agent and shows, word by word, what it understood, how many products are left, and when it decides
to show one.

```
cd starter_kit/ps1-anticipatory-commerce
python evaluate.py --agent ../../agent.py                       # official scorer on dev.jsonl
python evaluate.py --agent ../../agent.py --log ../../outputs/dev_results.jsonl
python evaluate.py --agent ../../agent.py --data ../../stress.jsonl --no-baseline

cd ../..
python demo.py --dev 12                                          # watch one dev request live
python demo.py "mujhe gulabi Mehrin dress XS saadhe teen hazaar tak chahiye"
python demo.py                                                   # type your own requests
python stress.py                                                 # rebuild the stress set
python tune.py 0 1 2                                             # sweep the commit delay
```

## Files

| File | What it is |
|---|---|
| `agent.py` | The agent: `Reader` (words → filters) and `Agent` (shelf, pin, commit, final check) |
| `web_demo.py`, `web/index.html` | Visual web demo running the real agent (http://localhost:8765) |
| `demo.py` | The same demo in the terminal |
| `docs/` | Source pages for the abstract and architecture-note PDFs |
| `stress.py` / `stress.jsonl` | Our own out-of-distribution test set |
| `tune.py` | Sweeps the commit delay and reports score on each half of dev, to check for overfitting |
| `ARCHITECTURE.md` | One-page architecture note |
| `outputs/` | Scorer outputs on the public dev set and the stress set |
| `starter_kit/` | The organisers' kit, unchanged (`catalogue.csv`, `search.py`, `dev.jsonl`, `evaluate.py`) |

At run time the agent never reads `dev.jsonl` or any test data. It reads `catalogue.csv` once to
learn its vocabulary (brand names, which categories have sizes) and looks up every product through
the counted `tools.search`.
