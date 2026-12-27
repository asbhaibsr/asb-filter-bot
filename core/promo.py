# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🔗 Links mode: movie / file search ka result nahi — koi kuch bhi likhe, hamare saare channel
# aur kamai (ASB Links shortlink, ASB Rewards, Games) ke button jate hain.
# Saath me: groups ki list, sabko / groups ko message, aur apne aap jaane wala message.

import asyncio
import logging
import time

from pyrogram.errors import FloodWait, InputUserDeactivated, PeerIdInvalid, UserIsBlocked

import config
from core import access, rich, ui
from core import text as T
from core.state import S, bot, db

log = logging.getLogger("promo")
SEEN = {}          # group -> kab DB me likha (har 6 ghante me ek baar)
LASTU = {}         # (chat, user) -> aakhri jawab
LASTC = {}         # chat -> aakhri jawab
cast = {"on": False, "stop": False}

TEXT = ("👋 <b>{name}</b>!\n"
        "🎁 Hamare saare channel aur <b>FREE kamai</b> ke link 👇\n\n"
        "💸 <b>ASB Links</b> — link chhota karo, har view par kamao\n"
        "🎁 <b>ASB Rewards</b> — roz free points, UPI / Google Play\n"
        "🎮 <b>ASB Games</b> — free games")

GONE_WORDS = ("forbidden", "not a member", "kicked", "private", "deactivated", "not found", "invalid", "write", "admin_required", "banned", "participant")


def buttons():
    """Admin ne badle hon to wahi, warna pehle se bane button (2-2 ek line me)."""
    rows = [x for x in (S["lbtns"] or []) if isinstance(x, (list, tuple)) and len(x) == 2 and str(x[1]).startswith(("http://", "https://", "tg://"))]
    if not rows:
        rows = [["📢 ASB Channel", config.CHANNEL_LINK], ["🎁 Free Codes channel", bot.join_link or config.FREECODES_LINK],
                ["💸 Link se kamao", config.ASB_LINKS], ["🎁 ASB Rewards", config.ASB_REWARDS_BOT],
                ["✅ Payment proof", config.PROOF_LINK], ["🎮 ASB Games", config.ASB_GAMES],
                ["👥 Group", bot.group_link or config.ASB_WEBSITE], ["🌐 Website", config.ASB_WEBSITE]]
    btns = [ui.u(t[:40], url) for t, url in rows if url]
    return [btns[i:i + 2] for i in range(0, len(btns), 2)]


def card(name=""):
    try:
        text = (S["ltext"] or TEXT).replace("{name}", T.esc(name or "Dost"))
    except Exception:
        text = TEXT.replace("{name}", "Dost")
    return text, ui.kb(*buttons())


async def seen(chat):
    """Bot jis group me hai uski list (sabko message ke liye)."""
    now = time.time()
    if now - SEEN.get(chat.id, 0) < 6 * 3600:
        return
    if len(SEEN) > 20000:
        SEEN.clear()
    SEEN[chat.id] = now
    try:
        await db.groups.update_one({"_id": chat.id}, {"$set": {"t": (chat.title or "")[:80], "at": int(now), "gone": False}}, upsert=True)
    except Exception as e:
        log.warning("group save: %s", e)


async def reply(client, message):
    """Links mode: kisi bhi message par link wala card. Group me ek user ko 2 min me ek hi baar (spam na lage)."""
    user = message.from_user
    if not user or user.is_bot:
        return
    chat = message.chat.id
    pm = chat == user.id
    now = time.time()
    gap = 3 if pm else 120
    if now - LASTU.get((chat, user.id), 0) < gap or (not pm and now - LASTC.get(chat, 0) < 4):
        return
    if len(LASTU) > 20000:
        LASTU.clear()
    LASTU[(chat, user.id)] = LASTC[chat] = now
    text, markup = card(user.first_name)
    try:
        k = await rich.send(client, chat, text, markup, reply_to=None if pm else message.id)
    except FloodWait as e:
        await asyncio.sleep(min(e.value, 30))
        return
    except Exception as e:
        log.info("links card: %s", e)
        return
    if not pm and k:
        await access.later_delete(chat, [k.id], S["delmin"])


# ───────── kisko bhejna hai ─────────
async def user_ids():
    return [u["_id"] async for u in db.users.find({"blk": {"$ne": True}, "ban": {"$ne": True}}, {"_id": 1})]


