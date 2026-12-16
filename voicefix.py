"""Voice clean-up for spoken requests. Only used on speech input, never on the scored text path.

Speech-to-text does not know a store's product names, so "Kudova" comes back as "cuddle va" and
Hindi comes back in Devanagari. Three small steps fix most of it:

1. hindi_to_latin   Devanagari -> Hinglish in Latin letters ("काली चप्पल" -> "kaali chappal"),
                    with a short list of English shop words written in Devanagari ("साइज़" -> "size").
2. snap             join 1-3 neighbouring words and match them to the store's own vocabulary
                    (brands, category and colour names) by spelling and by sound.
3. pick_best        the browser gives up to 5 guesses; keep the one that hits the most store words.
Standard library only.
"""
import difflib
import re

# ------------------------------------------------------------------ 1. Devanagari -> Latin
V = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ऋ": "ri", "ए": "e", "ऐ": "ai",
     "ओ": "o", "औ": "au", "ऍ": "e", "ऑ": "o"}
M = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri", "े": "e", "ै": "ai", "ो": "o",
     "ौ": "au", "ॅ": "e", "ॉ": "o"}
C = {"क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n", "च": "ch", "छ": "chh", "ज": "j", "झ": "jh",
     "ञ": "n", "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n", "त": "t", "थ": "th", "द": "d",
     "ध": "dh", "न": "n", "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m", "य": "y", "र": "r",
     "ल": "l", "व": "v", "श": "sh", "ष": "sh", "स": "s", "ह": "h", "ळ": "l"}
NUKTA = {"क": "q", "ख": "kh", "ग": "g", "ज": "z", "ड": "d", "ढ": "dh", "फ": "f"}
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")
LOAN = {"साइज़": "size", "साइज": "size", "ब्लैक": "black", "व्हाइट": "white", "ब्लू": "blue", "रेड": "red",
        "ग्रीन": "green", "पिंक": "pink", "ग्रे": "grey", "नेवी": "navy", "ब्राउन": "brown", "गोल्ड": "gold",
        "शूज़": "shoes", "शूज": "shoes", "जूते": "shoes", "रनिंग": "running", "स्नीकर्स": "sneakers",
        "स्नीकर": "sneakers", "स्लाइड्स": "slides", "स्लाइड": "slides", "सैंडल": "sandals", "सैंडल्स": "sandals",
        "ड्रेस": "dress", "टी-शर्ट": "t-shirt", "टीशर्ट": "t-shirt", "शर्ट": "shirt", "जींस": "jeans",
        "बैग": "bag", "बैकपैक": "backpack", "जैकेट": "jacket", "हुडी": "hoodie", "कैप": "cap", "वॉलेट": "wallet",
        "हेडफ़ोन": "headphones", "हेडफोन": "headphones", "वॉच": "watch", "अंडर": "under", "बजट": "budget",
        "रुपये": "rupees", "रुपए": "rupees", "रूपए": "rupees", "ब्रांड": "brand", "नंबर": "number",
        "मीडियम": "medium", "स्मॉल": "small", "लार्ज": "large", "एक्सएल": "XL", "प्लीज़": "please", "प्लीज": "please",
        "यूके": "UK", "मैक्स": "max", "मतलब": "matlab", "नहीं": "nahi", "नही": "nahi", "सॉरी": "sorry",
        "वेट": "wait", "मीन": "mean", "आई": "I", "चाहिए": "chahiye", "मुझे": "mujhe", "लिए": "liye",
        "सौ": "sau", "हज़ार": "hazaar", "हजार": "hazaar", "एक्सएस": "XS", "एक्स": "X", "के": "ke", "की": "ki", "का": "ka", "से": "se", "है": "hai", "में": "mein"}


def _word(w):
    if w in LOAN:
        return LOAN[w]
    out, i = [], 0
    while i < len(w):
        ch = w[i]
        nxt = w[i + 1] if i + 1 < len(w) else ""
        if ch in C:
            base = C[ch]
            if nxt == "़":
                base, i = NUKTA.get(ch, base), i + 1
                nxt = w[i + 1] if i + 1 < len(w) else ""
            if nxt in M:
                out.append(base + M[nxt]); i += 2; continue
            if nxt == "्":
                out.append(base); i += 2; continue
            out.append(base + "a"); i += 1; continue
        if ch in V:
            out.append(V[ch])
        elif ch in "ंँ":
            out.append("n")
        elif ch == "ः":
            out.append("h")
        elif ch not in "़्":
            out.append(ch)
        i += 1
    s = "".join(out)
    if len(s) > 2 and s.endswith("a") and not s.endswith("aa") and re.search(r"[aeiou].*[^aeiou]a$", s):
        s = s[:-1]                                   # schwa deletion: "taka" -> "tak"
    s = re.sub(r"ee$", "i", s)                       # "kaalee" -> "kaali"
    s = re.sub(r"oo$", "u", s)
    s = re.sub(r"([^a])aa$", r"\1a", s)               # "kaalaa" -> "kaala"
    return s


def hindi_to_latin(text):
    if not re.search(r"[ऀ-ॿ]", text):
        return text.translate(DIGITS)
    text = text.translate(DIGITS)

    def one(w):
        m = re.match(r"^(.*?)([,.!?।]*)$", w)
        core, tail = m.group(1), m.group(2).replace("।", ".")
        return (_word(core) if re.search(r"[ऀ-ॿ]", core) else core) + tail
    return " ".join(one(w) for w in text.split())


