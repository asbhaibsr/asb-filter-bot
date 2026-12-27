# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Group management ka data aur chhote helper.
# parser / split_quotes VJ-FILTER-BOT (@VJ_Bots, GPL-2.0) se hain.
# Data "asf_gm_" naam ki jagah me: settings, warns, notes, filters, logs, ginti. Kuch bhi apne aap delete nahi hota.

import re
import time
from typing import List

from pyrogram import enums
from pyrogram.types import InlineKeyboardButton

import config
from core.state import db
from core.util import background

DEFAULT = {
    "lang": "hi",
    # 🧠 gaali
    "abuse": True, "abuse_level": 2, "abuse_words": [], "abuse_allow": [], "blacklist": [],
    # 🖼 sticker / GIF / photo
    "media": True, "nsfw": True, "nsfw_level": "medium", "nsfw_ai": False, "media_action": "mute",
    # 🛡 suraksha
    "antilink": False, "phishing": True, "antiflood": True, "antispam": True, "stickerflood": True,
    "antibot": True, "impersonate": True, "raid": True, "captcha": False, "captcha_min": 3, "newbie_min": 0,
    # ⚠️ warning
    "warn_limit": config.WARN_LIMIT, "warn_mode": "mute", "mute_min": 30,
    # 👋 welcome
    "welcome": True, "welcome_text": None, "welcome_img": False, "goodbye_text": None, "goodbye": False, "clean_service": False,
    "rules": None, "locks": [], "lockdown": False, "trusted": [], "ann": [],
    # ➕ Rose / GroupHelp / Combot jaise
    "antichannel": False, "cleancmd": False, "disabled": [], "log_chat": 0,
    "night": False, "night_from": 23, "night_to": 7,
}
_ADMIN = {}
_ROWS = {}
_CHAT = {}


def _c(name):
    return db.main["asf_gm_" + name]


# ── admin hai? (5 min yaad) ──
async def is_group_admin(client, chat_id, user_id):
    if not user_id:
        return False
    if user_id == config.OWNER_ID:
        return True
    hit = _ADMIN.get((chat_id, user_id))
    if hit and time.time() - hit[1] < 300:
        return hit[0]
    try:
        m = await client.get_chat_member(chat_id, user_id)
        ok = m.status in (enums.ChatMemberStatus.ADMINISTRATOR, enums.ChatMemberStatus.OWNER)
    except Exception:
        ok = False
    if len(_ADMIN) > 5000:
        _ADMIN.clear()
    _ADMIN[(chat_id, user_id)] = (ok, time.time())
    return ok


def clear_admin_cache(chat_id=None):
    for k in list(_ADMIN):
        if chat_id is None or k[0] == chat_id:
            _ADMIN.pop(k, None)


# ── group settings (1 min yaad) ──
async def get_chat(chat_id):
    hit = _CHAT.get(chat_id)
    if hit and time.time() - hit[1] < 60:
        return hit[0]
    d = await _c("chats").find_one({"_id": int(chat_id)}) or {}
    data = {**DEFAULT, **{k: v for k, v in d.items() if k != "_id"}}
    if len(_CHAT) > 3000:
        _CHAT.clear()
    _CHAT[chat_id] = (data, time.time())
    return data


async def set_chat(chat_id, **v):
    await _c("chats").update_one({"_id": int(chat_id)}, {"$set": v}, upsert=True)
    _CHAT.pop(chat_id, None)


async def chat_doc(chat_id):
    """Backup ke liye: sirf jo badla gaya hai"""
    return await _c("chats").find_one({"_id": int(chat_id)}) or {"_id": int(chat_id)}


# ── warn ──
def _wid(chat_id, uid):
    return f"{chat_id}:{uid}"


async def add_warn(chat_id, uid, reason):
    await _c("warns").update_one({"_id": _wid(chat_id, uid)}, {"$push": {"reasons": reason or "-"}, "$inc": {"count": 1},
                                                              "$set": {"chat": int(chat_id), "uid": int(uid), "at": int(time.time())}}, upsert=True)
    return (await get_warns(chat_id, uid))[0]


async def get_warns(chat_id, uid):
    d = await _c("warns").find_one({"_id": _wid(chat_id, uid)}) or {}
    return d.get("count", 0), d.get("reasons", [])


async def remove_warn(chat_id, uid):
    n, why = await get_warns(chat_id, uid)
    if n <= 0:
        return 0
    await _c("warns").update_one({"_id": _wid(chat_id, uid)}, {"$set": {"count": n - 1, "reasons": why[:-1]}})
    return n - 1


