# ASB Filter Bot — group management ka data aur chhote helper
# parser / split_quotes VJ-FILTER-BOT (@VJ_Bots, GPL-2.0) se hain.

import asyncio
import re
import time
from typing import List

from pyrogram import enums
from pyrogram.types import InlineKeyboardButton

import config
from core.state import db

WELCOME = "<b>Hey {mention}, {chatname} me aapka swagat hai! 🌸</b>"
GOODBYE = "<b>{first} group chhod gaye. 👋</b>"
DEFAULT = {"welcome": True, "welcome_text": None, "goodbye_text": None, "goodbye": False, "clean_service": False, "rules": None,
           "warn_limit": config.WARN_LIMIT, "warn_mode": "ban", "antilink": False, "antiflood": False, "blacklist": []}
_ADMIN = {}
_ROWS = {}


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


# ── group settings ──
async def get_chat(chat_id):
    d = await _c("chats").find_one({"_id": int(chat_id)}) or {}
    return {**DEFAULT, **{k: v for k, v in d.items() if k != "_id"}}


async def set_chat(chat_id, **v):
    await _c("chats").update_one({"_id": int(chat_id)}, {"$set": v}, upsert=True)


# ── warn ──
def _wid(chat_id, uid):
    return f"{chat_id}:{uid}"


async def add_warn(chat_id, uid, reason):
    await _c("warns").update_one({"_id": _wid(chat_id, uid)}, {"$push": {"reasons": reason or "-"}, "$inc": {"count": 1}}, upsert=True)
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


# ── notes ──
async def save_note(chat_id, name, text, file_id=None, file_type=None):
    await _c("notes").update_one({"_id": f"{chat_id}:{name}"}, {"$set": {"chat": int(chat_id), "name": name, "text": text, "file_id": file_id}}, upsert=True)


async def get_note(chat_id, name):
    return await _c("notes").find_one({"_id": f"{chat_id}:{name}"})


async def list_notes(chat_id):
    return [n["name"] async for n in _c("notes").find({"chat": int(chat_id)})]


async def clear_note(chat_id, name):
    return (await _c("notes").delete_one({"_id": f"{chat_id}:{name}"})).deleted_count > 0


# ── filters ──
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
            x.message_type = t
            return x


async def delete_later(m, seconds):
    async def job():
        await asyncio.sleep(seconds)
        try:
            await m.delete()
        except Exception:
            pass
    _JOBS.add(t := asyncio.ensure_future(job()))
    t.add_done_callback(_JOBS.discard)


_JOBS = set()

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
        btn = InlineKeyboardButton(m.group(2), url=m.group(3).strip())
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


