# ASB Filter Bot — group management (admin panel → On/Off → Group commands se chalu hota hai)
# Ye file VJ-FILTER-BOT (@VJ_Bots, YT @Tech_VJ, GPL-2.0) wale repo ke group management par bani hai. Unka credit yahan rakhna zaroori hai.
# ban/kick/mute/warn, promote, pin, purge, welcome/goodbye, rules, notes, filters, blacklist, antilink, antiflood

import asyncio
import logging
import re
import time
from datetime import datetime, timedelta

from pyrogram import Client, enums, filters
from pyrogram.types import ChatPermissions, ChatPrivileges, InlineKeyboardButton, InlineKeyboardMarkup

from config import SPAM_BLOCK_TIME, SPAM_MSG_LIMIT, SPAM_TIME_WINDOW
from core import gm as mdb
from core.gm import clear_admin_cache, delete_later, get_file_id, is_group_admin, parse_time, parser, split_quotes
from core.state import S, bot


async def _on(_f, _c, m):
    return S["rose"] and S.group_ok(m.chat.id)

logger = logging.getLogger(__name__)
GROUP = filters.group & filters.create(_on)
_CHAT_CACHE = {}      # chat_id -> (settings, time)
_FLOOD = {}           # (chat, user) -> [timestamps]
LINK_RE = re.compile(r"(https?://|www\.|t\.me/|telegram\.me/|\.com\b|\.in\b|\.xyz\b)", re.I)


async def gm(chat_id):
    hit = _CHAT_CACHE.get(chat_id)
    if hit and time.time() - hit[1] < 60:
        return hit[0]
    data = await mdb.get_chat(chat_id)
    _CHAT_CACHE[chat_id] = (data, time.time())
    return data


async def gm_set(chat_id, **values):
    await mdb.set_chat(chat_id, **values)
    _CHAT_CACHE.pop(chat_id, None)


def mention(user):
    return user.mention if user else "user"


async def need_admin(client, message) -> bool:
    if not message.from_user:
        await message.reply("Anonymous admin mode band karke try karo.")
        return False
    if not await is_group_admin(client, message.chat.id, message.from_user.id):
        await message.reply("Ye command sirf group admin ke liye hai.")
        return False
    return True


async def get_target(client, message):
    """Reply wala user, ya /cmd @username / id. Returns (user, baaki_text)."""
    parts = message.text.split(None, 2) if message.text else []
    if message.reply_to_message and message.reply_to_message.from_user:
        rest = message.text.split(None, 1)[1] if len(parts) > 1 else ""
        return message.reply_to_message.from_user, rest
    if len(parts) > 1:
        ident = parts[1]
        try:
            user = await client.get_users(int(ident) if ident.lstrip("-").isdigit() else ident)
            return user, parts[2] if len(parts) > 2 else ""
        except Exception:
            await message.reply("Ye user nahi mila. Uske message par reply karke command do.")
            return None, ""
    await message.reply("Kis par? User ke message par reply karo ya @username likho.")
    return None, ""


async def protected(client, message, user) -> bool:
    if user.id == bot.id:
        await message.reply("Main khud par ye nahi kar sakta 🙂")
        return True
    if await is_group_admin(client, message.chat.id, user.id):
        await message.reply("Admin par ye action nahi ho sakta.")
        return True
    return False


async def _act(client, message, action, user, seconds=0, reason=""):
    chat = message.chat.id
    extra = {"until_date": datetime.now() + timedelta(seconds=seconds)} if seconds else {}
    try:
        if action == "ban":
            await client.ban_chat_member(chat, user.id, **extra)
        elif action == "kick":
            await client.ban_chat_member(chat, user.id)
            await asyncio.sleep(1)
            await client.unban_chat_member(chat, user.id)
        elif action == "mute":
            await client.restrict_chat_member(chat, user.id, ChatPermissions(), **extra)
        return True
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{e}</code>\nMujhe admin banao aur ban/restrict ka right do.")
        return False


