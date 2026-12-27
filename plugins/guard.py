# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🛡 Apne aap group ki suraksha: har message ki jaanch → delete + warning ladder.
# Naye member: raid, bot, nakli admin, captcha, welcome. Sirf maalik ke ijazat wale groups me.

import asyncio
import logging
import random
import time
from datetime import datetime, timedelta

from pyrogram import Client, enums, filters

import config
from core import abuse, card, gm, guard, media, nsfw, perms, promo, rich, ui
from core.lang import t
from core.state import S, bot, db, is_owner
from core.util import esc, later_delete, span, tell_owner

log = logging.getLogger("guard")
NOTED = {}             # anjaan group ko "chalu nahi" kitni der pehle bataya
ADMINS = {}            # chat → (admin naam, kab)


# ───────── ijazat ─────────
async def ask_owner_group(client, chat):
    await tell_owner(client, f"👥 <b>{esc(chat.title)}</b>\n<code>{chat.id}</code>\n\nIs group me ASB Guard chalu karun?", key=f"grp{chat.id}", every=86400,
                     reply_markup=ui.kb([ui.b("✅ Haan, chalu karo", f"ga|{chat.id}"), ui.b("❌ Nahi", f"gn|{chat.id}")]))


async def allowed(client, message):
    """Maalik ne is group ko ijazat di hai? Nahi to maalik se poochho, group ko din me ek baar batao."""
    chat = message.chat
    if S.group_ok(chat.id):
        return not S["maint"]
    if chat.id in S["blocked"]:
        return False
    await ask_owner_group(client, chat)
    if time.time() - NOTED.get(chat.id, 0) > 86400 and message.from_user and await gm.is_group_admin(client, chat.id, message.from_user.id):
        NOTED[chat.id] = time.time()
        try:
            k = await client.send_message(chat.id, t("not_approved", "hi", owner=config.OWNER_USERNAME))
            await later_delete(chat.id, [k.id], 2)
        except Exception:
            pass
    return False


_LINKED = {}


async def linked_chat(client, chat_id):
    """Group se juda channel (uske post / admin 'channel ke naam se' chalte hain)"""
    hit = _LINKED.get(chat_id)
    if hit and time.time() - hit[1] < 3600:
        return hit[0]
    lid = 0
    try:
        g = await client.get_chat(chat_id)
        lid = getattr(getattr(g, "linked_chat", None), "id", 0) or 0
    except Exception:
        pass
    _LINKED[chat_id] = (lid, time.time())
    return lid


async def skip_user(client, m, cfg):
    """Admin / maalik / bharose wale / group ka apna naam (anonymous admin) → jaanch nahi"""
    if m.sender_chat:
        # group ka apna naam (anonymous admin) ya group se juda channel (uske post apne aap aate hain)
        return m.sender_chat.id == m.chat.id or m.sender_chat.id == await linked_chat(client, m.chat.id)
    u = m.from_user
    if not u or u.id == bot.id:
        return True
    if u.id in (cfg.get("trusted") or []) or is_owner(u.id):
        return True
    return await gm.is_group_admin(client, m.chat.id, u.id)


# ───────── saza ─────────
def who(user, m=None):
    if user:
        return user.mention
    sc = getattr(m, "sender_chat", None)
    return esc(sc.title) if sc else "member"


async def restrict(client, chat, uid, seconds):
    extra = {"until_date": datetime.now() + timedelta(seconds=seconds)} if seconds else {}
    await client.restrict_chat_member(chat, uid, perms.mute(), **extra)


async def delete(client, m):
    try:
        await m.delete()
        await gm.count(m.chat.id, deleted=1)
        return True
    except Exception as e:
        log.info("delete: %s", type(e).__name__)
        return False


def alert_kb(chat_id, uid, lang, muted=False, review=False, extra=None):
    rows = [[ui.b(t("btn_rules", lang), f"gr|{chat_id}")]]
    if extra:
        rows.append(extra)
    if uid:
        rows.append([ui.b(t("btn_unmute", lang), f"gu|{uid}") if muted else ui.b(t("btn_unwarn", lang), f"gw|{uid}")])
        if review:
            rows.append([rich.red(ui.b(t("btn_ban", lang), f"gb|{uid}"))])
    return ui.kb(*rows)