async def reset_warns(chat_id, uid):
    await _c("warns").update_one({"_id": _wid(chat_id, uid)}, {"$set": {"count": 0, "reasons": []}})


async def warned_users(chat_id, limit=30):
    return await _c("warns").find({"chat": int(chat_id), "count": {"$gt": 0}}).sort("count", -1).limit(limit).to_list(limit)


# ── mute / ban ka hisaab (dashboard ke liye) ──
async def mark(chat_id, uid, kind, until=0, name=""):
    """kind: mute / ban / free"""
    await _c("acts").update_one({"_id": _wid(chat_id, uid)}, {"$set": {"chat": int(chat_id), "uid": int(uid), "k": kind, "until": int(until), "n": (name or "")[:40], "at": int(time.time())}}, upsert=True)


async def active_counts(chat_id=None):
    now = time.time()
    base = {"chat": int(chat_id)} if chat_id else {}
    mutes = await _c("acts").count_documents({**base, "k": "mute", "$or": [{"until": 0}, {"until": {"$gt": now}}]})
    bans = await _c("acts").count_documents({**base, "k": "ban", "$or": [{"until": 0}, {"until": {"$gt": now}}]})
    return mutes, bans


# ── ginti aur log ──
STAT_KEYS = ("deleted", "abuse", "media", "warns", "mutes", "bans", "kicks", "spam", "links", "flood", "raid", "captcha_ok", "captcha_fail", "joins", "reports", "bots", "nsfw")


async def count(chat_id, **inc):
    try:
        await _c("stats").update_one({"_id": int(chat_id)}, {"$inc": inc}, upsert=True)
        await db.meta.update_one({"_id": "gm_total"}, {"$inc": inc}, upsert=True)
    except Exception:
        pass


async def stats(chat_id=None):
    if chat_id is None:
        d = await db.meta.find_one({"_id": "gm_total"}) or {}
    else:
        d = await _c("stats").find_one({"_id": int(chat_id)}) or {}
    return {k: d.get(k, 0) for k in STAT_KEYS}


async def top_groups(limit=10):
    return await _c("stats").find({}).sort("deleted", -1).limit(limit).to_list(limit)


async def log(chat_id, act, user=None, why="", by=None, title=""):
    """Har action ka hisaab: group ke /reports aur maalik ke dashboard me dikhta hai (aakhri 200)."""
    row = {"at": int(time.time()), "a": act, "u": getattr(user, "id", 0) or 0, "n": (getattr(user, "first_name", "") or "")[:40],
           "w": (why or "")[:120], "b": getattr(by, "id", 0) or 0, "c": int(chat_id), "t": (title or "")[:40]}
    try:
        await _c("logs").update_one({"_id": int(chat_id)}, {"$push": {"r": {"$each": [row], "$slice": -200}}}, upsert=True)
        await db.meta.update_one({"_id": "gm_recent"}, {"$push": {"r": {"$each": [row], "$slice": -60}}}, upsert=True)
    except Exception:
        pass
    try:
        cfg = await get_chat(chat_id)
        if cfg.get("log_chat"):
            background(_to_log_chat(int(cfg["log_chat"]), row))
    except Exception:
        pass


async def _to_log_chat(log_chat, r):
    """Group ka apna log channel (/setlog): har action ki ek line"""
    from html import escape
    from core.state import bot
    try:
        who = f'<a href="tg://user?id={r["u"]}">{escape(r["n"] or str(r["u"]))}</a>' if r["u"] else "—"
        by = f' · 👮 <a href="tg://user?id={r["b"]}">admin</a>' if r["b"] else ""
        await bot.client.send_message(log_chat, f"🧾 <b>{escape(r['t'] or str(r['c']))}</b>\n{escape(r['a'])} · {who} <code>{r['u']}</code>{by}"
                                      + (f"\n📌 {escape(r['w'])}" if r["w"] else ""), disable_web_page_preview=True)
    except Exception:
        pass


async def logs(chat_id=None, limit=15):
    if chat_id is None:
        d = await db.meta.find_one({"_id": "gm_recent"}) or {}
    else:
        d = await _c("logs").find_one({"_id": int(chat_id)}) or {}
    return list(reversed((d.get("r") or [])[-limit:]))


# ── 🖼 roki hui sticker / GIF / photo ──
async def add_media(chat_id, kind, key, fp=None, label=""):
    await _c("media").update_one({"_id": f"{chat_id}:{kind}:{key}"}, {"$set": {"chat": int(chat_id), "k": kind, "key": key, "fp": fp, "l": label[:40], "at": int(time.time())}}, upsert=True)
    _MEDIA.pop(chat_id, None)