# ══════════════ BAN / KICK / MUTE ══════════════
@Client.on_message(filters.command(["ban", "tban", "sban"]) & GROUP)
async def ban_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, rest = await get_target(client, message)
    if not user or await protected(client, message, user):
        return
    cmd = message.command[0].lower()
    seconds = 0
    if cmd == "tban":
        seconds = parse_time(rest.split()[0] if rest else "")
        if not seconds:
            return await message.reply("Time do: /tban 1h (s/m/h/d)")
        rest = rest.split(None, 1)[1] if len(rest.split()) > 1 else ""
    if await _act(client, message, "ban", user, seconds):
        if cmd == "sban":
            await message.delete()
            if message.reply_to_message:
                await message.reply_to_message.delete()
            return
        await message.reply(f"🔨 {mention(user)} ban ho gaya{' ' + rest if rest else ''}" + (f" ({seconds // 60} min)" if seconds else ""))


@Client.on_message(filters.command("unban") & GROUP)
async def unban_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    try:
        await client.unban_chat_member(message.chat.id, user.id)
        await message.reply(f"✅ {mention(user)} unban ho gaya, ab wapas aa sakta hai.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{e}</code>")


@Client.on_message(filters.command("kick") & GROUP)
async def kick_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, rest = await get_target(client, message)
    if not user or await protected(client, message, user):
        return
    if await _act(client, message, "kick", user):
        await message.reply(f"👢 {mention(user)} ko group se nikal diya.")


@Client.on_message(filters.command("kickme") & GROUP)
async def kickme_cmd(client, message):
    if not message.from_user or await is_group_admin(client, message.chat.id, message.from_user.id):
        return await message.reply("Admin khud ko kick nahi kar sakta.")
    if await _act(client, message, "kick", message.from_user):
        await message.reply("👋 Theek hai, bye!")


@Client.on_message(filters.command(["mute", "tmute"]) & GROUP)
async def mute_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, rest = await get_target(client, message)
    if not user or await protected(client, message, user):
        return
    seconds = 0
    if message.command[0].lower() == "tmute":
        seconds = parse_time(rest.split()[0] if rest else "")
        if not seconds:
            return await message.reply("Time do: /tmute 30m (s/m/h/d)")
    if await _act(client, message, "mute", user, seconds):
        await message.reply(f"🔇 {mention(user)} mute" + (f" for {seconds // 60} min" if seconds else ""))


@Client.on_message(filters.command("unmute") & GROUP)
async def unmute_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    try:
        chat = await client.get_chat(message.chat.id)
        perms = chat.permissions or ChatPermissions(can_send_messages=True, can_send_media_messages=True,
                                                    can_add_web_page_previews=True)
        await client.restrict_chat_member(message.chat.id, user.id, perms)
        await message.reply(f"🔊 {mention(user)} unmute ho gaya.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{e}</code>")


# ══════════════ WARN ══════════════
async def _warn(client, message, user, reason):
    data = await gm(message.chat.id)
    count = await mdb.add_warn(message.chat.id, user.id, reason)
    limit = int(data.get("warn_limit") or 3)
    if count >= limit:
        await mdb.reset_warns(message.chat.id, user.id)
        mode = data.get("warn_mode", "ban")
        if await _act(client, message, mode, user):
            return await message.reply(f"⛔ {mention(user)} ki {limit}/{limit} warn poori — action: <b>{mode}</b>")
        return
    btn = InlineKeyboardMarkup([[InlineKeyboardButton("Warn hatao (admin)", callback_data=f"rmwarn#{user.id}")]])
    await message.reply(f"⚠️ {mention(user)} ko warn: <b>{count}/{limit}</b>" + (f"\nWajah: {reason}" if reason else ""), reply_markup=btn)


@Client.on_message(filters.command(["warn", "dwarn"]) & GROUP)
async def warn_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, reason = await get_target(client, message)
    if not user or await protected(client, message, user):
        return
    if message.command[0].lower() == "dwarn" and message.reply_to_message:
        try:
            await message.reply_to_message.delete()
        except Exception:
            pass
    await _warn(client, message, user, reason)


