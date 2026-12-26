# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Peeche chalne wale kaam: delete, premium yaad dilana, backup, bot ko jagaye rakhna, setup check

import asyncio
import io
import json
import logging
import time

import aiohttp

import config
from core import access, indexer, ui
from core.shortlink import shorten
from core.state import S, bot, db
from core.text import esc, span

log = logging.getLogger("jobs")


async def every(seconds, fn, *a, first=0):
    await asyncio.sleep(first)
    while True:
        try:
            await fn(*a)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            log.warning("%s: %s", fn.__name__, e)
        await asyncio.sleep(seconds)


async def deleter(client):
    rows = await db.dels.find({"at": {"$lte": time.time()}}).sort("at", 1).limit(100).to_list(100)
    for r in rows:
        try:
            await client.delete_messages(r["c"], r["m"])
        except Exception as e:
            if time.time() - r["at"] < 600 and type(e).__name__ == "FloodWait":
                await asyncio.sleep(min(getattr(e, "value", 5), 30))
                continue
        await db.dels.delete_one({"_id": r["_id"]})
        await asyncio.sleep(0.05)


async def reminders(client):
    now = time.time()
    rows = await db.users.find({"pu": {"$gt": now, "$lt": now + 86400}, "rem": False}).to_list(500)
    for u in rows:
        await db.set_user(u["_id"], rem=True)
        try:
            await client.send_message(u["_id"], f"⏰ <b>Premium khatam hone wala hai</b>\nBaaki: <b>{span(u['pu'] - now)}</b>", reply_markup=ui.kb([ui.b("👑 Aage badhao", "prem")]))
        except Exception:
            pass
        await asyncio.sleep(0.05)


async def dump(col, limit=200000):
    out, n = [], 0
    async for d in col.find({}):
        out.append(d)
        n += 1
        if n >= limit:
            break
        if n % 500 == 0:
            await asyncio.sleep(0)
    return out


async def send_backup(client, name, data, caption):
    f = io.BytesIO(await asyncio.to_thread(lambda: json.dumps(data, ensure_ascii=False, default=str).encode()))
    f.name = name
    await client.send_document(config.LOG_CHANNEL, f, file_name=name, caption=caption)


async def backup(client):
    users = await dump(db.users)
    data = {"kab": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "users": users, "requests": await dump(db.reqs), "codes": await dump(db.codes),
            "settings": {k: v for k, v in S.v.items() if k != "sl_api"}}
    await send_backup(client, "ASB-Filter-backup-" + time.strftime("%Y-%m-%d") + ".json", data, f"💾 <b>Backup</b>\n👤 Users: {len(users)}")
    await db.set_meta("backup_at", int(time.time()))


async def weekly_backup(client):
    if time.time() - int(await db.get_meta("backup_at", 0) or 0) > 7 * 86400:
        await backup(client)


async def old_users_backup(client):
    """Purane bot ke users ki list pehli baar me hi file bana kar rakh do (sirf padhna, koi badlav nahi)."""
    if await db.get_meta("old_backup"):
        return
    users, groups = await dump(db.old_users), await dump(db.old_groups)
    if users or groups:
        slim = [{k: u.get(k) for k in ("id", "name")} for u in users]
        await send_backup(client, "Purane-users.json", {"users": slim, "groups": groups}, f"💾 <b>Purane bot ka data safe</b>\n👤 Users: <b>{len(users)}</b>\n👥 Groups: <b>{len(groups)}</b>\n\nDatabase me bhi waisa hi hai, kuch hataya nahi.")
    await db.set_meta("old_backup", int(time.time()))


async def keep_awake():
    """Koyeb free server 1 ghanta khaali rahe to so jata hai; khud ko jagate raho."""
    if config.PUBLIC_URL:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http:
            async with http.get(config.PUBLIC_URL + "/health") as r:
                await r.read()


