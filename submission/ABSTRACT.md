# WalkAhead: an anticipatory shopping agent that never shows the wrong product

**AgentX, Techfest IIT Bombay 2026–27, Challenge 1: Anticipatory Commerce**

## Problem
Shopping assistants wait for the shopper to finish, then search. A good human assistant is already
walking to the shelf halfway through "black running shoes, size nine, under two thousand…". Guessing
early is easy; guessing early without ever being wrong is the hard part.

## What we built
WalkAhead reads a request one word at a time in three stages:
1. **Reader.** It turns the words so far into filters (category, colour, size, brand, budget). It
   handles synonyms ("runners", "slides", "joggers"), Indian price formats ("3.7k", "₹1,500/-",
   "fifteen hundred"), Hindi–English ("gulabi dress, dhai hazaar tak") and brand typos. The last
   mention wins, so mid-request corrections are handled naturally.
2. **Shelf.** As soon as the category is heard, it runs one search for that category and narrows
   the results locally as filters arrive. That makes exactly one search per request; the baseline
   needs 1.53.
3. **Commit gate.** Our key observation is that a late constraint can never make a pinned product
   wrong, because the target fits every filter. Only a change of mind can, and changes of mind come
   right after the last filter ("size 8, I mean 7"). So the agent commits once exactly one product
   is left and the shopper has visibly moved on, with no correction cue in between. At the end it
   re-checks the full request before answering.

## Results (official evaluate.py)
- **Dev set:** score **45.5** against the baseline's 20.0. Accuracy is **100%** (baseline 52.7%),
  with **0 wrong commits**, **0 wasted searches** and 0.26 ms per word.
- Accuracy is 100% on every tag: plain, corrections, late constraints and Hindi–English.
- **Generalisation:** our own 300-request stress set uses unseen phrasings ("on second thought",
  "2500/-", "UK10", typos). It scores 45.5, with 100% accuracy and 0 wrong commits.

## Innovation
- **A safety rule that explains itself:** the agent only watches for corrections. This took wrong
  commits from 17 to 0 while keeping most of the earliness.
- **Walk-to-the-shelf retrieval:** one category-level search, then local narrowing.
- **Built for Indian shoppers:** Hinglish numbers ("saadhe teen hazaar", "satrah sau"), Hindi
  colours, and post-positive negation ("M size nahi, small").
- **Out-of-distribution testing** with a stress-set generator.

## Impact
WalkAhead shows results while the shopper is still speaking or typing, without ever misleading
them. Every decision traces back to explicit filters, so it can be audited.

## Cost estimate
It makes no model or API calls at run time and needs no GPU. At 0.26 ms per word, one million
requests a day takes about 65 CPU-minutes, which one small VM (about ₹2,500 a month) can serve.
That is about ₹0.0001 per request, with 35% less search load than the baseline. An optional small
LLM fallback for unknown words, run only at the end of a request, would add very little cost.

## Build summary
Python standard library only. The repository holds the agent, a live demo, the stress-set
generator, an architecture note and the dev-set outputs.