@Client.on_callback_query(filters.regex(r"^rmwarn#"))
async def rmwarn_cb(client, query):
    if not await is_group_admin(client, query.message.chat.id, query.from_user.id):
        return await query.answer("Sirf admin.", show_alert=True)
    uid = int(query.data.split("#")[1])
    left = await mdb.remove_warn(query.message.chat.id, uid)
    await query.message.edit_text(f"✅ Ek warn hata di gayi ({query.from_user.mention}). Ab: {left}")


@Client.on_message(filters.command(["unwarn", "rmwarn"]) & GROUP)
async def unwarn_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if user:
        left = await mdb.remove_warn(message.chat.id, user.id)
        await message.reply(f"✅ {mention(user)} ki ek warn hati. Ab: {left}")


@Client.on_message(filters.command("warns") & GROUP)
async def warns_cmd(client, message):
    if message.reply_to_message or len(message.command) > 1:
        user, _ = await get_target(client, message)
    else:
        user = message.from_user
    if not user:
        return
    count, reasons = await mdb.get_warns(message.chat.id, user.id)
    limit = (await gm(message.chat.id)).get("warn_limit", 3)
    text = f"{mention(user)}: <b>{count}/{limit}</b> warn"
    if reasons:
        text += "\n" + "\n".join(f"• {r}" for r in reasons[-10:])
    await message.reply(text)


@Client.on_message(filters.command(["resetwarns", "resetwarn"]) & GROUP)
async def resetwarns_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if user:
        await mdb.reset_warns(message.chat.id, user.id)
        await message.reply(f"✅ {mention(user)} ki saari warn reset.")


@Client.on_message(filters.command("setwarnlimit") & GROUP)
async def setwarnlimit_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2 or not message.command[1].isdigit() or not 1 <= int(message.command[1]) <= 20:
        return await message.reply("Aise: /setwarnlimit 3 (1 se 20)")
    await gm_set(message.chat.id, warn_limit=int(message.command[1]))
    await message.reply(f"Warn limit ab {message.command[1]}")


@Client.on_message(filters.command("warnmode") & GROUP)
async def warnmode_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2 or message.command[1].lower() not in ("ban", "mute", "kick"):
        return await message.reply("Aise: /warnmode ban | mute | kick")
    await gm_set(message.chat.id, warn_mode=message.command[1].lower())
    await message.reply(f"Warn poori hone par ab: {message.command[1].lower()}")


# ══════════════ PROMOTE / ADMINS ══════════════
@Client.on_message(filters.command(["promote", "demote"]) & GROUP)
async def promote_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    up = message.command[0].lower() == "promote"
    privs = ChatPrivileges(can_manage_chat=True, can_delete_messages=True, can_restrict_members=True,
                           can_invite_users=True, can_pin_messages=True, can_manage_video_chats=True) if up else ChatPrivileges(
        can_manage_chat=False, can_delete_messages=False, can_restrict_members=False, can_invite_users=False,
        can_pin_messages=False, can_manage_video_chats=False, can_change_info=False, can_promote_members=False)
    try:
        await client.promote_chat_member(message.chat.id, user.id, privileges=privs)
        clear_admin_cache(message.chat.id)
        await message.reply(f"{'⬆️' if up else '⬇️'} {mention(user)} {'admin bana' if up else 'admin se hata'}.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{e}</code>\nMujhe 'add new admins' right chahiye.")


@Client.on_message(filters.command(["adminlist", "admins"]) & GROUP)
async def adminlist_cmd(client, message):
    lines = []
    async for m in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
        if m.user.is_bot:
            continue
        lines.append(("👑 " if m.status == enums.ChatMemberStatus.OWNER else "• ") + m.user.mention)
    await message.reply("<b>Admins:</b>\n" + "\n".join(lines))


@Client.on_message(filters.command("reload") & GROUP)
async def reload_cmd(client, message):
    clear_admin_cache(message.chat.id)
    await message.reply("✅ Admin list refresh ho gayi.")


