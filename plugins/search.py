# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Group me file search

import re
import time

from pyrogram import Client, filters
from pyrogram.types import InlineQueryResultArticle, InputTextMessageContent

from core import access, promo, results, rich, rush, ui
from core import text as T
from core.state import S, bot, db, is_owner, premium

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
    await promo.seen(message.chat)
    if S["lmode"]:                                         # 🔗 links mode: result nahi, sirf hamare link
        if not LINK.search(text) and not S["maint"]:
            await promo.reply(client, message)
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
    chat = message.chat.id
    q, s = await results.find(text, uid, who=user.mention if user else "")
    if q["chat"] or not q["w"]:
        return
    if not s and len(q["w"]) > 5 and not q["asked"]:       # lambi baat-cheet par "nahi mila" mat bolo
        return
    vip = False
    if rush.line.busy(chat):                               # bheed: line me lagao, aur user ko dikhao ki dekh liya
        vip = premium({**await db.user(uid), "_id": uid}) if uid else False
        try:
            await client.send_reaction(chat, message.id, emoji="👀")
        except Exception:
            pass
    if not await rush.line.enter(chat, vip):
        return
    out, markup = results.view(s) if s else await results.nothing(q, text)
    k = await rich.send(client, chat, out, markup, reply_to=message.id)
    await access.later_delete(chat, [k.id], S["delmin"] if s else 2)


@Client.on_callback_query(filters.regex(r"^s\|[0-9a-f]{8}\|[mpnlqsey]\|"))
async def search_btn(client, q):
    _s, sid, what, val = q.data.split("|", 3)
    s = results.LIVE.get(sid)
    if not s:
        return await q.answer("⌛ Ye list purani ho gayi. Naam dobara likho.", show_alert=True)
    if s["uid"] and s["uid"] != q.from_user.id:
        return await q.answer("Ye kisi aur ki search hai. Aap apna naam likho 🙂", show_alert=True)
    await q.answer()
    await rich.edit(q.message, *results.press(s, what, val))


@Client.on_callback_query(filters.regex(r"^dy\|\w+$"))
async def did_you_mean(client, q):
    text = results.ASKED.get(q.data[3:])
    pm = q.message.chat.id == q.from_user.id
    _q, s = await results.find(text or "", q.from_user.id, who="" if pm else q.from_user.mention, pm=pm)
    if not s:
        return await q.answer("⌛ Ye purana ho gaya. Naam dobara likho.", show_alert=True)
    await q.answer()
    await rich.edit(q.message, *results.view(s))


@Client.on_inline_query()
async def inline(client, iq):
    """Kisi bhi chat me: @bot naam (BotFather me inline on hona chahiye)"""
    text = (iq.query or "").strip()
    rows = []
    if S["lmode"]:
        return await iq.answer([], cache_time=60, is_personal=True, switch_pm_text="🎁 ASB — free kamai ke link", switch_pm_parameter="home")
    if S["inline"] and not S["maint"] and len(text) >= 2:
        _q, s = await results.find(text, iq.from_user.id)
        for d in (s["files"][:20] if s else []):
            about = " · ".join(x for x in (T.size(d.get("z")), d.get("q"), ", ".join(d.get("l") or [])) if x)
            rows.append(InlineQueryResultArticle(title=d["name"][:100], description=about, id=d["_id"],
                                                 input_message_content=InputTextMessageContent(f"🎬 <b>{T.esc(d['name'])}</b>\n💾 {T.esc(about)}", disable_web_page_preview=True),
                                                 reply_markup=ui.kb([ui.u("📥 File lo", access.file_link(d["_id"]))])))
    await iq.answer(rows, cache_time=30, is_personal=True, switch_pm_text="" if rows else ("Naam likho" if len(text) < 2 else "Nahi mila, request bhejo"), switch_pm_parameter="" if rows else "home")


@Client.on_message(filters.new_chat_members & filters.group, group=3)
async def added(client, message):
    if not any(m.id == bot.id for m in message.new_chat_members or []):
        return
    promo.SEEN.pop(message.chat.id, None)
    await promo.seen(message.chat)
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