async def punish(client, m, why, cfg, serious=False, note=None, extra=None):
    """Message delete + warning ladder. why: lang.py ki 'why_…' chabi. note: wajah ke saath ek aur line, extra: ek aur button line"""
    chat, user, lang = m.chat.id, m.from_user, cfg.get("lang", "hi")
    await delete(client, m)
    reason = t(why, lang) + (f" — {note}" if note else "")
    if not user:                                           # channel ke naam se aaya: bas delete
        return
    limit = max(1, int(cfg.get("warn_limit") or 3))
    mute_s = max(60, int(cfg.get("mute_min") or 30) * 60)
    head = [t("alert_head", lang)]
    if serious and cfg.get("media_action") in ("mute", "ban"):
        act = cfg["media_action"]
        try:
            if act == "ban":
                await client.ban_chat_member(chat, user.id)
                await gm.mark(chat, user.id, "ban", 0, user.first_name)
                await gm.count(chat, bans=1)
                line = "🔨 Ban"
            else:
                await restrict(client, chat, user.id, mute_s)
                await gm.mark(chat, user.id, "mute", time.time() + mute_s, user.first_name)
                await gm.count(chat, mutes=1)
                line = t("muted_for", lang, who=who(user), time=span(mute_s))
        except Exception as e:
            line = f"⚠️ Action nahi hua (<i>{type(e).__name__}</i>) — bot ko ban / restrict ka right do"
        await gm.log(chat, act, user, reason, title=m.chat.title)
        text = "\n".join(head + [t("member", lang, who=who(user)), t("reason", lang, why=reason), t("action", lang, act=t("deleted", lang)), "", line, "", t("stay_safe", lang)])
        return await _post(client, chat, text, alert_kb(chat, user.id, lang, muted=act == "mute", extra=extra), 3, user.id)
    n = await gm.add_warn(chat, user.id, reason)
    await gm.count(chat, warns=1)
    await gm.log(chat, "warn", user, reason, title=m.chat.title)
    if n < limit:
        polite = t("polite2" if n == limit - 1 else "polite1", lang)
        text = "\n".join(head + ["", t("warn_line", lang, n=n, limit=limit), t("member", lang, who=who(user)), t("reason", lang, why=reason),
                                 t("action", lang, act=t("deleted_warn", lang)), "", polite, "", t("stay_safe", lang)])
        return await _post(client, chat, text, alert_kb(chat, user.id, lang, extra=extra), 3, user.id)
    # had poori: mute (ya group ki setting: ban / kick). Baar baar → admin dekhein
    await gm.reset_warns(chat, user.id)
    strikes = await _strike(chat, user.id)
    mode = cfg.get("warn_mode") or "mute"
    review = strikes >= 2 and mode == "mute"
    secs = mute_s * (4 if review else 1)
    try:
        if mode == "ban":
            await client.ban_chat_member(chat, user.id)
            await gm.mark(chat, user.id, "ban", 0, user.first_name)
            await gm.count(chat, bans=1)
            line = "🔨 Ban"
        elif mode == "kick":
            await client.ban_chat_member(chat, user.id)
            await asyncio.sleep(1)
            await client.unban_chat_member(chat, user.id)
            await gm.count(chat, kicks=1)
            line = "👢 Kick"
        else:
            await restrict(client, chat, user.id, secs)
            await gm.mark(chat, user.id, "mute", time.time() + secs, user.first_name)
            await gm.count(chat, mutes=1)
            line = t("muted_for", lang, who=who(user), time=span(secs))
    except Exception as e:
        line = f"⚠️ Action nahi hua (<i>{type(e).__name__}</i>) — bot ko ban / restrict ka right do"
    await gm.log(chat, mode, user, reason, title=m.chat.title)
    text = "\n".join(head + ["", t("warn_line", lang, n=limit, limit=limit), t("member", lang, who=who(user)), t("reason", lang, why=reason),
                             t("action", lang, act=t("deleted_mute", lang)), "", line] + (["", t("review", lang, who=who(user))] if review else []) + ["", t("stay_safe", lang)])
    await _post(client, chat, text, alert_kb(chat, user.id, lang, muted=mode == "mute", review=review, extra=extra), 10 if review else 5)