# ══════════════ PIN / DELETE / PURGE ══════════════
@Client.on_message(filters.command(["pin", "unpin"]) & GROUP)
async def pin_cmd(client, message):
    if not await need_admin(client, message):
        return
    try:
        if message.command[0].lower() == "pin":
            if not message.reply_to_message:
                return await message.reply("Jis message ko pin karna hai us par reply karo.")
            loud = len(message.command) > 1 and message.command[1].lower() in ("loud", "notify")
            await message.reply_to_message.pin(disable_notification=not loud)
            await message.reply("📌 Pin ho gaya.")
        else:
            if message.reply_to_message:
                await message.reply_to_message.unpin()
            else:
                await client.unpin_chat_message(message.chat.id)
            await message.reply("Unpin ho gaya.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{e}</code>")


@Client.on_message(filters.command("del") & GROUP)
async def del_cmd(client, message):
    if not await need_admin(client, message):
        return
    if message.reply_to_message:
        try:
            await message.reply_to_message.delete()
            await message.delete()
        except Exception as e:
            await message.reply(f"Nahi ho paya: <code>{e}</code>")


@Client.on_message(filters.command("purge") & GROUP)
async def purge_cmd(client, message):
    if not await need_admin(client, message):
        return
    if not message.reply_to_message:
        return await message.reply("Jahan se delete karna hai us message par reply karo.")
    ids = list(range(message.reply_to_message.id, message.id + 1))
    if len(ids) > 1000:
        return await message.reply("Ek baar mein 1000 message tak.")
    done = 0
    for i in range(0, len(ids), 100):
        try:
            done += await client.delete_messages(message.chat.id, ids[i:i + 100]) or 0
        except Exception:
            pass
    k = await client.send_message(message.chat.id, f"🧹 {done} message saaf.")
    await delete_later(k, 5)


# ══════════════ WELCOME / GOODBYE ══════════════
def fill(text, user, chat, count=0):
    vals = {
        "{first}": user.first_name or "", "{last}": user.last_name or "",
        "{fullname}": f"{user.first_name or ''} {user.last_name or ''}".strip(),
        "{mention}": user.mention, "{username}": f"@{user.username}" if user.username else user.mention,
        "{id}": str(user.id), "{chatname}": chat.title or "", "{count}": str(count),
    }
    for k, v in vals.items():
        text = text.replace(k, v)
    return text


@Client.on_message(filters.command("setwelcome") & GROUP)
async def setwelcome_cmd(client, message):
    if not await need_admin(client, message):
        return
    text = message.text.html.split(None, 1)[1] if len(message.command) > 1 else (
        message.reply_to_message.text.html if message.reply_to_message and message.reply_to_message.text else None)
    if not text:
        return await message.reply("Aise: /setwelcome Hey {mention}, {chatname} mein swagat!")
    await gm_set(message.chat.id, welcome_text=text)
    await gm_set(message.chat.id, welcome=True)
    await message.reply("✅ Welcome message set. Dekhne ke liye /welcome")


@Client.on_message(filters.command("resetwelcome") & GROUP)
async def resetwelcome_cmd(client, message):
    if await need_admin(client, message):
        await gm_set(message.chat.id, welcome_text=None)
        await message.reply("Welcome message default par aa gaya.")


@Client.on_message(filters.command("welcome") & GROUP)
async def welcome_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) > 1 and message.command[1].lower() in ("on", "off", "yes", "no"):
        on = message.command[1].lower() in ("on", "yes")
        await gm_set(message.chat.id, welcome=on)
        return await message.reply(f"Welcome {'on ✅' if on else 'off ❌'}")
    data = await gm(message.chat.id)
    await message.reply(f"Welcome: {'on' if data.get('welcome', True) else 'off'}\n\n" +
                        fill(data.get("welcome_text") or mdb.WELCOME, message.from_user, message.chat))


@Client.on_message(filters.command("setgoodbye") & GROUP)
async def setgoodbye_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /setgoodbye {first} chala gaya 👋")
    await gm_set(message.chat.id, goodbye_text=message.text.html.split(None, 1)[1], goodbye=True)
    await message.reply("✅ Goodbye message set aur on.")


