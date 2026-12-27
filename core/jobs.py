# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Peeche chalne wale kaam: delete, backup, bot ko jagaye rakhna, captcha ka time, group ke announcement.
# ⛔ Apne aap koi broadcast / links message NAHI jata. Sabko message sirf maalik ke bhejne par.

import asyncio
import io
import json
import logging
import time

import aiohttp
from pyrogram.types import BotCommand, BotCommandScopeAllChatAdministrators, BotCommandScopeAllGroupChats, BotCommandScopeAllPrivateChats, BotCommandScopeChat

import config
from core import gm, logs, nsfw, ui
from core.state import S, bot, db
from core.util import esc, tell_owner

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
        await db.dels.delete_one({"_id": r["_id"]})          # sirf "baad me delete karna hai" wali parchi
        await asyncio.sleep(0.05)


async def dump(col, limit=300000):
    out, n = [], 0
    async for d in col.find({}):
        out.append(d)
        n += 1
        if n >= limit:
            break
        if n % 500 == 0:
            await asyncio.sleep(0)
    return out


async def send_backup(client, name, data, caption, to=None):
    f = io.BytesIO(await asyncio.to_thread(lambda: json.dumps(data, ensure_ascii=False, default=str).encode()))
    f.name = name
    await client.send_document(to or config.LOG_CHANNEL, f, file_name=name, caption=caption)


GM_COLS = ("chats", "warns", "notes", "filters", "media", "acts", "stats", "logs")


async def backup(client, to=None):
    """Poora backup: users, groups, aur har group ki settings / warns / notes / filters."""
    users = await dump(db.users)
    data = {"kab": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "users": users, "groups": await dump(db.groups),
            "settings": S.v, **{"gm_" + c: await dump(db.col("asf_gm_" + c)) for c in GM_COLS}}
    await send_backup(client, "ASB-Guard-backup-" + time.strftime("%Y-%m-%d") + ".json", data,
                      f"💾 <b>Backup</b>\n👤 Users: {len(users)}\n👥 Groups: {len(data['groups'])}\n⚙️ Group settings: {len(data['gm_chats'])}", to=to)
    await db.set_meta("backup_at", int(time.time()))


async def weekly_backup(client):
    if time.time() - int(await db.get_meta("backup_at", 0) or 0) > 7 * 86400:
        await backup(client)


async def first_backup(client):
    """Naye (security) bot ke pehli baar chalte hi, kuch bhi badalne se pehle: purane bot ka poora data file me (sirf padhna)."""
    if await db.get_meta("guard_backup"):
        return
    old_u, old_g = await dump(db.old_users), await dump(db.old_groups)
    users, groups = await dump(db.users), await dump(db.groups)
    data = {"kab": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()), "old_users": old_u, "old_groups": old_g, "users": users, "groups": groups,
            "settings": await db.get_meta("settings", {}), **{"gm_" + c: await dump(db.col("asf_gm_" + c)) for c in GM_COLS}}
    cap = (f"💾 <b>Security bot se pehle ka poora backup</b>\n👤 Purane users: <b>{len(old_u)}</b>\n👥 Purane groups: <b>{len(old_g)}</b>\n"
           f"👤 Bot users: <b>{len(users)}</b>\n👥 Bot groups: <b>{len(groups)}</b>\n\nDatabase me sab waisa hi hai, kuch hataya nahi.")
    for to in (config.LOG_CHANNEL, config.OWNER_ID):
        try:
            await send_backup(client, "Pehle-ka-backup-" + time.strftime("%Y-%m-%d") + ".json", data, cap, to=to)
            await db.set_meta("guard_backup", int(time.time()))
            return
        except Exception as e:
            log.warning("pehla backup %s: %s", to, type(e).__name__)


async def keep_awake():
    """Koyeb free server 1 ghanta khaali rahe to so jata hai; khud ko jagate raho."""
    if config.PUBLIC_URL:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as http:
            async with http.get(config.PUBLIC_URL + "/health") as r:
                await r.read()


