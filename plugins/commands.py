# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Maalik ke seedhe commands (private me). Jo /admin me button se hota hai wahi yahan ek line me.

import asyncio
import io
import os

from pyrogram import Client, filters

import config
from core import gm, jobs, logs, rich, ui, wait
from plugins import admin as A

mine = filters.private & filters.user(config.OWNER_ID)


@Client.on_message(filters.command(["stats", "groups", "check", "backup"]) & mine)
async def pages(client, message):
    wait.drop(message.from_user.id)
    cmd = message.command[0].lower()
    if cmd == "check":
        k = await message.reply("🩺 Dekh raha hoon…")
        text, _ok = await jobs.setup_check(client)
        return await k.edit_text(text, reply_markup=ui.kb([ui.b("🔄 Dobara", "a|check")], A.HOME))
    if cmd == "backup":
        k = await message.reply("💾 Bana raha hoon…")
        try:
            await jobs.backup(client, to=message.chat.id)
            return await k.edit_text("✅ Backup upar bhej diya.")
        except Exception as e:
            return await k.edit_text(f"❌ Backup nahi bana: {type(e).__name__}")
    text, markup = await (A.page_groups(0) if cmd == "groups" else A.page_home())
    await rich.send(client, message.chat.id, text, markup)


@Client.on_message(filters.command(["broadcast", "gcast", "ucast"]) & mine)
async def broadcast_cmd(client, message):
    """/broadcast = poochho kisko · /gcast = sirf groups · /ucast = sirf users (kisi message ke reply me)"""
    cmd = message.command[0].lower()
    r = message.reply_to_message
    if r and cmd in ("gcast", "ucast"):
        t = "g" if cmd == "gcast" else "u"
        return await r.reply(f"📣 Ye message <b>{'saare groups' if t == 'g' else 'saare users'}</b> ko bhej dun?", quote=True,
                             reply_markup=ui.kb([rich.green(ui.b("✅ Haan, bhejo", f"bc|go|{r.id}|{t}")), ui.b("❌ Nahi", "adm")]))
    if r:
        return await r.reply("📣 Ye message <b>kisko</b> bhejun?", quote=True, reply_markup=A.cast_kb(r.id))
    wait.ask(message.from_user.id, "adm_cast")
    await message.reply("📣 Jo bhejna hai wo yahan bhejo (text, photo, video…). Phir poochunga: users, groups ya dono.\n\n"
                        "Tip: kisi message ke reply me <code>/gcast</code> = sirf groups, <code>/ucast</code> = sirf users.")


@Client.on_message(filters.command(["gblock", "gunblock"]) & mine)
async def gblock(client, message):
    """Saare groups me ek sticker / GIF / photo / pack band: us par reply karke /gblock (pack ke liye /gblock pack)"""
    from core import media
    rep = message.reply_to_message
    got = media.info(rep) if rep else None
    if not got:
        return await message.reply("Kisi sticker / GIF / photo par reply karke /gblock likho. Poora pack: /gblock pack")
    kind, uid, pack, thumb = got
    if message.command[0].lower() == "gunblock":
        for k, key in (("uid", uid), ("fp", uid), ("pack", pack)):
            if key:
                await gm.del_media(0, k, key)
        return await message.reply("✅ Saare groups me allowed.")
    if len(message.command) > 1 and message.command[1].lower() == "pack" and pack:
        await gm.add_media(0, "pack", pack, label=pack)
        return await message.reply(f"🚫 Saare groups me pack <b>{pack}</b> band.")
    await gm.add_media(0, "uid", uid, label=kind)
    fp = await media.fingerprint(client, uid, thumb)
    if fp is not None:
        await gm.add_media(0, "fp", uid, fp=format(fp, "016x"), label=kind)
    await message.reply(f"🚫 Saare groups me ye {kind} band" + (" (milte julte bhi)." if fp is not None else "."))


@Client.on_message(filters.command(["linksmode", "links"]) & mine)
async def linksmode_cmd(client, message):
    arg = (message.command[1].lower() if len(message.command) > 1 else "")
    if arg in ("on", "off"):
        from core.state import S
        await S.put("lmode", arg == "on")
    text, markup = await A.page_promo()
    await message.reply(text, reply_markup=markup, disable_web_page_preview=True)


@Client.on_message(filters.command("logs") & mine)
async def logs_cmd(client, message):
    if len(logs.LINES) > 8:
        f = io.BytesIO("\n\n".join(logs.LINES).encode())
        f.name = "galtiyan.txt"
        await client.send_document(message.chat.id, f, file_name="galtiyan.txt", caption="🧾 Aakhri galtiyan")
    text, markup = await A.page_logs()
    await message.reply(text, reply_markup=markup)


@Client.on_message(filters.command("restart") & mine)
async def restart(client, message):
    await message.reply("♻️ Bot dobara chalu ho raha hai, 1 minute ruko…")
    await asyncio.sleep(1)
    os._exit(1)                                             # Koyeb khud dobara chala deta hai
