# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Admin panel (sirf maalik): /admin

import asyncio
import logging
import re
import secrets
import time

from pyrogram import Client, filters
from pyrogram.errors import FloodWait, InputUserDeactivated, MessageNotModified, PeerIdInvalid, UserIsBlocked

import config
from core import access, indexer, jobs, stream, ui, wait
from core import text as T
from core.shortlink import clean_site, shorten
from core.state import CAPTION, S, bot, db, deep

log = logging.getLogger("admin")
owner = filters.user(config.OWNER_ID)
cast = {"on": False, "stop": False}
B = ui.b
HOME = [B("⬅️ Admin panel", "adm")]


def onoff(key, text, page):
    return B(("🟢 " if S[key] else "🔴 ") + text, f"t|{key}|{page}")


async def put(q, text, markup):
    try:
        if q.message.photo:
            await q._client.send_message(q.from_user.id, text, reply_markup=markup, disable_web_page_preview=True)
        else:
            await q.message.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
    except MessageNotModified:
        pass
    try:
        await q.answer()
    except Exception:
        pass


# ───────── pages ─────────
async def page_home():
    t = await db.today()
    text = (f"🛠 <b>Admin panel</b>\n\n📅 <b>Aaj</b>\n👤 Naye user: <b>{t.get('users', 0)}</b>\n📥 Files gayi: <b>{t.get('files', 0)}</b>\n🔗 Shortlink poore: <b>{t.get('verify', 0)}</b>\n\n👇 Kya karna hai?")
    return text, ui.kb([B("📊 Poori ginti", "a|stats"), B("🩺 Setup check", "a|check")],
                       [B("👑 Premium", "a|prem"), B("🎟 Gift code", "a|codes")],
                       [B("🔗 Shortlink", "a|short"), B("📢 Channel join", "a|join")],
                       [B("📣 Sabko message", "a|cast"), B("📝 Requests", "a|reqs")],
                       [B("📂 Files", "a|files"), B("🚫 User ban", "a|ban")],
                       [B("📄 Caption", "a|cap"), B("⏳ Delete time", "a|del")],
                       [B("⚙️ On / Off", "a|set"), B("💾 Backup", "a|backup")])


async def page_stats():
    now = time.time()
    users, prem, act, ban, blk, old = await asyncio.gather(
        db.users.count_documents({}), db.users.count_documents({"pu": {"$gt": now}}), db.users.count_documents({"seen": {"$gt": now - 86400}}),
        db.users.count_documents({"ban": True}), db.users.count_documents({"blk": True}), db.old_users.estimated_document_count())
    rows = await db.stats()
    files = sum(r[1] for r in rows)
    space = "\n".join(f"• {n}: {c} files, {T.size(b) if b >= 0 else 'nahi khuli'}{' / 512 MB' if b >= 0 else ''}" for n, c, b in rows)
    return (f"📊 <b>Poori ginti</b>\n\n👤 Is bot ke users: <b>{users}</b>\n🟢 24 ghante me aaye: <b>{act}</b>\n👑 Premium: <b>{prem}</b>\n🚫 Ban: {ban} · Bot band kiya: {blk}\n\n"
            f"🗂 Purane bot ke users (safe): <b>{old}</b>\n\n📁 Files: <b>{files}</b>\n{space}" + ("\n⚠️ Band: " + ", ".join(db.dead) if db.dead else "") +
            f"\n\n▶️ Abhi stream par: {stream.slots.busy()} / {stream.slots.total}\n⏱ Bot {T.span(now - bot.started)} se chalu"), ui.kb([B("🔄 Dobara", "a|stats")], HOME)


async def page_prem():
    n = await db.users.count_documents({"pu": {"$gt": time.time()}})
    plans = "\n".join(f"• {d} din — {T.esc(p)}" for d, p in S["plans"])
    return (f"👑 <b>Premium</b>\n\nAbhi premium users: <b>{n}</b>\n\n💳 Plan (users ko yahi dikhta hai)\n{plans}"), ui.kb(
        [B("➕ Premium do", "a|give"), B("➖ Hatao", "a|take")], [B("📋 List", "a|plist"), B("💳 Plan badlo", "a|plans")],
        [onoff("trial", "1 din free trial", "prem")], [onoff("refer", "Dost lao, free pao", "prem")], HOME)