async def _strike(chat, uid):
    c = db.col("asf_gm_warns")
    await c.update_one({"_id": f"{chat}:{uid}"}, {"$inc": {"strikes": 1}}, upsert=True)
    d = await c.find_one({"_id": f"{chat}:{uid}"}) or {}
    return d.get("strikes", 1)


_ALERTS = {}
QUIET = {"chat": 5, "window": 30, "user": 10}


def quiet(chat, uid=0):
    """Spam ki lehar me bot khud alert ki baarish na kare: group me 30 sec me 5 se zyada, ya ek hi member par
    10 sec me ek se zyada alert → chup (saza / delete fir bhi hota hai)"""
    now = time.time()
    q = [x for x in _ALERTS.get(chat, []) if now - x[0] < QUIET["window"]]
    if len(q) >= QUIET["chat"] or (uid and any(u == uid and now - at < QUIET["user"] for at, u in q)):
        _ALERTS[chat] = q
        return True
    q.append((now, uid))
    _ALERTS[chat] = q
    if len(_ALERTS) > 5000:
        _ALERTS.clear()
    return False


async def _post(client, chat, text, markup, minutes, uid=0):
    if quiet(chat, uid):
        return None
    try:
        k = await rich.send(client, chat, text, markup)
        if k:
            await later_delete(chat, [k.id], minutes)
        return k
    except Exception as e:
        log.info("alert: %s", type(e).__name__)


async def notice(client, m, why, lang, minutes=1):
    if quiet(m.chat.id, m.from_user.id if m.from_user else (m.sender_chat.id if m.sender_chat else 0)):
        return
    try:
        k = await client.send_message(m.chat.id, f"🚫 {who(m.from_user, m)}: {t(why, lang)}")
        await later_delete(m.chat.id, [k.id], minutes)
    except Exception:
        pass