async def captcha_timeout(client):
    """Jisne time par captcha nahi dabaya: group se hatao (wapas aa sakta hai)."""
    for r in await gm.captcha_late():
        await gm.captcha_done(r["chat"], r["uid"], "late")
        try:
            await client.ban_chat_member(r["chat"], r["uid"])
            await asyncio.sleep(1)
            await client.unban_chat_member(r["chat"], r["uid"])
            await gm.count(r["chat"], captcha_fail=1, kicks=1)
            await gm.log(r["chat"], "captcha_kick", type("U", (), {"id": r["uid"], "first_name": ""})(), "captcha nahi dabaya")
        except Exception as e:
            log.info("captcha kick: %s", type(e).__name__)
        if r.get("mid"):
            try:
                await client.delete_messages(r["chat"], [r["mid"]])
            except Exception:
                pass


async def announcements(client):
    """Group admin ne jo announcement lagaya (/announce) wahi, usi group me. Maalik ka broadcast nahi."""
    now = time.time()
    async for d in db.col("asf_gm_chats").find({"ann": {"$exists": True}}, {"ann": 1}):
        anns, changed = d.get("ann") or [], False
        if not anns or not S.group_ok(d["_id"]):
            continue
        for a in anns:
            if a.get("next", 0) <= now:
                a["next"] = now + a["h"] * 3600
                changed = True
                try:
                    await client.send_message(d["_id"], a["t"], disable_web_page_preview=True)
                except Exception as e:
                    log.info("announce %s: %s", d["_id"], type(e).__name__)
        if changed:
            await gm.set_chat(d["_id"], ann=anns)


async def lift_lockdowns(client):
    """Raid wala lockdown apne aap khatam (admin ka khud lagaya hua nahi)."""
    now = time.time()
    async for d in db.col("asf_gm_chats").find({"lockdown": True}, {"lock_until": 1, "perms": 1, "lang": 1}):
        until = d.get("lock_until") or 0
        if until and until < now:
            from plugins.group_cmds import lockdown_off
            await lockdown_off(client, d["_id"], d)


async def setup_check(client):
    """Har cheez theek hai ya nahi, seedhi list. Wapas: (text, sab theek?)"""
    rows, bad = [], False

    def put(good, text, fix=""):
        nonlocal bad
        bad = bad or not good
        rows.append(("✅ " if good else "❌ ") + text + ("" if good or not fix else f"\n     👉 {fix}"))

    try:
        c = await client.get_chat(config.LOG_CHANNEL)
        m = await client.get_chat_member(c.id, bot.id)
        put(str(getattr(m.status, "name", m.status)).upper() in ("ADMINISTRATOR", "OWNER"), f"Log channel: {esc(c.title)}", "Bot ko yahan admin banao")
    except Exception as e:
        put(False, f"Log channel <code>{config.LOG_CHANNEL}</code>", f"Bot ko yahan admin banao <i>({type(e).__name__})</i>")
    ok = 0
    for gid in S.group_ids():
        try:
            g = await client.get_chat(gid)
            m = await client.get_chat_member(g.id, bot.id)
            admin = str(getattr(m.status, "name", m.status)).upper() in ("ADMINISTRATOR", "OWNER")
            put(admin, f"Group: {esc(g.title)}", "Bot ko yahan admin banao (delete, ban, pin, invite)")
            ok += admin
            if gid == config.GROUP_ID and not bot.group_link:
                try:
                    bot.group_link = f"https://t.me/{g.username}" if g.username else (await client.create_chat_invite_link(g.id, name="ASB Guard")).invite_link
                except Exception:
                    pass
        except Exception:
            continue
    rows.append(f"👥 Chalu groups: <b>{len(S.group_ids())}</b> (admin: {ok})")
    if nsfw.available():
        st = nsfw.STATS
        avg = st["ms"] // st["frames"] if st["frames"] else 0
        rows.append(f"🔞 Gandi photo model (bot ka apna): ✅ chalu · jaanchi: {st['checked']} · pakdi: {st['bad']} · chhodi (bheed): {st['skipped']}"
                    + (f" · ek frame ~{avg} ms" if avg else "") + f" · memory ~{nsfw.memory_mb()} MB")
    else:
        put(False, "🔞 Gandi photo model", "onnxruntime / numpy install nahi hue ya models/open_nsfw.onnx nahi mila — Koyeb par Redeploy karo")
    rows.append("🤖 OpenAI photo check (extra, zaroori nahi): " + ("✅ key lagi hai" if config.OPENAI_API_KEY else "⚪ band — bot ka apna model kaafi hai"))
    rows.append("✅ Database chalu")
    return "🩺 <b>Setup check</b>\n\n" + "\n".join(rows) + ("\n\n🎉 Sab theek hai!" if not bad else ""), not bad


