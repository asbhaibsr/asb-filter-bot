# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 👮 Group admin ke commands. Kuch hissa VJ-FILTER-BOT (@VJ_Bots, YT @Tech_VJ, GPL-2.0) ke group management par bana hai,
# unka license LICENSE-group-manage.txt me hai.

import asyncio
import io
import json
import logging
import time
from datetime import datetime, timedelta

from pyrogram import Client, enums, filters
from pyrogram.types import ChatPermissions, ChatPrivileges

from core import gm, guard, media, nsfw, promo, ui
from core.gm import is_group_admin, parse_time, split_quotes
from core.lang import t
from core.state import S, bot, is_owner
from core.util import esc, later_delete, span

log = logging.getLogger("gcmd")


async def _ok(_f, _c, m):
    return S.group_ok(m.chat.id) and not S["maint"]

GROUP = filters.group & filters.create(_ok)
PERM_KEYS = ("can_send_messages", "can_send_media_messages", "can_send_other_messages", "can_send_polls", "can_add_web_page_previews",
             "can_change_info", "can_invite_users", "can_pin_messages")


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
    """Reply wala user, ya /cmd @username / id. Wapas: (user, baaki_text)"""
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


async def act(client, message, action, user, seconds=0, reason=""):
    chat = message.chat.id
    extra = {"until_date": datetime.now() + timedelta(seconds=seconds)} if seconds else {}
    try:
        if action == "ban":
            await client.ban_chat_member(chat, user.id, **extra)
            await gm.mark(chat, user.id, "ban", time.time() + seconds if seconds else 0, user.first_name)
            await gm.count(chat, bans=1)
        elif action == "kick":
            await client.ban_chat_member(chat, user.id)
            await asyncio.sleep(1)
            await client.unban_chat_member(chat, user.id)
            await gm.count(chat, kicks=1)
        elif action == "mute":
            await client.restrict_chat_member(chat, user.id, ChatPermissions(), **extra)
            await gm.mark(chat, user.id, "mute", time.time() + seconds if seconds else 0, user.first_name)
            await gm.count(chat, mutes=1)
        await gm.log(chat, action, user, reason, by=message.from_user, title=message.chat.title)
        return True
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{esc(e)}</code>\nMujhe admin banao aur ban / restrict ka right do.")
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
    if await act(client, message, "ban", user, seconds, rest):
        if cmd == "sban":
            for x in (message, message.reply_to_message):
                try:
                    await x.delete()
                except Exception:
                    pass
            return
        await message.reply(f"🔨 {mention(user)} ban" + (f" ({span(seconds)})" if seconds else "") + (f"\n📌 {esc(rest)}" if rest else ""))


@Client.on_message(filters.command("unban") & GROUP)
async def unban_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    try:
        await client.unban_chat_member(message.chat.id, user.id)
        await gm.mark(message.chat.id, user.id, "free")
        await gm.log(message.chat.id, "unban", user, by=message.from_user, title=message.chat.title)
        await message.reply(f"✅ {mention(user)} unban ho gaya, ab wapas aa sakta hai.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{esc(e)}</code>")


@Client.on_message(filters.command("kick") & GROUP)
async def kick_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, rest = await get_target(client, message)
    if not user or await protected(client, message, user):
        return
    if await act(client, message, "kick", user, 0, rest):
        await message.reply(f"👢 {mention(user)} ko group se nikal diya.")


@Client.on_message(filters.command("kickme") & GROUP)
async def kickme_cmd(client, message):
    if not message.from_user or await is_group_admin(client, message.chat.id, message.from_user.id):
        return await message.reply("Admin khud ko kick nahi kar sakta.")
    if await act(client, message, "kick", message.from_user, 0, "kickme"):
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
    if await act(client, message, "mute", user, seconds, rest):
        await message.reply(f"🔇 {mention(user)} mute" + (f" ({span(seconds)})" if seconds else ""))


async def unmute_user(client, chat_id, uid):
    g = await client.get_chat(chat_id)
    perms = g.permissions or ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True)
    await client.restrict_chat_member(chat_id, uid, perms)
    await gm.mark(chat_id, uid, "free")


@Client.on_message(filters.command("unmute") & GROUP)
async def unmute_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    try:
        await unmute_user(client, message.chat.id, user.id)
        await gm.log(message.chat.id, "unmute", user, by=message.from_user, title=message.chat.title)
        await message.reply(f"🔊 {mention(user)} unmute ho gaya.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{esc(e)}</code>")


# ══════════════ WARN ══════════════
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
    await warn_user(client, message, user, reason or "Admin ne warn diya")


async def warn_user(client, message, user, reason):
    from plugins.guard import alert_kb, restrict
    chat = message.chat.id
    cfg = await gm.get_chat(chat)
    lang, limit = cfg.get("lang", "hi"), max(1, int(cfg.get("warn_limit") or 3))
    n = await gm.add_warn(chat, user.id, reason)
    await gm.count(chat, warns=1)
    await gm.log(chat, "warn", user, reason, by=message.from_user, title=message.chat.title)
    if n < limit:
        return await message.reply("\n".join([t("alert_head", lang), "", t("warn_line", lang, n=n, limit=limit), t("member", lang, who=user.mention),
                                              t("reason", lang, why=esc(reason)), "", t("polite2" if n == limit - 1 else "polite1", lang)]),
                                   reply_markup=alert_kb(chat, user.id, lang))
    await gm.reset_warns(chat, user.id)
    mode = cfg.get("warn_mode") or "mute"
    secs = max(60, int(cfg.get("mute_min") or 30) * 60)
    if mode == "mute":
        try:
            await restrict(client, chat, user.id, secs)
            await gm.mark(chat, user.id, "mute", time.time() + secs, user.first_name)
            await gm.count(chat, mutes=1)
        except Exception as e:
            return await message.reply(f"Mute nahi hua: <code>{esc(e)}</code>")
        return await message.reply(f"⛔ {user.mention}: {limit}/{limit} warn poori\n" + t("muted_for", lang, who=user.mention, time=span(secs)),
                                   reply_markup=alert_kb(chat, user.id, lang, muted=True))
    if await act(client, message, mode, user, 0, reason):
        await message.reply(f"⛔ {user.mention}: {limit}/{limit} warn poori — <b>{mode}</b>")