# ───────── har message ki jaanch ─────────
@Client.on_message(filters.group & filters.incoming & ~filters.service, group=-5)
@Client.on_edited_message(filters.group & ~filters.service, group=-5)
async def check(client, m):
    await promo.seen(m.chat)                               # sabko message wali group list
    if not S.group_ok(m.chat.id):
        await allowed(client, m)
        return m.stop_propagation()                       # bina ijazat wale group me bot kuch nahi karta
    if S["maint"]:
        return
    cfg = await gm.get_chat(m.chat.id)
    chat, uid, lang = m.chat.id, (m.from_user.id if m.from_user else 0), cfg.get("lang", "hi")
    stop = m.stop_propagation
    if m.from_user and not m.from_user.is_bot and not m.edit_date and not (m.text or "").startswith("/"):
        gm.activity(chat, m.from_user)                         # /top ke liye ginti
    # 🌍 maalik ka global ban
    if uid and not is_owner(uid) and await gm.is_gbanned(uid) and not await gm.is_group_admin(client, chat, uid):
        await delete(client, m)
        try:
            await client.ban_chat_member(chat, uid)
            await gm.count(chat, bans=1)
            await gm.log(chat, "gban", m.from_user, "global ban list me", title=m.chat.title)
        except Exception:
            pass
        return stop()
    # 📢 kisi aur channel ke naam se message
    if m.sender_chat and m.sender_chat.id != chat and cfg.get("antichannel") and m.sender_chat.id != await linked_chat(client, chat):
        await delete(client, m)
        try:
            await client.ban_chat_member(chat, m.sender_chat.id)
            await gm.log(chat, "ban", type("U", (), {"id": m.sender_chat.id, "first_name": m.sender_chat.title or "channel"})(), t("why_channel", lang), title=m.chat.title)
        except Exception:
            pass
        await notice(client, m, "why_channel", lang)
        return stop()
    if await skip_user(client, m, cfg):
        return
    text = guard.message_text(m)
    if m.text and m.text.startswith("/"):                  # command: baaki jaanch nahi, par "/gaali" se bachna nahi
        if cfg.get("abuse", True) and await is_abuse(m.text[1:].replace("@" + (bot.username or "-"), " "), cfg):
            await gm.count(chat, abuse=1)
            await punish(client, m, "why_abuse", cfg)
            return stop()
        name = m.text[1:].split(None, 1)[0].split("@", 1)[0].lower() if len(m.text) > 1 else ""
        if name and name in (cfg.get("disabled") or []):    # admin ne ye command aam member ke liye band ki
            await delete(client, m)
            return stop()
        if cfg.get("cleancmd"):                             # command message 1 minute baad saaf
            await later_delete(chat, [m.id], 1)
        return
    if cfg.get("lockdown"):
        await delete(client, m)
        return stop()
    lk = guard.locked(m, cfg.get("locks"))
    if lk:
        await delete(client, m)
        return stop()
    links = guard.urls(m)
    if uid and guard.newbie(chat, uid, int(cfg.get("newbie_min") or 0)) and (links or m.photo or m.video or m.document or m.animation or m.sticker):
        await delete(client, m)
        await notice(client, m, "why_newbie", lang)
        return stop()
    # 🧠 gaali
    if cfg.get("abuse", True) and text:
        if await is_abuse(text, cfg):
            await gm.count(chat, abuse=1)
            await punish(client, m, "why_abuse", cfg)
            return stop()
    # 🎣 fraud link / nakli giveaway
    if cfg.get("phishing", True) and (links or text):
        if links and guard.phishing(m, links):
            await gm.count(chat, links=1)
            await punish(client, m, "why_phish", cfg)
            return stop()
        if guard.giveaway(m, links):
            await gm.count(chat, spam=1)
            await punish(client, m, "why_giveaway", cfg)
            return stop()
    if cfg.get("antilink") and links and not all(guard.own(x) for x in links):
        await delete(client, m)
        await gm.count(chat, links=1)
        await notice(client, m, "why_link", lang)
        return stop()
    # 🖼 sticker / GIF / photo
    if (cfg.get("media", True) or cfg.get("nsfw", True)) and media.info(m):
        rules = await gm.media_rules(chat) if cfg.get("media", True) else []
        ai = bool(cfg.get("nsfw_ai") and config.OPENAI_API_KEY)
        level = (cfg.get("nsfw_level") or "medium") if (cfg.get("nsfw", True) and nsfw.available()) else None
        if rules or ai or level:
            bad, why, got = await media.check(client, m, rules, ai, level)
            if bad and why == "nsfw":
                await gm.count(chat, media=1, nsfw=1)
                score = got if isinstance(got, float) else None
                sure = score is None or score >= nsfw.SURE                 # bahut pakka → seedha mute / ban, warna warning
                uid_f = (media.info(m) or (0, ""))[1]
                note = f"🔞 {int(score * 100)}%" if score is not None else None
                extra = [ui.b(t("btn_not_nsfw", lang), f"nk|{uid_f}")] if uid_f and len(uid_f) < 50 else None
                await punish(client, m, "why_nsfw", cfg, serious=sure, note=note, extra=extra)
                return stop()
            if bad:
                await gm.count(chat, media=1)
                await punish(client, m, "why_media", cfg, serious=True)
                return stop()
    if uid and cfg.get("stickerflood", True) and (m.sticker or m.animation) and guard.sticker_flood(chat, uid):
        await delete(client, m)
        await gm.count(chat, spam=1)
        await punish(client, m, "why_stickers", cfg)
        return stop()
    if uid and cfg.get("antiflood", True) and guard.flood(chat, uid, config.SPAM_MSG_LIMIT, config.SPAM_TIME_WINDOW):
        await delete(client, m)
        await gm.count(chat, flood=1)
        try:
            await restrict(client, chat, uid, config.SPAM_BLOCK_TIME)
            await gm.mark(chat, uid, "mute", time.time() + config.SPAM_BLOCK_TIME, m.from_user.first_name)
            await gm.count(chat, mutes=1)
            await gm.log(chat, "mute", m.from_user, t("why_flood", lang), title=m.chat.title)
            await _post(client, chat, t("muted_for", lang, who=who(m.from_user), time=span(config.SPAM_BLOCK_TIME)) + f"\n📌 {t('why_flood', lang)}",
                        alert_kb(chat, uid, lang, muted=True), 1)
        except Exception:
            pass
        return stop()
    if uid and cfg.get("antispam", True) and text and guard.repeated(chat, uid, text):
        await delete(client, m)
        await gm.count(chat, spam=1)
        await notice(client, m, "why_spam", lang)
        return stop()