async def page_plist():
    now = time.time()
    rows = await db.users.find({"pu": {"$gt": now}}).sort("pu", 1).limit(40).to_list(40)
    return "📋 <b>Premium users</b> (jiska pehle khatam, wo upar)\n\n" + ("\n".join(f"• {T.esc(u.get('n') or '?')} <code>{u['_id']}</code> — {T.span(u['pu'] - now)}" for u in rows) or "Abhi koi nahi."), ui.kb([B("⬅️ Wapas", "a|prem")])


async def page_codes():
    rows = await db.codes.find({"left": {"$gt": 0}}).limit(20).to_list(20)
    return ("🎟 <b>Gift code</b>\n\nCode banao aur giveaway me baanto. Jo pehle dalega usse Premium milega.\n\n" +
            ("\n".join(f"• <code>{c['_id']}</code> — {c['d']} din, {c['left']} baaki" for c in rows) or "Abhi koi code nahi.")), ui.kb([B("➕ Naya code", "a|newcode")], HOME)


async def page_short():
    k = S["sl_api"]
    return (f"🔗 <b>Shortlink</b>\n\nSite: <code>{T.esc(S['sl_url'])}</code>\nAPI key: <code>{T.esc(k[:4] + '…' + k[-4:] if k else 'khaali')}</code>\nEk baar karne par: <b>{S['vhours']} ghante</b>\n\n"
            "🟢 On: user link poora karega, phir file\n🔴 Off: channel join ke baad seedhi file"), ui.kb(
        [onoff("shortlink", "Shortlink", "short")], [B("🌐 Site aur key badlo", "a|sl"), B("⏱ Ghante badlo", "a|vh")], [B("🧪 Test karo", "a|sltest")], HOME)


async def page_join():
    return (f"📢 <b>Channel join</b>\n\nChannel: <code>{S['join_ch']}</code>\nLink: {T.esc(bot.join_link or 'abhi nahi bana (bot ko admin banao)')}\n\n"
            "“Request wala” on karoge to user ki join request bhejte hi file mil jayegi. Request aap channel me accept karte ho."), ui.kb(
        [onoff("join", "Join zaroori", "join")], [onoff("join_req", "Request wala", "join")], [B("✏️ Channel badlo", "a|jch")], HOME)


async def page_files():
    st, (rows) = indexer.state, await db.stats()
    n = sum(r[1] for r in rows)
    if st["on"]:
        s = f"⏳ Padh raha hoon… message no. {st['at']}\n📥 Mili: {st['seen']} · nayi: {st['saved']}"
    elif st["error"]:
        s = "⚠️ Ruk gaya. Bot ko file channel me admin banao, phir “Nayi files dekho” dabao."
    else:
        s = "✅ Channel poora padha hua hai" + (f" ({T.span(time.time() - st['done'])} pehle)" if st["done"] else "")
    return f"📂 <b>Files</b>\n\nKul: <b>{n}</b>\n{s}\n\nChannel me nayi file daalte hi khud jud jati hai.", ui.kb([B("🔄 Dekho kahan tak hua", "a|files")], [B("➕ Nayi files dekho", "a|idx")], [B("♻️ Shuru se poora padho", "a|idxall")], HOME)


async def page_reqs():
    rows = await db.reqs.find({}).to_list(500)
    rows.sort(key=lambda r: (-(r.get("p") or 0), -len(r.get("by") or []), r.get("at") or 0))
    btn = [[B("✅ " + r["name"][:30], f"rd|{access.short_key(r['_id'])}")] for r in rows[:8]]
    return ("📝 <b>Requests</b> (👑 premium sabse upar)\n\n" + ("\n".join(f"{'👑 ' if r.get('p') else '• '}{T.esc(r['name'])} — {len(r.get('by') or [])} log" for r in rows[:25]) or "Koi request nahi.") +
            "\n\nFile channel me daaloge to maangne walon ko khud khabar jayegi. List se hatana ho to neeche dabao:"), ui.kb(*btn, HOME)