@Client.on_message(filters.command(["unwarn", "rmwarn"]) & GROUP)
async def unwarn_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if user:
        left = await gm.remove_warn(message.chat.id, user.id)
        await message.reply(f"✅ {mention(user)} ki ek warn hati. Ab: {left}")


@Client.on_message(filters.command("warns") & GROUP)
async def warns_cmd(client, message):
    user = message.from_user
    if message.reply_to_message or len(message.command) > 1:
        user, _ = await get_target(client, message)
    if not user:
        return
    count, reasons = await gm.get_warns(message.chat.id, user.id)
    limit = (await gm.get_chat(message.chat.id)).get("warn_limit", 3)
    text = f"{mention(user)}: <b>{count}/{limit}</b> warn"
    if reasons:
        text += "\n" + "\n".join(f"• {esc(r)}" for r in reasons[-10:])
    await message.reply(text)


@Client.on_message(filters.command("warnings") & GROUP)
async def warnings_cmd(client, message):
    if message.reply_to_message or len(message.command) > 1:
        return await warns_cmd(client, message)
    if not await need_admin(client, message):
        return
    rows = await gm.warned_users(message.chat.id)
    limit = (await gm.get_chat(message.chat.id)).get("warn_limit", 3)
    if not rows:
        return await message.reply("✅ Abhi kisi par warning nahi hai.")
    lines = [f"• <code>{r.get('uid')}</code> — <b>{r.get('count')}/{limit}</b> · {esc((r.get('reasons') or ['-'])[-1])}" for r in rows]
    await message.reply("⚠️ <b>Warning list</b>\n\n" + "\n".join(lines) + "\n\nKisi ki poori history: uske message par reply karke /warnings")


@Client.on_message(filters.command(["resetwarns", "resetwarn"]) & GROUP)
async def resetwarns_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if user:
        await gm.reset_warns(message.chat.id, user.id)
        await message.reply(f"✅ {mention(user)} ki saari warn reset.")


@Client.on_message(filters.command("setwarnlimit") & GROUP)
async def setwarnlimit_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2 or not message.command[1].isdigit() or not 1 <= int(message.command[1]) <= 20:
        return await message.reply("Aise: /setwarnlimit 3 (1 se 20)")
    await gm.set_chat(message.chat.id, warn_limit=int(message.command[1]))
    await message.reply(f"Warn limit ab {message.command[1]}")


@Client.on_message(filters.command("warnmode") & GROUP)
async def warnmode_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2 or message.command[1].lower() not in ("ban", "mute", "kick"):
        return await message.reply("Aise: /warnmode mute | ban | kick")
    await gm.set_chat(message.chat.id, warn_mode=message.command[1].lower())
    await message.reply(f"Warn poori hone par ab: {message.command[1].lower()}")


# ══════════════ TRUST ══════════════
@Client.on_message(filters.command(["trust", "untrust", "approve", "unapprove"]) & GROUP)
async def trust_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    cfg = await gm.get_chat(message.chat.id)
    tr = set(cfg.get("trusted") or [])
    on = message.command[0].lower() in ("trust", "approve")
    (tr.add if on else tr.discard)(user.id)
    await gm.set_chat(message.chat.id, trusted=sorted(tr))
    await message.reply(f"{'🤝 ' + mention(user) + ' ab bharose wale hain — bot inke message nahi rokega.' if on else '✅ ' + mention(user) + ' ab aam member.'}")


@Client.on_message(filters.command(["approved", "trusted"]) & GROUP)
async def trusted_cmd(client, message):
    if not await need_admin(client, message):
        return
    tr = (await gm.get_chat(message.chat.id)).get("trusted") or []
    if not tr:
        return await message.reply("Koi bharose wala member nahi. Reply karke /approve likho.")
    await message.reply("🤝 <b>Bharose wale member</b> (bot inke message nahi rokta)\n\n" + "\n".join(f"• <a href=\"tg://user?id={u}\">{u}</a>" for u in tr[:50]))


# ══════════════ PROMOTE / ADMINS ══════════════
@Client.on_message(filters.command(["promote", "demote"]) & GROUP)
async def promote_cmd(client, message):
    if not await need_admin(client, message):
        return
    user, _ = await get_target(client, message)
    if not user:
        return
    up = message.command[0].lower() == "promote"
    privs = ChatPrivileges(can_manage_chat=True, can_delete_messages=True, can_restrict_members=True, can_invite_users=True, can_pin_messages=True,
                           can_manage_video_chats=True) if up else ChatPrivileges(can_manage_chat=False)
    try:
        await client.promote_chat_member(message.chat.id, user.id, privileges=privs)
        gm.clear_admin_cache(message.chat.id)
        await message.reply(f"{'⬆️' if up else '⬇️'} {mention(user)} {'admin bana' if up else 'admin se hata'}.")
    except Exception as e:
        await message.reply(f"Nahi ho paya: <code>{esc(e)}</code>\nMujhe 'add new admins' right chahiye.")


@Client.on_message(filters.command(["adminlist", "admins"]) & GROUP)
async def adminlist_cmd(client, message):
    lines = []
    async for x in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
        if not x.user.is_bot:
            lines.append(("👑 " if x.status == enums.ChatMemberStatus.OWNER else "• ") + x.user.mention)
    await message.reply("<b>Admins:</b>\n" + "\n".join(lines))


@Client.on_message(filters.command("reload") & GROUP)
async def reload_cmd(client, message):
    gm.clear_admin_cache(message.chat.id)
    await message.reply("✅ Admin list refresh ho gayi.")


# ══════════════ PIN / DELETE / PURGE / CLEAN ══════════════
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
        await message.reply(f"Nahi ho paya: <code>{esc(e)}</code>")


@Client.on_message(filters.command("del") & GROUP)
async def del_cmd(client, message):
    if not await need_admin(client, message):
        return
    if message.reply_to_message:
        try:
            await message.reply_to_message.delete()
            await message.delete()
            await gm.count(message.chat.id, deleted=1)
        except Exception as e:
            await message.reply(f"Nahi ho paya: <code>{esc(e)}</code>")


async def _wipe(client, chat, ids):
    done = 0
    for i in range(0, len(ids), 100):
        try:
            done += await client.delete_messages(chat, ids[i:i + 100]) or 0
        except Exception:
            pass
    await gm.count(chat, deleted=done)
    return done


