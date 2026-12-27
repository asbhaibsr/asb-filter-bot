# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Maalik ke seedhe commands. Jo /admin me button se hota hai wahi yahan ek line me.
# Aur: channel ka message forward karo → channel jud jaye; koi file bhejo → uska link mil jaye.

import asyncio
import os
import re

from pyrogram import Client, enums, filters

import config
from core import access, indexer, logs, rich, ui, wait
from core import text as T
from core.shortlink import clean_site, shorten
from core.state import S, db
from plugins import admin as A

mine = filters.private & filters.user(config.OWNER_ID)
PAGE = {"stats": "stats", "channels": "files", "requests": "reqs", "premiumusers": "plist", "look": "look", "settings": "set"}


def usage(text):
    return "✍️ Aise likho:\n" + text


@Client.on_message(filters.command(list(PAGE) + ["check"]) & mine)
async def pages(client, message):
    wait.drop(message.from_user.id)
    cmd = message.command[0].lower()
    if cmd == "check":
        k = await message.reply("🩺 Dekh raha hoon…")
        text, _ok = await A.jobs.setup_check(client)
        return await k.edit_text(text, reply_markup=ui.kb([ui.b("🔄 Dobara", "a|check")], A.HOME))
    text, markup = await A.PAGES[PAGE[cmd]]()
    await rich.send(client, message.chat.id, text, markup)


@Client.on_message(filters.command("index") & mine)
async def index_cmd(client, message):
    """/index            → saare jude channel, sirf nayi files
    /index all        → saare channel shuru se
    /index -100… | @naam | t.me/… link → naya channel jodo aur poora padho
    kisi channel ke message par reply karke bhi chalta hai"""
    arg = message.text.split(None, 1)[1].strip() if len(message.command) > 1 else ""
    rep = message.reply_to_message
    if not arg and rep and rep.forward_from_chat:
        return await offer(message, rep, now=client)
    k = await message.reply("📂 Shuru kar raha hoon…")
    if not arg or arg.lower() == "all":
        return A.start_index(client, k, again=bool(arg))
    ch, top = indexer.parse_channel(arg)
    if not ch:
        return await k.edit_text(usage("<code>/index</code> saari nayi files\n<code>/index all</code> shuru se sab\n<code>/index -1001234567890</code>\n<code>/index @channelname</code>\n<code>/index t.me/c/123456/789</code>\n\nYa channel ka koi message mujhe forward kar do."))
    chat, why = await indexer.connect(client, ch, top)
    if not chat:
        return await k.edit_text(f"❌ Ye channel nahi khula <i>({why})</i>.\n\nPehle bot ko us channel me <b>admin</b> banao, phir dobara bhejo.")
    A.start_index(client, k, only=chat.id, again=True)


async def offer(message, fwd, now=None):
    chat, mid = fwd.forward_from_chat, fwd.forward_from_message_id or 0
    indexer.TOP[chat.id] = max(indexer.TOP.get(chat.id, 0), mid)
    if now:
        k = await message.reply("📂 Shuru kar raha hoon…")
        return A.start_index(now, k, only=chat.id, again=True)
    have = chat.id in S["channels"]
    await message.reply(f"📢 <b>{T.esc(chat.title)}</b>\n<code>{chat.id}</code>\n\n" + ("✅ Ye channel juda hua hai." if have else "Is channel ka kya karun?"),
                        reply_markup=ui.kb([rich.blue(ui.b("♻️ Poora dobara padho" if have else "📂 Iski saari files padho", f"ca|file|{chat.id}"))],
                                           [ui.b("📢 User ko ye join karao", f"ca|join|{chat.id}")] if not have else [], A.HOME))


async def _fwd(_f, _c, m):
    c = m.forward_from_chat
    return bool(c) and c.type == enums.ChatType.CHANNEL


@Client.on_message(mine & filters.incoming & filters.create(_fwd), group=3)
async def forwarded(client, message):
    """Maalik ne kisi channel ka message bheja: jude channel ki file ho to link, warna channel jodne ka button."""
    if message.forward_from_chat.id in S["channels"]:
        d = indexer.doc_from(message)
        if d and await db.file(d["_id"]):
            return await message.reply(link_text(d), reply_markup=link_kb(d))
    await offer(message, message)