async def setup_check(client):
    """Har cheez theek hai ya nahi, seedhi list. Wapas: (text, sab theek?)"""
    rows, ok = [], True

    def put(good, text, fix=""):
        nonlocal ok
        ok = ok and good
        rows.append(("✅ " if good else "❌ ") + text + ("" if good or not fix else f"\n     👉 {fix}"))

    async def admin_in(chat, label):
        try:
            c = await client.get_chat(chat)
            m = await client.get_chat_member(chat, bot.id)
            good = str(getattr(m.status, "name", m.status)).upper() in ("ADMINISTRATOR", "OWNER")
            put(good, f"{label}: {esc(c.title)}", "Bot ko yahan admin banao")
            return c if good else None
        except Exception:
            put(False, f"{label} <code>{chat}</code>", "Bot ko yahan admin banao")

    await admin_in(config.FILE_CHANNEL, "File channel")
    if S["join"]:
        c = await admin_in(S["join_ch"], "Join channel")
        if c:
            await make_join_link(client, c)
    await admin_in(config.LOG_CHANNEL, "Log channel")
    group = None
    for gid in reversed(S.group_ids()):
        try:
            group = await client.get_chat(gid)
            break
        except Exception:
            continue
    if group:
        put(True, f"Search group: {esc(group.title)}")
        try:
            bot.group_link = f"https://t.me/{group.username}" if group.username else await invite(client, group.id)
        except Exception:
            put(False, "Group ka link", "Bot ko group me admin banao")
    else:
        put(False, "Search group nahi mila", "Bot ko group me jodo aur admin banao, baaki main khud pehchan lunga")
    put(not db.dead, "Database: " + (f"{len(db.files)} chalu" if not db.dead else "band hai: " + ", ".join(db.dead)), "Bot chalta rahega, ye DB MongoDB par ruki hui hai")
    if S["shortlink"]:
        link, why = await shorten(config.CHANNEL_LINK)
        put(bool(link), "ASB Links shortlink", why)
    if S["stream"]:
        put(bool(config.PUBLIC_URL), "Stream / Download page", "Koyeb me PUBLIC_URL daalo (aapki Koyeb app ka link)")
    return "🩺 <b>Setup check</b>\n\n" + "\n".join(rows) + ("\n\n🎉 Sab theek hai!" if ok else "\n\nTheek karke /admin → Setup check dobara dabao."), ok


async def invite(client, chat_id, request=False):
    """Bot ka apna invite link: ek baar bana kar yaad rakho, taaki purane message ke link chalte rahein."""
    key = f"link:{chat_id}:{'req' if request else 'join'}"
    link = await db.get_meta(key)
    if not link:
        link = (await client.create_chat_invite_link(chat_id, name="ASB Filter Bot", creates_join_request=request)).invite_link
        await db.set_meta(key, link)
    return link


async def make_join_link(client, chat):
    """Join channel ka link: request wala ya seedha."""
    try:
        bot.join_link = f"https://t.me/{chat.username}" if chat.username and not S["join_req"] else await invite(client, chat.id, bool(S["join_req"]))
    except Exception as e:
        log.warning("join link: %s", e)


async def on_start(client):
    """Bot chalu hote hi ek baar."""
    text, ok = await setup_check(client)
    last = int(await db.get_meta("boot_at", 0) or 0)
    await db.set_meta("boot_at", int(time.time()))
    if not ok or time.time() - last > 6 * 3600:            # baar baar restart par maalik ko pareshan mat karo
        await access.tell_owner(client, "🚀 <b>Bot chalu ho gaya</b>\n\n" + text, reply_markup=ui.kb([ui.b("🛠 Admin panel", "adm")]))
    await old_users_backup(client)
    await db.load_vocab()
    await indexer.run(client)


def start_all(client):
    todo = [every(15, deleter, client, first=10), every(1800, reminders, client, first=60), every(6 * 3600, weekly_backup, client, first=900),
            every(600, keep_awake, first=30), every(6 * 3600, indexer.run, client, first=6 * 3600), once(on_start, client)]
    return [asyncio.ensure_future(t) for t in todo]


async def once(fn, *a):
    try:
        await fn(*a)
    except Exception as e:
        log.exception("%s: %s", fn.__name__, e)
