# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Group me file search

import re
import time

from pyrogram import Client, filters
from pyrogram.errors import MessageNotModified

from core import access, results, ui
from core import text as T
from core.state import S, bot, is_owner

LINK = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|@\w{4,})", re.I)
LAST = {}


async def ask_owner_group(client, chat):
    """Anjaan group: maalik se ek button me poochho."""
    await access.tell_owner(client, f"👥 <b>{T.esc(chat.title)}</b>\n<code>{chat.id}</code>\n\nIs group me file search chalu karun?", key=f"grp{chat.id}", every=86400,
                            reply_markup=ui.kb([ui.b("✅ Haan, chalu karo", f"ga|{chat.id}"), ui.b("❌ Nahi", "x")]))


@Client.on_message(filters.group & filters.text & filters.incoming & ~filters.via_bot, group=2)
async def group_search(client, message):
    text = (message.text or "").strip()
    if not text or text[0] in "/!#." or (message.from_user and message.from_user.is_bot):
        return
    if not S.group_ok(message.chat.id):
        return await ask_owner_group(client, message.chat)
    if S["maint"] or len(text) > 90 or "\n" in text or LINK.search(text):
        return
    user = message.from_user
    uid = user.id if user else 0
    if uid and time.time() - LAST.get(uid, 0) < 1.2:       # ek user lagataar na bheje
        return
    if len(LAST) > 5000:
        LAST.clear()
    LAST[uid] = time.time()
    q, s = await results.find(text, uid, who=user.mention if user else "")
    if q["chat"] or not q["w"]:
        return
    if s:
        out, markup = results.view(s)
        k = await message.reply(out, reply_markup=markup, disable_web_page_preview=True, quote=True)
        return await access.later_delete(message.chat.id, [k.id], S["delmin"])
    if len(q["w"]) > 5 and not q["asked"]:                  # lambi baat-cheet par "nahi mila" mat bolo
        return
    k = await message.reply(f"😕 <b>{T.esc(text[:60])}</b> nahi mila.\n\n✏️ Spelling Google par dekh lo\n📝 Ya request bhej do, aate hi khabar milegi", quote=True,
                            reply_markup=ui.kb([ui.u("✏️ Spelling dekho", "https://www.google.com/search?q=" + ui.quote(text[:60] + " movie")), ui.b("📝 Request bhejo", results.ask_key(text))]))
    await access.later_delete(message.chat.id, [k.id], 2)


@Client.on_callback_query(filters.regex(r"^s\|[0-9a-f]{8}\|[mpqls]\|"))
async def search_btn(client, q):
    _s, sid, what, val = q.data.split("|", 3)
    s = results.LIVE.get(sid)
    if not s:
        return await q.answer("⌛ Ye list purani ho gayi. Naam dobara likho.", show_alert=True)
    if s["uid"] and s["uid"] != q.from_user.id:
        return await q.answer("Ye kisi aur ki search hai. Aap apna naam likho 🙂", show_alert=True)
    text, markup = results.press(s, what, val)
    try:
        await q.message.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
    except MessageNotModified:
        pass
    await q.answer()


@Client.on_message(filters.new_chat_members & filters.group, group=3)
async def added(client, message):
    if not any(m.id == bot.id for m in message.new_chat_members or []):
        return
    by = message.from_user
    if by and is_owner(by.id):
        if not S.group_ok(message.chat.id):
            await S.put("groups", S["groups"] + [message.chat.id])
        await message.reply("✅ <b>Search chalu hai!</b>\n\nMujhe admin bana do, phir yahan file ka naam likho.")
    elif not S.group_ok(message.chat.id):
        await ask_owner_group(client, message.chat)


@Client.on_message(filters.command("setgroup") & filters.group)
async def setgroup(client, message):
    if not message.from_user or not is_owner(message.from_user.id):
        return
    if not S.group_ok(message.chat.id):
        await S.put("groups", S["groups"] + [message.chat.id])
    await message.reply("✅ Is group me search chalu hai.")


@Client.on_message(filters.migrate_to_chat_id | filters.migrate_from_chat_id, group=4)
async def moved(client, message):
    """Chhota group supergroup bane to uski ID badal jati hai — nayi bhi jod lo."""
    old, new = message.migrate_from_chat_id or message.chat.id, message.migrate_to_chat_id or message.chat.id
    if S.group_ok(old) and not S.group_ok(new):
        await S.put("groups", S["groups"] + [new])


@Client.on_message(filters.command("id"))
async def id_cmd(client, message):
    t = f"🆔 Chat: <code>{message.chat.id}</code>"
    if message.from_user:
        t += f"\n👤 Aap: <code>{message.from_user.id}</code>"
    r = message.reply_to_message
    if r and r.forward_from_chat:
        t += f"\n📢 {T.esc(r.forward_from_chat.title)}: <code>{r.forward_from_chat.id}</code>"
    await message.reply(t)
