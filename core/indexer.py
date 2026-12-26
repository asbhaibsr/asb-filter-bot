# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# File channel ko shuru se aakhir tak khud padhna. Jahan tak padha wo yaad rehta hai,
# isliye restart par wahin se aage chalta hai. Aapko kuch karna nahi padta.

import asyncio
import logging
import time

from pyrogram.errors import FloodWait

import config
from core import access
from core import text as T
from core.state import db

log = logging.getLogger("indexer")
BATCH = 200
EMPTY_STOP = 25              # itni khaali khep (5,000 message) lagataar = channel khatam
state = {"on": False, "at": 0, "saved": 0, "seen": 0, "error": "", "done": 0}


def doc_from(m):
    media = m.document or m.video or m.audio
    if not media or not (media.file_size or 0):
        return None
    cap = str(m.caption or "")
    name = getattr(media, "file_name", None) or ""
    p = T.parse_file(name, cap)
    return {"_id": T.file_key(p["name"], media.file_size), "ch": m.chat.id, "mid": m.id, "z": int(media.file_size), "mt": getattr(media, "mime_type", None) or "",
            "at": int(time.time()), **{k: v for k, v in p.items() if v not in (None, [], "")}}


async def run(client, again=False):
    """again=True: channel shuru se dobara padho."""
    if state["on"]:
        return
    state.update(on=True, error="", saved=0, seen=0)
    key = f"index:{config.FILE_CHANNEL}"
    try:
        pos = 0 if again else int(await db.get_meta(key, 0) or 0)
        first = pos == 0
        cur, empty, last = pos + 1, 0, pos
        while empty < EMPTY_STOP:
            state["at"] = cur
            try:
                got = await client.get_messages(config.FILE_CHANNEL, list(range(cur, cur + BATCH)))
            except FloodWait as e:
                await asyncio.sleep(min(e.value, 600) + 2)
                continue
            docs, live = [], 0
            for m in got or []:
                if not m or m.empty:
                    continue
                live += 1
                last = max(last, m.id)
                try:
                    d = doc_from(m)
                except Exception as e:
                    log.warning("doc %s: %s", m.id, e)
                    continue
                if d:
                    docs.append(d)
            new = await db.save_files(docs)
            state["seen"] += len(docs)
            state["saved"] += len(new)
            if new and not first:                          # bot band tha tab aayi files
                await access.new_file_alerts(client, new)
            empty = 0 if live else empty + 1
            cur += BATCH
            if live:
                await db.set_meta(key, last)
            await asyncio.sleep(1.5)
        state["done"] = int(time.time())
        log.info("index poora: %s files, %s nayi", state["seen"], state["saved"])
    except Exception as e:
        state["error"] = type(e).__name__
        log.warning("index ruka: %s", e)
        await access.tell_owner(client, "⚠️ File channel nahi padh pa raha. Bot ko <b>file channel me admin</b> banao, phir /admin → Files → Nayi files dekho.", "index")
    finally:
        state["on"] = False