@Client.on_message(filters.command(["purge", "clean"]) & GROUP)
async def purge_cmd(client, message):
    """/purge (reply) = us message se ab tak. /clean 50 = aakhri 50 message."""
    if not await need_admin(client, message):
        return
    if message.reply_to_message:
        ids = list(range(message.reply_to_message.id, message.id + 1))
    elif len(message.command) > 1 and message.command[1].isdigit():
        n = min(int(message.command[1]), 500)
        ids = list(range(max(1, message.id - n), message.id + 1))
    else:
        return await message.reply("Aise: kisi message par reply karke /purge, ya /clean 50 (aakhri 50 message)")
    if len(ids) > 1000:
        return await message.reply("Ek baar me 1000 message tak.")
    done = await _wipe(client, message.chat.id, ids)
    await gm.log(message.chat.id, "clean", message.from_user, f"{done} message", by=message.from_user, title=message.chat.title)
    k = await client.send_message(message.chat.id, f"🧹 {done} message saaf.")
    await later_delete(message.chat.id, [k.id], 1)


# ══════════════ LOCK / LOCKDOWN ══════════════
@Client.on_message(filters.command(["lock", "unlock"]) & GROUP)
async def lock_cmd(client, message):
    if not await need_admin(client, message):
        return
    on = message.command[0].lower() == "lock"
    want = [w.lower() for w in message.command[1:]]
    names = "\n".join(f"<code>{k}</code> — {v}" for k, v in guard.LOCKS.items())
    if not want or any(w not in guard.LOCKS for w in want):
        return await message.reply(f"Aise: /{message.command[0].lower()} sticker gif link\n\n{names}")
    cfg = await gm.get_chat(message.chat.id)
    locks = set(cfg.get("locks") or [])
    locks = locks | set(want) if on else locks - set(want)
    await gm.set_chat(message.chat.id, locks=sorted(locks))
    await message.reply(("🔒 Band: " if on else "🔓 Khula: ") + ", ".join(guard.LOCKS[w] for w in want) + "\n(Admin par lock nahi lagta)")


@Client.on_message(filters.command("locks") & GROUP)
async def locks_cmd(client, message):
    locks = (await gm.get_chat(message.chat.id)).get("locks") or []
    await message.reply("🔒 <b>Band cheezein:</b>\n" + ("\n".join("• " + guard.LOCKS.get(x, x) for x in locks) if locks else "Kuch band nahi."))


async def lockdown_on(client, chat_id, minutes=0):
    """Sab ke message band (sirf admin). Pehle wali permissions yaad rakhte hain taaki wapas wahi lagein."""
    perms = {}
    try:
        g = await client.get_chat(chat_id)
        p = g.permissions
        perms = {k: getattr(p, k, None) for k in PERM_KEYS} if p else {}
        await client.set_chat_permissions(chat_id, ChatPermissions())
    except Exception as e:
        log.info("lockdown perms: %s", type(e).__name__)
    await gm.set_chat(chat_id, lockdown=True, lock_until=int(time.time() + minutes * 60) if minutes else 0, perms=perms)


async def lockdown_off(client, chat_id, cfg=None):
    cfg = cfg or await gm.get_chat(chat_id)
    perms = {k: v for k, v in (cfg.get("perms") or {}).items() if v is not None and k in PERM_KEYS}
    try:
        await client.set_chat_permissions(chat_id, ChatPermissions(**perms) if perms else ChatPermissions(
            can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_send_polls=True, can_add_web_page_previews=True, can_invite_users=True))
    except Exception as e:
        log.info("unlock perms: %s", type(e).__name__)
    await gm.set_chat(chat_id, lockdown=False, lock_until=0)
    try:
        k = await client.send_message(chat_id, t("lockdown_off", (cfg or {}).get("lang", "hi")))
        await later_delete(chat_id, [k.id], 5)
    except Exception:
        pass


@Client.on_message(filters.command(["lockdown", "unlockdown"]) & GROUP)
async def lockdown_cmd(client, message):
    if not await need_admin(client, message):
        return
    cfg = await gm.get_chat(message.chat.id)
    if message.command[0].lower() == "lockdown":
        mins = parse_time(message.command[1]) // 60 if len(message.command) > 1 else 0
        await lockdown_on(client, message.chat.id, mins)
        await gm.log(message.chat.id, "lockdown", message.from_user, f"{mins} min" if mins else "jab tak khola na jaye", by=message.from_user, title=message.chat.title)
        return await message.reply(t("lockdown_on", cfg.get("lang", "hi")) + (f"\n⏳ {span(mins * 60)} baad apne aap khulega." if mins else "\n/unlockdown se kholo."),
                                   reply_markup=ui.kb([ui.b("🔓 Lockdown khatam", f"gl|{message.chat.id}")]))
    await lockdown_off(client, message.chat.id, cfg)


# ══════════════ GAALI KI LIST ══════════════
@Client.on_message(filters.command(["addword", "delword", "allowword", "unallowword", "blacklist", "unblacklist"]) & GROUP)
async def words_cmd(client, message):
    if not await need_admin(client, message):
        return
    cmd = message.command[0].lower()
    words = [w.lower() for w in message.text.split(None, 1)[1].split(",")] if len(message.command) > 1 else []
    words = [w.strip() for w in words if w.strip()][:50]
    if not words:
        return await message.reply(f"Aise: /{cmd} shabd1, shabd2")
    cfg = await gm.get_chat(message.chat.id)
    key = "abuse_allow" if "allow" in cmd else "abuse_words"
    cur = set(cfg.get(key) or [])
    if cmd in ("addword", "allowword", "blacklist"):
        cur |= set(words)
    else:
        cur -= set(words)
        if key == "abuse_words":
            await gm.set_chat(message.chat.id, blacklist=[w for w in cfg.get("blacklist") or [] if w not in words])
    await gm.set_chat(message.chat.id, **{key: sorted(cur)})
    await message.reply(("✅ Jod diya: " if cmd in ("addword", "allowword", "blacklist") else "✅ Hata diya: ") + ", ".join(esc(w) for w in words) +
                        ("\n(Ye shabd kabhi gaali nahi mane jayenge)" if cmd == "allowword" else ""))