async def page_set():
    return ("⚙️ <b>On / Off</b>\n\n▶️ Stream: file ke saath Stream / Download button\n🔒 Forward band: free wale file aage nahi bhej payenge\n🛡 Group commands: ban, mute, warn, welcome, rules…\n🛠 Bot band: sirf aap use kar paoge"), ui.kb(
        [onoff("stream", "Stream / Download", "set")], [onoff("protect", "Forward band", "set")], [onoff("rose", "Group commands", "set")], [onoff("maint", "Bot band (kaam chal raha hai)", "set")], HOME)


async def page_del():
    def mark(m):
        t = f"{m} min" if m < 60 else ("1 ghanta" if m == 60 else f"{m // 60} ghante")
        return B(("✅ " if S["delmin"] == m else "") + t, f"v|delmin|{m}")
    return f"⏳ <b>Delete time</b>\n\nFree wali file aur group ki list <b>{S['delmin']} minute</b> baad hat jati hai. (Premium ki file nahi hatti)", ui.kb(
        [mark(m) for m in (5, 10, 15)], [mark(m) for m in (30, 60, 180)], HOME)


async def page_cap():
    demo = access.caption_for({"name": "ASB Film 2026 Hindi 1080p.mkv", "z": 2147483648, "q": "1080p", "l": ["Hindi"]})
    return f"📄 <b>Caption</b> (har file ke niche)\n\nAbhi aisa dikhta hai:\n———\n{demo}\n———", ui.kb([B("✏️ Badlo", "a|capset"), B("♻️ Pehle jaisa", "a|capreset")], HOME)


async def page_ban():
    rows = await db.users.find({"ban": True}).limit(20).to_list(20)
    return "🚫 <b>Ban users</b>\n\n" + ("\n".join(f"• {T.esc(u.get('n') or '?')} <code>{u['_id']}</code>" for u in rows) or "Koi ban nahi."), ui.kb([B("🚫 Ban karo", "a|doban"), B("✅ Unban karo", "a|unban")], HOME)


PAGES = {"stats": page_stats, "prem": page_prem, "plist": page_plist, "codes": page_codes, "short": page_short, "join": page_join, "files": page_files,
         "reqs": page_reqs, "set": page_set, "del": page_del, "cap": page_cap, "ban": page_ban}
ASK = {
    "give": ("adm_give", "➕ <b>Premium do</b>\n\nUser ki ID aur din likho:\n<code>123456789 30</code>\n\n(ID user ke “Mera account” me dikhti hai)", "prem"),
    "take": ("adm_take", "➖ Kiska premium hatana hai? User ki ID likho.", "prem"),
    "plans": ("adm_plans", "💳 <b>Plan badlo</b>\n\nHar line me din aur daam likho:\n<code>7 ₹29\n30 ₹79\n90 ₹199</code>", "prem"),
    "newcode": ("adm_code", "🎟 <b>Naya code</b>\n\nKitne din aur kitne log:\n<code>7 10</code>\n(7 din wala code, 10 log le sakte hain)", "codes"),
    "sl": ("adm_sl", "🌐 Site aur API key ek line me bhejo:\n<code>up.asbrewards.online APIKEY</code>", "short"),
    "vh": ("adm_vh", "⏱ Ek baar shortlink karne par kitne ghante free? (1 se 168)", "short"),
    "jch": ("adm_jch", "✏️ Naye channel ki ID bhejo (jaise <code>-1001234567890</code>).\nPehle bot ko us channel me admin bana dena.", "join"),
    "capset": ("adm_cap", "✏️ Naya caption bhejo. Ye shabd apne aap badal jayenge:\n<code>{name}</code> file ka naam\n<code>{size}</code> size\n<code>{more}</code> quality aur bhasha\n\nBold / link jaisa Telegram me likhoge waisa hi aayega.", "cap"),
    "doban": ("adm_ban", "🚫 Kisko ban karna hai? User ki ID likho.", "ban"),
    "unban": ("adm_unban", "✅ Kiska ban hatana hai? User ki ID likho.", "ban"),
    "cast": ("adm_cast", "📣 <b>Sabko message</b>\n\nJo bhejna hai wo yahan bhejo (text, photo, video, kuch bhi). Bhejne se pehle main ek baar poochunga.", None),
}