USER_CMDS = [("start", "Bot shuru karo"), ("asb", "ASB Rewards, Games, Links"), ("help", "Madad")]
GROUP_CMDS = [("rules", "Group ke rules"), ("report", "Admin ko batao (reply karke)"), ("warns", "Meri warnings"), ("asb", "ASB Rewards, Games, Links"), ("help", "Madad")]
ADMIN_CMDS = [("settings", "Group settings (button se)"), ("warn", "Warning do"), ("warnings", "Warning list"), ("mute", "Mute karo"), ("unmute", "Mute hatao"),
              ("ban", "Ban karo"), ("unban", "Ban hatao"), ("kick", "Nikalo"), ("clean", "Aakhri message saaf"), ("purge", "Reply se ab tak saaf"),
              ("lock", "Kuch band karo"), ("unlock", "Kholo"), ("lockdown", "Emergency lockdown"), ("unlockdown", "Lockdown khatam"), ("filter", "Auto jawab"),
              ("addword", "Gaali list me jodo"), ("blockmedia", "Reply: sticker / GIF band"), ("scan", "Reply: photo kitni gandi"), ("reports", "Aakhri actions"), ("stats", "Group ki ginti"),
              ("rules", "Rules"), ("setrules", "Rules likho"), ("setwelcome", "Welcome likho"), ("lang", "hi / en"), ("backup", "Settings backup"), ("help", "Saari commands")]
OWNER_CMDS = [("admin", "Admin dashboard"), ("stats", "Poori ginti"), ("groups", "Groups aur ijazat"), ("broadcast", "Sabko message (khud)"), ("gcast", "Reply: sirf groups"),
              ("ucast", "Reply: sirf users"), ("check", "Setup check"), ("backup", "Poora backup"), ("logs", "Aakhri galtiyan"), ("restart", "Bot dobara chalu")]


async def set_commands(client):
    def cmds(rows):
        return [BotCommand(c, d) for c, d in rows]
    for rows, scope in ((USER_CMDS, BotCommandScopeAllPrivateChats()), (GROUP_CMDS, BotCommandScopeAllGroupChats()),
                        (ADMIN_CMDS, BotCommandScopeAllChatAdministrators()), (OWNER_CMDS + USER_CMDS, BotCommandScopeChat(config.OWNER_ID))):
        try:
            await client.set_bot_commands(cmds(rows), scope=scope)
        except Exception as e:
            log.info("commands: %s", type(e).__name__)


async def on_start(client):
    """Bot chalu hote hi ek baar."""
    await first_backup(client)
    await gm.nsfw_load()
    await set_commands(client)
    text, ok = await setup_check(client)
    last = int(await db.get_meta("boot_at", 0) or 0)
    await db.set_meta("boot_at", int(time.time()))
    if not ok or time.time() - last > 6 * 3600:
        await tell_owner(client, "🚀 <b>ASB Group Guard chalu</b>\n\n" + text, reply_markup=ui.kb([ui.b("🛠 Admin dashboard", "adm")]))


def start_all(client):
    todo = [every(15, deleter, client, first=10), every(6 * 3600, weekly_backup, client, first=1800), every(600, keep_awake, first=30),
            every(30, captcha_timeout, client, first=20), every(60, announcements, client, first=120), every(60, lift_lockdowns, client, first=60),
            every(60, logs.flush_owner, client, first=60), once(on_start, client)]
    return [asyncio.ensure_future(t) for t in todo]


async def once(fn, *a):
    try:
        await fn(*a)
    except Exception as e:
        log.exception("%s: %s", fn.__name__, e)
