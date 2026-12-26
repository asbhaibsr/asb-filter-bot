# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# File ke naam aur user ki search ko samajhna: title, saal, quality, bhasha, season/episode,
# aur galat spelling ko sahi karna. Is file me Telegram / database ka kuch nahi hai.

import difflib
import hashlib
import html
import re

LANGS = {
    "hindi": "Hindi", "hin": "Hindi", "hind": "Hindi", "english": "English", "eng": "English",
    "tamil": "Tamil", "tam": "Tamil", "telugu": "Telugu", "tel": "Telugu", "malayalam": "Malayalam", "mal": "Malayalam",
    "kannada": "Kannada", "kan": "Kannada", "bengali": "Bengali", "bangla": "Bengali", "ben": "Bengali",
    "marathi": "Marathi", "mar": "Marathi", "punjabi": "Punjabi", "pun": "Punjabi", "gujarati": "Gujarati", "guj": "Gujarati",
    "bhojpuri": "Bhojpuri", "bhoj": "Bhojpuri", "urdu": "Urdu", "korean": "Korean", "kor": "Korean",
    "japanese": "Japanese", "jap": "Japanese", "jpn": "Japanese", "chinese": "Chinese", "spanish": "Spanish",
    "dual": "Dual Audio", "multi": "Multi Audio",
}
# ye chhote code sirf file ke naam me bhasha maane jate hain, search me nahi ("mar", "ben" naam bhi ho sakte hain)
SHORT_LANGS = {"hin", "eng", "tam", "tel", "mal", "kan", "ben", "mar", "pun", "guj", "kor", "jap", "jpn", "bhoj", "hind"}

QUALITY_ORDER = ["2160p", "1440p", "1080p", "720p", "540p", "480p", "360p", "240p", "144p"]
QUALITY_ALIAS = {"4k": "2160p", "uhd": "2160p", "2k": "1440p", "fhd": "1080p"}

# title inme se kisi par aakar khatam ho jata hai
TAGS = set("""x264 x265 h264 h265 hevc avc av1 10bit 8bit hdr hdr10 web webdl webrip dl bluray blu brrip bdrip bdremux remux hdrip
hdtv dvdrip dvdscr dvd predvd predvdrip camrip hdcam cam hdts hdtc hq hd esub esubs msub sub subs subbed dubbed dub org aac aac2 ac3 dd ddp ddp5 dd5
dts atmos mkv mp4 avi mov webm m4v nf amzn hmax dsnp zee5 sonyliv jhs hs hotstar netflix untouched uncut unrated extended proper repack
combined complete audio line clean rip true v2 v3 zip rar pdf""".split())
JUNK = {"mkv", "mp4", "avi", "mov", "webm", "m4v", "the", "a", "an", "of", "and", "ka", "ki", "ke", "to", "in"}

# search me ye shabd bekaar hain
STOP = set("""movie movies film films picture web series webseries show serial please pls plz bhai bhaiya bro sir admin yaar dost
chahiye chaiye chahie chiye chahye bhejo bhej send dedo dena do de link links file files download downlod full hd new naya nayi latest mil milegi milega
hai h kya koi mujhe muje mujh ko me mein mai main want need find search dhundo dhoondo karo kar dubbed quality print the a an of and ka ki ke to in part all""".split())
CHAT = set("""hi hii hiii hello helo hey hlo hlw salam assalamualaikum walaikum namaste good morning night evening gm gn ok okay okk k
thanks thank thanku thankyou shukriya tnx ty nice wow lol haha hahaha kaise kaisa ho hu hun hoon kon kaun kahan kab kyu kyun aap tum mera meri mere tera
nahi nhi na han haan ha yes no bye brother bhaijan acha accha achha theek thik sahi good bad mast bilkul abhi aaj kal""".split())