@Client.on_message(filters.command("goodbye") & GROUP)
async def goodbye_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) > 1 and message.command[1].lower() in ("on", "off"):
        await gm_set(message.chat.id, goodbye=message.command[1].lower() == "on")
        return await message.reply(f"Goodbye {message.command[1].lower()}")
    data = await gm(message.chat.id)
    await message.reply(f"Goodbye: {'on' if data.get('goodbye') else 'off'}  (/goodbye on|off)")


@Client.on_message(filters.command("cleanservice") & GROUP)
async def cleanservice_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2 or message.command[1].lower() not in ("on", "off"):
        return await message.reply("Aise: /cleanservice on | off  (join/leave ke system message delete)")
    await gm_set(message.chat.id, clean_service=message.command[1].lower() == "on")
    await message.reply(f"Clean service {message.command[1].lower()}")


@Client.on_message(filters.new_chat_members & GROUP)
async def on_join(client, message):
    chat = message.chat
    data = await gm(chat.id)
    if data.get("clean_service"):
        try:
            await message.delete()
        except Exception:
            pass
    for user in message.new_chat_members:
        if user.is_bot:
            continue
        if not data.get("welcome", True):
            continue
        try:
            count = await client.get_chat_members_count(chat.id)
        except Exception:
            count = 0
        k = await client.send_message(chat.id, fill(data.get("welcome_text") or mdb.WELCOME, user, chat, count),
                                      disable_web_page_preview=True)
        await delete_later(k, 300)


@Client.on_message(filters.left_chat_member & GROUP)
async def on_leave(client, message):
    data = await gm(message.chat.id)
    if data.get("clean_service"):
        try:
            await message.delete()
        except Exception:
            pass
    user = message.left_chat_member
    if not user or user.is_bot or not data.get("goodbye"):
        return
    k = await client.send_message(message.chat.id, fill(data.get("goodbye_text") or mdb.GOODBYE, user, message.chat))
    await delete_later(k, 120)


# ══════════════ RULES ══════════════
@Client.on_message(filters.command("setrules") & GROUP)
async def setrules_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /setrules 1. Spam nahi 2. Link nahi")
    await gm_set(message.chat.id, rules=message.text.html.split(None, 1)[1])
    await message.reply("✅ Rules set. /rules se dekho.")


@Client.on_message(filters.command("clearrules") & GROUP)
async def clearrules_cmd(client, message):
    if await need_admin(client, message):
        await gm_set(message.chat.id, rules=None)
        await message.reply("Rules hata diye.")


@Client.on_message(filters.command("rules") & GROUP)
async def rules_cmd(client, message):
    rules = (await gm(message.chat.id)).get("rules")
    await message.reply(f"<b>📜 {message.chat.title} ke rules:</b>\n\n{rules}" if rules else "Is group mein abhi rules set nahi hain.")


# ══════════════ NOTES ══════════════
@Client.on_message(filters.command("save") & GROUP)
async def save_note_cmd(client, message):
    if not await need_admin(client, message):
        return
    parts = message.text.html.split(None, 2)
    if len(parts) < 2:
        return await message.reply("Aise: /save naam text  (ya kisi message par reply karke /save naam)")
    name = parts[1].lower().lstrip("#")
    text, file_id, ftype = (parts[2] if len(parts) > 2 else ""), None, None
    rep = message.reply_to_message
    if rep:
        media = get_file_id(rep)
        if media:
            file_id, ftype = media.file_id, media.message_type
        text = text or (rep.caption.html if rep.caption else (rep.text.html if rep.text else ""))
    if not text and not file_id:
        return await message.reply("Note khaali nahi ho sakta.")
    await mdb.save_note(message.chat.id, name, text, file_id, ftype)
    await message.reply(f"✅ Note <code>{name}</code> save. Lene ke liye: #{name} ya /get {name}")


@Client.on_message(filters.command("get") & GROUP)
async def get_note_cmd(client, message):
    if len(message.command) < 2:
        return await message.reply("Aise: /get naam")
    note = await mdb.get_note(message.chat.id, message.command[1].lower().lstrip("#"))
    if not note:
        return await message.reply("Ye note nahi mila. /notes dekho.")
    await send_saved(client, message, note)


