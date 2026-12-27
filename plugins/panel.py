# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# ⚙️ Group ka settings panel (/settings) — har button sach me kaam karta hai.
# Aur warning / report message ke button (rules, warn hatao, unmute, ban…).

import time

from pyrogram import Client, filters
from pyrogram.errors import MessageNotModified

import config
from core import gm, nsfw, rich, ui
from core.lang import t
from core.state import S
from core.util import esc, span

B = ui.b
TOGGLES = [
    ("abuse", "🧠 Gaali pakdo"), ("nsfw", "🔞 Gandi photo / GIF (bot khud)"), ("media", "🖼 Band sticker / GIF"), ("phishing", "🎣 Fraud link / giveaway"), ("antilink", "🔗 Har link band"),
    ("antiflood", "🌊 Flood"), ("antispam", "📢 Repeat spam"), ("stickerflood", "🎭 Sticker spam"), ("antibot", "🤖 Bot rok"),
    ("impersonate", "🕵️ Nakli admin"), ("raid", "🚨 Raid rok"), ("captcha", "🧩 Captcha"), ("welcome", "👋 Welcome"),
    ("antichannel", "📢 Channel ke naam se rok"), ("cleancmd", "🧹 Command msg saaf"), ("night", "🌙 Night mode"),
    ("welcome_img", "🖼 Welcome photo"), ("goodbye", "👋 Goodbye"), ("clean_service", "🧹 Join msg hatao"), ("nsfw_ai", "🤖 AI photo check"),
]
CYCLE = {
    "abuse_level": ([2, 1], lambda v: "aam" if v == 2 else "strict (halki gaali bhi)", "🧠 Gaali level"),
    "nsfw_level": (["low", "medium", "high"], lambda v: nsfw.LEVEL_NAMES.get(v, str(v)), "🔞 Gandi photo had"),
    "warn_limit": ([2, 3, 4, 5], str, "⚠️ Warning had"),
    "mute_min": ([10, 30, 60, 360, 1440], lambda v: span(v * 60), "🔇 Mute time"),
    "warn_mode": (["mute", "ban", "kick"], str, "⛔ Had par"),
    "media_action": (["mute", "warn", "ban"], str, "🖼 Band media par"),
    "captcha_min": ([1, 3, 5, 10], lambda v: f"{v} min", "🧩 Captcha time"),
    "newbie_min": ([0, 10, 60, 1440], lambda v: "band" if not v else f"{span(v * 60)}", "🐣 Naye member: link / media rok"),
    "night_from": ([20, 21, 22, 23, 0, 1], lambda v: f"{int(v):02d}:00", "🌙 Night shuru"),
    "night_to": ([5, 6, 7, 8, 9], lambda v: f"{int(v):02d}:00", "☀️ Night khatam"),
    "lang": (["hi", "en"], lambda v: "Hinglish" if v == "hi" else "English", "🌐 Bhasha"),
}


# Panel ke hisse: (naam, [toggle ya cycle chabi])
SECTIONS = {
    "guard": ("🛡 Suraksha", ["phishing", "antilink", "antiflood", "antispam", "stickerflood", "antibot", "impersonate", "raid", "antichannel"]),
    "abuse": ("🧠 Gaali & photo", ["abuse", "abuse_level", "nsfw", "nsfw_level", "media", "media_action", "nsfw_ai"]),
    "punish": ("⚠️ Saza", ["warn_limit", "warn_mode", "mute_min"]),
    "join": ("👋 Naye member", ["captcha", "captcha_min", "newbie_min", "welcome", "welcome_img", "goodbye", "clean_service"]),
    "night": ("🌙 Night & saaf", ["night", "night_from", "night_to", "cleancmd"]),
    "lang": ("🌐 Bhasha", ["lang"]),
}
SECTION_OF = {k: sec for sec, (_n, keys) in SECTIONS.items() for k in keys}
LINE = ui.LINE


def on(v):
    return "🟢" if v else "🔴"