_SPLIT = re.compile(r"[^\w]+", re.UNICODE)
_URL = re.compile(r"(https?://\S+|www\.\S+|t\.me/\S+|\b[\w-]+\.(?:com|in|net|org|xyz|me|site|lol|vip|pro)\b)", re.I)
_AT = re.compile(r"@\w+")
_EXT = re.compile(r"\.(mkv|mp4|avi|mov|webm|m4v|ts|flv|zip|rar|pdf|mp3|m4a|srt|apk)$", re.I)
_SE = re.compile(r"\bs(?:eason)?\s*0*(\d{1,2})\s*[\s._-]*e(?:p|pisode|pisodes)?\s*0*(\d{1,4})\b", re.I)
_S = re.compile(r"\b(?:s|season|seasons)\s*0*(\d{1,2})\b", re.I)
_E = re.compile(r"\b(?:e|ep|episode|episodes)\s*0*(\d{1,4})\b", re.I)
_YEAR = re.compile(r"\b(19[3-9]\d|20[0-4]\d)\b")
_Q = re.compile(r"\b(2160|1440|1080|720|540|480|360|240|144)\s*p?\b|\b(4k|2k|uhd|fhd)\b", re.I)


def clean_name(name):
    """User ko dikhane wala saaf naam: @username, link aur underscore hata kar."""
    s = html.unescape(str(name or ""))
    s = _URL.sub(" ", _AT.sub(" ", s))
    m = _EXT.search(s.strip())
    ext = m.group(0) if m else ""
    if ext:
        s = s.strip()[:-len(ext)]
    s = re.sub(r"[\[\](){}|~*`<>]", " ", s)
    s = re.sub(r"[._+]+", " ", s)
    s = re.sub(r"\s+-+\s+|^\s*-+|-+\s*$", " ", s)
    s = " ".join(s.split())
    return (s + ext.lower()) if s else ""


def _scan(s, short_lang=True):
    """Naam me se saal, quality, bhasha, season, episode nikalo. Wapas: info, bacha hua text."""
    info = {"y": None, "q": None, "l": [], "s": None, "e": None}
    cut = len(s)
    m = _SE.search(s)
    if m:
        info["s"], info["e"] = int(m.group(1)), int(m.group(2))
        cut = min(cut, m.start())
    else:
        m = _S.search(s)
        if m:
            info["s"] = int(m.group(1))
            cut = min(cut, m.start())
        m = _E.search(s)
        if m:
            info["e"] = int(m.group(1))
            cut = min(cut, m.start())
    years = [m for m in _YEAR.finditer(s) if m.start() > 0] or list(_YEAR.finditer(s))
    if years:
        info["y"] = int(years[-1].group(1))
        if years[-1].start() > 0:
            cut = min(cut, years[-1].start())
    m = _Q.search(s)
    if m:
        info["q"] = (m.group(1) + "p") if m.group(1) else QUALITY_ALIAS[m.group(2).lower()]
        if m.start() > 0:
            cut = min(cut, m.start())
    for m in re.finditer(r"\w+", s):
        w = m.group(0).lower()
        if w in LANGS and (short_lang or w not in SHORT_LANGS):
            if LANGS[w] not in info["l"]:
                info["l"].append(LANGS[w])
    return info, cut


def words(s):
    return [w for w in _SPLIT.split(re.sub(r"['’`]", "", str(s or "").lower()).replace("_", " ")) if w]