async def is_abuse(text, cfg):
    words = list(cfg.get("abuse_words") or []) + list(cfg.get("blacklist") or []) + list(await global_words())
    return abuse.engine_for(words, cfg.get("abuse_allow") or []).check(text, int(cfg.get("abuse_level") or 2))[0]


_GW = {"at": 0, "w": []}


async def global_words():
    """Maalik ki apni gaali list (saare groups me)"""
    if time.time() - _GW["at"] > 120:
        _GW["w"] = await db.get_meta("abuse_global", []) or []
        _GW["at"] = time.time()
    return _GW["w"]


# ───────── naye member ─────────
async def admin_names(client, chat):
    hit = ADMINS.get(chat)
    if hit and time.time() - hit[1] < 600:
        return hit[0]
    names = []
    try:
        async for x in client.get_chat_members(chat, filter=enums.ChatMembersFilter.ADMINISTRATORS):
            if not x.user.is_bot:
                names.append(" ".join(filter(None, [x.user.first_name, x.user.last_name])))
                if x.user.username:
                    names.append(x.user.username)
    except Exception:
        pass
    ADMINS[chat] = (names, time.time())
    return names


@Client.on_message(filters.new_chat_members & filters.group, group=-4)
async def joined(client, m):
    chat = m.chat
    if any(x.id == bot.id for x in m.new_chat_members or []):
        return await bot_added(client, m)
    if not S.group_ok(chat.id) or S["maint"]:
        return
    cfg = await gm.get_chat(chat.id)
    lang = cfg.get("lang", "hi")
    by = m.from_user
    by_admin = bool(by) and await gm.is_group_admin(client, chat.id, by.id)
    if cfg.get("clean_service"):
        await delete(client, m)
    for user in m.new_chat_members:
        await gm.count(chat.id, joins=1)
        if not is_owner(user.id) and await gm.is_gbanned(user.id):
            try:
                await client.ban_chat_member(chat.id, user.id)
                await gm.count(chat.id, bans=1)
                await gm.log(chat.id, "gban", user, "global ban list me", title=chat.title)
            except Exception:
                pass
            continue
        if user.is_bot:
            if cfg.get("antibot", True) and not by_admin:
                try:
                    await client.ban_chat_member(chat.id, user.id)
                    await gm.count(chat.id, bots=1, kicks=1)
                    await gm.log(chat.id, "bot_kick", user, "bina admin ke joda gaya bot", by=by, title=chat.title)
                    await _post(client, chat.id, t("bot_kicked", lang, who=esc(user.first_name)), None, 1)
                except Exception:
                    pass
            continue
        guard.joined(chat.id, user.id)
        if cfg.get("raid", True) and guard.raid(chat.id, config.RAID_JOINS):
            if not cfg.get("lockdown"):
                from plugins.group_cmds import lockdown_on
                await lockdown_on(client, chat.id, minutes=config.RAID_LOCK_MIN)
                await gm.count(chat.id, raid=1)
                await gm.log(chat.id, "raid", user, f"{config.RAID_JOINS}+ log 1 minute me", title=chat.title)
                await _post(client, chat.id, t("raid", lang, n=config.RAID_JOINS, min=config.RAID_LOCK_MIN), None, config.RAID_LOCK_MIN)
                cfg = await gm.get_chat(chat.id)
        if cfg.get("impersonate", True) and not by_admin:
            like = guard.looks_like(" ".join(filter(None, [user.first_name, user.last_name])), await admin_names(client, chat.id))
            if like and not await gm.is_group_admin(client, chat.id, user.id):
                await gm.log(chat.id, "impersonate", user, "naam admin jaisa", title=chat.title)
                await _post(client, chat.id, t("impersonate", lang, who=user.mention, admin=esc(like)), alert_kb(chat.id, user.id, lang, review=True), 10)
        if cfg.get("captcha"):
            await send_captcha(client, chat, user, cfg)
        else:
            await welcome(client, chat, user, cfg)