@Client.on_message(filters.command(["words", "blacklists"]) & GROUP)
async def wordlist_cmd(client, message):
    if not await need_admin(client, message):
        return
    cfg = await gm.get_chat(message.chat.id)
    mine = sorted(set((cfg.get("abuse_words") or []) + (cfg.get("blacklist") or [])))
    allow = cfg.get("abuse_allow") or []
    from core.abuse import ROOTS
    await message.reply(f"🧠 <b>Gaali pakadna:</b> {'🟢 on' if cfg.get('abuse', True) else '🔴 off'} · {'strict (halki bhi)' if int(cfg.get('abuse_level') or 2) == 1 else 'aam'}\n"
                        f"📚 Bot ki apni list: {len(ROOTS)} jad shabd (har spelling, number, nishan wale roop khud pakde jate hain)\n\n"
                        f"➕ <b>Aapke shabd ({len(mine)}):</b> " + (", ".join(esc(w) for w in mine) or "—") +
                        f"\n✅ <b>Kabhi gaali nahi ({len(allow)}):</b> " + (", ".join(esc(w) for w in allow) or "—"))


# ══════════════ STICKER / GIF / PHOTO BLOCK ══════════════
@Client.on_message(filters.command(["blockmedia", "blockpack", "unblockmedia"]) & GROUP)
async def blockmedia_cmd(client, message):
    if not await need_admin(client, message):
        return
    rep = message.reply_to_message
    got = media.info(rep) if rep else None
    cmd = message.command[0].lower()
    if not got:
        return await message.reply(f"Kisi sticker / GIF / photo par reply karke /{cmd} likho.")
    kind, uid, pack, thumb = got
    chat = message.chat.id
    if cmd == "unblockmedia":
        n = sum([await gm.del_media(chat, "uid", uid), await gm.del_media(chat, "fp", uid), await gm.del_media(chat, "pack", pack) if pack else False])
        return await message.reply("✅ Ab ye allowed hai." if n else "Ye pehle se band nahi tha.")
    if cmd == "blockpack":
        if not pack:
            return await message.reply("Ye sticker kisi pack ka nahi hai. /blockmedia use karo.")
        await gm.add_media(chat, "pack", pack, label=pack)
        text = f"🚫 Poora sticker pack <b>{esc(pack)}</b> band."
    else:
        await gm.add_media(chat, "uid", uid, label=kind)
        fp = await media.fingerprint(client, uid, thumb)
        if fp is not None:
            await gm.add_media(chat, "fp", uid, fp=format(fp, "016x"), label=kind)
        text = f"🚫 Ye {kind} band." + (" Iske milte julte (size badle / compress) bhi pakde jayenge." if fp is not None else "")
    try:
        await rep.delete()
    except Exception:
        pass
    await message.reply(text)


@Client.on_message(filters.command("blocked") & GROUP)
async def blocked_cmd(client, message):
    if not await need_admin(client, message):
        return
    rows = [r for r in await gm.media_rules(message.chat.id) if r["chat"] == message.chat.id]
    packs = [r["key"] for r in rows if r["k"] == "pack"]
    files = len({r["key"] for r in rows if r["k"] in ("uid", "fp")})
    await message.reply("🖼 <b>Band media</b>\n\n📦 Sticker pack: " + (", ".join(esc(p) for p in packs) or "—") + f"\n🧩 Alag sticker / GIF / photo: <b>{files}</b>\n\n"
                        "Hatane ke liye usi par reply karke /unblockmedia")


@Client.on_message(filters.command(["scan", "nsfwcheck"]) & GROUP)
async def scan_cmd(client, message):
    """Admin: kisi photo / sticker / GIF par reply karke /scan → bot ka model kitna gandi maanta hai"""
    if not await need_admin(client, message):
        return
    rep = message.reply_to_message
    got = media.pick(rep) if rep else None
    if not got or not got[1]:
        return await message.reply("Kisi photo / sticker / GIF / video par reply karke /scan likho.")
    if not nsfw.available():
        return await message.reply("⚠️ Gandi photo wala model abhi chal nahi raha. Owner /check dekhein.")
    k = await message.reply("🔎 Dekh raha hoon…")
    cfg = await gm.get_chat(message.chat.id)
    thr = nsfw.LEVELS.get(cfg.get("nsfw_level"), nsfw.LEVELS["medium"])
    nsfw.SCORES.pop(got[0], None)
    s = await nsfw.score(client, got[0], got[1], got[2], stop_at=None)
    if s is None:
        return await k.edit_text("⚠️ Is file ko check nahi kar paya (download nahi hui ya bot busy hai). Thodi der baad try karo.")
    verdict = "🔞 <b>Gandi</b> — group me ye roki jayegi" if s >= thr and got[0] not in nsfw.OK else ("🟡 Shak hai, par had se kam — roki nahi jayegi" if s >= 0.4 else "✅ Saaf")
    await k.edit_text(f"🔎 <b>Bot ki jaanch</b>\n\nGandapan: <b>{int(s * 100)}%</b> · group ki had: {int(thr * 100)}%\n{verdict}\n\n"
                      "Had badalni ho to /settings → 🔢 Number wali settings → 🔞 Gandi photo had")


# ══════════════ ➕ ROSE / GROUPHELP / COMBOT JAISE ══════════════
@Client.on_message(filters.command(["disable", "enable", "disabled"]) & GROUP)
async def disable_cmd(client, message):
    """Aam member ke liye koi command band (admin ke liye chalti rehti hai)"""
    if not await need_admin(client, message):
        return
    cfg = await gm.get_chat(message.chat.id)
    cur = list(cfg.get("disabled") or [])
    cmd = message.command[0].lower()
    if cmd == "disabled" or len(message.command) < 2:
        return await message.reply("🚫 <b>Aam member ke liye band commands</b>\n" + (", ".join("/" + c for c in cur) or "koi nahi") +
                                   "\n\nBand: /disable report · Kholo: /enable report")
    names = [x.lstrip("/").split("@")[0].lower() for x in message.command[1:] if x.strip("/")]
    names = [n for n in names if n not in ("settings", "enable", "disable", "disabled")]
    cur = sorted(set(cur) | set(names)) if cmd == "disable" else [c for c in cur if c not in names]
    await gm.set_chat(message.chat.id, disabled=cur)
    await message.reply(("🚫 Band (aam member ke liye): " if cmd == "disable" else "✅ Khul gaya: ") + ", ".join("/" + n for n in names))