def _summary(cfg):
    lvl = nsfw.LEVEL_NAMES.get(cfg.get("nsfw_level"), "Theek").split(" ")[1]
    return (f"🧠 Gaali {on(cfg.get('abuse'))}  🔞 Gandi photo {on(cfg.get('nsfw'))} ({lvl})  🖼 Band media {on(cfg.get('media'))}\n"
            f"🎣 Fraud link {on(cfg.get('phishing'))}  🌊 Flood {on(cfg.get('antiflood'))}  🚨 Raid {on(cfg.get('raid'))}\n"
            f"🧩 Captcha {on(cfg.get('captcha'))}  👋 Welcome {on(cfg.get('welcome'))}  🌙 Night {on(cfg.get('night'))}\n"
            f"⚠️ {cfg.get('warn_limit')} warning → {cfg.get('warn_mode')} ({span(int(cfg.get('mute_min') or 30) * 60)})")


def panel(chat_id, cfg, title="", page="home"):
    """page: 'home' ya SECTIONS ki chabi. (Purane 0 / 1 bhi chalte hain.)"""
    c = str(chat_id)
    page = {"0": "home", 0: "home", "1": "punish", 1: "punish"}.get(page, page)
    if page not in SECTIONS:
        btns = [B(name, f"sp|{c}|{k}") for k, (name, _keys) in SECTIONS.items()]
        rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
        rows.append([rich.red(B("🚨 Lockdown", f"sl|{c}")) if not cfg.get("lockdown") else rich.green(B("🔓 Lockdown khatam", f"gl|{c}")), B("📊 Ginti", f"ss|{c}")])
        rows.append([B("🧾 Aakhri actions", f"sr|{c}"), B("❌ Band karo", "sx")])
        locks = ", ".join(cfg.get("locks") or []) or "kuch nahi"
        text = (f"⚙️ <b>{esc(title)}</b>\n{LINE}\n{_summary(cfg)}\n🔒 Lock: {esc(locks)}" +
                ("\n\n🚨 <b>Lockdown chalu hai</b>" if cfg.get("lockdown") else "") +
                ("" if nsfw.available() else "\n⚠️ Gandi photo wala model abhi load nahi hua (owner /check dekhein)") +
                "\n\n👇 Hissa chuno. Button dabate hi badal jata hai.")
        return text, ui.kb(*rows)
    name, keys = SECTIONS[page]
    rows = []
    tg = dict(TOGGLES)
    for k in keys:
        if k == "nsfw_ai" and not config.OPENAI_API_KEY:
            continue
        if k in tg:
            rows.append([B(f"{on(cfg.get(k))} {tg[k][2:].strip()}", f"st|{c}|{k}")])
        elif k in CYCLE:
            vals, show, label = CYCLE[k]
            rows.append([B(f"{label}: {show(cfg.get(k))}", f"sn|{c}|{k}")])
    rows.append([B("⬅️ Wapas", f"sp|{c}|home"), B("❌ Band", "sx")])
    hint = {"guard": "Ye sab apne aap chalta hai. Admin aur /approve wale member par nahi lagta.",
            "abuse": "🔞 Gandi photo: bot khud dekhta hai, koi key nahi chahiye.\nHad: 🟢 Kam = sirf pakki gandi · 🔴 Sakht = thoda shak bhi.",
            "punish": "Had poori hone par saza. Baar baar galti → lamba mute + admin ke liye Ban button.",
            "join": "Captcha: naya member button dabaye tabhi likh sake. Time ke andar na dabaye to bahar.",
            "night": "India ke time se. Raat me sirf admin likh sakte hain.",
            "lang": "Bot ke group message is bhasha me."}.get(page, "")
    return f"⚙️ <b>{esc(title)} — {name}</b>\n{LINE}\n{hint}\n\n🟢 chalu · 🔴 band · dabao to badle", ui.kb(*rows)


async def _admin(client, q, chat_id):
    if await gm.is_group_admin(client, chat_id, q.from_user.id):
        return True
    await q.answer("Ye sirf group admin ke liye hai.", show_alert=True)
    return False


