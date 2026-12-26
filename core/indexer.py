# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# File channel ko shuru se aakhir tak padhna aur har file ko samajhna (naam, saal, bhasha, quality, season).
# Jahan tak padha wo yaad rehta hai. Kitne bhi channel jud sakte hain: S["channels"]

import asyncio
import logging
import re
import time

from pyrogram.errors import FloodWait

from core import access
from core import text as T
from core.state import S, db

log = logging.getLogger("indexer")
BATCH = 200
EMPTY_STOP = 100             # aakhri message pata na ho to itni khaali khep (20,000 message) tak dekho
state = {"on": False, "stop": False, "ch": 0, "title": "", "at": 0, "top": 0, "saved": 0, "seen": 0, "error": "", "done": 0}
TOP = {}                     # channel → sabse bada message number jo dikha


def doc_from(m):
    media = m.document or m.video or m.audio
    if not media or not (media.file_size or 0):
        return None
    cap = str(m.caption or "")
    name = getattr(media, "file_name", None) or ""
    p = T.parse_file(name, cap)
    try:
        at = int(m.date.timestamp())
    except Exception:
        at = int(time.time())
    return {"_id": T.file_key(p["name"], media.file_size), "ch": m.chat.id, "mid": m.id, "z": int(media.file_size), "mt": getattr(media, "mime_type", None) or "",
            "at": at, **{k: v for k, v in p.items() if v not in (None, [], "")}}


def parse_channel(text):
    """'-100123', '@naam', 't.me/naam/55', 't.me/c/123/55' → (channel, aakhri message number ya 0)"""
    text = str(text or "").strip()
    m = re.search(r"t\.me/c/(\d+)(?:/\d+)*/(\d+)", text)
    if m:
        return int("-100" + m.group(1)), int(m.group(2))
    m = re.search(r"t\.me/c/(\d+)", text)
    if m:
        return int("-100" + m.group(1)), 0
    m = re.search(r"t\.me/([A-Za-z]\w{3,})(?:/(\d+))?", text)
    if m:
        return m.group(1), int(m.group(2) or 0)
    m = re.fullmatch(r"-100\d{6,}", text)
    if m:
        return int(text), 0
    m = re.fullmatch(r"@([A-Za-z]\w{3,})", text)
    if m:
        return m.group(1), 0
    return None, 0


async def last_id(client, ch):
    """Channel ka aakhri message number. Pakka tareeka: ek khaali message bhej kar turant hatao (bina notification)."""
    try:
        m = await client.send_message(ch, "🔄", disable_notification=True)
        try:
            await client.delete_messages(ch, [m.id])
        except Exception as e:
            log.warning("test message nahi hata: %s", type(e).__name__)
        TOP[ch] = max(TOP.get(ch, 0), m.id - 1)
    except Exception:
        pass                                               # likhne ki ijazat nahi: andaze se padh lenge
    return TOP.get(ch, 0)


def bar(done, total, n=12):
    k = min(n, int(n * done / total)) if total else 0
    return "▓" * k + "░" * (n - k) + f" {min(100, int(100 * done / total)) if total else 0}%"


def progress():
    s = state
    head = f"📂 <b>{T.esc(s['title'])}</b>\n"
    if s["top"]:
        return head + f"{bar(s['at'], s['top'])}\n\n📨 {min(s['at'], s['top']):,} / {s['top']:,} message dekhe\n📁 Files mili: <b>{s['seen']:,}</b>\n🆕 Nayi: <b>{s['saved']:,}</b>"
    return head + f"\n📨 {s['at']:,} message dekhe\n📁 Files mili: <b>{s['seen']:,}</b>\n🆕 Nayi: <b>{s['saved']:,}</b>"


async def one(client, ch, again=False, probe=True, report=None):
    """Ek channel. Wapas: "" (theek) ya galti ka naam."""
    key = f"index:{ch}"
    pos = 0 if again else int(await db.get_meta(key, 0) or 0)
    first = not await db.get_meta(f"indexed:{ch}")
    try:
        chat = await client.get_chat(ch)
        state.update(ch=ch, title=chat.title or str(ch), at=pos, top=0, saved=0, seen=0, error="")
        await client.get_messages(ch, [max(1, pos)])       # padhne ki ijazat hai?
    except Exception as e:
        return type(e).__name__
    top = state["top"] = await last_id(client, ch) if probe else 0
    stop = EMPTY_STOP if probe else 10                     # bina test message ke: 2,000 khaali number tak dekho
    cur, empty, last = pos + 1, 0, pos
    while not state["stop"]:
        if top and cur > top:
            break
        if not top and empty >= stop:
            break
        state["at"] = cur
        try:
            got = await client.get_messages(ch, list(range(cur, cur + BATCH)))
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
        if new and not first and not again:                # bot band tha tab aayi files
            await access.new_file_alerts(client, new)
        empty = 0 if live else empty + 1
        cur += BATCH
        if live:
            await db.set_meta(key, last)
        if report:
            await report()
        await asyncio.sleep(1.2)
    if not state["stop"]:
        state["at"] = top or last
        await db.set_meta(f"indexed:{ch}", int(time.time()))
    return ""


async def run(client, again=False, only=None, probe=True, report=None):
    """Saare jude channel (ya sirf `only`). Wapas: [(naam, files mili, nayi, galti)] ya None (pehle se chal raha hai)."""
    if state["on"]:
        return None
    state.update(on=True, stop=False, error="")
    out = []
    try:
        for ch in [only] if only else list(S["channels"]):
            why = await one(client, ch, again, probe, report)
            out.append((state["title"] if not why else str(ch), state["seen"] if not why else 0, state["saved"] if not why else 0, why))
            if why:
                state["error"] = why
                log.warning("channel %s nahi padha: %s", ch, why)
            if state["stop"]:
                break
        state["done"] = int(time.time())
    except Exception as e:
        state["error"] = type(e).__name__
        log.exception("index ruka: %s", e)
        out.append((state["title"], state["seen"], state["saved"], type(e).__name__))
    finally:
        state["on"] = False
    return out


async def quiet(client):
    """Har 6 ghante: beech me koi file chhooti ho to (channel me kuch likhe bina)."""
    await run(client, probe=False) if all([await db.get_meta(f"indexed:{c}") for c in S["channels"]]) else None


async def connect(client, ch, top=0):
    """Naya file channel jodo. Wapas: (chat ya None, galti)"""
    try:
        chat = await client.get_chat(ch)
        await client.get_messages(chat.id, [1])
    except Exception as e:
        return None, type(e).__name__
    if top:
        TOP[chat.id] = max(TOP.get(chat.id, 0), top)
    if chat.id not in S["channels"]:
        await S.put("channels", S["channels"] + [chat.id])
    return chat, ""