@Client.on_message(filters.command(["slowmode", "slow"]) & GROUP)
async def slowmode_cmd(client, message):
    if not await need_admin(client, message):
        return
    arg = message.command[1].lower() if len(message.command) > 1 else ""
    secs = 0 if arg in ("off", "0", "band") else (int(arg) if arg.isdigit() else parse_time(arg) or -1) if arg else -1
    allowed = [0, 10, 30, 60, 300, 900, 3600]
    if secs < 0:
        return await message.reply("Aise: /slowmode 10s | 30s | 1m | 5m | 15m | 1h | off")
    secs = min(allowed, key=lambda a: abs(a - secs))
    try:
        await client.set_slow_mode(message.chat.id, secs or None)
    except Exception as e:
        return await message.reply(f"⚠️ Nahi hua ({type(e).__name__}). Bot ko 'group badlo' (change info) ka right do.")
    await gm.log(message.chat.id, "setting", message.from_user, f"slow mode {secs}s", by=message.from_user, title=message.chat.title)
    await message.reply(f"🐢 Slow mode: har member {span(secs)} me ek message." if secs else "🐇 Slow mode band.")


@Client.on_message(filters.command(["nightmode", "night"]) & GROUP)
async def night_cmd(client, message):
    """🌙 Raat me group apne aap band, subah apne aap khule (India ka time)"""
    if not await need_admin(client, message):
        return
    a = [x.lower() for x in message.command[1:]]
    cfg = await gm.get_chat(message.chat.id)
    put = {}
    if a and a[0] in ("on", "off"):
        put["night"] = a[0] == "on"
        a = a[1:]
    if len(a) >= 2 and all(x.isdigit() and 0 <= int(x) <= 23 for x in a[:2]) and a[0] != a[1]:
        put.update(night_from=int(a[0]), night_to=int(a[1]), night=put.get("night", True))
    if not put:
        return await message.reply(f"🌙 Night mode: {'🟢 chalu' if cfg.get('night') else '🔴 band'} · {cfg.get('night_from')}:00 se {cfg.get('night_to')}:00 (India time)\n\n"
                                   "Aise: /nightmode on · /nightmode off · /nightmode 23 7")
    await gm.set_chat(message.chat.id, **put)
    cfg = await gm.get_chat(message.chat.id)
    await gm.log(message.chat.id, "setting", message.from_user, f"night {cfg.get('night')} {cfg.get('night_from')}-{cfg.get('night_to')}", by=message.from_user, title=message.chat.title)
    await message.reply(f"🌙 Night mode {'🟢 chalu' if cfg.get('night') else '🔴 band'}: roz {cfg.get('night_from')}:00 se {cfg.get('night_to')}:00 tak group band (sirf admin likh sakte hain).")


@Client.on_message(filters.command(["setlog", "unsetlog", "logchannel"]) & GROUP)
async def setlog_cmd(client, message):
    """Group ke har action ki line ek channel me (ban, mute, warn, gaali, gandi photo…)"""
    if not await need_admin(client, message):
        return
    chat = message.chat.id
    if message.command[0].lower() == "unsetlog":
        await gm.set_chat(chat, log_chat=0)
        return await message.reply("✅ Log channel hata diya.")
    arg = message.command[1] if len(message.command) > 1 else ""
    if not arg.lstrip("-").isdigit():
        cur = (await gm.get_chat(chat)).get("log_chat")
        return await message.reply((f"🧾 Abhi log channel: <code>{cur}</code>\n\n" if cur else "") +
                                   "Aise: bot ko apne channel me admin banao, phir yahan /setlog -100xxxxxxxxxx (channel ki ID)")
    cid = int(arg)
    try:
        k = await client.send_message(cid, f"✅ <b>{esc(message.chat.title or '')}</b> ka log ab yahan aayega.")
    except Exception as e:
        return await message.reply(f"⚠️ Us channel me message nahi bhej paya ({type(e).__name__}). Bot ko wahan admin banao.")
    await gm.set_chat(chat, log_chat=cid)
    del k
    await message.reply("🧾 Log channel lag gaya. Har action ki line wahan jayegi.")


@Client.on_message(filters.command(["top", "topall", "active"]) & GROUP)
async def top_cmd(client, message):
    """🏆 Sabse zyada baat karne wale member (is hafte / hamesha)"""
    week = message.command[0].lower() != "topall" and not (len(message.command) > 1 and message.command[1].lower() in ("all", "sab"))
    rows = await gm.top_members(message.chat.id, week)
    if not rows:
        return await message.reply("Abhi ginti shuru hui hai. Thodi der baad /top dekho.")
    medal = ["🥇", "🥈", "🥉"]

    lines = [f"{medal[i] if i < 3 else f'{i + 1}.'} <a href=\"tg://user?id={r['uid']}\">{esc(r.get('name') or str(r['uid']))}</a> — {r.get('n', 0)}" for i, r in enumerate(rows)]
    await message.reply(("🏆 <b>Is hafte ke top members</b>\n\n" if week else "🏆 <b>Hamesha ke top members</b>\n\n") + "\n".join(lines) +
                        ("\n\nSab samay ka: /topall" if week else ""))


@Client.on_message(filters.command(["gban", "ungban", "gbans"]))
async def gban_cmd(client, message):
    """🌍 Sirf maalik: kisi spammer ko aapke saare groups se ek saath ban"""
    if not message.from_user or not is_owner(message.from_user.id):
        return
    cmd = message.command[0].lower()
    if cmd == "gbans":
        d = await gm.gbans(True)
        return await message.reply("🌍 <b>Global ban list</b>\n\n" + ("\n".join(f"• <code>{u}</code> {esc(v.get('n') or '')} — {esc(v.get('r') or '')}" for u, v in list(d.items())[:50]) or "khali"))
    user = message.reply_to_message.from_user if message.reply_to_message and message.reply_to_message.from_user else None
    arg = message.command[1] if len(message.command) > 1 else ""
    uid = user.id if user else (int(arg) if arg.lstrip("-").isdigit() else 0)
    if not uid or is_owner(uid) or uid == bot.id:
        return await message.reply("Kisi ke message par reply karke /gban wajah, ya /gban user_id wajah")
    reason = " ".join(message.command[2 if not user else 1:])[:100]
    if cmd == "ungban":
        await gm.ungban(uid)
        done = 0
        for g in S.group_ids():
            try:
                await client.unban_chat_member(g, uid)
                done += 1
            except Exception:
                pass
            await asyncio.sleep(0.2)
        return await message.reply(f"✅ <code>{uid}</code> global ban se hata. {done} group me unban.")
    await gm.gban(uid, reason, user.first_name if user else "")
    done = 0
    for g in S.group_ids():
        try:
            await client.ban_chat_member(g, uid)
            done += 1
            await gm.log(g, "gban", user or type("U", (), {"id": uid, "first_name": ""})(), reason or "global ban", by=message.from_user)
        except Exception:
            pass
        await asyncio.sleep(0.2)
    if message.reply_to_message:
        try:
            await message.reply_to_message.delete()
        except Exception:
            pass
    await message.reply(f"🌍 <code>{uid}</code> global ban: {done} group se ban. Naye group me aaye to bhi ban hoga." + (f"\n📌 {esc(reason)}" if reason else ""))


