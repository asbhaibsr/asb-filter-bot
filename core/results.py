# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Search ka nateeja. Teen look (admin panel se): button / list / number.
# Upar info card (naam, saal, bhasha, quality, season), neeche filter, page aur premium.

import secrets
import time
from collections import Counter, OrderedDict

from core import text as T
from core import ui
from core.rich import blue, green
from core.state import S, db, deep

KEEP = ("_id", "name", "ti", "q", "l", "s", "e", "y", "z")
LIVE = OrderedDict()         # sid → search. Sirf aakhri 300 yaad (memory bachane ke liye)
ASKED = OrderedDict()        # jo naam nahi mila: "request bhejo" aur "kya ye chahiye" button ke liye
KEYS = ("n", "l", "q", "s", "e", "y")
NAMES = {"n": "🎬 Kaunsi", "l": "🗣 Bhasha", "q": "🎚 Quality", "s": "📺 Season", "e": "🎞 Episode", "y": "📅 Saal"}


def remember(text):
    k = secrets.token_hex(4)
    ASKED[k] = " ".join(str(text).split())[:80]
    while len(ASKED) > 3000:
        ASKED.popitem(last=False)
    return k


def ask_key(text):
    return "rq|" + remember(text)


def make(files, title, uid, who="", pm=False, fixed=None, took=0.0, plain=False):
    sid = secrets.token_hex(4)
    s = {"id": sid, "uid": uid, "q": title, "fixed": fixed, "who": who, "pm": pm, "f": {}, "page": 0, "took": took, "plain": plain,
         "files": [{k: d.get(k) for k in KEEP if d.get(k) is not None} for d in files]}
    LIVE[sid] = s
    while len(LIVE) > 300:
        LIVE.popitem(last=False)
    return s


async def find(text, uid, who="", pm=False):
    """Wapas: (samjhi hui search, nateeja ya None)"""
    q = T.parse_query(text)
    if not q["w"]:
        return q, None
    t = time.monotonic()
    files, fixed = await db.search(q, spell=S["spell"])
    if not files:
        return q, None
    return q, make(files, " ".join(str(text).split())[:60], uid, who, pm, fixed, time.monotonic() - t)


def shown(s):
    return [d for d in s["files"] if T.matches(d, s["f"])]


def field(k):
    return "ti" if k == "n" else k


def choices(s, key):
    """Is filter ke liye kya kya mil raha hai (baaki filter laga kar)."""
    f = {k: v for k, v in s["f"].items() if k != key}
    got = []
    for d in s["files"]:
        if T.matches(d, f):
            v = d.get(field(key))
            for x in (v or []) if key == "l" else [v]:
                if x is not None and x not in got:
                    got.append(x)
    if key == "q":
        got.sort(key=lambda x: T.QUALITY_ORDER.index(x) if x in T.QUALITY_ORDER else 99)
    elif key == "y":
        got.sort(reverse=True)
    elif key != "n":                                       # naam: sabse kareeb wala pehle (list pehle se saji hai)
        got.sort()
    return got


def label(key, v, s=None):
    if key == "n":
        d = next((d for d in s["files"] if d.get("ti") == v), None) if s else None
        return T.nice(d) if d else str(v).title()
    return {"s": f"Season {v}", "e": f"Ep {v}"}.get(key, str(v))


def runs(nums):
    """[1,2,3,5] → '1-3, 5'"""
    out, nums = [], sorted(set(nums))
    for n in nums:
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(str(a) if a == b else f"{a}-{b}" for a, b in out)


