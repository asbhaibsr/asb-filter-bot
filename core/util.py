# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Chhote kaam jo har jagah chahiye: HTML escape, time likhna, maalik ko batana, baad me delete.

import asyncio
import html
import logging
import time

import config

log = logging.getLogger("util")
TOLD = {}
_JOBS = set()


def esc(s):
    return html.escape(str(s or ""), quote=False)


def span(sec):
    """86400 → '1 din', 5400 → '1 ghante 30 min'"""
    sec = max(0, int(sec))
    d, h, m = sec // 86400, sec % 86400 // 3600, sec % 3600 // 60
    if d:
        return f"{d} din" + (f" {h} ghante" if h else "")
    if h:
        return f"{h} ghante" + (f" {m} min" if m else "")
    return f"{max(1, m)} min"


def background(coro):
    t = asyncio.ensure_future(coro)
    _JOBS.add(t)
    t.add_done_callback(_JOBS.discard)
    return t


async def tell_owner(client, text, key=None, every=3600, reply_markup=None):
    """Maalik ko bot me message; na ja sake to log channel me."""
    if key:
        if time.time() - TOLD.get(key, 0) < every:
            return
        if len(TOLD) > 5000:
            TOLD.clear()
        TOLD[key] = time.time()
    for chat in (config.OWNER_ID, config.LOG_CHANNEL):
        try:
            return await client.send_message(chat, text, reply_markup=reply_markup, disable_web_page_preview=True)
        except Exception as e:
            log.info("tell_owner %s: %s", chat, type(e).__name__)


async def later_delete(chat_id, ids, minutes):
    """Message baad me delete. DB me likha jata hai, isliye restart ke baad bhi delete hota hai."""
    from core.state import db
    ids = [i for i in (ids if isinstance(ids, list) else [ids]) if i]
    if ids and minutes:
        try:
            await db.dels.insert_one({"c": chat_id, "m": ids, "at": int(time.time() + minutes * 60)})
        except Exception as e:
            log.warning("later_delete: %s", e)