# ------------------------------------------------------------------ 2. snap to the store's words
NUMBER_WORDS = "zero one two three four five six seven eight nine ten eleven twelve twenty thirty forty fifty hundred thousand ek do teen char chaar paanch chhe saat aath nau das sau hazaar hazar dedh dhai saadhe".split()
COMMON = set("""i im me my we you your need want show find get give looking for in of the a an and or to too
with please size under below max budget rupees rs inr upto up tak se ke ki ka hai mujhe chahiye dikhao bhai
bhaiya mere meri liye aur bhi wala wali hello hi hey can could do have any some one two three four five six
seven eight nine ten eleven hundred thousand k no not wait sorry mean matlab actually nahi haan yes ok okay
it is that this so but just only also more than less colour color brand number uk us black white blue red
green pink grey gray navy brown gold silver small medium large shoes shoe slides sandals dress watch bag cap
running sneakers shirt jeans kurta kurti hoodie jacket wallet headphones mein main mai rang ko par pe ya wale dena dijiye humko hume aap tum kya koi kuch ek do teen char paanch chhe saat aath nau das sau hazaar number naap""".split())


def _key(s):
    """A rough sound key: similar-sounding spellings get the same key ("kudova", "cudova", "koodova")."""
    s = s.lower()
    for a, b in (("ph", "f"), ("ck", "k"), ("q", "k"), ("x", "ks"), ("z", "s"), ("w", "v"), ("ee", "i"),
                 ("oo", "u"), ("ou", "u"), ("y", "i"), ("th", "t"), ("dh", "d"), ("bh", "b"), ("kh", "k"),
                 ("gh", "g"), ("sh", "s")):
        s = s.replace(a, b)
    s = re.sub(r"c(?=[aoukr]|$)", "k", s).replace("c", "s")
    s = re.sub(r"(.)\1+", r"\1", s)
    return s[0] + re.sub(r"[aeiou]", "", s[1:]) if s else s


def vocabulary(reader):
    """The store words worth snapping to: brands (always), plus category/colour phrases that are
    not ordinary English, from the agent's own Reader (which was built from the catalogue)."""
    words = {}
    for b_low, b in reader.brands.items():
        words[b_low.replace(" ", "")] = b
    for ph, field, value in reader.phrases:
        if field in ("category", "colour"):
            w = " ".join(ph)
            if len(w.replace(" ", "")) >= 5 and w not in COMMON:
                words.setdefault(w.replace(" ", ""), w)
    return words


def snap(text, reader):
    """Replace 1-3 neighbouring words that sound like a store word. Returns (text, fixes)."""
    vocab = vocabulary(reader)
    keys = {k: _key(k) for k in vocab}
    # whole words the agent already understands on their own (never merge them into a brand)
    field_words = {ph[0] for ph, field, _ in reader.phrases if len(ph) == 1 and field != "brand"} | set(NUMBER_WORDS)
    toks = text.split()
    out, fixes, i = [], [], 0
    while i < len(toks):
        best = None
        for n in (3, 2, 1):
            win = toks[i:i + n]
            if len(win) < n:
                continue
            raw = re.sub(r"[^a-z]", "", "".join(win).lower())
            if len(raw) < 4 or (n == 1 and (raw in COMMON or raw in vocab)):
                continue
            known = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in win]
            if n > 1 and any(k in field_words or k in COMMON or k.isdigit() for k in known):
                continue
            if n == 1 and (known[0] in field_words or known[0].isdigit()):
                continue
            if n > 1 and all(re.sub(r"[^a-z]", "", w.lower()) in COMMON for w in win):
                continue
            kr = _key(raw)
            for k, target in vocab.items():
                if abs(len(k) - len(raw)) > 3:
                    continue
                rr = difflib.SequenceMatcher(None, raw, k).ratio()
                sc = max(rr, difflib.SequenceMatcher(None, kr, keys[k]).ratio() - .04 if rr >= .5 else 0)
                if sc >= 0.8 and (not best or sc > best[0]):
                    best = (sc, n, target, " ".join(win))
            if best and best[1] == n:
                break
        if best:
            sc, n, target, heard = best
            tail = re.search(r"[,.!?]+$", toks[i + n - 1])
            out.append(target + (tail.group(0) if tail else ""))
            fixes.append({"heard": heard, "as": target})
            i += n
        else:
            out.append(toks[i])
            i += 1
    return " ".join(out), fixes


def hits(text, reader):
    """How many store words a guess contains (used to choose between speech guesses)."""
    f = reader.read(text.split(), final=True)
    return len(f) * 2 + sum(1 for w in text.lower().split() if w.strip(",.") in reader.vocab)


def clean(text, reader):
    latin = hindi_to_latin(text)
    snapped, fixes = snap(latin, reader)
    return snapped, ([{"heard": text, "as": latin}] if latin != text else []) + fixes


def pick_best(alts, reader):
    """Choose the speech guess that the store understands best; ties keep the engine's own order."""
    scored = []
    for i, a in enumerate(a for a in alts if a.strip()):
        c, fx = clean(a, reader)
        scored.append((hits(c, reader), -i, a, c, fx))
    if not scored:
        return {"raw": "", "text": "", "fixes": []}
    scored.sort(reverse=True)
    _, _, raw, c, fx = scored[0]
    return {"raw": raw, "text": c, "fixes": fx, "scores": [s[0] for s in scored]}