@Client.on_message(filters.command("admin") & filters.private & owner)
async def admin_cmd(client, message):
    wait.drop(message.from_user.id)
    text, markup = await page_home()
    await message.reply(text, reply_markup=markup)


@Client.on_callback_query(filters.regex(r"^(adm$|a\||t\||v\||gp\||ga\||rd\||bc\|)"))
async def admin_btn(client, q):
    if q.from_user.id != config.OWNER_ID:
        return await q.answer("Ye sirf admin ke liye hai.", show_alert=True)
    p = q.data.split("|")
    uid = q.from_user.id
    if p[0] == "adm":
        wait.drop(uid)
        return await put(q, *await page_home())
    if p[0] == "t":                                        # on / off
        if isinstance(S[p[1]], bool):
            await S.put(p[1], not S[p[1]])
        if p[1] in ("join", "join_req"):
            access.MEMBER.clear()
            try:
                await jobs.make_join_link(client, await client.get_chat(S["join_ch"]))
            except Exception:
                pass
        return await put(q, *await PAGES[p[2]]())
    if p[0] == "v" and p[1] == "delmin":
        await S.put("delmin", int(p[2]))
        return await put(q, *await page_del())
    if p[0] == "gp":                                       # "premium chahiye" wale message se ek click
        until = await grant(client, int(p[1]), int(p[2]))
        await q.answer("✅ Premium de diya", show_alert=False)
        return await q.message.edit_text(q.message.text.html + f"\n\n✅ <b>{p[2]} din de diya</b> ({T.span(until - time.time())} baaki)")
    if p[0] == "ga":
        gid = int(p[1])
        if not S.group_ok(gid):
            await S.put("groups", S["groups"] + [gid])
        await q.message.edit_text(q.message.text.html + "\n\n✅ <b>Chalu kar diya</b>")
        await q.answer("✅ Search chalu")
        return await jobs.setup_check(client)
    if p[0] == "rd":
        async for r in db.reqs.find({}):
            if access.short_key(r["_id"]) == p[1]:
                await db.reqs.delete_one({"_id": r["_id"]})
        return await put(q, *await page_reqs())
    if p[0] == "bc":
        return await broadcast_btn(client, q, p)
    what = p[1]
    if what in PAGES:
        wait.drop(uid)
        return await put(q, *await PAGES[what]())
    if what in ASK:
        if what == "cast" and cast["on"]:
            return await q.answer("Ek message abhi ja raha hai, khatam hone do.", show_alert=True)
        key, text, back = ASK[what]
        wait.ask(uid, key)
        return await put(q, text, ui.kb([B("⬅️ Wapas", f"a|{back}" if back else "adm")]))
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
            return await put(q, f"❌ Backup nahi gaya ({T.esc(type(e).__name__)}). Bot ko log channel me admin banao.", ui.kb(HOME))
    if what in ("idx", "idxall"):
        if indexer.state["on"]:
            return await q.answer("Pehle se chal raha hai.", show_alert=True)
        asyncio.ensure_future(indexer.run(client, again=what == "idxall"))
        await asyncio.sleep(0.3)
        return await put(q, *await page_files())
    if what == "sltest":
        await q.answer("Test kar raha hoon…")
        link, why = await shorten(config.CHANNEL_LINK)
        return await put(q, f"✅ Chal raha hai!\n{T.esc(link)}" if link else f"❌ Nahi chala: <b>{T.esc(why)}</b>\n\nASB Links site par API key aur “API chalu” dekho.", ui.kb([B("⬅️ Wapas", "a|short")]))
    if what == "capreset":
        await S.put("caption", CAPTION)
        return await put(q, *await page_cap())
    await q.answer()


