# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# File channel me nayi file aaye to khud save, aur join channel ke aane-jaane wale

import logging

from pyrogram import Client, enums, filters

import config
from core import access, indexer
from core.state import S, db

log = logging.getLogger("channel")


@Client.on_message(filters.chat(config.FILE_CHANNEL) & (filters.document | filters.video | filters.audio), group=5)
async def new_file(client, message):
    d = indexer.doc_from(message)
    if not d:
        return
    new = await db.save_files([d])
    if new:
        await access.new_file_alerts(client, new)


@Client.on_chat_join_request()
async def join_request(client, req):
    if req.chat.id == S["join_ch"]:
        await db.touch(req.from_user.id, req.from_user.first_name, req.from_user.username)
        await db.set_user(req.from_user.id, jr=True)


@Client.on_chat_member_updated()
async def member_change(client, up):
    if up.chat.id != S["join_ch"]:
        return
    new = up.new_chat_member
    gone = not new or new.status in (enums.ChatMemberStatus.LEFT, enums.ChatMemberStatus.BANNED)
    user = (new or up.old_chat_member).user
    if gone and user:                                      # channel chhod diya → agli file par phir join
        access.MEMBER.pop(user.id, None)
        if (await db.user(user.id)).get("jr"):
            await db.set_user(user.id, jr=False)
