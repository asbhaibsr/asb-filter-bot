# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🧠 Gaali pakadne ka engine (Hindi, Hinglish, English).
# Ek ek gaali ki lakhon spelling likhne ki jagah, har message ko pehle "saaf" kiya jata hai:
#   • chhote / bade akshar, ajeeb font, Russian jaise dikhne wale akshar → aam akshar
#   • number aur nishan → akshar  (ch0d → chod, $ala → sala, @ → a)
#   • beech ke nishan hatao  (m.c → mc, ch*tiya → chtiya, b-c → bc)
#   • alag alag likhe akshar jodo  (c h u t i y a → chutiya)
#   • lambi kheenchi spelling chhoti  (chuuuutiyaaa → chutiya)
#   • Hinglish ki aawaz ek jaisi  (ee→i, oo→u, w→v, z→j, q→k, ph→f, y→i)
# Phir har shabd ko gaali ki list se milate hain: seedha, shuru me, ya 1-2 akshar ki galti ke saath.
# Aam shabd (chutti, gandi, class, pass…) kabhi gaali nahi maane jate.

import re
import unicodedata

# 3 = bahut gandi (maa-behen, sex), 2 = gaali, 1 = halki (sirf "strict" mode me)
ROOTS = {
    # ── Hinglish ──
    "madarchod": 3, "maderchod": 3, "madarchood": 3, "madarjat": 3, "maadarchod": 3, "mdrchod": 3, "madarchot": 3,
    "behenchod": 3, "bhenchod": 3, "bhanchod": 3, "benchod": 3, "behnchod": 3, "bahenchod": 3, "bhenchood": 3, "bhenchot": 3, "behenchot": 3,
    "bhosdike": 3, "bhosdika": 3, "bhosdiki": 3, "bhosda": 3, "bhosdi": 3, "bhosadi": 3, "bhosadike": 3, "bhosdiwala": 3, "bhosdk": 3, "bsdk": 3,
    "chutiya": 2, "chutiye": 2, "chutiyapa": 2, "chootiya": 2, "chutia": 2, "chut": 0, "chutmarike": 3, "chutad": 2,
    "chodu": 3, "chodne": 3, "chudai": 3, "chudwa": 3, "chudwaa": 3, "chudne": 3, "chudasi": 3, "chudakad": 3, "chodna": 3, "chudi": 0,
    "lund": 3, "lauda": 3, "lawda": 3, "lavda": 3, "lawde": 3, "lavde": 3, "laude": 3, "loda": 3, "lodu": 3, "laudu": 3, "lodue": 3, "lundura": 3, "lundfakir": 3,
    "gand": 0, "gaandu": 3, "gandu": 3, "gandfat": 3, "gaandmara": 3, "gandmara": 3, "gaandfat": 3,
    "randi": 3, "raand": 3, "randwa": 3, "rundi": 3, "randibaaz": 3, "randikhana": 3,
    "harami": 2, "haramzada": 3, "haramzadi": 3, "haramjada": 3, "haramkhor": 2, "haraamkhor": 2,
    "kutiya": 2, "kuttiya": 2, "kutte": 1, "kutta": 1, "kamina": 1, "kamine": 1, "kamini": 1, "saala": 1, "saale": 1, "saali": 1, "sala": 1,
    "chinal": 3, "chhinal": 3, "bhadwa": 3, "bhadwe": 3, "bhadva": 3, "bhadve": 3, "bhadua": 3, "dalla": 2, "dalle": 2,
    "jhaant": 3, "jhant": 3, "jhantu": 3, "jhaatu": 3, "jhatu": 3, "tatte": 3, "tatti": 1, "hijda": 2, "hijra": 2, "chakka": 0,
    "mc": 2, "bc": 2, "bkl": 3, "bkc": 3, "mkc": 3, "tmkc": 3, "mkb": 3, "mkl": 3, "bhenkelode": 3, "bhenkalauda": 3, "maakelode": 3,
    "betichod": 3, "bhaichod": 3, "chodmarike": 3, "gandmaraa": 3, "lundchoos": 3, "suwar": 1, "suar": 1, "kuttekamine": 2,
    # ── English ──
    "fuck": 3, "fucker": 3, "fucking": 3, "fuckin": 3, "fucked": 3, "motherfucker": 3, "mofo": 2, "fck": 3, "fuk": 3, "fuking": 3, "fcuk": 3, "phuck": 3,
    "bitch": 2, "bitches": 2, "biatch": 2, "bastard": 2, "asshole": 3, "arsehole": 3, "dickhead": 3, "dick": 2, "cock": 2, "pussy": 3, "cunt": 3,
    "slut": 3, "whore": 3, "hoe": 1, "bullshit": 1, "shit": 1, "nigger": 3, "nigga": 3, "faggot": 3, "fag": 2, "retard": 1, "porn": 2, "xxx": 2, "nude": 2, "nudes": 2,
    # ── हिंदी ──
    "मादरचोद": 3, "मादरजात": 3, "बहनचोद": 3, "बहेनचोद": 3, "भेनचोद": 3, "भैनचोद": 3, "बेटीचोद": 3, "भोसडी": 3, "भोसडा": 3, "भोसडीके": 3, "भोसडीका": 3,
    "चूतिया": 2, "चुतिया": 2, "चूतिये": 2, "चुतिये": 2, "चूत": 3, "चोदू": 3, "चुदाई": 3, "चोदना": 3, "चुदवा": 3, "लंड": 3, "लन्ड": 3, "लौडा": 3, "लवडा": 3, "लौडे": 3,
    "गांड": 3, "गाण्ड": 3, "गांडू": 3, "गान्डू": 3, "रंडी": 3, "रण्डी": 3, "हरामी": 2, "हरामजादा": 3, "हरामजादी": 3, "हरामखोर": 2, "कुतिया": 2,
    "भडवा": 3, "भडवे": 3, "छिनाल": 3, "झांट": 3, "झाटू": 3, "कमीना": 1, "कमीने": 1, "साला": 1, "साली": 1, "कुत्ता": 1, "कुत्ते": 1, "हिजडा": 2,
}

