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
from pyrogram.types import BotCommand, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, BotCommandScopeChat

import config
from core import access, indexer, logs, promo, stream, ui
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


async def setup_check(client, net=True):
    """Har cheez theek hai ya nahi, seedhi list. Join / group link bhi yahin taaza hote hain. Wapas: (text, sab theek?)
    net=False: shortlink ki site par test link mat banao."""
    rows, bad = [], set()

    def put(good, text, fix="", key=""):
        if not good:
            bad.add(key or text)
        rows.append(("✅ " if good else "❌ ") + text + ("" if good or not fix else f"\n     👉 {fix}"))

    async def admin_in(chat, label):
        try:
            c = await client.get_chat(chat)
            m = await client.get_chat_member(c.id, bot.id)
            good = str(getattr(m.status, "name", m.status)).upper() in ("ADMINISTRATOR", "OWNER")
            put(good, f"{label}: {esc(c.title)}", "Bot ko yahan admin banao", f"ch{chat}")
            return c if good else None
        except Exception as e:
            put(False, f"{label} <code>{chat}</code>", f"Bot ko yahan admin banao <i>({type(e).__name__})</i>", f"ch{chat}")

    for ch in S["channels"]:
        await admin_in(ch, "File channel")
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
            put(False, "Group ka link", "Bot ko group me admin banao", "group")
    else:
        put(False, "Search group nahi mila", "Bot ko group me jodo aur admin banao, baaki main khud pehchan lunga", "group")
    rows.append(f"✅ Database: {len(db.files)} chalu" + (f" (band: {len(db.dead)}, bot par koi asar nahi)" if db.dead else ""))
    if S["shortlink"] and net:
        link, why = await shorten(config.CHANNEL_LINK)
        put(bool(link), "ASB Links shortlink", why, "short")
    if S["stream"]:
        put(bool(config.PUBLIC_URL), "Stream / Download page", "Koyeb me PUBLIC_URL daalo (aapki Koyeb app ka link)", "url")
    bot.bad = bad - {"short", "url"}                      # ye do user ke admin banane se theek nahi hote
    return "🩺 <b>Setup check</b>\n\n" + "\n".join(rows) + ("\n\n🎉 Sab theek hai!" if not bad else "\n\n❌ wali cheez theek karte hi main khud jaan jaunga."), not bad


async def heal(client):
    """Bot ko baad me admin banaya ho to khud pehchano: link banao aur files padhna shuru karo."""
    if bot.bad:
        before = set(bot.bad)
        await setup_check(client, net=False)
        if before - bot.bad - {"start"} and not bot.bad:
            await access.tell_owner(client, "🎉 <b>Sab jud gaya!</b>\nChannel, group aur link, sab theek hai.", reply_markup=ui.kb([ui.b("🛠 Admin panel", "adm")]))
    for ch in S["channels"]:
        if f"ch{ch}" not in bot.bad and not indexer.state["on"] and not await db.get_meta(f"indexed:{ch}"):
            await first_index(client, ch)


async def first_index(client, ch):
    """Channel pehli baar padho aur maalik ko batao."""
    got = await indexer.run(client, only=ch, again=True)   # shuru se, taaki pehle ka adhoora kaam bhi poora ho
    if got and not got[0][3]:
        name, seen, new, _why = got[0]
        await access.tell_owner(client, f"📂 <b>{esc(name)}</b> poora padh liya!\n📁 Files: <b>{seen:,}</b>\n🆕 Nayi: <b>{new:,}</b>\n\nAb inme se koi bhi group me search hogi.")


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


USER_CMDS = [("start", "Bot shuru karo"), ("request", "File mangao"), ("top", "Is hafte ki pasand"), ("new", "Nayi files"), ("premium", "Premium plan"),
             ("refer", "Dost lao, premium pao"), ("alerts", "File aate hi khabar"), ("me", "Mera account"), ("redeem", "Gift code dalo"), ("asb", "ASB Rewards, Games, Links"), ("help", "Madad")]
OWNER_CMDS = [("admin", "Admin panel"), ("index", "Channel ki saari files padho"), ("channels", "Jude hue channel"), ("stats", "Poori ginti"), ("check", "Setup check"),
              ("addpremium", "ID din: premium do"), ("removepremium", "ID: premium hatao"), ("premiumusers", "Premium list"), ("broadcast", "Sabko message (users / groups)"), ("gcast", "Reply: sirf groups ko"), ("linksmode", "on / off: sirf hamare link"),
              ("shortlink", "on / off / site key"), ("requests", "Logon ki request"), ("ban", "ID: user ban"), ("unban", "ID: ban hatao"), ("delfile", "naam: file list se hatao"),
              ("logs", "Aakhri galtiyan"), ("restart", "Bot dobara chalu")]
GROUP_CMDS = [("request", "File mangao"), ("top", "Is hafte ki pasand"), ("new", "Nayi files"), ("asb", "ASB Rewards, Games, Links"), ("help", "Madad")]


async def set_commands(client):
    """User ko user wale, group me group wale, aur maalik ko sab commands dikhen."""
    def cmds(rows):
        return [BotCommand(c, d) for c, d in rows]
    for rows, scope in ((USER_CMDS, BotCommandScopeAllPrivateChats()), (GROUP_CMDS, BotCommandScopeAllGroupChats()), (OWNER_CMDS + USER_CMDS, BotCommandScopeChat(config.OWNER_ID))):
        try:
            await client.set_bot_commands(cmds(rows), scope=scope)
        except Exception as e:                             # maalik ne abhi /start na kiya ho to uska baad me lagega
            log.info("commands: %s", type(e).__name__)


async def on_start(client):
    """Bot chalu hote hi ek baar."""
    await set_commands(client)
    await stream.meter.sync(db)
    text, ok = await setup_check(client)
    last = int(await db.get_meta("boot_at", 0) or 0)
    await db.set_meta("boot_at", int(time.time()))
    if not ok or time.time() - last > 6 * 3600:            # baar baar restart par maalik ko pareshan mat karo
        await access.tell_owner(client, "🚀 <b>Bot chalu ho gaya</b>\n\n" + text, reply_markup=ui.kb([ui.b("🛠 Admin panel", "adm")]))
    await old_users_backup(client)
    await db.load_vocab()
    await heal(client)
    if not indexer.state["on"]:
        await indexer.quiet(client)


async def bandwidth(client):
    m = stream.meter
    await m.sync(db)
    for gb in (95, 80):
        if m.used > gb * 1024 ** 3:
            if await db.get_meta(f"{m.key}:{gb}") is None:
                await db.set_meta(f"{m.key}:{gb}", 1)
                await access.tell_owner(client, f"▶️ <b>Stream {gb} GB ho gaya is mahine</b>\nKoyeb free ki had 100 GB hai." + (" Ab stream agle mahine tak ruk gaya. Files Telegram me chalti rahengi." if gb == 95 and S["bwcap"] else ""))
            break


def start_all(client):
    todo = [every(15, deleter, client, first=10), every(1800, reminders, client, first=60), every(6 * 3600, weekly_backup, client, first=900),
            every(600, keep_awake, first=30), every(6 * 3600, indexer.quiet, client, first=6 * 3600), every(90, heal, client, first=90),
            every(60, bandwidth, client, first=60), every(86400, db.clean_top, first=3600), every(300, promo.auto, client, first=900), every(60, logs.flush_owner, client, first=60), once(on_start, client)]
    return [asyncio.ensure_future(t) for t in todo]


async def once(fn, *a):
    try:
        await fn(*a)
    except Exception as e:
        log.exception("%s: %s", fn.__name__, e)