async def grant(client, uid, days):
    until = await db.add_premium(uid, days * 86400)
    try:
        await client.send_message(uid, f"🎉 <b>Aapka Premium chalu ho gaya!</b>\n👑 {days} din\n\nAb na shortlink, na channel join. File seedhi milegi, aur yahan bot me bhi naam likh kar search kar sakte ho.", reply_markup=ui.kb([ui.b("👑 Kya kya milega", "prem")]))
    except Exception:
        pass
    return until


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


async def answer(client, message, what):
    text = (message.text or "").strip()
    nums = re.findall(r"-?\d+", text)

    async def bad(msg, back):
        wait.ask(message.from_user.id, "adm_" + what)
        await message.reply("❌ " + msg + "\nDobara likho:", reply_markup=ui.kb([B("⬅️ Wapas", back)]))

    if what == "cast":
        return await message.reply("📣 Upar wala message sabko bhej dun?", quote=True, reply_markup=ui.kb([B("✅ Haan, bhejo", f"bc|go|{message.id}"), B("❌ Nahi", "adm")]))
    if what == "give":
        if len(nums) != 2 or not 1 <= int(nums[1]) <= 3650:
            return await bad("Aise likho: <code>123456789 30</code>", "a|prem")
        uid, days = int(nums[0]), int(nums[1])
        known = bool(await db.user(uid))
        until = await grant(client, uid, days)
        return await message.reply(f"✅ <code>{uid}</code> ko {days} din Premium de diya.\nKul baaki: {T.span(until - time.time())}" + ("" if known else "\n\n⚠️ Is user ne abhi bot start nahi kiya. Start karte hi Premium milega."), reply_markup=ui.kb([B("⬅️ Wapas", "a|prem")]))
    if what in ("take", "ban", "unban"):
        if len(nums) != 1:
            return await bad("Sirf user ki ID likho.", "a|prem" if what == "take" else "a|ban")
        uid = int(nums[0])
        if what == "take":
            await db.set_user(uid, pu=0)
            return await message.reply(f"✅ <code>{uid}</code> ka Premium hata diya.", reply_markup=ui.kb([B("⬅️ Wapas", "a|prem")]))
        if uid == config.OWNER_ID:
            return await message.reply("Khud ko ban nahi kar sakte 🙂")
        await db.set_user(uid, ban=what == "ban")
        return await message.reply(f"✅ <code>{uid}</code> " + ("ban ho gaya." if what == "ban" else "ka ban hata diya."), reply_markup=ui.kb([B("⬅️ Wapas", "a|ban")]))
    if what == "plans":
        plans = []
        for line in text.splitlines():
            m = re.match(r"\s*(\d{1,4})\s*(?:din)?\s*[-—:]?\s*(\S.{0,20})$", line)
            if m and int(m.group(1)) > 0:
                plans.append([int(m.group(1)), m.group(2).strip()])
        if not plans or len({d for d, _p in plans}) != len(plans) or len(plans) > 6:
            return await bad("Har line me din aur daam likho (max 6 plan).", "a|prem")
        await S.put("plans", plans)
        t, k = await page_prem()
        return await message.reply("✅ Plan badal gaye.\n\n" + t, reply_markup=k)
    if what == "code":
        if len(nums) != 2 or not (1 <= int(nums[0]) <= 365 and 1 <= int(nums[1]) <= 100000):
            return await bad("Aise likho: <code>7 10</code>", "a|codes")
        code = "ASB" + "".join(secrets.choice("ABCDEFGHJKLMNPQRSTUVWXYZ23456789") for _ in range(7))
        await db.codes.insert_one({"_id": code, "d": int(nums[0]), "left": int(nums[1]), "by": [], "at": int(time.time())})
        return await message.reply(f"✅ <b>Code ban gaya</b>\n\n🎟 <code>{code}</code>\n👑 {nums[0]} din · {nums[1]} log\n\nYa ye link baanto, dabate hi mil jayega:\n<code>{deep('c_' + code)}</code>", reply_markup=ui.kb([B("⬅️ Wapas", "a|codes")]))
    if what == "sl":
        parts = text.split()
        if len(parts) != 2 or "." not in parts[0]:
            return await bad("Aise likho: <code>up.asbrewards.online APIKEY</code>", "a|short")
        link, why = await shorten(config.CHANNEL_LINK, parts[0], parts[1])
        if not link:
            return await bad(f"Ye site / key nahi chali: {T.esc(why)}", "a|short")
        await S.put("sl_url", clean_site(parts[0]))
        await S.put("sl_api", parts[1])
        try:
            await message.delete()                          # key chat me padi na rahe
        except Exception:
            pass
        return await client.send_message(message.from_user.id, "✅ Nayi site lag gayi aur test bhi ho gaya.", reply_markup=ui.kb([B("⬅️ Wapas", "a|short")]))
    if what == "vh":
        if len(nums) != 1 or not 1 <= int(nums[0]) <= 168:
            return await bad("1 se 168 ke beech number likho.", "a|short")
        await S.put("vhours", int(nums[0]))
        return await message.reply(f"✅ Ab ek baar karne par {nums[0]} ghante free.", reply_markup=ui.kb([B("⬅️ Wapas", "a|short")]))
    if what == "jch":
        try:
            c = await client.get_chat(int(nums[0]))
            await client.get_chat_member(c.id, bot.id)
        except Exception:
            return await bad("Ye channel nahi khula. Pehle bot ko wahan admin banao.", "a|join")
        await S.put("join_ch", c.id)
        access.MEMBER.clear()
        bot.join_link = ""
        await jobs.make_join_link(client, c)
        return await message.reply(f"✅ Ab users <b>{T.esc(c.title)}</b> join karenge.", reply_markup=ui.kb([B("⬅️ Wapas", "a|join")]))
    if what == "cap":
        html = message.text.html if message.text else ""
        try:
            html.format(name="x", size="x", more="x")
            good = "{name}" in html and len(html) <= 700
        except Exception:
            good = False
        if not good:
            return await bad("Caption me <code>{name}</code> zaroor ho aur 700 akshar se chhota ho.", "a|cap")
        await S.put("caption", html)
        t, k = await page_cap()
        return await message.reply("✅ Caption badal gaya.\n\n" + t, reply_markup=k, disable_web_page_preview=True)