# Jinme do akshar ka farak matlab badal deta hai (gaand = gaali, gand = gandagi; choot = gaali, chut = chhootna)
RAW = {"gaand": 3, "gaandu": 3, "gaandmara": 3, "choot": 3}

# Ye roots shabd ke shuru / beech me bhi pakde jate hain (terimadarchod, chutiyapanti, bhosdiwale…)
STEM = {"madarchod", "behenchod", "bhenchod", "bhanchod", "benchod", "bhosdike", "bhosdi", "bhosda", "chutiya", "chutiye", "gaandu", "gandu", "lavde", "lawde",
        "lauda", "lawda", "randi", "haramzada", "haramkhor", "motherfucker", "fuck", "fucker", "asshole", "bitch", "chudai", "betichod", "jhantu",
        "मादरचोद", "बहनचोद", "भेनचोद", "भोसडी", "चूतिया", "चुतिया", "गांडू", "हरामजादा", "रंडी"}

# Kai shabd milkar gaali (akele shabd aam hain)
PHRASES = {"maa ki chut": 3, "maa ka bhosda": 3, "maa chudao": 3, "teri maa ki": 3, "teri chut": 3, "chut ke": 3, "chut me": 3, "chut mar": 3, "chut ka": 3, "teri maa ka": 3, "teri behen ki": 3, "teri bhen ki": 3, "maa chod": 3, "maa ki aankh": 2,
           "bhen ke": 3, "behen ke lode": 3, "maa ke lode": 3, "gaand mar": 3, "gand mar": 3, "gaand me": 3, "gand me": 3, "lund le": 3, "mooh me le": 3,
           "son of a bitch": 3, "fuck you": 3, "fuck off": 3, "suck my": 3, "teri ma ki": 3, "teri maa ko": 3, "tere baap ki": 2,
           "तेरी माँ की": 3, "तेरी मां की": 3, "तेरी बहन की": 3, "माँ की चूत": 3, "मां की चूत": 3, "गांड मार": 3}

# Kabhi gaali nahi (aam baat)
SAFE = {"chutti", "chuttiyan", "chutney", "choodi", "chudi", "chudiyan", "choodiyan", "chudiya", "chutki", "chutkule", "chutkula", "gandi", "ganda", "gande", "gandhi", "gandagi", "gandgi", "gandak",
        "class", "classes", "pass", "password", "passed", "glass", "grass", "mass", "bass", "assam", "assistant", "assignment", "asset", "assets", "ask",
        "shitake", "scunthorpe", "cocktail", "cockroach", "peacock", "hancock", "dickens", "chodo", "chod", "chhod", "chhodo", "chodna", "chodunga",
        "lunda", "landa", "lund?", "hoe?", "saal", "salad", "salam", "salaam", "sala?", "kuttan", "kutti?", "bcz", "becoz", "bc?", "mca", "bca", "mcd",
        "madarsa", "madras", "randomly", "random", "randi?", "bhosle", "lodge", "loda?", "gandh", "sugandh", "durgandh", "shampoo", "mcq", "mcqs", "abcd", "doc",
        "pussycat", "dikh", "dikha", "dikhao", "dick?", "hijab", "chakkar", "chaka", "xxxl", "tattoo"}
SAFE = {w for w in SAFE if not w.endswith("?")}
# chodna, chudi, chakka: kai matlab (chhodna, choodi, cricket ka chhakka) → gaali nahi maana
for w in ("chodna", "chudi", "chakka"):
    ROOTS.pop(w, None)

LEET = str.maketrans({"0": "o", "1": "i", "3": "e", "4": "a", "5": "s", "7": "t", "8": "b", "9": "g", "@": "a", "$": "s", "!": "i", "|": "i",
                      "€": "e", "£": "l", "¥": "y", "+": "t", "л": "l", "ı": "i",
                      # Russian / Greek jaise dikhne wale akshar
                      "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "у": "y", "х": "x", "і": "i", "ј": "j", "к": "k", "м": "m", "т": "t", "н": "h", "в": "b",
                      "α": "a", "ε": "e", "ο": "o", "ρ": "p", "τ": "t", "υ": "u", "ι": "i", "κ": "k", "ν": "v"})
