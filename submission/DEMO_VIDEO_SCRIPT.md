# 3-minute demo video: script

## Before you record (2 minutes)
1. Open PowerShell and run:
   ```
   cd "C:\Ojas Data\Claude\agentx"
   python web_demo.py
   ```
2. Open **http://localhost:8765** in Chrome or Edge. Press `F11` for full screen.
3. Start screen recording with `Win + Alt + R` (Xbox Game Bar), or use OBS or Loom.
   Press `Win + Alt + R` again to stop. The video is saved in `Videos\Captures`.

Read the *italic* lines aloud. **Bold** lines are what you click.

---

### 0:00–0:20 · The idea (top of the page)
*"Hi, we're team ___ and this is WalkAhead, our entry for AgentX Challenge 1. Normal shopping
assistants wait for you to finish, then search. A good shopkeeper is already walking to the shelf
while you're still talking. WalkAhead does the same: it finds your product before you finish
speaking, and it never shows you a wrong one."*

### 0:20–0:55 · Example 1: a normal request
**Scroll to the demo. Click "Normal request".**

*"Each word arrives one at a time, just like a real shopper. In box 2 you can see what the agent has
understood so far: colour olive, brand Urbanyx. When it hears 'sandals', it does one search and
pulls the sandals shelf. Box 3 shows the products left on that shelf. With size six, only one is
left. It waits one word to make sure the shopper isn't changing their mind, then shows the product,
six words before the shopper finished, using one search in total."*

### 0:55–1:35 · Example 2: the shopper changes their mind (most important)
**Click "Shopper changes mind".**

*"This is the hard case. At 'size 8' only one product is left, so a greedy agent would show it, and it
would be wrong. Watch box 4: the agent hears 'I mean' and turns red, 'Hold on'. It doesn't show
anything. Then the size changes from 8 to 7, and it shows the right product. Our key idea: a detail
added later can never make the product wrong. Only a change of mind can, so that's all we watch for.
That's why we have zero wrong products."*

### 1:35–1:55 · Example 3: Hinglish
**Click "Hinglish".**

*"It understands Hinglish too. 'Gulabi' is pink, and 'saadhe teen hazaar tak' means up to 3,500 rupees.
It found the product four words early."*

*(Optional, if you have time: click "Brand typo". It still works when the brand is misspelt.)*

### 1:55–2:35 · Results
**Scroll down to "Results on the official scorer".**

*"On the official scoring script with the 300 practice requests, we score 45.5 against the baseline's
20. We get the right product 100% of the time against 53%, show zero wrong products, and use exactly
one search per request. Every request type is at 100%: normal, changes of mind, late details and
Hinglish. The hidden test set will use new wording, so we also built our own test set with phrases
the agent had never seen, and it still scores 45.5 with zero wrong products."*

### 2:35–3:00 · Cost and close
**Scroll back up to the top.**

*"It's pure Python with no AI API and no GPU. Each word takes a quarter of a millisecond, so one
small server can handle a million requests a day for about one hundredth of a paisa each. Next we
want to add voice input. Thank you!"*

---
**If you go over 3:00:** cut example 3. Keep example 2, because the judges score robustness directly.

**Backup option** if the browser demo doesn't open: run `python demo.py --dev 12` in the terminal.
