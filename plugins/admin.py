# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🛠 Maalik ka dashboard (sirf private me): /admin
# Ginti, groups ki ijazat, aakhri actions, har group ki ginti, sabko message (sirf hath se), links, gaali list, backup.

import asyncio
import logging
import time

from pyrogram import Client, filters

import config
from core import gm, jobs, logs, promo, rich, ui, wait
from core.state import S, bot, db
from core.util import esc

log = logging.getLogger("admin")
owner = filters.user(config.OWNER_ID)
cast = promo.cast
B = ui.b
HOME = [B("⬅️ Dashboard", "adm")]
_MEMBERS = {"at": 0, "n": 0}
PER = 8


def onoff(key, text, page):
    return B(("🟢 " if S[key] else "🔴 ") + text, f"t|{key}|{page}")


async def put(q, text, markup):
    await rich.edit(q.message, text, markup)
    try:
        await q.answer()
    except Exception:
        pass


async def members():
    """Saare chalu groups ke members (10 min yaad)"""
    if time.time() - _MEMBERS["at"] > 600 and bot.client:
        n = 0
        for gid in S.group_ids():
            try:
                n += await bot.client.get_chat_members_count(gid)
            except Exception:
                pass
        _MEMBERS.update(at=time.time(), n=n)
    return _MEMBERS["n"]


async def known_groups():
    """Bot ko pata saare group: [(id, naam, chalu?)]"""
    rows = {}
    async for g in db.groups.find({}, {"t": 1, "gone": 1}):
        if isinstance(g.get("_id"), int):
            rows[g["_id"]] = (g.get("t") or "", bool(g.get("gone")))
    try:
        async for g in db.old_groups.find({}, {"id": 1, "title": 1}):
            gid = g.get("id", g.get("_id"))
            if isinstance(gid, int) and gid < 0:
                rows.setdefault(gid, (g.get("title") or "", False))
    except Exception:
        pass
    for gid in S.group_ids():
        rows.setdefault(gid, ("", False))
    return sorted(((gid, t, S.group_ok(gid), gone) for gid, (t, gone) in rows.items()), key=lambda r: (not r[2], r[1].lower()))


# ───────── pages ─────────
async def page_home():
    s = await gm.stats()
    mutes, bans = await gm.active_counts()
    users, old = await asyncio.gather(db.users.count_documents({}), db.old_users.estimated_document_count())
    t = await db.today()
    text = ("🛠 <b>ASB Guard — Dashboard</b>" + ("\n🛑 <b>Bot band hai</b> (sirf aap)" if S["maint"] else "") + "\n\n"
            f"👥 Chalu groups: <b>{len(S.group_ids())}</b> · 🛡 Members surakshit: <b>{await members():,}</b>\n"
            f"👤 Bot users: <b>{users:,}</b> · purane bot ke: <b>{old:,}</b> (safe)\n\n"
            f"🗑 Delete message: <b>{s['deleted']:,}</b>\n🧠 Gaali pakdi: <b>{s['abuse']:,}</b>\n🖼 Sticker / GIF / photo roke: <b>{s['media']:,}</b>\n"
            f"🎣 Fraud / link: <b>{s['links']:,}</b> · 📢 Spam: <b>{s['spam']:,}</b> · 🌊 Flood: <b>{s['flood']:,}</b>\n"
            f"⚠️ Warnings: <b>{s['warns']:,}</b>\n🔇 Abhi mute: <b>{mutes}</b> · 🔨 Abhi ban: <b>{bans}</b>\n"
            f"🚨 Raid: <b>{s['raid']}</b> · 🤖 Captcha pass / fail: <b>{s['captcha_ok']}</b> / <b>{s['captcha_fail']}</b>\n\n"
            f"📅 Aaj naye user: <b>{t.get('users', 0)}</b>")
    return text, ui.kb([B("👥 Groups / ijazat", "a|groups|0"), B("📊 Har group", "a|per")],
                       [B("🧾 Aakhri actions", "a|recent"), B("🧠 Gaali list (sab group)", "a|words")],
                       [B("📣 Sabko message (khud)", "a|cast"), B("🔗 ASB links", "a|promo")],
                       [B("🩺 Setup check", "a|check"), B("💾 Backup", "a|backup"), B("🧾 Galtiyan", "a|logs")],
                       [onoff("maint", "Bot band (kaam chal raha)", "home"), B("🔄", "adm")])