# ══════════════ RULES / WELCOME ══════════════
@Client.on_message(filters.command("setrules") & GROUP)
async def setrules_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /setrules 1. Gaali nahi 2. Spam nahi")
    await gm.set_chat(message.chat.id, rules=message.text.html.split(None, 1)[1])
    await message.reply("✅ Rules set. /rules se dekho.")


@Client.on_message(filters.command("clearrules") & GROUP)
async def clearrules_cmd(client, message):
    if await need_admin(client, message):
        await gm.set_chat(message.chat.id, rules=None)
        await message.reply("Rules hata diye.")


def rules_text(cfg, title):
    r = cfg.get("rules")
    return f"📜 <b>{esc(title)} ke rules</b>\n\n{r}" if r else t("rules_none", cfg.get("lang", "hi"))


@Client.on_message(filters.command("rules") & GROUP)
async def rules_cmd(client, message):
    cfg = await gm.get_chat(message.chat.id)
    await message.reply(rules_text(cfg, message.chat.title), reply_markup=ui.kb(*promo.buttons()[:1]))


@Client.on_message(filters.command("setwelcome") & GROUP)
async def setwelcome_cmd(client, message):
    if not await need_admin(client, message):
        return
    text = message.text.html.split(None, 1)[1] if len(message.command) > 1 else (
        message.reply_to_message.text.html if message.reply_to_message and message.reply_to_message.text else None)
    if not text:
        return await message.reply("Aise: /setwelcome Hey {mention}, {chatname} me swagat!\n\n{first} {last} {fullname} {mention} {username} {id} {chatname} {count}")
    await gm.set_chat(message.chat.id, welcome_text=text, welcome=True)
    await message.reply("✅ Welcome message set.")


@Client.on_message(filters.command("resetwelcome") & GROUP)
async def resetwelcome_cmd(client, message):
    if await need_admin(client, message):
        await gm.set_chat(message.chat.id, welcome_text=None)
        await message.reply("Welcome message pehle jaisa.")


@Client.on_message(filters.command(["welcome", "goodbye", "cleanservice", "antilink", "antiflood", "captcha", "antibot", "antiraid"]) & GROUP)
async def onoff_cmd(client, message):
    if not await need_admin(client, message):
        return
    cmd = message.command[0].lower()
    key = {"cleanservice": "clean_service", "antiraid": "raid"}.get(cmd, cmd)
    if len(message.command) < 2 or message.command[1].lower() not in ("on", "off", "yes", "no"):
        cur = (await gm.get_chat(message.chat.id)).get(key)
        return await message.reply(f"{cmd}: {'🟢 on' if cur else '🔴 off'}  (/{cmd} on | off)")
    on = message.command[1].lower() in ("on", "yes")
    await gm.set_chat(message.chat.id, **{key: on})
    await message.reply(f"{cmd} {'🟢 on' if on else '🔴 off'}")


@Client.on_message(filters.command("setgoodbye") & GROUP)
async def setgoodbye_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /setgoodbye {first} chala gaya 👋")
    await gm.set_chat(message.chat.id, goodbye_text=message.text.html.split(None, 1)[1], goodbye=True)
    await message.reply("✅ Goodbye message set aur on.")


@Client.on_message(filters.command("lang") & GROUP)
async def lang_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2 or message.command[1].lower() not in ("hi", "en"):
        return await message.reply("Aise: /lang hi (Hinglish) ya /lang en (English)")
    await gm.set_chat(message.chat.id, lang=message.command[1].lower())
    await message.reply("✅ Bhasha: Hinglish" if message.command[1].lower() == "hi" else "✅ Language: English")


# ══════════════ NOTES / FILTERS ══════════════
@Client.on_message(filters.command("save") & GROUP)
async def save_note_cmd(client, message):
    if not await need_admin(client, message):
        return
    parts = message.text.html.split(None, 2)
    if len(parts) < 2:
        return await message.reply("Aise: /save naam text  (ya kisi message par reply karke /save naam)")
    name = parts[1].lower().lstrip("#")
    text, file_id = (parts[2] if len(parts) > 2 else ""), None
    rep = message.reply_to_message
    if rep:
        f = gm.get_file_id(rep)
        if f:
            file_id = f.file_id
        text = text or (rep.caption.html if rep.caption else (rep.text.html if rep.text else ""))
    if not text and not file_id:
        return await message.reply("Note khaali nahi ho sakta.")
    await gm.save_note(message.chat.id, name, text, file_id)
    await message.reply(f"✅ Note <code>{esc(name)}</code> save. Lene ke liye: #{esc(name)} ya /get {esc(name)}")


@Client.on_message(filters.command("get") & GROUP)
async def get_note_cmd(client, message):
    if len(message.command) < 2:
        return await message.reply("Aise: /get naam")
    note = await gm.get_note(message.chat.id, message.command[1].lower().lstrip("#"))
    if not note:
        return await message.reply("Ye note nahi mila. /notes dekho.")
    from plugins.guard import send_saved
    await send_saved(message, note)


@Client.on_message(filters.command(["notes", "saved"]) & GROUP)
async def notes_cmd(client, message):
    names = await gm.list_notes(message.chat.id)
    await message.reply("<b>📝 Notes:</b>\n" + "\n".join(f"• <code>#{esc(n)}</code>" for n in names) if names else "Koi note nahi hai.")