async def del_media(chat_id, kind, key):
    _MEDIA.pop(chat_id, None)
    return (await _c("media").delete_one({"_id": f"{chat_id}:{kind}:{key}"})).deleted_count > 0


_MEDIA = {}


async def media_rules(chat_id):
    """Group + maalik ki global list (chat 0). 2 min yaad."""
    hit = _MEDIA.get(chat_id)
    if hit and time.time() - hit[1] < 120:
        return hit[0]
    rows = await _c("media").find({"chat": {"$in": [int(chat_id), 0]}}).to_list(2000)
    _MEDIA[chat_id] = (rows, time.time())
    return rows


# ── captcha ──
async def captcha_set(chat_id, uid, answer, until, mid=0):
    await _c("captcha").update_one({"_id": _wid(chat_id, uid)}, {"$set": {"chat": int(chat_id), "uid": int(uid), "ans": answer, "until": int(until), "mid": mid, "st": "wait"}}, upsert=True)


async def captcha_get(chat_id, uid):
    return await _c("captcha").find_one({"_id": _wid(chat_id, uid)})


async def captcha_done(chat_id, uid, st="ok"):
    await _c("captcha").update_one({"_id": _wid(chat_id, uid)}, {"$set": {"st": st}})


async def captcha_late():
    return await _c("captcha").find({"st": "wait", "until": {"$lt": time.time()}}).limit(50).to_list(50)


# ── notes ──
async def save_note(chat_id, name, text, file_id=None, file_type=None):
    await _c("notes").update_one({"_id": f"{chat_id}:{name}"}, {"$set": {"chat": int(chat_id), "name": name, "text": text, "file_id": file_id}}, upsert=True)


async def get_note(chat_id, name):
    return await _c("notes").find_one({"_id": f"{chat_id}:{name}"})


async def list_notes(chat_id):
    return [n["name"] async for n in _c("notes").find({"chat": int(chat_id)})]


async def clear_note(chat_id, name):
    return (await _c("notes").delete_one({"_id": f"{chat_id}:{name}"})).deleted_count > 0


# ── filters (auto reply) ──
async def filter_rows(chat_id):
    hit = _ROWS.get(chat_id)
    if hit and time.time() - hit[1] < 60:
        return hit[0]
    rows = await _c("filters").find({"chat": int(chat_id)}).to_list(500)
    _ROWS[chat_id] = (rows, time.time())
    return rows


async def add_filter(chat_id, name, text, file_id=None):
    await _c("filters").update_one({"_id": f"{chat_id}:{name}"}, {"$set": {"chat": int(chat_id), "name": name, "text": text, "file_id": file_id}}, upsert=True)
    _ROWS.pop(chat_id, None)


async def get_filters(chat_id):
    return [f["name"] for f in await filter_rows(chat_id)]


async def delete_filter(chat_id, name):
    _ROWS.pop(chat_id, None)
    return (await _c("filters").delete_one({"_id": f"{chat_id}:{name}"})).deleted_count > 0


# ── helper ──
def get_file_id(m):
    for t in ("photo", "animation", "audio", "document", "video", "video_note", "voice", "sticker"):
        x = getattr(m, t, None)
        if x:
            try:
                x.message_type = t
            except Exception:
                pass
            return x


async def delete_later(m, seconds):
    import asyncio

    async def job():
        await asyncio.sleep(seconds)
        try:
            await m.delete()
        except Exception:
            pass
    background(job())


BTN_URL_REGEX = re.compile(r"(\\?\[([^\[\]]+?)\]\(buttonurl:/{0,2}((?:https?://|t\.me/)[^)]+?)(:same)?\))")
SMART_OPEN = "“"
SMART_CLOSE = '”'
START_CHAR = ('\'', '"', SMART_OPEN)


def parse_time(text: str) -> int:
    """'30m' '2h' '1d' -> seconds (0 agar galat)"""
    m = re.fullmatch(r"(\d+)\s*([smhd])", (text or "").strip().lower())
    if not m:
        return 0
    return int(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]


def split_quotes(text: str) -> List:
    if not any(text.startswith(char) for char in START_CHAR):
        return text.split(None, 1)
    counter = 1
    while counter < len(text):
        if text[counter] == "\\":
            counter += 1
        elif text[counter] == text[0] or (text[0] == SMART_OPEN and text[counter] == SMART_CLOSE):
            break
        counter += 1
    else:
        return text.split(None, 1)
    key = remove_escapes(text[1:counter].strip())
    rest = text[counter + 1:].strip()
    if not key:
        key = text[0] + text[0]
    return list(filter(None, [key, rest]))