@Client.on_message(filters.command(["notes", "saved"]) & GROUP)
async def notes_cmd(client, message):
    names = await mdb.list_notes(message.chat.id)
    await message.reply("<b>📝 Notes:</b>\n" + "\n".join(f"• <code>#{n}</code>" for n in names) if names else "Koi note nahi hai.")


@Client.on_message(filters.command("clear") & GROUP)
async def clear_note_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /clear naam")
    ok = await mdb.clear_note(message.chat.id, message.command[1].lower().lstrip("#"))
    await message.reply("Note hata diya." if ok else "Ye note nahi mila.")


# ══════════════ FILTERS (purana filters data wahi rehta hai) ══════════════
@Client.on_message(filters.command(["filter", "add"]) & GROUP)
async def addfilter_cmd(client, message):
    if not await need_admin(client, message):
        return
    args = message.text.html.split(None, 1)
    if len(args) < 2:
        return await message.reply("Aise: /filter hello Hi bhai!  (ya reply karke /filter hello)")
    extracted = split_quotes(args[1])
    text = extracted[0].lower()
    rep = message.reply_to_message
    fileid = None
    reply_text = extracted[1] if len(extracted) >= 2 else ((rep.text or rep.caption).html if rep and (rep.text or rep.caption) else "")
    if rep:
        media = get_file_id(rep)
        if media:
            fileid = media.file_id
    if not reply_text and not fileid:
        return await message.reply("Filter ke saath kuch text ya file do.")
    await mdb.add_filter(message.chat.id, text, reply_text, fileid)
    await message.reply(f"✅ Filter <code>{text}</code> add.")


@Client.on_message(filters.command(["filters", "viewfilters"]) & GROUP)
async def filters_cmd(client, message):
    texts = await mdb.get_filters(message.chat.id)
    await message.reply(f"<b>🔖 Filters ({len(texts)}):</b>\n" + "\n".join(f"• <code>{t}</code>" for t in texts) if texts else "Koi filter nahi hai.")


@Client.on_message(filters.command(["stop", "delfilter"]) & GROUP)
async def stopfilter_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /stop hello")
    name = message.text.split(None, 1)[1].strip().lower()
    await message.reply("✅ Filter hata diya." if await mdb.delete_filter(message.chat.id, name) else "Ye filter nahi mila.")


# ══════════════ BLACKLIST / ANTILINK / ANTIFLOOD ══════════════
@Client.on_message(filters.command(["blacklist", "addblacklist", "unblacklist", "rmblacklist"]) & GROUP)
async def blacklist_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /blacklist word  ya  /unblacklist word")
    words = [w.lower() for w in message.command[1:]]
    data = await gm(message.chat.id)
    bl = set(data.get("blacklist") or [])
    add = message.command[0].lower() in ("blacklist", "addblacklist")
    bl = bl | set(words) if add else bl - set(words)
    await gm_set(message.chat.id, blacklist=sorted(bl))
    await message.reply(f"{'➕ Blacklist mein' if add else '➖ Blacklist se hataya'}: " + ", ".join(words))


@Client.on_message(filters.command("blacklists") & GROUP)
async def blacklists_cmd(client, message):
    bl = (await gm(message.chat.id)).get("blacklist") or []
    await message.reply("<b>🚫 Blacklist:</b>\n" + "\n".join(f"• {w}" for w in bl) if bl else "Blacklist khaali hai.")


@Client.on_message(filters.command(["antilink", "antiflood"]) & GROUP)
async def anti_cmd(client, message):
    if not await need_admin(client, message):
        return
    key = message.command[0].lower()
    if len(message.command) < 2 or message.command[1].lower() not in ("on", "off"):
        cur = (await gm(message.chat.id)).get(key)
        return await message.reply(f"{key}: {'on' if cur else 'off'}  (/{key} on|off)")
    await gm_set(message.chat.id, **{key: message.command[1].lower() == "on"})
    extra = f"\n({SPAM_MSG_LIMIT} message {SPAM_TIME_WINDOW} sec mein = {SPAM_BLOCK_TIME} sec mute)" if key == "antiflood" else ""
    await message.reply(f"{key} {message.command[1].lower()} ✅{extra}")