@Client.on_message(filters.command("clear") & GROUP)
async def clear_note_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /clear naam")
    ok = await gm.clear_note(message.chat.id, message.command[1].lower().lstrip("#"))
    await message.reply("Note hata diya." if ok else "Ye note nahi mila.")


@Client.on_message(filters.command(["filter", "add"]) & GROUP)
async def addfilter_cmd(client, message):
    if not await need_admin(client, message):
        return
    args = message.text.html.split(None, 1)
    if len(args) < 2:
        return await message.reply("Aise: /filter hello Hi bhai!  (ya kisi message par reply karke /filter hello)\nButton: [Naam](buttonurl:https://...)")
    extracted = split_quotes(args[1])
    name = extracted[0].lower()
    rep = message.reply_to_message
    text = extracted[1] if len(extracted) >= 2 else ((rep.text or rep.caption).html if rep and (rep.text or rep.caption) else "")
    f = gm.get_file_id(rep) if rep else None
    if not text and not f:
        return await message.reply("Filter ke saath kuch text ya file do.")
    await gm.add_filter(message.chat.id, name, text, f.file_id if f else None)
    await message.reply(f"✅ Auto jawab <code>{esc(name)}</code> add.")


@Client.on_message(filters.command(["filters", "viewfilters"]) & GROUP)
async def filters_cmd(client, message):
    names = await gm.get_filters(message.chat.id)
    await message.reply(f"<b>🔖 Auto jawab ({len(names)}):</b>\n" + "\n".join(f"• <code>{esc(n)}</code>" for n in names) if names else "Koi auto jawab nahi hai.")


@Client.on_message(filters.command(["stop", "delfilter"]) & GROUP)
async def stopfilter_cmd(client, message):
    if not await need_admin(client, message):
        return
    if len(message.command) < 2:
        return await message.reply("Aise: /stop hello")
    ok = await gm.delete_filter(message.chat.id, message.text.split(None, 1)[1].lower())
    await message.reply("✅ Hata diya." if ok else "Ye auto jawab nahi mila.")


# ══════════════ REPORT / REPORTS / STATS ══════════════
@Client.on_message(filters.command(["report", "admin"]) & GROUP)
async def report_cmd(client, message):
    rep = message.reply_to_message
    if not rep or not message.from_user:
        return await message.reply("Jis message ki shikayat karni hai us par reply karke /report likho.")
    cfg = await gm.get_chat(message.chat.id)
    lang = cfg.get("lang", "hi")
    bad = rep.from_user
    await gm.count(message.chat.id, reports=1)
    await gm.log(message.chat.id, "report", bad, (rep.text or rep.caption or "media")[:80], by=message.from_user, title=message.chat.title)
    tags = []
    try:
        async for x in client.get_chat_members(message.chat.id, filter=enums.ChatMembersFilter.ADMINISTRATORS):
            if not x.user.is_bot:
                tags.append(f"<a href=\"tg://user?id={x.user.id}\">\u200b</a>")
    except Exception:
        pass
    uid = bad.id if bad else 0
    await rep.reply(f"🚩 <b>Report</b>{''.join(tags[:20])}\n👤 {bad.mention if bad else 'member'}\n📣 {message.from_user.mention} ne admin ko bulaya.",
                    reply_markup=ui.kb([ui.b("🗑 Delete", f"gd|{rep.id}"), ui.b("⚠️ Warn", f"gx|{uid}|{rep.id}")],
                                       [ui.b("🔇 Mute 1h", f"gm|{uid}"), ui.b("🔨 Ban", f"gb|{uid}")]) if uid else None)
    k = await message.reply(t("report_sent", lang))
    await later_delete(message.chat.id, [k.id, message.id], 1)


NAMES = {"warn": "⚠️ Warn", "mute": "🔇 Mute", "ban": "🔨 Ban", "kick": "👢 Kick", "unban": "✅ Unban", "unmute": "🔊 Unmute", "report": "🚩 Report",
         "raid": "🚨 Raid", "lockdown": "🔒 Lockdown", "clean": "🧹 Saaf", "bot_kick": "🤖 Bot hataya", "impersonate": "🕵️ Nakli admin", "captcha_kick": "🤖 Captcha fail", "approve": "✅ Chalu"}


def log_lines(rows):
    out = []
    for r in rows:
        when = time.strftime("%d %b %H:%M", time.gmtime(r.get("at", 0) + 19800))
        out.append(f"• {when} · {NAMES.get(r.get('a'), r.get('a'))} · {esc(r.get('n') or r.get('u'))}" + (f" · <i>{esc(r.get('w'))}</i>" if r.get("w") else ""))
    return out


@Client.on_message(filters.command("reports") & GROUP)
async def reports_cmd(client, message):
    if not await need_admin(client, message):
        return
    rows = await gm.logs(message.chat.id, 20)
    await message.reply("🧾 <b>Aakhri actions</b>\n\n" + ("\n".join(log_lines(rows)) or "Abhi kuch nahi hua."))


def stats_text(s, title, mutes=0, bans=0, members=None):
    return (f"📊 <b>{esc(title)}</b>\n\n" + (f"👥 Members: <b>{members}</b>\n" if members is not None else "") +
            f"🗑 Delete kiye message: <b>{s['deleted']}</b>\n🧠 Gaali pakdi: <b>{s['abuse']}</b>\n🖼 Sticker / GIF / photo roke: <b>{s['media']}</b> (🔞 gandi: <b>{s.get('nsfw', 0)}</b>)\n"
            f"🎣 Link / fraud: <b>{s['links']}</b> · 📢 Spam: <b>{s['spam']}</b> · 🌊 Flood: <b>{s['flood']}</b>\n"
            f"⚠️ Warnings: <b>{s['warns']}</b> · 🔇 Mute: <b>{s['mutes']}</b> · 🔨 Ban: <b>{s['bans']}</b> · 👢 Kick: <b>{s['kicks']}</b>\n"
            f"⏳ Abhi mute: <b>{mutes}</b> · Abhi ban: <b>{bans}</b>\n"
            f"🙋 Naye member: <b>{s['joins']}</b> · 🤖 Captcha pass / fail: <b>{s['captcha_ok']}</b> / <b>{s['captcha_fail']}</b>\n"
            f"🚨 Raid roke: <b>{s['raid']}</b> · 🤖 Bot hataye: <b>{s['bots']}</b> · 🚩 Report: <b>{s['reports']}</b>")