ZERO = re.compile("[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]")
DEVA_FIX = str.maketrans({"\u093c": None, "\u0901": "\u0902", "\u0929": "\u0928", "\u0931": "\u0930", "\u0934": "\u0933", "\u095c": "\u0921", "\u095d": "\u0922"})
WORD = re.compile(r"[a-z\u0900-\u097f]+")


def _fold(text, one="i"):
    t = ZERO.sub("", unicodedata.normalize("NFKC", text or "")).lower()
    if one != "i":
        t = t.replace("1", one).replace("|", one).replace("!", one)
    t = "".join(c for c in unicodedata.normalize("NFKD", t) if not unicodedata.combining(c) or "\u0900" <= c <= "\u097f")
    return t.translate(LEET).translate(DEVA_FIX)


def sound(w):
    """Hinglish aawaz ka ek roop: chuuutiyaa / chootiya / chutia → chutia"""
    if not w.isascii():
        return re.sub(r"(.)\1+", r"\1", w)
    for a, b in (("ph", "f"), ("ck", "k"), ("ee", "i"), ("oo", "u"), ("w", "v"), ("z", "j"), ("q", "k"), ("y", "i")):
        w = w.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", w)


def tokens(text, one="i"):
    """Message → saaf shabd. Beech ke nishan hata kar (ch*tiya, m.c) aur alag likhe akshar (c h u t i y a) jod deta hai."""
    words = []
    for piece in _fold(text, one).split():
        parts = WORD.findall(piece)
        if parts:
            words.append("".join(parts))
    out, run = [], []
    for w in words + [""]:
        if len(w) == 1:
            run.append(w)
            continue
        if len(run) >= 2:
            out.append("".join(run))
        else:
            out += run
        run = []
        if w:
            out.append(w)
    return out


def _dist(a, b, k):
    """Levenshtein, k se zyada ho to k+1"""
    if abs(len(a) - len(b)) > k:
        return k + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur, low = [i], i
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
            low = min(low, cur[-1])
        if low > k:
            return k + 1
        prev = cur
    return prev[-1]


class Engine:
    def __init__(self, extra=None, allow=None):
        self.roots = {}
        for w, sev in ROOTS.items():
            self.roots.setdefault(sound(w), max(sev, self.roots.get(sound(w), 0)))
        for w in extra or ():
            w = _fold(w).strip()
            if w:
                self.roots[sound(w.replace(" ", ""))] = max(2, self.roots.get(sound(w.replace(" ", "")), 0))
        self.stems = {sound(w) for w in STEM} | {sound(_fold(w).replace(" ", "")) for w in extra or () if len(w.replace(" ", "")) >= 5}
        self.safe = {sound(w) for w in SAFE} | {sound(_fold(w)) for w in allow or ()}
        self.phrases = {re.sub(r"\s+", " ", _fold(p)): s for p, s in PHRASES.items()}
        self.long = [(r, s) for r, s in self.roots.items() if len(r) >= 5]
        self.raw = {_fold(w): s for w, s in RAW.items()}

    def word(self, w):
        """Ek shabd → (gaali ka root, kitni buri) ya None"""
        k = sound(w)
        if len(k) < 2 or k in self.safe or w in self.safe:
            return None
        raw = re.sub(r"(.)\1\1+", r"\1\1", w)                      # gaaaand → gaand (gand = gandagi, gaali nahi)
        if raw in self.raw:
            return raw, self.raw[raw]
        if k in self.roots and self.roots[k]:
            return k, self.roots[k]
        for st in self.stems:                                   # shuru / beech me (terimadarchod, chutiyapanti)
            if len(st) >= 5 and st in k:
                return st, self.roots.get(st, 2) or 2
        if len(k) >= 5:                                          # 1-2 akshar ki galti (madarchd, bhosdikee, behnchood)
            for r, s in self.long:
                lim = 2 if len(r) >= 9 else 1
                if s and abs(len(r) - len(k)) <= lim and k[0] == r[0] and _dist(k, r, lim) <= lim:
                    return r, s
        return None

    def check(self, text, level=2):
        """Wapas: (gaali hai?, sabse buri kitni, mile shabd). level: 2 = aam, 1 = strict (halki bhi)."""
        hits, worst = [], 0
        words = tokens(text)
        alt = tokens(text, "l") if any(c in (text or "") for c in "1|!") else []
        for w in words + alt:
            got = self.word(w)
            if got:
                hits.append(got[0])
                worst = max(worst, got[1])
        flat = " " + " ".join(words) + " "
        for p, s in self.phrases.items():
            if (" " + p + " ") in flat:
                hits.append(p.replace(" ", ""))
                worst = max(worst, s)
        return worst >= level, worst, hits


DEFAULT = Engine()
_CACHE = {}


def engine_for(extra=(), allow=()):
    if not extra and not allow:
        return DEFAULT
    key = (tuple(sorted(extra)), tuple(sorted(allow)))
    e = _CACHE.get(key)
    if not e:
        if len(_CACHE) > 300:
            _CACHE.clear()
        e = _CACHE[key] = Engine(extra, allow)
    return e
