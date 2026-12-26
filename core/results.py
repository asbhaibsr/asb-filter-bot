# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Search ka nateeja: buttons, page, aur quality / bhasha / season ke filter.

import secrets
import time
from collections import OrderedDict

from core import text as T
from core import ui
from core.state import S, db, deep

PAGE = 8
KEEP = ("_id", "name", "ti", "q", "l", "s", "e", "y", "z")
LIVE = OrderedDict()         # sid → search. Sirf aakhri 300 yaad (memory bachane ke liye)


ASKED = OrderedDict()        # jo file nahi mili uska naam, "request bhejo" button ke liye


def ask_key(text):
    k = secrets.token_hex(4)
    ASKED[k] = " ".join(str(text).split())[:80]
    while len(ASKED) > 2000:
        ASKED.popitem(last=False)
    return "rq|" + k


async def find(text, uid, who="", pm=False):
    """Wapas: search (dict) ya None"""
    q = T.parse_query(text)
    if not q["w"]:
        return q, None
    files, fixed = await db.search(q)
    if not files:
        return q, None
    sid = secrets.token_hex(4)
    s = {"id": sid, "uid": uid, "q": " ".join(str(text).split())[:60], "fixed": fixed, "who": who, "pm": pm, "f": {}, "page": 0, "at": time.time(),
         "files": [{k: d.get(k) for k in KEEP if d.get(k) is not None} for d in files]}
    LIVE[sid] = s
    while len(LIVE) > 300:
        LIVE.popitem(last=False)
    return q, s


def shown(s):
    return [d for d in s["files"] if T.matches(d, s["f"])]


def choices(s, key):
    """Is filter ke liye kya kya mil raha hai (baaki filter laga kar)."""
    f = {k: v for k, v in s["f"].items() if k != key}
    got = []
    for d in s["files"]:
        if T.matches(d, f):
            for v in (d.get(key) if key == "l" else [d.get(key)]) or []:
                if v is not None and v not in got:
                    got.append(v)
    if key == "q":
        got.sort(key=lambda x: T.QUALITY_ORDER.index(x) if x in T.QUALITY_ORDER else 99)
    else:
        got.sort()
    return got


NAMES = {"q": "🎚 Quality", "l": "🗣 Bhasha", "s": "📺 Season"}


def view(s):
    """(text, buttons)"""
    files = shown(s)
    pages = max(1, (len(files) + PAGE - 1) // PAGE)
    s["page"] = min(max(0, s["page"]), pages - 1)
    part = files[s["page"] * PAGE:(s["page"] + 1) * PAGE]
    sid = s["id"]
    rows = [[ui.b(ui.file_label(d), "g|" + d["_id"]) if s["pm"] else ui.u(ui.file_label(d), deep("f_" + d["_id"]))] for d in part]
    pick = [ui.b((f"✅ {'Season ' if k == 's' else ''}{s['f'][k]}" if s["f"].get(k) is not None else NAMES[k]), f"s|{sid}|m|{k}")
            for k in ("q", "l", "s") if s["f"].get(k) is not None or len(choices(s, k)) > 1]
    if pick:
        rows.append(pick)
    if pages > 1:
        rows.append([ui.b("⬅️", f"s|{sid}|p|{s['page'] - 1}") if s["page"] else ui.b("·", "x"),
                     ui.b(f"{s['page'] + 1} / {pages}", "x"),
                     ui.b("➡️", f"s|{sid}|p|{s['page'] + 1}") if s["page"] + 1 < pages else ui.b("·", "x")])
    if 1 < len(files) <= 60:
        rows.append([ui.b(f"📦 Sab {len(files)} files ek saath 👑", f"g|a_{sid}") if s["pm"] else ui.u(f"📦 Sab {len(files)} files ek saath 👑", deep("a_" + sid))])
    if not s["pm"]:
        rows.append([ui.u("👑 Bina link, seedha file", deep("prem"))])
    text = ui.result_text(s["q"], s["fixed"], len(files), s["page"] + 1, pages, s["who"], s["f"], 0 if s["pm"] else S["delmin"])
    return text, ui.kb(*rows)


def menu(s, key):
    """Quality / bhasha / season chunne ka menu."""
    sid, cur = s["id"], s["f"].get(key)
    opts = [ui.b(("✅ " if v == cur else "") + (f"Season {v}" if key == "s" else str(v)), f"s|{sid}|{key}|{i}") for i, v in enumerate(choices(s, key))][:24]
    return ui.kb(*[opts[i:i + 3] for i in range(0, len(opts), 3)],
                 [ui.b("🔄 Sab dikhao", f"s|{sid}|{key}|-")], [ui.b("⬅️ Wapas", f"s|{sid}|p|{s['page']}")])


def press(s, what, val):
    """Button dabaya → naya (text, buttons)"""
    if what == "m":
        return view(s)[0], menu(s, val)
    if what == "p":
        s["page"] = int(val)
    elif what in ("q", "l", "s"):
        opts = choices(s, what)
        if val == "-":
            s["f"].pop(what, None)
        elif int(val) < len(opts):
            s["f"][what] = opts[int(val)]
        s["page"] = 0
    return view(s)
