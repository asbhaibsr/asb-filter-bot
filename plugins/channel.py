# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# File channel me nayi file aaye to khud save, aur join channel ke aane-jaane wale

import asyncio
import logging

from pyrogram import Client, enums, filters

from core import access, indexer, jobs, ui
from core import text as T
from core.state import S, bot, db, is_owner

log = logging.getLogger("channel")


JOBS = set()


def later(coro):
    t = asyncio.ensure_future(coro)
    JOBS.add(t)
    t.add_done_callback(JOBS.discard)


async def _file_channel(_f, _c, m):
    return m.chat.id in S["channels"]


@Client.on_message(filters.create(_file_channel) & (filters.document | filters.video | filters.audio), group=5)
async def new_file(client, message):
    indexer.TOP[message.chat.id] = max(indexer.TOP.get(message.chat.id, 0), message.id)
    d = indexer.doc_from(message)
    if not d:
        return
    new = await db.save_files([d])
    if new:
        await access.new_file_alerts(client, new)


@Client.on_chat_join_request()
async def join_request(client, req):
    if req.chat.id != S["join_ch"]:
        return
    u = req.from_user
    await db.touch(u.id, u.first_name, u.username)
    await db.set_user(u.id, jr=True)
    if S["approve"]:
        try:
            await client.approve_chat_join_request(req.chat.id, u.id)
        except Exception as e:
            log.warning("approve: %s", type(e).__name__)
    if S["join_req"] or S["approve"]:
        await access.joined_now(client, u.id, u.first_name)


GONE = (enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED)


@Client.on_chat_member_updated()
async def member_change(client, up):
    new, old = up.new_chat_member, up.old_chat_member
    user = (new or old).user if (new or old) else None
    if not user:
        return
    if user.id == bot.id:                                  # khud bot ko joda / admin banaya
        return await me_changed(client, up)
    if up.chat.id != S["join_ch"]:
        return
    if not new or new.status in GONE:                      # channel chhod diya → agli file par phir join
        access.MEMBER.pop(user.id, None)
        if (await db.user(user.id)).get("jr"):
            await db.set_user(user.id, jr=False)
    elif not old or old.status in GONE:                    # abhi joda → maangi hui file khud bhejo
        await access.joined_now(client, user.id, user.first_name)


async def me_changed(client, up):
    chat, new = up.chat, up.new_chat_member
    admin = bool(new) and new.status == enums.ChatMemberStatus.ADMINISTRATOR
    bot.bad.add(f"ch{chat.id}")                            # haalat badli: dobara jaancho
    if not admin:
        return
    if chat.id in S["channels"] or chat.id == S["join_ch"] or S.group_ok(chat.id):
        return later(jobs.heal(client))
    if chat.type == enums.ChatType.CHANNEL and up.from_user and is_owner(up.from_user.id):
        bot.bad.discard(f"ch{chat.id}")
        await access.tell_owner(client, f"📢 <b>{T.esc(chat.title)}</b> me mujhe admin bana diya.\n\nIs channel ka kya karun?",
                                reply_markup=ui.kb([ui.b("📂 Iski saari files padho", f"ca|file|{chat.id}")], [ui.b("📢 User ko ye join karao", f"ca|join|{chat.id}")], [ui.b("❌ Kuch nahi", "adm")]))