@Client.on_message(mine & filters.incoming & (filters.document | filters.video | filters.audio) & ~filters.create(_fwd), group=3)
async def upload(client, message):
    """Maalik ne seedhi file bheji: file channel me daalo, list me jodo, link do."""
    for ch in S["channels"]:
        try:
            m = await client.copy_message(ch, message.chat.id, message.id)
            m = await client.get_messages(ch, m.id)
        except Exception:
            continue
        d = indexer.doc_from(m)
        if d:
            new = await db.save_files([d])
            if new:
                await access.new_file_alerts(client, new)
            return await message.reply("✅ File channel me daal di.\n\n" + link_text(d), reply_markup=link_kb(d))
    await message.reply("❌ File channel me nahi daal paya. Bot ko file channel me admin banao (post karne ki ijazat ke saath).")


def link_text(d):
    return f"🎬 <b>{T.esc(d['name'])}</b>\n💾 {T.size(d['z'])}\n\n🔗 Is file ka link:\n<code>{access.file_link(d['_id'])}</code>"


def link_kb(d):
    return ui.kb([ui.u("📤 Share karo", "https://t.me/share/url?url=" + ui.quote(access.file_link(d["_id"])))])


@Client.on_message(filters.command(["addpremium", "add_premium", "removepremium", "remove_premium", "ban", "unban"]) & mine)
async def user_cmds(client, message):
    cmd = message.command[0].lower().replace("_", "")
    nums = re.findall(r"\d+", " ".join(message.command[1:]))
    need = 2 if cmd == "addpremium" else 1
    if len(nums) < need:
        return await message.reply(usage("<code>/addpremium 123456789 30</code>" if need == 2 else f"<code>/{cmd} 123456789</code>") + "\n\n(User ki ID uske /me me dikhti hai)")
    await A.answer(client, message, {"addpremium": "give", "removepremium": "take"}.get(cmd, cmd), " ".join(nums[:need]))


@Client.on_message(filters.command("shortlink") & mine)
async def shortlink_cmd(client, message):
    arg = message.command[1:]
    if len(arg) == 1 and arg[0].lower() in ("on", "off"):
        await S.put("shortlink", arg[0].lower() == "on")
    elif len(arg) == 2:
        link, why = await shorten(config.CHANNEL_LINK, arg[0], arg[1])
        try:
            await message.delete()                          # key chat me padi na rahe
        except Exception:
            pass
        if not link:
            return await client.send_message(message.chat.id, f"❌ Ye site / key nahi chali: <b>{T.esc(why)}</b>\nPurani wali hi lagi hai.")
        await S.put("sl_url", clean_site(arg[0]))
        await S.put("sl_api", arg[1])
        await S.put("shortlink", True)
    text, markup = await A.page_short()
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


@Client.on_message(filters.command(["linksmode", "links"]) & mine)
async def linksmode_cmd(client, message):
    """/linksmode on|off — search ki jagah sirf hamare link. /links — page"""
    arg = (message.command[1].lower() if len(message.command) > 1 else "")
    if arg in ("on", "off"):
        await S.put("lmode", arg == "on")
    text, markup = await A.page_promo()
    await message.reply(text, reply_markup=markup, disable_web_page_preview=True)


@Client.on_message(filters.command("delfile") & mine)
async def delfile(client, message):
    if len(message.command) < 2:
        return await message.reply(usage("<code>/delfile file ka naam</code>"))
    q = T.parse_query(message.text.split(None, 1)[1])
    files = (await db.search(q))[0][:10] if q["w"] else []
    if not files:
        return await message.reply("Ye file list me nahi hai.")
    await message.reply("🗑 Kaunsi file list se hatani hai? (Channel me waisi hi rahegi)", reply_markup=ui.kb(*[[ui.b("❌ " + ui.file_label(d, 55), "df|" + d["_id"])] for d in files]))


@Client.on_message(filters.command("logs") & mine)
async def logs_cmd(client, message):
    if len(logs.LINES) > 8:
        import io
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


