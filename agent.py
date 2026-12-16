"""Anticipatory shopping agent (Techfest AgentX, Challenge 1).

Reads a request one word at a time, keeps a running reading of the shopper's filters,
pulls the "shelf" (one search per category) as soon as the category is known, narrows
that shelf locally as filters arrive, and commits only when exactly one product is left
AND the request no longer looks like it might change.

Standard library only. Run from the starter kit folder:
    python evaluate.py --agent ../../agent.py
"""
import difflib
import re

from search import load_catalogue

# ---------------------------------------------------------------- vocabulary

CATEGORY_PHRASES = {
    "running shoes": ["running shoes", "running shoe", "runners", "runner", "running sneakers",
                      "jogging shoes", "sports shoes", "sport shoes", "trail shoes", "road shoes"],
    "sneakers": ["sneakers", "sneaker", "casual shoes", "casual shoe", "kicks", "canvas shoes",
                 "lifestyle shoes", "street shoes"],
    "sandals": ["sandals", "sandal", "slides", "slide", "flip flops", "flip flop", "flipflops",
                "slippers", "slipper", "chappal", "chappals", "floaters", "floater", "sliders"],
    "backpacks": ["backpacks", "backpack", "rucksack", "rucksacks", "school bag", "college bag",
                  "laptop bag", "daypack", "bagpack", "bag", "bags"],
    "caps": ["caps", "cap", "baseball cap", "hat", "hats", "topi"],
    "dresses": ["dresses", "dress", "frock", "frocks", "gown", "one piece"],
    "headphones": ["headphones", "headphone", "headset", "headsets", "earphones", "earphone",
                   "earbuds", "over ear", "on ear"],
    "hoodies": ["hoodies", "hoodie", "hoody", "hooded sweatshirt", "hooded sweatshirts",
                "sweatshirt", "sweatshirts", "sweat shirt", "hooded jacket"],
    "jackets": ["jackets", "jacket", "windcheater", "bomber", "puffer", "windbreaker"],
    "jeans": ["jeans", "jean", "denims", "denim", "pair of jeans"],
    "kurtas": ["kurtas", "kurta", "kurti", "kurtis"],
    "shirts": ["shirts", "shirt", "formal shirt", "dress shirt", "button down", "button up"],
    "t-shirts": ["t shirts", "t shirt", "tshirt", "tshirts", "tee", "tees", "tee shirt", "polo",
                 "polo shirt", "polo t shirt", "round neck", "crew neck"],
    "track pants": ["track pants", "track pant", "trackpants", "trackpant", "joggers", "jogger",
                    "sweatpants", "sweat pants", "lowers", "lower", "trackies", "track suit pants"],
    "wallets": ["wallets", "wallet", "purse", "billfold", "card holder"],
    "watches": ["watches", "watch", "wrist watch", "wristwatch", "wrist watches", "ghadi", "ghadi"],
}

COLOUR_PHRASES = {
    "navy": ["navy", "navy blue", "dark blue", "midnight blue", "neevy"],
    "olive": ["olive", "olive green", "army green", "military green"],
    "blue": ["blue", "sky blue", "light blue", "royal blue", "neela", "nila", "neeli", "nili", "neele", "nile", "aasmani"],
    "black": ["black", "jet black", "kaala", "kala", "kaali", "kali", "kaale", "kale", "kaale rang", "kala rang"],
    "white": ["white", "off white", "safed", "safaid", "safed rang", "safeid", "sufaid"],
    "grey": ["grey", "gray", "charcoal", "ash", "slate", "dark grey", "light grey", "dark gray", "light gray"],
    "red": ["red", "crimson", "laal", "lal", "scarlet", "laal rang"],
    "green": ["green", "hara", "hari", "hare", "dark green", "light green", "bottle green"],
    "yellow": ["yellow", "mustard", "peela", "pila", "peeli", "pili", "peele", "pile"],
    "pink": ["pink", "gulabi", "gulaabi", "rose", "baby pink"],
    "brown": ["brown", "bhura", "bhoora", "bhure", "chocolate", "coffee"],
    "maroon": ["maroon", "burgundy", "wine", "mehroon", "maroon red"],
    "beige": ["beige", "cream", "ivory", "off-white beige", "sand"],
    "tan": ["tan", "camel"],
    "gold": ["gold", "golden", "sunehra", "sunehri"],
    "silver": ["silver", "chandi", "steel"],
}