def parser(text, keyword=""):
    """[Naam](buttonurl:https://...) → button. Aakhir me :same likho to usi line me."""
    rows = []
    for m in BTN_URL_REGEX.finditer(text):
        url = m.group(3).strip()
        btn = InlineKeyboardButton(m.group(2), url=url if url.startswith("http") else "https://" + url)
        if m.group(4) and rows:
            rows[-1].append(btn)
        else:
            rows.append([btn])
    return BTN_URL_REGEX.sub("", text).strip(), rows, []


def remove_escapes(text: str) -> str:
    res = ""
    is_escaped = False
    for ch in text:
        if is_escaped:
            res += ch
            is_escaped = False
        elif ch == "\\":
            is_escaped = True
        else:
            res += ch
    return res


# ══════════════ 🔞 bot ke model ki yaad (asf_gm_nsfw) ══════════════
async def nsfw_save(uid, bad, score=None, fp=None):
    """Gandi nikli file (aur uska fingerprint) ya admin ka "galat pakda" yaad rakho. Kuch delete nahi hota."""
    try:
        doc = {"bad": bool(bad), "at": int(time.time())}
        if score is not None:
            doc["s"] = round(float(score), 3)
        if fp is not None:
            doc["fp"] = format(int(fp), "016x")
        await _c("nsfw").update_one({"_id": str(uid)}, {"$set": doc}, upsert=True)
    except Exception:
        pass


async def nsfw_load():
    """Bot chalu hone par: pehle pakdi gandi photo ke nishan + admin ki "theek hai" list memory me"""
    from core import nsfw
    try:
        rows = await _c("nsfw").find({}).sort("at", -1).limit(5000).to_list(5000)
        ok_fp = [int(d["fp"], 16) for d in rows if not d.get("bad") and d.get("fp")]
        for d in rows:
            if not d.get("bad"):
                nsfw.OK.add(d["_id"])
                continue
            if d.get("s") is not None:
                nsfw.SCORES[d["_id"]] = (float(d["s"]), d.get("at", 0))
            if d.get("fp"):
                fp = int(d["fp"], 16)
                if not any(bin(fp ^ o).count("1") <= 6 for o in ok_fp):
                    nsfw.remember_bad(fp)
    except Exception:
        pass
    return len(nsfw.BAD_FP), len(nsfw.OK)


# ══════════════ 🏆 sabse active member (/top) — har message par DB nahi, 1 minute me ek baar ══════════════
_ACT = {}


def week_key(ts=None):
    return time.strftime("%G-W%V", time.gmtime(ts or time.time()))


def activity(chat_id, user):
    k = (int(chat_id), int(user.id))
    row = _ACT.setdefault(k, [0, ""])
    row[0] += 1
    row[1] = (user.first_name or "")[:40]


async def activity_flush():
    if not _ACT:
        return 0
    rows, wk = list(_ACT.items()), week_key()
    _ACT.clear()
    for (chat, uid), (n, name) in rows:
        base = {"chat": chat, "uid": uid, "name": name, "at": int(time.time())}
        try:
            await _c("activity").update_one({"_id": f"{chat}:{uid}"}, {"$inc": {"n": n}, "$set": {**base, "wk": "all"}}, upsert=True)
            await _c("activity").update_one({"_id": f"{chat}:{uid}:{wk}"}, {"$inc": {"n": n}, "$set": {**base, "wk": wk}}, upsert=True)
        except Exception:
            pass
    return len(rows)


async def top_members(chat_id, week=True, limit=10):
    await activity_flush()
    return await _c("activity").find({"chat": int(chat_id), "wk": week_key() if week else "all"}).sort("n", -1).limit(limit).to_list(limit)


# ══════════════ 🌍 global ban: maalik ka ban aapke saare groups me ══════════════
_GB = {"at": 0, "d": {}}


async def gbans(fresh=False):
    if fresh or time.time() - _GB["at"] > 60:
        rows = await _c("gbans").find({"on": True}).to_list(10000)
        _GB.update(at=time.time(), d={int(r["_id"]): r for r in rows})
    return _GB["d"]


async def gban(uid, reason="", name=""):
    await _c("gbans").update_one({"_id": int(uid)}, {"$set": {"on": True, "r": (reason or "")[:100], "n": (name or "")[:40], "at": int(time.time())}}, upsert=True)
    return await gbans(True)


async def ungban(uid):
    """Ban hatao (record rehta hai, bas 'on' band)"""
    await _c("gbans").update_one({"_id": int(uid)}, {"$set": {"on": False, "off_at": int(time.time())}})
    return await gbans(True)


async def is_gbanned(uid):
    return int(uid) in await gbans()