# ───────── sabko message ─────────
async def broadcast_btn(client, q, p):
    if p[1] == "stop":
        cast["stop"] = True
        return await q.answer("Rok raha hoon…")
    if cast["on"]:
        return await q.answer("Ek message abhi ja raha hai.", show_alert=True)
    cast.update(on=True, stop=False)
    await q.answer("🚀 Shuru")
    asyncio.ensure_future(broadcast(client, q.message, q.from_user.id, int(p[2])))


async def broadcast(client, status, chat_id, msg_id):
    done = fail = blocked = 0
    began = time.time()
    try:
        ids = [u["_id"] async for u in db.users.find({"blk": {"$ne": True}, "ban": {"$ne": True}}, {"_id": 1})]
        for i, uid in enumerate(ids, 1):
            if cast["stop"]:
                break
            for _try in range(3):
                try:
                    await client.copy_message(uid, chat_id, msg_id)
                    done += 1
                    break
                except FloodWait as e:
                    await asyncio.sleep(e.value + 1)
                except (UserIsBlocked, InputUserDeactivated, PeerIdInvalid):
                    blocked += 1
                    await db.set_user(uid, blk=True)
                    break
                except Exception:
                    fail += 1
                    break
            if i % 50 == 0:
                try:
                    await status.edit_text(f"📣 Ja raha hai… {i} / {len(ids)}", reply_markup=ui.kb([B("🛑 Roko", "bc|stop")]))
                except Exception:
                    pass
            await asyncio.sleep(0.05)
        await status.edit_text(f"{'🛑 Rok diya' if cast['stop'] else '✅ Sabko bhej diya'}\n\n📬 Pahuncha: <b>{done}</b>\n🚫 Bot band kiya hua: {blocked}\n⚠️ Nahi gaya: {fail}\n⏱ {T.span(time.time() - began)}", reply_markup=ui.kb(HOME))
    except Exception as e:
        log.warning("broadcast: %s", e)
    finally:
        cast["on"] = False