LETTER_SIZES = {
    "xs": "XS", "s": "S", "m": "M", "l": "L", "xl": "XL", "xxl": "XXL", "2xl": "XXL",
    "small": "S", "medium": "M", "large": "L",
    "extra small": "XS", "extra large": "XL", "extra extra large": "XXL", "double xl": "XXL",
    "x small": "XS", "x large": "XL", "xx large": "XXL",
}
SIZE_CUES = {"size", "sized", "uk", "us", "eu", "ind", "waist", "number", "no", "naap"}

ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
        "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
        "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
        "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40, "fourty": 40, "fifty": 50,
        "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
        # Hindi / Hinglish
        "ek": 1, "do": 2, "teen": 3, "char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6,
        "che": 6, "chheh": 6, "saat": 7, "aath": 8, "nau": 9, "das": 10, "gyarah": 11,
        "gyaarah": 11, "barah": 12, "baarah": 12, "terah": 13, "chaudah": 14, "pandrah": 15,
        "pandra": 15, "solah": 16, "satrah": 17, "satra": 17, "atharah": 18, "athara": 18,
        "unnis": 19, "bees": 20, "tees": 30, "chalis": 40, "pachas": 50, "pachaas": 50,
        "dedh": 1.5, "derh": 1.5, "dhai": 2.5, "dhaai": 2.5, "adhai": 2.5, "dhaee": 2.5}
UNITS = {"hundred": 100, "thousand": 1000, "k": 1000, "grand": 1000,
         "sau": 100, "so": 100, "hazaar": 1000, "hazar": 1000, "hajar": 1000, "hajaar": 1000}
HALF_UP = {"saade", "saadhe", "sadhe", "sade"}           # "saadhe teen hazaar" = 3500
NEGATORS = {"not", "except", "without"}                  # Hindi "nahi" comes AFTER the word, see read()
NOT_A_CEILING = {"above", "over", "more", "least", "minimum", "min", "atleast", "upar", "starting"}

# Words that announce a change of mind. If one arrives, any reading so far is suspect.
CORRECTION_CUES = {"no", "wait", "sorry", "actually", "oops", "rather", "instead", "change",
                   "meant", "mean", "scratch", "correction", "make", "nahi", "nahin", "nope",
                   "hmm", "um", "or", "na", "matlab", "balki", "hold", "second", "scrap", "switch",
                   "replace", "prefer", "cancel", "forget", "ignore", "correct", "err", "ugh",
                   "rephrase", "galti", "badal", "badlo", "nai", "swap", "better", "instead"}
# Words that usually lead into another filter or a correction, so they are not a sign of "done".
HOLD_WORDS = {"i", "im", "and", "also", "oh", "plus", "so", "but", "in", "from", "by", "only",
              "size", "sized", "uk", "us", "waist", "the", "a", "an", "that", "it", "its", "one",
              "more", "thing", "colour", "color", "brand", "ek", "aur", "baat", "haan", "ka", "ki",
              "ke", "wala", "wali", "under", "below", "within", "max", "budget", "upto", "up", "to",
              "less", "than", "around", "about", "with", "of", "like", "uh", "er", "ah", "well",
              "should", "must", "be", "make", "sure", "price", "rs", "on", "let", "lets", "just"}


def norm_tokens(words):
    """Split raw words into lowercase tokens; remember each token's raw form and word index."""
    out = []
    for i, w in enumerate(words):
        w2 = w.replace("₹", " rs ").replace("-", " ").replace("/", " ").replace("—", " ")
        w2 = re.sub(r"(?i)\b(uk|us|eu|size|waist)(\d+)\b", r"\1 \2", w2)    # "UK10" -> "UK 10"
        for raw in w2.split():
            low = raw.lower()
            # money like rs.2,000 / 3.7k / 1,500/-
            m = re.match(r"^(?:rs\.?|inr)?(\d[\d,]*(?:\.\d+)?)(k)?[.,!?)]*$", low)
            if m:
                out.append((m.group(1).replace(",", ""), raw, i))
                if m.group(2):
                    out.append(("k", raw, i))
                continue
            tok = re.sub(r"[^a-z0-9']", "", low).replace("'", "")
            if tok in ("rs", "inr", "rupees", "rupee", "bucks"):
                tok = "rs"
            if tok:
                out.append((tok, raw.strip(".,!?;:()\"'"), i))
    return out