async def page_groups(page=0):
    rows = await known_groups()
    pages = max(1, (len(rows) + PER - 1) // PER)
    page = max(0, min(page, pages - 1))
    part = rows[page * PER:(page + 1) * PER]
    lines = [f"{'🟢' if ok else ('⚫' if gone else '⚪')} {esc(t or '?')[:30]} <code>{gid}</code>" for gid, t, ok, gone in part]
    btns = [[B(("⛔ Band: " if ok else "✅ Chalu: ") + (t or str(gid))[:24], f"{'gn' if ok else 'ga'}|{gid}|{page}")] for gid, t, ok, gone in part]
    nav = [B("⬅️", f"a|groups|{page - 1}")] if page else []
    nav += [B(f"{page + 1}/{pages}", "x")] + ([B("➡️", f"a|groups|{page + 1}")] if page + 1 < pages else [])
    text = ("👥 <b>Groups</b>\n🟢 chalu · ⚪ ijazat nahi · ⚫ bot hata diya gaya\n\nBot sirf 🟢 wale groups me kaam karta hai.\n\n" + ("\n".join(lines) or "Abhi koi group nahi."))
    return text, ui.kb(*btns, nav, HOME)


async def page_per():
    rows = await gm.top_groups(12)
    names = {gid: t for gid, t, _ok, _g in await known_groups()}
    lines = [f"• <b>{esc(names.get(r['_id']) or r['_id'])}</b>\n   🗑 {r.get('deleted', 0)} · 🧠 {r.get('abuse', 0)} · 🖼 {r.get('media', 0)} · ⚠️ {r.get('warns', 0)} · 🔇 {r.get('mutes', 0)} · 🔨 {r.get('bans', 0)}"
             for r in rows]
    return "📊 <b>Har group ki ginti</b>\n\n" + ("\n".join(lines) or "Abhi kuch nahi hua."), ui.kb(HOME)


async def page_recent():
    from plugins.group_cmds import log_lines
    rows = await gm.logs(None, 25)
    out = []
    for line, r in zip(log_lines(rows), rows):
        out.append(line + (f" · {esc(r.get('t'))}" if r.get("t") else ""))
    return "🧾 <b>Aakhri actions (saare group)</b>\n\n" + ("\n".join(out) or "Abhi kuch nahi hua."), ui.kb([B("🔄 Taaza", "a|recent")], HOME)


async def page_words():
    w = await db.get_meta("abuse_global", []) or []
    from core.abuse import ROOTS
    return (f"🧠 <b>Gaali list — saare groups</b>\n\nBot ki apni list: <b>{len(ROOTS)}</b> jad shabd. Har badli spelling, number, nishan, alag likhe akshar khud pakde jate hain.\n\n"
            f"➕ Aapke shabd ({len(w)}): " + (", ".join(esc(x) for x in w) or "—") + "\n\nHar group apne shabd bhi /addword se jod sakta hai."), ui.kb(
        [B("➕ Shabd jodo", "a|gword"), B("➖ Shabd hatao", "a|gunword")], HOME)


async def page_promo():
    rows = promo.buttons()
    names = "\n".join("• " + " · ".join(b.text for b in r) for r in rows)
    return ("🔗 <b>ASB links</b>\n\nYe button /start, welcome message, rules aur bot ke andar har jawab me dikhte hain.\n\n"
            f"<b>Button:</b>\n{names}\n\n"
            "⛔ <b>Apne aap koi message nahi jata.</b> Sabko message sirf jab aap 📣 dabao."), ui.kb(
        [onoff("lmode", "Bot me koi bhi likhe → links", "promo")],
        [onoff("lgroup", "Group me bhi har message par links", "promo")],
        [B("✏️ Button badlo", "a|lbtn"), B("✏️ Upar ka text", "a|ltext")],
        [B("👀 Kaisa dikhta hai", "a|lprev")],
        [B("📣 Abhi bhejo → 👥 Groups", "bc|lk|g"), B("👤 Users", "bc|lk|u")], HOME)


async def page_logs():
    rows = list(logs.LINES)[-12:]
    return "🧾 <b>Aakhri galtiyan</b>\n\n" + ("\n\n".join(f"<code>{esc(x[-300:])}</code>" for x in rows) or "Koi galti nahi 🎉"), ui.kb([B("🧹 Saaf karo", "a|logclear")], HOME)


PAGES = {"home": page_home, "per": page_per, "recent": page_recent, "words": page_words, "promo": page_promo, "logs": page_logs}
ASK = {
    "cast": ("adm_cast", "📣 <b>Sabko message</b>\n\nJo bhejna hai wo yahan bhejo (text, photo, video, kuch bhi). Phir poochunga: users, groups ya dono.", None),
    "lbtn": ("adm_lbtn", "✏️ <b>Links ke button</b>\n\nHar line me: <code>Naam | link</code> (max 12)\n<code>📢 ASB Channel | https://t.me/asbhai_bsr\n💸 Link se kamao | https://up.asbrewards.online/</code>\n\nPehle jaise karne ke liye <code>pehle jaisa</code> likho.", "promo"),
    "ltext": ("adm_ltext", "✏️ Button ke upar ka text bhejo. <code>{name}</code> = user ka naam.\nPehle jaisa karne ke liye <code>pehle jaisa</code> likho.", "promo"),
    "gword": ("adm_gword", "➕ Kaunse shabd saare groups me gaali maane jayein? Comma se alag likho:\n<code>shabd1, shabd2</code>", "words"),
    "gunword": ("adm_gunword", "➖ Kaunse shabd list se hatane hain? Comma se alag likho.", "words"),
}


@Client.on_message(filters.command(["admin", "dashboard"]) & filters.private & owner)
async def admin_cmd(client, message):
    wait.drop(message.from_user.id)
    text, markup = await page_home()
    await message.reply(text, reply_markup=markup)


@Client.on_callback_query(filters.regex(r"^(adm$|a\||t\||ga\||gn\||bc\|)"))
async def admin_btn(client, q):
    if q.from_user.id != config.OWNER_ID:
        return await q.answer("Ye sirf maalik ke liye hai.", show_alert=True)
    p = q.data.split("|")
    uid = q.from_user.id
    if p[0] == "adm":
        wait.drop(uid)
        return await put(q, *await page_home())
    if p[0] == "t":
        if isinstance(S[p[1]], bool):
            await S.put(p[1], not S[p[1]])
        return await put(q, *await PAGES[p[2]]())
    if p[0] in ("ga", "gn"):
        gid = int(p[1])
        if p[0] == "ga":
            await S.approve(gid)
            await gm.log(gid, "approve", q.from_user, "maalik ne chalu kiya")
            await q.answer("✅ Chalu")
            try:
                await client.send_message(gid, "✅ <b>ASB Guard is group me chalu ho gaya!</b>\nMujhe admin banao (delete, ban, pin, invite), phir admin /settings likhein.")
            except Exception:
                pass
        else:
            if gid == config.GROUP_ID:
                return await q.answer("Ye aapka apna group hai, hamesha chalu rehta hai.", show_alert=True)
            await S.disapprove(gid)
            await q.answer("⛔ Band")
        if len(p) > 2 and p[2].isdigit():
            return await put(q, *await page_groups(int(p[2])))
        try:
            return await q.message.edit_text(q.message.text.html + ("\n\n✅ <b>Chalu kar diya</b>" if p[0] == "ga" else "\n\n⛔ <b>Mana kar diya</b>"))
        except Exception:
            return
    if p[0] == "bc":
        return await broadcast_btn(client, q, p)
    what = p[1]
    if what == "groups":
        return await put(q, *await page_groups(int(p[2]) if len(p) > 2 and p[2].lstrip("-").isdigit() else 0))
    if what in PAGES:
        wait.drop(uid)
        return await put(q, *await PAGES[what]())
    if what in ASK:
        if what == "cast" and cast["on"]:
            return await q.answer("Ek message abhi ja raha hai, khatam hone do.", show_alert=True)
        key, text, back = ASK[what]
        wait.ask(uid, key)
        return await put(q, text, ui.kb([B("⬅️ Wapas", f"a|{back}" if back else "adm")]))
    if what == "lprev":
        await q.answer()
        return await rich.send(client, uid, *promo.card(q.from_user.first_name))
    if what == "check":
        await q.answer("Dekh raha hoon…")
        text, _ok = await jobs.setup_check(client)
        return await put(q, text, ui.kb([B("🔄 Dobara", "a|check")], HOME))
    if what == "backup":
        await q.answer("💾 Bana raha hoon…")
        try:
            await jobs.backup(client)
            return await put(q, "✅ Backup file <b>log channel</b> me bhej di.\n\nHar hafte ye khud bhi jati hai.", ui.kb(HOME))
        except Exception as e:
            return await put(q, f"❌ Backup nahi gaya ({esc(type(e).__name__)}). Bot ko log channel me admin banao.", ui.kb(HOME))
    if what == "logclear":
        logs.LINES.clear()
        return await put(q, *await page_logs())
    await q.answer()


# ───────── maalik ka likha hua jawab ─────────
async def _asked(_f, _c, m):
    if not m.from_user or m.from_user.id != config.OWNER_ID:
        return False
    return str(wait._W.get(m.from_user.id, ("",))[0]).startswith("adm_") and not (m.text or "").startswith("/")


@Client.on_message(filters.private & filters.incoming & filters.create(_asked), group=1)
async def admin_answer(client, message):
    what, _d = wait.take(message.from_user.id)
    if what:
        try:
            await answer(client, message, what[4:])
        except Exception as e:
            log.exception("admin jawab: %s", e)
            await message.reply("⚠️ Kuch dikkat aayi. /admin se dobara karo.")
    message.stop_propagation()


async def answer(client, message, what, text=None):
    text = (text or message.text or "").strip()

    async def bad(msg, back):
        wait.ask(message.from_user.id, "adm_" + what)
        await message.reply("❌ " + msg + "\nDobara likho:", reply_markup=ui.kb([B("⬅️ Wapas", back)]))

    if what == "cast":
        return await message.reply("📣 Upar wala message <b>kisko</b> bhejun?", quote=True, reply_markup=cast_kb(message.id))
    if what in ("gword", "gunword"):
        words = [w.strip().lower() for w in text.split(",") if w.strip()][:100]
        if not words:
            return await bad("Kam se kam ek shabd likho.", "a|words")
        cur = set(await db.get_meta("abuse_global", []) or [])
        cur = cur | set(words) if what == "gword" else cur - set(words)
        await db.set_meta("abuse_global", sorted(cur))
        from plugins import guard
        guard._GW["at"] = 0
        t, k = await page_words()
        return await message.reply("✅ Ho gaya.\n\n" + t, reply_markup=k)
    if what in ("lbtn", "ltext"):
        if text.lower() in ("pehle jaisa", "default", "reset"):
            await S.put("lbtns" if what == "lbtn" else "ltext", [] if what == "lbtn" else "")
        elif what == "ltext":
            if len(text) > 900:
                return await bad("Text 900 akshar se chhota rakho.", "a|promo")
            await S.put("ltext", message.text.html if message.text else text)
        else:
            rows = []
            for line in text.splitlines():
                if "|" in line:
                    name, url = (x.strip() for x in line.split("|", 1))
                    if name and url.startswith(("https://", "http://", "tg://")):
                        rows.append([name[:40], url])
            if not rows or len(rows) > 12:
                return await bad("Har line me <code>Naam | https://link</code> likho (1 se 12 line).", "a|promo")
            await S.put("lbtns", rows)
        t, k = await page_promo()
        return await message.reply("✅ Badal gaya.\n\n" + t, reply_markup=k, disable_web_page_preview=True)


# ───────── sabko message (sirf maalik ke bhejne par) ─────────
def cast_kb(msg_id):
    return ui.kb([B("👤 Users ko", f"bc|go|{msg_id}|u"), B("👥 Groups ko", f"bc|go|{msg_id}|g")],
                 [rich.green(B("🌐 Dono ko (users + groups)", f"bc|go|{msg_id}|a"))], [B("❌ Nahi", "adm")])


async def broadcast_btn(client, q, p):
    if p[1] == "stop":
        cast["stop"] = True
        return await q.answer("Rok raha hoon…")
    if cast["on"]:
        return await q.answer("Ek message abhi ja raha hai.", show_alert=True)
    if p[1] == "lk":
        target = p[2] if len(p) > 2 and p[2] in ("u", "g", "a") else "g"
        cast.update(on=True, stop=False)
        await q.answer("🚀 Shuru")
        status = await rich.send(client, q.from_user.id, "📣 Links wala message ja raha hai…")
        asyncio.ensure_future(broadcast(client, status, 0, 0, target, links=True))
        return
    target = p[3] if len(p) > 3 and p[3] in ("u", "g", "a") else "u"
    cast.update(on=True, stop=False)
    await q.answer("🚀 Shuru")
    asyncio.ensure_future(broadcast(client, q.message, q.from_user.id, int(p[2]), target))


async def broadcast(client, status, chat_id, msg_id, target="u", links=False):
    began = time.time()
    try:
        if links:
            async def one(cid):
                return await rich.send(client, cid, *promo.card("Dosto"))
        else:
            async def one(cid):
                return await client.copy_message(cid, chat_id, msg_id)
        got = await promo.send_all(client, target, one, status=status)
        await status.edit_text(promo.report(got, began, cast["stop"]), reply_markup=ui.kb(HOME))
    except Exception as e:
        log.warning("broadcast: %s", e)
    finally:
        cast["on"] = False