async def _show(q, text, markup):
    try:
        await q.message.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
    except MessageNotModified:
        pass


@Client.on_message(filters.command(["settings", "panel"]) & filters.group)
async def settings_cmd(client, message):
    if not S.group_ok(message.chat.id):
        return
    if not message.from_user or not await gm.is_group_admin(client, message.chat.id, message.from_user.id):
        return await message.reply("Ye command sirf group admin ke liye hai.")
    cfg = await gm.get_chat(message.chat.id)
    text, markup = panel(message.chat.id, cfg, message.chat.title)
    await message.reply(text, reply_markup=markup)              # dhyan: pyrofork me reply() ka doosra hissa "quote" hai, button nahi


@Client.on_callback_query(filters.regex(r"^(st|sn|sp|sl|ss|sr)\|-?\d+"))
async def settings_btn(client, q):
    kind, chat, *rest = q.data.split("|")
    chat = int(chat)
    if not await _admin(client, q, chat):
        return
    cfg = await gm.get_chat(chat)
    title = q.message.chat.title or ""
    if kind == "st":
        key = rest[0]
        if key in dict(TOGGLES):
            if key == "nsfw_ai" and not config.OPENAI_API_KEY:
                return await q.answer("Koyeb me OPENAI_API_KEY daalo, tab ye chalega.", show_alert=True)
            await gm.set_chat(chat, **{key: not cfg.get(key)})
            await q.answer(("🟢 Chalu: " if not cfg.get(key) else "🔴 Band: ") + dict(TOGGLES)[key][2:])
            await gm.log(chat, "setting", q.from_user, f"{key} {'on' if not cfg.get(key) else 'off'}", by=q.from_user, title=title)
        return await _show(q, *panel(chat, await gm.get_chat(chat), title, SECTION_OF.get(key, "home")))
    if kind == "sn":
        key = rest[0]
        if key in CYCLE:
            vals = CYCLE[key][0]
            cur = cfg.get(key)
            nxt = vals[(vals.index(cur) + 1) % len(vals)] if cur in vals else vals[0]
            await gm.set_chat(chat, **{key: nxt})
            await q.answer(f"{CYCLE[key][2]}: {CYCLE[key][1](nxt)}")
        return await _show(q, *panel(chat, await gm.get_chat(chat), title, SECTION_OF.get(key, "home")))
    if kind == "sp":
        await q.answer()
        return await _show(q, *panel(chat, cfg, title, rest[0] if rest else "home"))
    if kind == "sl":
        from plugins.group_cmds import lockdown_on
        await lockdown_on(client, chat)
        await gm.log(chat, "lockdown", q.from_user, "panel se", by=q.from_user, title=title)
        await q.answer("🚨 Lockdown chalu")
        await client.send_message(chat, t("lockdown_on", cfg.get("lang", "hi")), reply_markup=ui.kb([B("🔓 Lockdown khatam", f"gl|{chat}")]))
        return await _show(q, *panel(chat, await gm.get_chat(chat), title, "home"))
    if kind == "ss":
        from plugins.group_cmds import stats_text
        s = await gm.stats(chat)
        mutes, bans = await gm.active_counts(chat)
        await q.answer()
        return await _show(q, stats_text(s, title, mutes, bans), ui.kb([B("⬅️ Settings", f"sp|{chat}|home")]))
    if kind == "sr":
        from plugins.group_cmds import log_lines
        await q.answer()
        rows = await gm.logs(chat, 15)
        return await _show(q, "🧾 <b>Aakhri actions</b>\n\n" + ("\n".join(log_lines(rows)) or "Abhi kuch nahi hua."), ui.kb([B("⬅️ Settings", f"sp|{chat}|home")]))


@Client.on_callback_query(filters.regex(r"^sx$"))
async def settings_close(client, q):
    if not await _admin(client, q, q.message.chat.id):
        return
    try:
        await q.message.delete()
    except Exception:
        await q.answer()