def head(s, files, page, pages):
    """Result ke upar ka hissa."""
    lines = []
    titles = Counter(d.get("ti") for d in files)
    one = len(titles) == 1 or (s["f"].get("n") is not None)
    if s["plain"]:
        lines.append(f"<b>{T.esc(s['q'])}</b>")
    elif S["card"] and one and files:
        top = files[0]
        years = sorted({d["y"] for d in files if d.get("y")})
        lines.append(f"🎬 <b>{T.esc(T.nice(top))}</b>" + (f" ({years[0]})" if len(years) == 1 else ""))
        langs = list(dict.fromkeys(x for d in files for x in d.get("l") or []))
        quals = [x for x in T.QUALITY_ORDER if any(d.get("q") == x for d in files)]
        seas = [d["s"] for d in files if d.get("s") is not None]
        eps = [d["e"] for d in files if d.get("e") is not None]
        if langs:
            lines.append("🗣 " + ", ".join(langs[:6]))
        if quals:
            lines.append("🎚 " + ", ".join(quals))
        if seas:
            lines.append("📺 Season " + runs(seas) + (f" · Episode {runs(eps)}" if len(set(seas)) == 1 and eps else ""))
    else:
        lines.append(f"🔎 <b>{T.esc(s['fixed'] or s['q'])}</b>")
    if s["fixed"]:
        lines.append(f"✏️ <i>{T.esc(s['q'])}</i> ki jagah ye mila")
    info = [f"📁 {len(files)} file"]
    if pages > 1:
        info.append(f"page {page}/{pages}")
    if S["timing"] and s["took"]:
        info.append(f"⚡ {max(0.01, s['took']):.2f} sec")
    lines.append(" · ".join(info))
    on = [label(k, v, s) for k, v in s["f"].items() if v is not None and not (k == "n" and S["card"])]
    if on:
        lines.append("✅ " + " · ".join(T.esc(x) for x in on))
    if s["who"]:
        lines.append(f"🙋 {s['who']}")
    return "\n".join(lines)


