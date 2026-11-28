# 3-minute demo video: script

**Record your screen** with OBS, Xbox Game Bar (`Win + Alt + R`) or Loom. Use a terminal with a
large font. Speak the lines in *italics*; the `code` lines are what you type.

Before recording, open a terminal and run:
```
cd "C:\Ojas Data\Claude\agentx"
$env:PYTHONIOENCODING="utf-8"
```

---

### 0:00–0:20 · The problem (show README.md or a title slide)
*"Hi, we're team ___ and this is WalkAhead, our entry for AgentX Challenge 1. Shopping assistants
wait for you to finish typing, then search. A good shopkeeper is already walking to the shelf
halfway through your sentence. WalkAhead does that, and it never shows you the wrong product."*

### 0:20–0:55 · Live demo 1: a normal request
`python demo.py "hey, do you have any olive Urbanyx sandals size six, for under Rs. 900 for my brother"`

*"Each line is one word arriving. Here are the filters it has understood so far. As soon as it hears
'sandals' it walks to the sandals shelf with one search. Every filter after that narrows the shelf
locally. At 'six' only one product is left. It waits one word to make sure the shopper has moved on,
then commits, six words before the shopper finished. It used one search in total."*

### 0:55–1:30 · Live demo 2: a correction (robustness)
`python demo.py "I need Kudova slides in black, budget eight hundred, size 8, I mean size 7 for my brother"`

*"This is the hard case. At 'size 8' one product is left, so a greedy agent would commit, and it
would be wrong. WalkAhead sees 'I mean', a correction cue, and holds back. It switches to size 7 and
commits that, still two words early and with no wrong commit. Our key observation is that late constraints can never make a
pinned product wrong, only changes of mind can. So we only need to watch for those."*

### 1:30–1:55 · Live demo 3: Hindi–English
`python demo.py "mujhe gulabi Mehrin dress XS saadhe teen hazaar tak chahiye"`

*"It handles Hinglish too: 'gulabi' is pink, and 'saadhe teen hazaar tak' means up to 3,500 rupees.
It commits four words early."*

### 1:55–2:35 · The official score
```
cd starter_kit\ps1-anticipatory-commerce
python evaluate.py --agent ../../agent.py
```
*"On the official scorer with the 300 dev requests, we score 45.5 against the baseline's 20. That's
100% accuracy against 53%, zero wrong commits, and exactly one search per request. Every tag is at
100%: corrections, late constraints and Hindi. Because the hidden set uses new wording, we built our
own stress set with phrasings it has never seen, and it holds at 45.5 with zero wrong commits."*

### 2:35–3:00 · Cost and close (show ARCHITECTURE.md)
*"It's pure Python with no API calls, at a quarter of a millisecond per word, so one small server
can handle a million requests a day for about one hundredth of a paisa each. Next we'd add voice
input and a small LLM fallback for unknown words. Thank you!"*

---
Tip: if you go over 3:00, cut demo 3 and keep the correction demo. Robustness is judged directly.