@Client.on_message(filters.command("stats") & GROUP)
async def stats_cmd(client, message):
    if not await need_admin(client, message):
        return
    s = await gm.stats(message.chat.id)
    mutes, bans = await gm.active_counts(message.chat.id)
    try:
        members = await client.get_chat_members_count(message.chat.id)
    except Exception:
        members = None
    await message.reply(stats_text(s, message.chat.title, mutes, bans, members))


# ══════════════ ANNOUNCEMENT ══════════════
@Client.on_message(filters.command(["announce", "announcements", "stopannounce"]) & GROUP)
async def announce_cmd(client, message):
    if not await need_admin(client, message):
        return
    cmd = message.command[0].lower()
    cfg = await gm.get_chat(message.chat.id)
    anns = list(cfg.get("ann") or [])
    if cmd == "announcements":
        return await message.reply("📢 <b>Announcement</b>\n\n" + ("\n".join(f"{i}. har {a['h']} ghante: {esc(a['t'][:60])}" for i, a in enumerate(anns, 1)) or "Koi nahi.") +
                                   "\n\nHatane ke liye: /stopannounce 1")
    if cmd == "stopannounce":
        try:
            anns.pop(int(message.command[1]) - 1)
        except Exception:
            return await message.reply("Aise: /stopannounce 1 (number /announcements me dikhta hai)")
        await gm.set_chat(message.chat.id, ann=anns)
        return await message.reply("✅ Announcement band.")
    parts = message.text.html.split(None, 2)
    hours = parse_time(parts[1]) // 3600 if len(parts) > 2 else 0
    if not hours or not 1 <= hours <= 168:
        return await message.reply("Aise: /announce 6h Group ke rules padh lo 🙏\n(1h se 168h ke beech, sirf isi group me jata hai)")
    if len(anns) >= 5:
        return await message.reply("Ek group me 5 announcement tak.")
    anns.append({"t": parts[2][:3000], "h": hours, "next": time.time() + hours * 3600})
    await gm.set_chat(message.chat.id, ann=anns)
    await message.reply(f"✅ Har {hours} ghante ye message is group me jayega. Band: /stopannounce {len(anns)}")


# ══════════════ BACKUP / RESTORE ══════════════
SAFE_KEYS = set(gm.DEFAULT) - {"ann"}


@Client.on_message(filters.command(["backup", "restore"]) & GROUP)
async def backup_cmd(client, message):
    if not await need_admin(client, message):
        return
    chat = message.chat.id
    if message.command[0].lower() == "backup":
        doc = await gm.chat_doc(chat)
        data = {"group": chat, "title": message.chat.title, "kab": time.strftime("%Y-%m-%d %H:%M"), "settings": {k: v for k, v in doc.items() if k in SAFE_KEYS},
                "notes": [{k: n.get(k) for k in ("name", "text", "file_id")} async for n in gm._c("notes").find({"chat": chat})],
                "filters": [{k: f.get(k) for k in ("name", "text", "file_id")} for f in await gm.filter_rows(chat)],
                "media": [{k: r.get(k) for k in ("k", "key", "fp", "l")} for r in await gm.media_rules(chat) if r.get("chat") == chat]}
        f = io.BytesIO(json.dumps(data, ensure_ascii=False, default=str, indent=1).encode())
        f.name = f"group-{abs(chat)}-backup.json"
        try:
            await client.send_document(message.from_user.id, f, file_name=f.name, caption=f"💾 <b>{esc(message.chat.title)}</b> ka backup\nWapas lagane ke liye group me is file par reply karke /restore")
            return await message.reply("✅ Backup aapko private me bhej diya.")
        except Exception:
            f.seek(0)
            return await client.send_document(chat, f, file_name=f.name, caption="💾 Backup (bot ko private me /start karo to wahan aayega)")
    rep = message.reply_to_message
    if not rep or not rep.document or not (rep.document.file_name or "").endswith(".json"):
        return await message.reply("Backup wali .json file par reply karke /restore likho.")
    try:
        raw = await client.download_media(rep.document.file_id, in_memory=True)
        data = json.loads(raw.getvalue().decode())
        sets = {k: v for k, v in (data.get("settings") or {}).items() if k in SAFE_KEYS}
        await gm.set_chat(chat, **sets)
        for n in data.get("notes") or []:
            if n.get("name"):
                await gm.save_note(chat, str(n["name"])[:60], n.get("text") or "", n.get("file_id"))
        for x in data.get("filters") or []:
            if x.get("name"):
                await gm.add_filter(chat, str(x["name"])[:60], x.get("text") or "", x.get("file_id"))
        for r in data.get("media") or []:
            if r.get("k") in ("uid", "fp", "pack") and r.get("key"):
                await gm.add_media(chat, r["k"], str(r["key"]), fp=r.get("fp"), label=r.get("l") or "")
    except Exception as e:
        return await message.reply(f"❌ File sahi nahi hai: <code>{esc(type(e).__name__)}</code>")
    await message.reply(f"✅ Wapas lag gaya: {len(sets)} settings, {len(data.get('notes') or [])} notes, {len(data.get('filters') or [])} auto jawab, {len(data.get('media') or [])} band media.")


# ══════════════ ID / INFO ══════════════
@Client.on_message(filters.command("id"))
async def id_cmd(client, message):
    text = f"🆔 Chat: <code>{message.chat.id}</code>"
    if message.from_user:
        text += f"\n👤 Aap: <code>{message.from_user.id}</code>"
    rep = message.reply_to_message
    if rep:
        if rep.from_user:
            text += f"\n👤 {esc(rep.from_user.first_name)}: <code>{rep.from_user.id}</code>"
        if rep.forward_from_chat:
            text += f"\n📢 {esc(rep.forward_from_chat.title)}: <code>{rep.forward_from_chat.id}</code>"
    await message.reply(text)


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
    count, _ = await gm.get_warns(message.chat.id, user.id)
    await message.reply(f"<b>👤 {user.mention}</b>\nID: <code>{user.id}</code>\nUsername: {'@' + esc(user.username) if user.username else '-'}\nWarns: {count}")