def view(s):
    """(text, buttons)"""
    files, style, sid = shown(s), S["rstyle"], s["id"]
    size = 8 if style == "button" else 10
    pages = max(1, (len(files) + size - 1) // size)
    s["page"] = min(max(0, s["page"]), pages - 1)
    part = files[s["page"] * size:(s["page"] + 1) * size]
    first = s["page"] * size + 1
    text, rows = head(s, files, s["page"] + 1, pages), []

    many = s["plain"] or not S["card"] or len({d.get("ti") for d in files}) > 1

    def btn(name, d):
        return blue(ui.b(name, "g|" + d["_id"]) if s["pm"] else ui.u(name, deep("f_" + d["_id"])))

    if style == "list":
        text += "\n\n" + "\n\n".join(f"<b>{i}.</b> <a href=\"{deep('f_' + d['_id'])}\">{T.esc(x)}</a>" for i, (d, x) in enumerate(zip(part, ui.file_labels(part, 90, many)), first)) + "\n\n👆 Naam par dabao, file mil jayegi"
    elif style == "number":
        text += "\n\n" + "\n".join(f"<b>{i}.</b> {T.esc(x)}" for i, x in enumerate(ui.file_labels(part, 80, many), first)) + "\n\n👇 Apna number dabao"
        nums = [btn(str(i), d) for i, d in enumerate(part, first)]
        rows += [nums[i:i + 5] for i in range(0, len(nums), 5)]
    else:
        text += "\n\n👇 Apni file dabao"
        rows += [[btn(x, d)] for d, x in zip(part, ui.file_labels(part, 62, many))]
    if not s["pm"] and S["delmin"]:
        text += f"\n⏳ {ui.minutes(S['delmin'])} me ye list hat jayegi"
    if S["fbtn"] and not s["plain"]:
        pick = []
        for k in KEYS:
            v = s["f"].get(k)
            if k == "e" and v is None and len(choices(s, "s")) > 1 and s["f"].get("s") is None:
                continue                                   # pehle season, phir episode
            if v is not None or len(choices(s, k)) > 1:
                pick.append(ui.b(("✅ " + label(k, v, s))[:22] if v is not None else NAMES[k], f"s|{sid}|m|{k}"))
        rows += [pick[i:i + 3] for i in range(0, len(pick), 3)]
    if pages > 1:
        rows.append([ui.b("⬅️ Pichhla", f"s|{sid}|p|{s['page'] - 1}") if s["page"] else ui.b("·", "x"),
                     ui.b(f"{s['page'] + 1} / {pages}", "x"),
                     ui.b("Agla ➡️", f"s|{sid}|p|{s['page'] + 1}") if s["page"] + 1 < pages else ui.b("·", "x")])
    if S["sendall"] and 1 < len(files) <= 60:
        rows.append([ui.b(f"📦 Sab {len(files)} ek saath 👑", f"g|a_{sid}") if s["pm"] else ui.u(f"📦 Sab {len(files)} ek saath 👑", deep("a_" + sid))])
    if S["padbtn"] and not s["pm"]:
        rows.append([green(ui.u("👑 Bina link, seedha file", deep("prem")))])
    return text, ui.kb(*rows)


def menu(s, key):
    """Filter chunne ka menu."""
    sid, cur = s["id"], s["f"].get(key)
    opts = []
    for i, v in enumerate(choices(s, key)[:80 if key == "e" else 24]):
        x = ui.b(("✅ " if v == cur else "") + label(key, v, s)[:40], f"s|{sid}|{key}|{i}")
        opts.append(green(x) if v == cur else x)
    n = {"n": 1, "e": 5}.get(key, 3)
    if key == "n":
        opts = opts[:15]
    return ui.kb(*[opts[i:i + n] for i in range(0, len(opts), n)],
                 [ui.b("🔄 Sab dikhao", f"s|{sid}|{key}|-"), ui.b("⬅️ Wapas", f"s|{sid}|p|{s['page']}")])


def press(s, what, val):
    """Button dabaya → naya (text, buttons)"""
    if what == "m":
        return view(s)[0], menu(s, val)
    if what == "p":
        s["page"] = int(val)
    elif what in KEYS:
        opts = choices(s, what)
        if val == "-":
            s["f"].pop(what, None)
        elif int(val) < len(opts):
            s["f"][what] = opts[int(val)]
        if what == "s":
            s["f"].pop("e", None)
        if what == "n":
            s["f"] = {k: v for k, v in s["f"].items() if k == "n"}
        s["page"] = 0
    return view(s)


async def nothing(q, text):
    """Kuch na mile to: (text, buttons) — milte julte naam aur request"""
    near = await db.similar(q) if S["spell"] else []
    rows = [[blue(ui.b("🎬 " + t.title()[:50], "dy|" + remember(t)))] for t in near]
    if S["reqon"]:
        rows.append([green(ui.b("📝 Nahi, request bhejo" if near else "📝 Request bhejo", ask_key(text)))])
    if not near:
        rows.append([ui.u("✏️ Sahi spelling dekho", "https://www.google.com/search?q=" + ui.quote(" ".join(text.split())[:60]))])
    out = f"😕 <b>{T.esc(' '.join(text.split())[:60])}</b> nahi mila.\n\n" + ("🤔 Kya inme se koi chahiye?" if near else "Sirf naam likho, extra shabd hata do.\nYa request bhej do, aate hi khabar milegi.")
    return out, ui.kb(*rows)


DEMO = [T.parse_file(n) for n in ("ASB Film 2026 Hindi 1080p.mkv", "ASB Film 2026 Hindi 720p.mkv", "ASB Film 2026 Tamil 480p.mkv")]


def demo():
    """Admin ko look ka namoona."""
    s = {"id": "0" * 8, "uid": 0, "q": "asb film", "fixed": None, "who": "", "pm": False, "f": {}, "page": 0, "took": 0.08, "plain": False,
         "files": [{**d, "_id": f"{i:012x}", "z": z} for i, (d, z) in enumerate(zip(DEMO, (2254857830, 1181116006, 471859200)))]}
    return view(s)[0]
