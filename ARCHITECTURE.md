# WalkAhead: architecture note

```
 word ──► Reader ──► filters so far ──► Shelf (1 search per category) ──► local narrowing
                     (+ confidence)                                           │
                                                          1 product left? ────┤
                                                                              ▼
                                         Commit gate: has the shopper moved on? ──► COMMIT
                                                                              │
 end of request ──► Reader(final) ──► re-check the full request against the shelf ──► answer
```

## 1. Reader: words → filters
- **Longest-phrase matching** over a vocabulary of category, colour, size and brand phrases,
  including synonyms ("runners", "slides", "rucksack", "hooded sweatshirt", "joggers", "tee") and
  Hindi words ("laal", "kaala", "gulabi").
- **The last mention wins.** That single rule handles mid-request corrections ("black, no wait,
  white"; "from Zentrail, sorry, from Urbanyx"). "Not X" is ignored as a value.
- **Number reader:** digits, Indian formats (`2,000`, `3.7k`, `₹1,500/-`), English words
  ("one thousand one hundred", "twenty five hundred") and Hindi ("dhai hazaar", "saadhe teen hazaar",
  "satrah sau"). Amounts of 100 or more are the budget, unless they come after "above" or "at
  least". Small numbers count as a size only next to a size cue ("size", "UK", "waist", "number"),
  or straight after a correction of a size ("size eight actually six").
- **Incomplete phrases are held back.** A number at the end of the words heard so far ("under
  two…") is not used until the next word or a pause shows it is complete.
- **Typo-tolerant brands** using `difflib` ("Pacevoo" → Pacevo).
- Sizes are dropped for size-less categories (bags, caps, watches) and checked against the sizes
  the category actually has.

## 2. Shelf: one search, then local narrowing
As soon as a category is heard, the agent runs **one** counted `tools.search` scoped to that
category, the way a sales assistant walks to the right shelf. Every later filter narrows that shelf
locally, so a typical request costs **exactly one search** (the baseline needs 1.53). A
category correction triggers a second search, capped by `MAX_SEARCHES`, which is the tunable
waste limit from the stretch goals.

## 3. Commit gate: when is a guess safe?
The key point: **in this task, late constraints cannot cause a wrong commit, but corrections can.**
The target satisfies every filter, so if the filters so far leave exactly one product, a filter
added later can only confirm it. A wrong commit only happens when the shopper changes their mind
*after* the product is pinned.
On dev, those changes of mind come straight after the shopper's last filter:
"…size 8, *I mean* size 7", "…small. *no, change that* to extra small". So the agent commits once
one product is left **and** the shopper has visibly moved on:
- at least one "moving-on" word since the pin ("for my dad", "please", "need it this week");
- no correction cue since the pin ("no", "wait", "sorry", "actually", "make", "rather", "on second
  thought", "matlab"…);
- connectors that announce more ("and", "in", "from", "I", "size") and words that end in a pause
  do not count as moving on.

The confidence score goes from 0.1 (a correction cue was heard) to 0.5 (one product is pinned) to
1.0 (commit). Sweeping the delay (`tune.py`) gave 43.7 with 17 wrong commits at no delay and 45.5
with **0 wrong commits** with the gate, and the results were the same on both halves of dev.

## 4. Final check
`finish()` re-reads the **whole** request and filters the shelf again. If the commit still matches,
it stands. Otherwise the agent answers with the corrected product. If nothing matches, it relaxes
filters in a fixed order (budget, size, brand, colour). If the category was never understood, it
falls back to a keyword search.

## Cost, latency, scale
- Pure Python and rules, with no model calls at run time: **0.26 ms per word** (p95 0.55 ms) on a laptop CPU.
- 1 search per request, 35% fewer than the baseline.
- 1 million requests a day of about 15 words is about 65 CPU-minutes, so one small VM can serve it.
- **Explainable:** every commit traces back to the filters it was based on, which matters when
  showing a product to a real shopper.

## Limits and next steps
- A word the vocabulary doesn't know can't be read. An LLM fallback (a small local model) could
  handle unknown words at `finish()` only, which keeps the cost close to zero.
- Speech-to-text input for a voice demo; the agent already accepts word-by-word streams.