def pause_after(words, toks, j):
    """True if token j is the last token of a word that ends in punctuation (a spoken pause)."""
    wi = toks[j][2]
    last_of_word = j + 1 >= len(toks) or toks[j + 1][2] != wi
    return last_of_word and bool(re.search(r"[,.;!?—]$", words[wi]))


class Reader:
    """Turns the words heard so far into filters. Later mentions override earlier ones."""

    def __init__(self, catalogue, extra=None):
        """Builds the vocabulary from the catalogue itself: brands, categories, colours and sizes.
        Words for categories/colours this file does not know yet come from the catalogue values
        (and their singular/plural), plus any `extra` synonyms a store adds: {"field": {value: [forms]}}."""
        extra = extra or {}
        self.brands = {}
        for p in catalogue:
            self.brands[p["brand"].lower()] = p["brand"]
        self.sized = {}
        for p in catalogue:
            self.sized.setdefault(p["category"], set()).add(p["size"])
        self.num_sizes = {p["size"] for p in catalogue if p["size"].isdigit()}
        self.phrases = []            # (token tuple, field, value)
        store_cats = {p["category"] for p in catalogue}
        cat_forms = {c: list(v) for c, v in CATEGORY_PHRASES.items() if c in store_cats}
        col_forms = {c: list(v) for c, v in COLOUR_PHRASES.items()}
        new_cats = [c for c in store_cats if c not in cat_forms]
        heads = {}
        for c in new_cats:
            base = c.lower()
            cat_forms[c] = [base, base[:-1] if base.endswith("s") else base + "s"]
            if " " in base:                       # "nehru jackets": "jacket" alone also means it
                heads.setdefault(base.split()[-1].rstrip("s"), []).append(c)
        taken = {f for forms in cat_forms.values() for f in forms}
        for head, cs in heads.items():
            if len(cs) == 1 and len(head) >= 4 and head not in taken:
                cat_forms[cs[0]] += [head, head + "s"]
        for c in {p["colour"] for p in catalogue if p["colour"]}:
            if c not in col_forms:
                col_forms[c] = [c.lower()]
        # a store's own colour name beats our synonym for it ("ivory" is a colour here, not beige)
        own = {p["colour"].lower() for p in catalogue if p["colour"]}
        for c in col_forms:
            if c not in own:
                col_forms[c] = [f for f in col_forms[c] if f not in own]
        # and a store's own synonyms beat ours ("off white" means ivory in a store that sells ivory)
        for field, table in (("category", cat_forms), ("colour", col_forms)):
            mine = {f: c for c, forms in extra.get(field, {}).items() for f in forms}
            for c in table:
                table[c] = [f for f in table[c] if mine.get(f, c) == c]
            for c, forms in extra.get(field, {}).items():
                table.setdefault(c, []).extend(forms)
        for cat, forms in cat_forms.items():
            for f in forms + [cat]:
                self.phrases.append((tuple(f.replace("-", " ").split()), "category", cat))
        for col, forms in col_forms.items():
            for f in forms:
                self.phrases.append((tuple(f.replace("-", " ").split()), "colour", col))
        for b_low, b in self.brands.items():
            self.phrases.append((tuple(b_low.split()), "brand", b))
        for f, s in LETTER_SIZES.items():
            self.phrases.append((tuple(f.split()), "size_letter", s))
        self.phrases.sort(key=lambda x: -len(x[0]))
        self.brand_tokens = [b for b in self.brands if " " not in b]
        self.vocab = {t for ph, _, _ in self.phrases for t in ph} | set(ONES) | set(UNITS) | HALF_UP | {"rs"}
        self.max_len = max(len(p[0]) for p in self.phrases)

    # numbers -----------------------------------------------------------
    @staticmethod
    def _num_token(t):
        if re.fullmatch(r"\d+(?:\.\d+)?", t):
            return float(t)
        return ONES.get(t)

    def _read_number(self, words, toks, i):
        """Parse a number phrase starting at i. Returns (value, next_index) or None.

        Handles 2000, 2,000, 3.7k, "fifteen hundred", "one thousand one hundred",
        "dhai hazaar", "saadhe teen hazaar", "satrah sau". A spoken pause (comma, full stop)
        ends the phrase, and a digit is never glued to a following number word.
        """
        total, cur, j, half, seen, digit = 0.0, 0.0, i, False, False, False
        while j < len(toks):
            t = toks[j][0]
            if t in HALF_UP and not seen:
                half, j = True, j + 1
                continue
            v = self._num_token(t)
            if v is not None:
                if seen and (digit or t[0].isdigit()):
                    break                        # "4000 das": two separate numbers
                if seen and 20 <= cur < 100 and cur % 10 == 0 and v < 10:
                    cur += v                     # "twenty five"
                elif seen and cur and not (cur >= 100 and v < 100):
                    break                        # "eight six": two separate numbers
                else:
                    cur += v
                seen, digit = True, t[0].isdigit()
                if half:
                    cur += 0.5
                    half = False
            elif seen and t in UNITS:
                u = UNITS[t]
                cur = (cur or 1) * u
                if u >= 1000:
                    total += cur
                    cur = 0.0
                digit = False
            elif seen and t == "and" and j + 1 < len(toks) and self._num_token(toks[j + 1][0]) is not None:
                pass
            else:
                break
            j += 1
            if pause_after(words, toks, j - 1):
                break
        if not seen:
            return None
        return total + cur, j

    # main --------------------------------------------------------------
    def read(self, words, final):
        toks = norm_tokens(words)
        f = {}
        n = len(toks)
        i = 0
        last_word = len(words) - 1
        while i < n:
            tok, raw, wi = toks[i]
            prev = toks[i - 1][0] if i else ""
            prev2 = toks[i - 2][0] if i > 1 else ""
            negated = prev in NEGATORS or (prev == "but" and prev2 in ("anything", "any", "colour", "color", "brand", "one", "else"))

            # a vocabulary phrase that starts with a number word ("one piece") is not a number
            multi = None
            if tok in ONES:
                for ph, field, value in self.phrases:
                    k = len(ph)
                    if k >= 2 and ph[0] == tok and tuple(t[0] for t in toks[i:i + k]) == ph:
                        multi = (k, field, value)
                        break
            if multi:
                k, field, value = multi
                if not negated:
                    f[field] = value
                i += k
                continue

            # number phrases: price or numeric size
            num = self._read_number(words, toks, i)
            if num is not None:
                val, j = num
                touches_end = toks[j - 1][2] == last_word
                is_digit_money = re.fullmatch(r"\d+(?:\.\d+)?", toks[j - 1][0]) and val >= 100
                after_size_cue = prev in SIZE_CUES and val < 20        # "size 8", "UK nine": cannot grow
                complete = (final or not touches_end or bool(is_digit_money) or after_size_cue
                            or pause_after(words, toks, j - 1) or toks[j - 1][0] in ("k", "thousand", "hazaar", "hazar"))
                if complete and val == int(val):
                    val = int(val)
                    nxt = toks[j][0] if j < n else ""
                    if val >= 100:
                        window = [t[0] for t in toks[max(0, i - 3):i]]
                        floor = any(w in NOT_A_CEILING
                                    and not (w == "more" and k and window[k - 1] in ("not", "no"))
                                    and not (w == "more" and k + 1 < len(window) and window[k + 1] == "thing")
                                    for k, w in enumerate(window))
                        if not floor:
                            f["max_price"] = val
                    elif str(val) in self.num_sizes:
                        cued = prev in SIZE_CUES or prev2 in ("size", "uk", "waist") or nxt in SIZE_CUES or nxt == "inch"
                        # "size eight actually six": a bare number right after a change of mind
                        recorrect = "size" in f and (prev in CORRECTION_CUES or prev2 in CORRECTION_CUES)
                        if cued or recorrect:
                            f["size"] = str(val)
                i = j
                continue

            # vocabulary phrases, longest first
            hit = None
            for k in range(min(self.max_len, n - i), 0, -1):
                key = tuple(t[0] for t in toks[i:i + k])
                for ph, field, value in self.phrases:
                    if len(ph) == k and ph == key:
                        hit = (k, field, value)
                        break
                if hit:
                    break
            if hit:
                k, field, value = hit
                end_word = toks[i + k - 1][2]
                # a phrase that ends on the last word may still grow ("navy" -> "navy blue",
                # "extra" -> "extra small"); growing never changes the field except for sizes
                if field == "size_letter":
                    if k == 1 and tok in ("s", "m", "l"):
                        upper = raw in ("S", "M", "L")
                        near_cue = prev in ("size", "sized") or (i + 1 < n and toks[i + 1][0] in ("size", "sized"))
                        if not (upper or near_cue):
                            i += 1
                            continue
                    if tok in ("small", "large") and end_word == last_word and not final:
                        pass   # fine: "extra" would have come first
                    if not negated:
                        f["size"] = value
                elif not negated:
                    f[field] = value
                i += k
                continue
            # misspelt or mis-heard brand ("Pacevoo", "Urbanix")
            if len(tok) >= 5 and tok.isalpha() and not negated:
                close = difflib.get_close_matches(tok, self.brand_tokens, n=1, cutoff=0.8)
                if close:
                    f["brand"] = self.brands[close[0]]
            i += 1

        cat = f.get("category")
        if cat and self.sized.get(cat) == {""}:
            f.pop("size", None)
        if cat and f.get("size") and f["size"] not in self.sized.get(cat, set()):
            f.pop("size", None)
        return f