def parse_file(name, caption=""):
    """File ka naam → {name, ti, y, q, l, s, e, t}. t = search ke shabd."""
    show = clean_name(name)
    if len(words(show)) < 1 or re.fullmatch(r"(video|document|file|vid|movie)?[\s\d_-]*(\.\w+)?", show, re.I):
        first = next((x for x in str(caption or "").splitlines() if words(clean_name(x))), "")
        show = clean_name(re.sub(r"<[^>]+>", "", first)) or show or "File"
    show = show[:180]
    base = _EXT.sub("", show)
    info, cut = _scan(base)
    if not info["l"] and caption:                       # bhasha naam me na ho to caption se
        cap, _ = _scan(clean_name(re.sub(r"<[^>]+>", " ", str(caption)))[:400], short_lang=False)
        info["l"] = cap["l"][:4]
        info["q"] = info["q"] or cap["q"]
    title = []
    for w in words(base[:cut]):
        if w in TAGS and title:
            break
        title.append(w)
    if not title:
        title = [w for w in words(base) if w not in TAGS] or words(base)
    toks = []
    for w in title + words(base):
        if w not in JUNK and w not in toks:
            toks.append(w)
    if not toks:
        toks = title[:]
    # "kal ki" / "kalki" dono se mile
    for a, b in zip(title, title[1:]):
        j = a + b
        if 4 <= len(j) <= 18 and j not in toks:
            toks.append(j)
    info.update(name=show, ti=" ".join(title)[:90], t=toks[:40])
    return info


def file_key(name, size):
    """Naam + size se pakki chhoti ID (dobara upload ho to bhi wahi)."""
    return hashlib.sha1((" ".join(words(name)) + "|" + str(int(size or 0))).encode()).hexdigest()[:12]


def parse_query(text):
    """User ki search → {w: title ke shabd, y, q, l, s, e, chat: baat-cheet hai kya}"""
    s = clean_name(text)
    s = re.sub(r"[^\w\s]", " ", s)
    info, _ = _scan(s, short_lang=False)
    raw = words(s)
    rest = _Q.sub(" ", _SE.sub(" ", s))
    if info["s"] is not None:
        rest = _S.sub(" ", rest)
    if info["e"] is not None:
        rest = _E.sub(" ", rest)
    ws = words(rest)
    if info["y"]:
        others = [w for w in ws if w != str(info["y"])]
        if [w for w in others if w not in STOP]:
            ws = others
        else:
            info["y"] = None                            # "1920", "2012" khud movie ka naam hai
    lang_words = [w for w in ws if w in LANGS and w not in SHORT_LANGS]
    core = [w for w in ws if w not in STOP and w not in lang_words]
    if not core and lang_words and not [w for w in ws if w in STOP]:
        core, info["l"] = lang_words, []                # "Hindi Medium" jaisa kuch bacha hi na ho
    if not core:
        core = [w for w in ws if w not in lang_words and w not in {"movie", "movies", "film", "series", "web", "please", "bhai", "chahiye", "h", "hai", "send", "link", "file", "the", "a"}]
    info["w"] = list(dict.fromkeys(core))[:8]
    info["chat"] = bool(raw) and all(w in CHAT or w in STOP for w in raw)
    info["asked"] = any(w in ("movie", "movies", "film", "series", "webseries", "chahiye", "download", "bhejo") for w in raw) or bool(info["y"] or info["s"] or info["q"])
    return info


# ───────────── galat spelling ─────────────
def sound(w):
    """Hinglish ka 'awaaz' code: pushpaa/pushpa, jawaan/jawan, bhulaiya/bhulaiyaa sab ek jaise."""
    w = w.lower()
    for a, b in (("ph", "f"), ("ck", "k"), ("q", "k"), ("w", "v"), ("z", "j"), ("x", "ks"), ("ee", "i"), ("oo", "u"),
                 ("ou", "u"), ("ai", "e"), ("ay", "e"), ("ei", "e"), ("y", "i"), ("c", "k")):
        w = w.replace(a, b)
    w = re.sub(r"(.)\1+", r"\1", w)
    w = re.sub(r"(?<=[bcdgjkpt])h", "", w)
    return w[:1] + re.sub(r"[aeiou]+$", "", w[1:]) if len(w) > 3 else w