# ───────── warning / report ke button ─────────
@Client.on_callback_query(filters.regex(r"^gr\|-?\d+$"))
async def rules_btn(client, q):
    cfg = await gm.get_chat(int(q.data.split("|")[1]))
    r = cfg.get("rules")
    if not r:
        return await q.answer(t("rules_none", cfg.get("lang", "hi")), show_alert=True)
    import re
    plain = re.sub(r"<[^>]+>", "", r)
    await q.answer(plain[:190] + ("…" if len(plain) > 190 else ""), show_alert=True)


@Client.on_callback_query(filters.regex(r"^g[wubmdxl]\|-?\d+"))
async def action_btn(client, q):
    p = q.data.split("|")
    chat = q.message.chat.id
    if not await _admin(client, q, chat):
        return
    kind, n = p[0], int(p[1])
    cfg = await gm.get_chat(chat)
    by = q.from_user
    who = f'<a href="tg://user?id={n}">user</a>'
    try:
        if kind == "gw":
            left = await gm.remove_warn(chat, n)
            note = f"✅ Ek warning hata di ({by.mention}). Ab: {left}"
        elif kind == "gu":
            from plugins.group_cmds import unmute_user
            await unmute_user(client, chat, n)
            await gm.log(chat, "unmute", type("U", (), {"id": n, "first_name": ""})(), by=by, title=q.message.chat.title)
            note = f"🔊 {who} unmute ({by.mention})"
        elif kind == "gb":
            await client.ban_chat_member(chat, n)
            await gm.mark(chat, n, "ban")
            await gm.count(chat, bans=1)
            await gm.log(chat, "ban", type("U", (), {"id": n, "first_name": ""})(), "button se", by=by, title=q.message.chat.title)
            note = f"🔨 {who} ban ({by.mention})"
        elif kind == "gm":
            from plugins.guard import restrict
            await restrict(client, chat, n, 3600)
            await gm.mark(chat, n, "mute", time.time() + 3600)
            await gm.count(chat, mutes=1)
            note = f"🔇 {who} 1 ghante ke liye mute ({by.mention})"
        elif kind == "gd":
            await client.delete_messages(chat, [n])
            await gm.count(chat, deleted=1)
            note = f"🗑 Message delete ({by.mention})"
        elif kind == "gx":
            from plugins.group_cmds import warn_user
            if len(p) > 2:
                try:
                    await client.delete_messages(chat, [int(p[2])])
                except Exception:
                    pass
            user = await client.get_users(n)
            await q.answer("⚠️")
            await warn_user(client, q.message, user, "Report par admin ne warn diya")
            note = f"⚠️ Warn diya ({by.mention})"
        elif kind == "gl":
            from plugins.group_cmds import lockdown_off
            await lockdown_off(client, chat, cfg)
            note = f"🔓 Lockdown khatam ({by.mention})"
        else:
            return await q.answer()
    except Exception as e:
        return await q.answer(f"Nahi hua: {type(e).__name__}. Bot ko admin rights do.", show_alert=True)
    try:
        await q.answer("✅")
    except Exception:
        pass
    try:
        await q.message.edit_text((q.message.text.html if q.message.text else "") + "\n\n" + note)
    except Exception:
        pass


@Client.on_callback_query(filters.regex(r"^nk\|"))
async def not_nsfw_btn(client, q):
    """Admin: "galat pakda" → ye file is bot me dobara gandi nahi maani jayegi"""
    chat = q.message.chat.id
    if not await _admin(client, q, chat):
        return
    uid = q.data.split("|", 1)[1]
    from core import media
    fp = media.FP.get(uid)
    nsfw.mark_ok(uid, fp)
    await gm.nsfw_save(uid, False, fp=fp)
    await gm.log(chat, "setting", q.from_user, "gandi photo: galat pakda, ab allowed", by=q.from_user, title=q.message.chat.title)
    await q.answer("✅ Theek. Ye photo / GIF ab nahi roki jayegi. User ki warning hatani ho to ✅ Warning hatao dabao.", show_alert=True)