def _has_link(message) -> bool:
    for ent in (message.entities or []) + (message.caption_entities or []):
        if ent.type in (enums.MessageEntityType.URL, enums.MessageEntityType.TEXT_LINK):
            return True
    text = message.text or message.caption or ""
    return bool(LINK_RE.search(text))


@Client.on_message(GROUP & filters.incoming & ~filters.service, group=-1)
async def guard(client, message):
    user = message.from_user
    if not user or user.is_bot or message.sender_chat:
        return
    data = await gm(message.chat.id)
    if not (data.get("blacklist") or data.get("antilink") or data.get("antiflood")):
        return
    if await is_group_admin(client, message.chat.id, user.id):
        return
    text = (message.text or message.caption or "").lower()
    reason = None
    if data.get("blacklist") and any(re.search(r"(^|\W)" + re.escape(w) + r"($|\W)", text) for w in data["blacklist"]):
        reason = "blacklist word"
    elif data.get("antilink") and _has_link(message):
        reason = "link allowed nahi"
    if reason:
        try:
            await message.delete()
            k = await client.send_message(message.chat.id, f"🚫 {user.mention}, {reason}.")
            await delete_later(k, 10)
        except Exception:
            pass
        return message.stop_propagation()
    if data.get("antiflood"):
        key = (message.chat.id, user.id)
        now = time.time()
        stamps = [t for t in _FLOOD.get(key, []) if now - t < SPAM_TIME_WINDOW] + [now]
        _FLOOD[key] = stamps
        if len(stamps) >= SPAM_MSG_LIMIT:
            _FLOOD[key] = []
            try:
                await client.restrict_chat_member(message.chat.id, user.id, ChatPermissions(),
                                                  until_date=datetime.now() + timedelta(seconds=SPAM_BLOCK_TIME))
                k = await client.send_message(message.chat.id, f"🔇 {user.mention} flood kar raha tha — {SPAM_BLOCK_TIME} sec mute.")
                await delete_later(k, 30)
            except Exception:
                pass
            return message.stop_propagation()


@Client.on_message(filters.command("info") & GROUP)
async def info_cmd(client, message):
    user = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else message.from_user
    if len(message.command) > 1 and not message.reply_to_message:
        try:
            user = await client.get_users(message.command[1])
        except Exception:
            return await message.reply("User nahi mila.")
    if not user:
        return
    text = (f"<b>👤 {user.mention}</b>\nID: <code>{user.id}</code>\n"
            f"Username: {'@' + user.username if user.username else '-'}")
    if message.chat.type in (enums.ChatType.GROUP, enums.ChatType.SUPERGROUP):
        count, _ = await mdb.get_warns(message.chat.id, user.id)
        text += f"\nWarns: {count}"
    await message.reply(text)


# ══════════════ #note aur filter ka jawab ══════════════
async def send_saved(client, message, hit):
    out, buttons, _a = parser(hit.get("text") or "")
    markup = InlineKeyboardMarkup(buttons) if buttons else None
    to = message.reply_to_message.id if message.reply_to_message else message.id
    try:
        if hit.get("file_id"):
            await client.send_cached_media(message.chat.id, hit["file_id"], caption=out, reply_markup=markup, reply_to_message_id=to)
        elif out.strip():
            await client.send_message(message.chat.id, out, reply_markup=markup, disable_web_page_preview=True, reply_to_message_id=to)
    except Exception as e:
        logger.warning("reply: %s", e)


@Client.on_message(filters.text & filters.incoming & ~filters.via_bot & GROUP, group=1)
async def replies(client, message):
    text = (message.text or "").strip()
    if not text or text[0] in "/!":
        return
    hit = None
    if text.startswith("#") and len(text) > 1:
        hit = await mdb.get_note(message.chat.id, text[1:].split()[0].lower())
    else:
        for f in sorted(await mdb.filter_rows(message.chat.id), key=lambda f: -len(f["name"])):
            if re.search(r"(^|\W)" + re.escape(f["name"]) + r"($|\W)", text, re.I):
                hit = f
                break
    if not hit:
        return
    await send_saved(client, message, hit)
    message.stop_propagation()