async def group_ids():
    gone = set()
    ids = []
    async for g in db.groups.find({}, {"gone": 1}):
        if isinstance(g.get("_id"), int):
            (gone.add(g["_id"]) if g.get("gone") else ids.append(g["_id"]))
    ids += [g for g in S.group_ids() if g not in ids]
    try:                                                   # purane bot ke groups (sirf padhte hain, kuch nahi likhte)
        async for g in db.old_groups.find({}, {"id": 1}):
            gid = g.get("id", g.get("_id"))
            if isinstance(gid, int) and gid < 0 and gid not in ids:
                ids.append(gid)
    except Exception:
        pass
    return [g for g in dict.fromkeys(ids) if g not in gone]


async def _mark_gone(gid):
    try:
        await db.groups.update_one({"_id": gid}, {"$set": {"gone": True, "at": int(time.time())}}, upsert=True)
    except Exception:
        pass


async def send_all(client, target, send, status=None, title="📣"):
    """target: u = users, g = groups, a = dono. send(chat_id) -> message ya None. Wapas: ginti."""
    got = {"done": 0, "blocked": 0, "fail": 0, "groups": 0, "users": 0}
    ids = []
    if target in ("g", "a"):
        ids += [(g, True) for g in await group_ids()]
    if target in ("u", "a"):
        ids += [(u, False) for u in await user_ids()]
    total = len(ids)
    for i, (cid, grp) in enumerate(ids, 1):
        if cast["stop"]:
            break
        for _try in range(3):
            try:
                await send(cid)
                got["done"] += 1
                got["groups" if grp else "users"] += 1
                break
            except FloodWait as e:
                await asyncio.sleep(min(e.value, 120) + 1)
            except (UserIsBlocked, InputUserDeactivated, PeerIdInvalid) as e:
                got["blocked"] += 1
                if grp:
                    await _mark_gone(cid)
                else:
                    await db.set_user(cid, blk=True)
                break
            except Exception as e:
                why = str(e).lower()
                if grp and any(w in why for w in GONE_WORDS):
                    got["blocked"] += 1
                    await _mark_gone(cid)
                else:
                    got["fail"] += 1
                break
        if status and i % 40 == 0:
            try:
                await status.edit_text(f"{title} Ja raha hai… {i} / {total}", reply_markup=ui.kb([ui.b("🛑 Roko", "bc|stop")]))
            except Exception:
                pass
        await asyncio.sleep(0.06)
    got["total"] = total
    return got


def report(got, began, stopped=False):
    return (f"{'🛑 Rok diya' if stopped else '✅ Bhej diya'}\n\n"
            f"📬 Pahuncha: <b>{got['done']}</b> (👥 {got['groups']} group · 👤 {got['users']} user)\n"
            f"🚫 Bot hataya / band kiya: {got['blocked']}\n⚠️ Nahi gaya: {got['fail']}\n⏱ {T.span(time.time() - began)}")


# ───────── apne aap jaane wala message ─────────
async def auto(client):
    hours = int(S["acast"] or 0)
    if not hours or cast["on"]:
        return
    last = int(await db.get_meta("acast_last", 0) or 0)
    if time.time() - last < hours * 3600:
        return
    await db.set_meta("acast_last", int(time.time()))
    cast.update(on=True, stop=False)
    began = time.time()
    try:
        old = {}
        async for g in db.groups.find({"am": {"$exists": True}}, {"am": 1}):
            old[g["_id"]] = g["am"]

        async def one(cid):
            text, markup = card("Dosto")
            k = await rich.send(client, cid, text, markup)
            if cid < 0 and k:
                if old.get(cid):                           # pichhla auto message hata do — group me kachra na ho
                    try:
                        await client.delete_messages(cid, [old[cid]])
                    except Exception:
                        pass
                await db.groups.update_one({"_id": cid}, {"$set": {"am": k.id, "gone": False}}, upsert=True)
            return k

        got = await send_all(client, S["acast_to"] or "g", one)
        try:
            await client.send_message(config.LOG_CHANNEL, "⏰ <b>Auto message</b> (har " + str(hours) + " ghante)\n" + report(got, began))
        except Exception:
            pass
    finally:
        cast["on"] = False