# ---------------------------------------------------------------- agent

def matches(p, f):
    for k, v in f.items():
        if k == "max_price":
            if p["price"] > v:
                return False
        elif k == "category":
            if p["category"] != v:
                return False
        elif p[k].lower() != str(v).lower():
            return False
    return True


class Agent:
    # tunables
    COMMIT_DELAY = 1          # words to wait after the reading first pins one product
    SEARCH_K = 500            # one search per category returns the whole shelf
    COUNT_FILTER_WORDS = True # a late filter that keeps the same product counts as moving on
    MAX_SEARCHES = 2          # cap on searches while listening (stretch goal: tunable waste limit)
    CATALOGUE = None          # None = the starter-kit catalogue; WalkAhead Studio sets a store's own rows
    EXTRA = None              # a store's own synonyms, see Reader
    BRAND_SHELF = True  # pull the brand's shelf when the brand is heard before the category

    def __init__(self, tools):
        self.tools = tools
        self.reader = Reader(self.CATALOGUE or load_catalogue(), self.EXTRA)   # vocabulary only; products come via search

    def start(self, request_id):
        self.words = []
        self.shelf_key = None
        self.shelf = []
        self.committed = None
        self.pinned = None       # (product_id, filters) first seen unique
        self.pinned_at = None
        self.searches = 0

    def _shelf_for(self, cat, final=False, brand=None):
        """One search per shelf. The shelf is the category, or the brand when the brand is heard
        first ("olive Urbanyx size 6 ..." can pin a product before the category is said). A brand
        shelf already holds every category of that brand, so it is kept when the category arrives.
        While listening we stop at MAX_SEARCHES (a tunable cap on wasted searches); the final
        check against the full request may always search once more."""
        if self.shelf_key and self.shelf_key[0] == "brand" and brand == self.shelf_key[1]:
            return self.shelf
        if cat:
            key, filt = ("category", cat), {"category": cat}
        elif brand and self.BRAND_SHELF:
            key, filt = ("brand", brand), {"brand": brand}
        else:
            return []
        if key != self.shelf_key:
            if self.searches >= self.MAX_SEARCHES and not final:
                return []
            self.shelf = self.tools.search("", filt, k=self.SEARCH_K)
            self.shelf_key = key
            self.searches += 1
        return self.shelf

    def _number_open(self):
        """True if the request ends in a budget that may still grow ("under one thousand" ->
        "under one thousand five hundred"). A number after a size cue ("size nine") is closed."""
        if re.search(r"[,.;!?]$", self.words[-1]):
            return False
        toks = [t for t, _, _ in norm_tokens(self.words[-4:])]
        isnum = lambda t: bool(re.fullmatch(r"\d+(?:\.\d+)?", t)) or t in ONES or t in UNITS or t in HALF_UP or t == "and"
        if not toks or not isnum(toks[-1]):
            return False
        last = toks[-1]
        if re.fullmatch(r"\d+(?:\.\d+)?", last) and float(last) >= 100:
            return False                      # "2000": a written amount is complete
        if last in ("hundred", "sau", "so"):
            return False                      # "fifteen hundred": done (an "and fifty" is rare)
        j = len(toks) - 1
        while j >= 0 and isnum(toks[j]):
            j -= 1
        return not (j >= 0 and toks[j] in SIZE_CUES)

    def observe(self, word):
        self.words.append(word)
        f = self.reader.read(self.words, final=False)
        out = {"filters": dict(f), "confidence": 0.0}
        cat, brand = f.get("category"), f.get("brand")
        if not cat and not (brand and self.BRAND_SHELF):
            self.pinned = None
            return out
        shelf = self._shelf_for(cat, brand=brand)
        left = [p for p in shelf if matches(p, f)]
        if not left and "max_price" in f and self.pinned and self._number_open():
            # a budget still being spoken can read too low for a moment ("under one thousand"
            # before "five hundred"): keep the pin, never commit while the number is open
            g = {k: v for k, v in f.items() if k != "max_price"}
            if any(p["product_id"] == self.pinned[0] and matches(p, g) for p in shelf):
                out["confidence"] = 0.5
                return out
        if len(left) != 1:
            self.pinned = None
            out["confidence"] = 1.0 / len(left) if left else 0.0
            return out
        pid = left[0]["product_id"]
        t = len(self.words)
        if not self.pinned or self.pinned[0] != pid:
            self.pinned, self.pinned_at = (pid, f), t
        conf = self._confidence(t)
        if self._number_open():
            conf = min(conf, 0.75)               # never commit in the middle of a number
        out["confidence"] = conf
        if self.committed is None and conf >= 1.0:
            self.committed = pid
            out["commit"] = pid
        return out

    def _confidence(self, t):
        """How safe it is to show the pinned product now.

        Late constraints cannot hurt (the target fits every filter), only a change of mind can,
        and a change of mind comes right after the shopper's last filter ("size 8, I mean 7").
        So once one product is left we wait until the shopper has clearly moved on: COMMIT_DELAY
        "safe" words (fillers like "for", "please", "need") with no correction cue since the pin.
        A word that names a filter, a connector that announces one ("in", "from", "and", "I"),
        or a word followed by a pause does not count as moving on.
        """
        after = self.words[self.pinned_at:]                     # words heard after the pin
        span = norm_tokens(self.words[self.pinned_at - 1:])     # include the pinning word
        if any(tok in CORRECTION_CUES for tok, _, _ in span):
            return 0.1
        safe = 0
        for w in after:
            toks = [tok for tok, _, _ in norm_tokens([w])]
            if not toks or any(tok in HOLD_WORDS for tok in toks):
                continue
            if not self.COUNT_FILTER_WORDS and any(tok in self.reader.vocab for tok in toks):
                continue
            if re.search(r"[,.;!?—]$", w):
                continue
            safe += 1
        return 0.5 + 0.5 * min(1.0, safe / self.COMMIT_DELAY) if self.COMMIT_DELAY else 1.0

    def finish(self):
        f = self.reader.read(self.words, final=True)
        text = " ".join(self.words)
        cat = f.get("category")
        if cat:
            pool = self._shelf_for(cat, final=True, brand=f.get("brand"))
            for drop in (None, "max_price", "size", "brand", "colour"):
                f.pop(drop, None)
                left = [p for p in pool if matches(p, f)]
                if left:
                    if self.committed and any(p["product_id"] == self.committed for p in left) and len(left) == 1:
                        return self.committed
                    return left[0]["product_id"] if len(left) == 1 else self._rank(left, text)
        hits = self.tools.search(text, {k: v for k, v in f.items() if k != "category"}, k=1)
        return hits[0]["product_id"] if hits else self.committed

    @staticmethod
    def _rank(cands, text):
        q = set(re.findall(r"[a-z0-9]+", text.lower()))
        def score(p):
            words = set(re.findall(r"[a-z0-9]+", f"{p['title']} {p['description']}".lower()))
            return (-len(q & words), p["price"])
        if q & {"cheapest", "cheap", "lowest", "sasta", "sabse", "budget-friendly"}:
            return min(cands, key=lambda p: p["price"])["product_id"]   # "cheapest black watch"
        return sorted(cands, key=score)[0]["product_id"]