class Vocab:
    """Database me jitne shabd hain unki list, spelling sudharne ke liye."""

    def __init__(self):
        self.count = {}
        self.by_sound = {}
        self.by_first = {}

    def add(self, w, n=1):
        if not w or len(w) > 24:
            return
        if w in self.count:
            self.count[w] += n
            return
        self.count[w] = n
        self.by_sound.setdefault(sound(w), []).append(w)
        self.by_first.setdefault(w[0], []).append(w)

    def fix(self, w):
        """w ke sabse kareeb wala asli shabd, ya None."""
        if w in self.count:
            return w
        if w.isdigit() or len(w) < 3:
            return None
        near = self.by_sound.get(sound(w))
        if near:
            return max(near, key=lambda x: (difflib.SequenceMatcher(None, w, x).ratio(), self.count[x]))
        starts = [x for x in self.by_first.get(w[0], ()) if len(w) >= 4 and x.startswith(w)]
        if starts:
            return max(starts, key=lambda x: (self.count[x], -len(x)))
        pool = [x for x in self.by_first.get(w[0], ()) if abs(len(x) - len(w)) <= 2 and not x.isdigit()]
        got = difflib.get_close_matches(w, pool, n=3, cutoff=0.74)
        if got:
            return max(got, key=lambda x: (round(difflib.SequenceMatcher(None, w, x).ratio(), 1), self.count[x]))
        return None

    def repair(self, ws):
        """Poori search ke shabd sudharo. Wapas: (sahi shabd, jo samajh nahi aaye)."""
        out, bad, i = [], [], 0
        while i < len(ws):
            w = ws[i]
            if w not in self.count and i + 1 < len(ws) and (w + ws[i + 1]) in self.count:
                out.append(w + ws[i + 1])               # "kal ki" → "kalki"
                i += 2
                continue
            f = self.fix(w)
            if f:
                out.append(f)
            else:
                cut = next((k for k in range(len(w) - 2, 1, -1) if w[:k] in self.count and w[k:] in self.count and k > 2 and len(w) - k > 1), None)
                if cut:
                    out += [w[:cut], w[cut:]]           # "bhoolbhulaiyaa" → do shabd
                else:
                    bad.append(w)
            i += 1
        return list(dict.fromkeys(out)), bad


# ───────────── nateeje sajana ─────────────
def rank(doc, q):
    extra = len([w for w in doc.get("ti", "").split() if w not in q["w"]])
    try:
        qi = QUALITY_ORDER.index(doc.get("q"))
    except ValueError:
        qi = 9
    return (extra, -(doc.get("y") or 0), doc.get("ti", ""), doc.get("s") or 0, doc.get("e") or 0, qi, -(doc.get("z") or 0))


def matches(doc, f):
    """Filter (quality / bhasha / season / episode / saal) par file baithti hai?"""
    if f.get("n") and doc.get("ti") != f["n"]:
        return False
    if f.get("q") and doc.get("q") != f["q"]:
        return False
    if f.get("l") and f["l"] not in (doc.get("l") or []):
        return False
    if f.get("s") is not None and doc.get("s") != f["s"]:
        return False
    if f.get("e") is not None and doc.get("e") != f["e"]:
        return False
    if f.get("y") and doc.get("y") != f["y"]:
        return False
    return True


def nice(doc):
    """Title waise hi likha hua jaise file ke naam me hai: 'ASB Film'"""
    want, out, n = doc.get("ti") or "", [], 0
    total = len(want.split())
    for tok in _EXT.sub("", doc.get("name") or "").split():
        if n >= total:
            break
        out.append(tok)
        n += len(words(tok))
    s = " ".join(out).strip(" -:") or want
    return s.title() if s.islower() or s.isupper() and len(s) > 5 else s


def size(n):
    n = float(n or 0)
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return ("%.0f %s" if u in ("B", "KB") or n >= 100 else "%.1f %s") % (n, u)
        n /= 1024


def esc(s):
    return html.escape(str(s or ""), quote=False)


def span(sec):
    """86400 → '1 din', 5400 → '1 ghanta 30 min'"""
    sec = max(0, int(sec))
    d, h, m = sec // 86400, sec % 86400 // 3600, sec % 3600 // 60
    if d:
        return f"{d} din" + (f" {h} ghante" if h else "")
    if h:
        return f"{h} ghante" + (f" {m} min" if m else "")
    return f"{max(1, m)} min"