async def bot_added(client, m):
    chat, by = m.chat, m.from_user
    promo.SEEN.pop(chat.id, None)
    await promo.seen(chat)
    if by and is_owner(by.id):
        await S.approve(chat.id)
        await gm.log(chat.id, "approve", by, "maalik ne joda", title=chat.title)
        return await m.reply("✅ <b>ASB Guard chalu hai!</b>\n\nMujhe admin bana do (delete, ban, pin, invite rights), phir /settings likho.")
    if S.group_ok(chat.id):
        return await m.reply("✅ <b>ASB Guard chalu hai!</b>\nMujhe admin banao, phir /settings likho.")
    await ask_owner_group(client, chat)
    await m.reply(t("not_approved", "hi", owner=config.OWNER_USERNAME))


def fill(text, user, chat, count=0):
    vals = {"{first}": esc(user.first_name or ""), "{last}": esc(user.last_name or ""),
            "{fullname}": esc(f"{user.first_name or ''} {user.last_name or ''}".strip()), "{mention}": user.mention,
            "{username}": f"@{user.username}" if user.username else user.mention, "{id}": str(user.id), "{chatname}": esc(chat.title or ""), "{count}": str(count)}
    for k, v in vals.items():
        text = text.replace(k, v)
    return text


WELCOME = {"hi": "<b>Hey {mention}, {chatname} me aapka swagat hai! 🌸</b>\nRules ke liye /rules dekho.",
           "en": "<b>Hey {mention}, welcome to {chatname}! 🌸</b>\nSee /rules for the group rules."}
GOODBYE = {"hi": "<b>{first} group chhod gaye. 👋</b>", "en": "<b>{first} left the group. 👋</b>"}


async def welcome(client, chat, user, cfg):
    if not cfg.get("welcome", True):
        return
    try:
        count = await client.get_chat_members_count(chat.id)
    except Exception:
        count = 0
    lang = cfg.get("lang", "hi")
    text = fill(cfg.get("welcome_text") or WELCOME.get(lang, WELCOME["hi"]), user, chat, count)
    markup = ui.kb([ui.b(t("btn_rules", lang), f"gr|{chat.id}")], *promo.buttons()[:2])
    try:
        pic = card.welcome_png(user.first_name, chat.title, count) if cfg.get("welcome_img") else None
        k = await (client.send_photo(chat.id, pic, caption=text[:1000], reply_markup=markup) if pic else client.send_message(chat.id, text, reply_markup=markup, disable_web_page_preview=True))
        await later_delete(chat.id, [k.id], 5)
    except Exception as e:
        log.info("welcome: %s", type(e).__name__)


@Client.on_message(filters.left_chat_member & filters.group, group=-4)
async def left(client, m):
    if not S.group_ok(m.chat.id):
        return
    cfg = await gm.get_chat(m.chat.id)
    if cfg.get("clean_service"):
        await delete(client, m)
    user = m.left_chat_member
    if not user or user.is_bot or not cfg.get("goodbye"):
        return
    try:
        k = await client.send_message(m.chat.id, fill(cfg.get("goodbye_text") or GOODBYE.get(cfg.get("lang", "hi"), GOODBYE["hi"]), user, m.chat))
        await later_delete(m.chat.id, [k.id], 2)
    except Exception:
        pass


# ───────── 🤖 captcha ─────────
async def send_captcha(client, chat, user, cfg):
    lang = cfg.get("lang", "hi")
    a, b = random.randint(2, 9), random.randint(1, 9)
    ans = a + b
    opts = list({ans, ans + random.randint(1, 3), max(1, ans - random.randint(1, 3)), ans + 4})
    while len(opts) < 4:
        opts.append(max(opts) + 1)
    random.shuffle(opts)
    try:
        await restrict(client, chat.id, user.id, 0)
    except Exception as e:
        log.info("captcha restrict: %s", type(e).__name__)
        return await welcome(client, chat, user, cfg)
    minutes = max(1, int(cfg.get("captcha_min") or 3))
    k = await client.send_message(chat.id, t("captcha", lang, who=user.mention, q=f"{a} + {b}", min=minutes),
                                  reply_markup=ui.kb([ui.b(str(o), f"cp|{user.id}|{o}") for o in opts]))
    await gm.captcha_set(chat.id, user.id, ans, time.time() + minutes * 60, k.id)


@Client.on_callback_query(filters.regex(r"^cp\|\d+\|\d+$"))
async def captcha_btn(client, q):
    _c, uid, val = q.data.split("|")
    uid, chat = int(uid), q.message.chat.id
    cfg = await gm.get_chat(chat)
    lang = cfg.get("lang", "hi")
    if q.from_user.id != uid:
        return await q.answer(t("captcha_notyou", lang), show_alert=True)
    row = await gm.captcha_get(chat, uid)
    if not row or row.get("st") != "wait":
        return await q.answer("⌛")
    if int(val) != int(row["ans"]):
        await gm.count(chat, captcha_fail=1)
        return await q.answer(t("captcha_wrong", lang), show_alert=True)
    await gm.captcha_done(chat, uid, "ok")
    await gm.count(chat, captcha_ok=1)
    try:
        await client.restrict_chat_member(chat, uid, perms.free())
    except Exception as e:
        log.info("captcha unmute: %s", type(e).__name__)
    await q.answer("✅")
    try:
        await q.message.delete()
    except Exception:
        pass
    await welcome(client, q.message.chat, q.from_user, cfg)


# ───────── notes (#naam), auto jawab (filter), links ─────────
@Client.on_message(filters.group & filters.text & filters.incoming & ~filters.via_bot, group=2)
async def replies(client, m):
    text = (m.text or "").strip()
    if not text or text.startswith("/") or not S.group_ok(m.chat.id) or S["maint"]:
        return
    chat = m.chat.id
    if text.startswith("#"):
        note = await gm.get_note(chat, text[1:].split()[0].lower())
        if note:
            return await send_saved(m, note)
    low = text.lower()
    for f in await gm.filter_rows(chat):
        if f["name"] and f["name"] in low and (f["name"] == low or f" {f['name']} " in f" {low} "):
            return await send_saved(m, f)
    if S["lgroup"] and not guard.urls(m):
        await promo.reply(client, m)


async def send_saved(m, row):
    text, buttons, _ = gm.parser(row.get("text") or "")
    markup = ui.kb(*buttons) if buttons else None
    try:
        if row.get("file_id"):
            await m.reply_cached_media(row["file_id"], caption=text or "", reply_markup=markup)
        else:
            await m.reply(text or "-", reply_markup=markup, disable_web_page_preview=True)
    except Exception as e:
        log.info("note/filter: %s", type(e).__name__)


@Client.on_message(filters.migrate_to_chat_id | filters.migrate_from_chat_id, group=4)
async def moved(client, message):
    """Chhota group supergroup bane to ID badal jati hai — nayi ko bhi ijazat."""
    old, new = message.migrate_from_chat_id or message.chat.id, message.migrate_to_chat_id or message.chat.id
    if S.group_ok(old) and not S.group_ok(new):
        await S.approve(new)

