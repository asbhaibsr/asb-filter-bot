# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# /start, menu, premium, mera account, refer, gift code, alert, request, ASB Rewards

import re
import time

from pyrogram import Client, filters
from pyrogram.errors import MessageNotModified

import config
from core import access, jobs, promo, results, rich, rush, ui, wait
from core import text as T
from core.state import S, db, deep, is_owner, premium


async def show(q, text, markup):
    """Menu badlo. File ke niche wala button ho to file ko mat chhedo, naya message bhejo."""
    try:
        await q.answer()
    except Exception:
        pass
    m = q.message
    if m.document or m.video or m.audio or m.photo:
        await rich.send(q._client, q.from_user.id, text, markup)
    else:
        await rich.edit(m, text, markup)


async def me_doc(user, ref=None):
    new = await db.touch(user.id, user.first_name, user.username, ref)
    return new, await db.user(user.id)


async def home(client, user, u):
    return await rich.send(client, user.id, ui.home_text(user.first_name, u.get("pu") or 0), ui.home_kb(is_owner(user.id)))


@Client.on_message(filters.command("start") & filters.private)
async def start_cmd(client, message):
    user = message.from_user
    if not user:
        return
    wait.drop(user.id)
    arg = message.command[1] if len(message.command) > 1 else ""
    ref = int(arg[2:]) if S["refer"] and re.fullmatch(r"r_\d{3,15}", arg) else None
    if ref and not await db.user(ref):
        ref = None
    new, u = await me_doc(user, ref)
    if new:
        try:
            by = f"\n👥 Laya: <code>{ref}</code>" if ref else ""
            await client.send_message(config.LOG_CHANNEL, f"🆕 <b>Naya user</b>\n{T.esc(user.first_name)} {'@' + user.username if user.username else ''}\n<code>{user.id}</code>{by}")
        except Exception:
            pass
        if ref:
            try:
                await client.send_message(ref, f"👋 <b>{T.esc(user.first_name)}</b> aapke link se aaya. Jaise hi wo pehli file lega, aapka 1 dost gina jayega.")
            except Exception:
                pass
    if re.fullmatch(r"f_[0-9a-f]{12}", arg):
        return await access.give(client, user.id, user.first_name, arg)
    if re.fullmatch(r"a_[0-9a-f]{8}", arg):
        s = results.LIVE.get(arg[2:])
        return await access.give(client, user.id, user.first_name, arg, results.shown(s) if s else None)
    if arg.startswith("v_"):
        nxt = await access.verified(client, user.id, user.first_name, arg[2:])
        if nxt:
            s = results.LIVE.get(nxt[2:]) if nxt.startswith("a_") else None
            await access.give(client, user.id, user.first_name, nxt, results.shown(s) if s else None)
        return
    if arg.startswith("c_"):
        return await redeem(client, user.id, arg[2:])
    if arg == "prem":
        return await rich.send(client, user.id, ui.premium_text(u), ui.premium_kb(u))
    if arg == "asb":
        return await message.reply(ui.asb_text(), reply_markup=ui.asb_kb())
    if S["lmode"] and not is_owner(user.id):              # 🔗 links mode: menu ki jagah hamare saare link
        return await rich.send(client, user.id, *promo.card(user.first_name))
    await home(client, user, u)
    if is_owner(user.id):
        await jobs.set_commands(client)                    # maalik ke commands tabhi lagte hain jab wo bot khol chuka ho


@Client.on_message(filters.command(["help", "premium", "plan", "myplan", "me", "asb", "redeem", "cancel", "refer", "alerts", "request", "top", "trending", "new"]) & filters.private)
async def simple_cmds(client, message):
    user = message.from_user
    if not user:
        return
    cmd = message.command[0].lower()
    _new, u = await me_doc(user)
    if cmd == "help":
        await message.reply(ui.HELP, reply_markup=ui.kb(ui.group_btn(), ui.BACK))
    elif cmd in ("premium", "plan", "myplan"):
        await rich.send(client, user.id, ui.premium_text(u), ui.premium_kb(u))
    elif cmd == "refer":
        await message.reply(*refer_page(user, u)) if S["refer"] else await message.reply("Ye abhi band hai.")
    elif cmd == "alerts":
        await message.reply(*alerts_page(user, u))
    elif cmd == "request":
        if not S["reqon"]:
            return await message.reply("Request abhi band hai.")
        if len(message.command) > 1:
            return await message.reply(await save_request(client, user, message.text.split(None, 1)[1]), reply_markup=ui.kb(ui.BACK))
        wait.ask(user.id, "req")
        await message.reply("📝 File ka poora naam likh kar bhejo.")
    elif cmd in ("top", "trending", "new"):
        await browse(client, message, user, cmd)
    elif cmd == "asb":
        await message.reply(ui.asb_text(), reply_markup=ui.asb_kb())
    elif cmd == "cancel":
        await message.reply("Theek hai, rehne diya." if wait.drop(user.id) else "Abhi kuch chal nahi raha.")
    elif cmd == "redeem":
        if len(message.command) > 1:
            return await redeem(client, user.id, message.command[1])
        wait.ask(user.id, "code")
        await message.reply("🎟 Apna gift code likh kar bhejo.")
    else:
        await message.reply(account_text(user, u), reply_markup=account_kb(u))


# ───────── trending / nayi files ─────────
async def listing(kind, uid, pm):
    """Wapas: (text, buttons) — kind: top / new"""
    if not S["trend"]:
        return "Ye abhi band hai.", None
    files = await (db.newest(40) if kind == "new" else db.top(20))
    if not files:
        return ("Abhi koi file nahi hai." if kind == "new" else "🔥 Is hafte abhi kisi ne file nahi li. Pehle aap lo 🙂"), None
    s = results.make(files, "🆕 Nayi files" if kind == "new" else "🔥 Is hafte ki sabse pasand", uid, pm=pm, plain=True)
    return results.view(s)


async def browse(client, message, user, cmd):
    pm = message.chat.id == user.id
    if S["lmode"]:
        return await promo.reply(client, message)
    if not pm and not await rush.line.enter(message.chat.id):
        return
    text, markup = await listing("new" if cmd == "new" else "top", user.id, pm)
    k = await rich.send(client, message.chat.id, text, markup, reply_to=None if pm else message.id)
    if not pm:
        await access.later_delete(message.chat.id, [k.id], S["delmin"])


@Client.on_message(filters.command(["top", "trending", "new", "request"]) & filters.group)
async def group_cmds(client, message):
    user = message.from_user
    if not user or not S.group_ok(message.chat.id):
        return
    if message.command[0].lower() != "request":
        return await browse(client, message, user, message.command[0].lower())
    if len(message.command) < 2 or not S["reqon"]:
        text = "Aise likho: <code>/request file ka naam</code>" if S["reqon"] else "Request abhi band hai."
    else:
        text = await save_request(client, user, message.text.split(None, 1)[1])
        if not await db.user(user.id):
            text += "\n\n👉 Khabar paane ke liye bot ko ek baar Start karo."
    k = await message.reply(text, reply_markup=ui.kb([ui.u("🤖 Bot kholo", deep("home"))]))
    await access.later_delete(message.chat.id, [k.id], 2)


@Client.on_message(filters.command(["help", "asb"]) & filters.group)
async def group_help(client, message):
    if not S.group_ok(message.chat.id):
        return
    if message.command[0].lower() == "asb":
        k = await message.reply(ui.asb_text(), reply_markup=ui.asb_kb(back=False))
    else:
        k = await message.reply("🔎 Bas file ka naam likho, jaise <code>asb film hindi</code>. Result me se apni file dabao.")
    await access.later_delete(message.chat.id, [k.id], S["delmin"])


# ───────── mera account ─────────
def account_text(user, u):
    now = time.time()
    prem = premium({**u, "_id": user.id})
    left = (u.get("pu") or 0) - now
    lines = [f"👤 <b>{T.esc(user.first_name)}</b>  <code>{user.id}</code>\n"]
    if prem:
        lines.append(f"👑 Premium: <b>{T.span(left) + ' baaki' if left > 0 else 'hamesha'}</b>")
    else:
        lines.append("👑 Premium: nahi")
        if S["shortlink"]:
            v = (u.get("vu") or 0) - now
            lines.append(f"🔗 Shortlink: {'✅ ' + T.span(v) + ' tak free' if v > 0 else 'file lete time karna hoga'}")
    lines.append(f"📥 Files li: <b>{u.get('got') or 0}</b>")
    if S["refer"]:
        lines.append(f"👥 Dost laye: <b>{u.get('refs') or 0}</b>")
    h = u.get("h") or []
    if h:
        lines.append("\n🕘 <b>Pichhli files</b> (dabao, dobara mil jayegi)")
    return "\n".join(lines)


def account_kb(u):
    return ui.kb(*[[ui.b("🎬 " + x["n"][:52], "g|" + x["i"])] for x in reversed((u.get("h") or [])[-5:])],
                 [ui.b("👑 Premium", "prem"), ui.b("👥 Dost lao", "refer")] if S["refer"] else [ui.b("👑 Premium", "prem")], ui.BACK)


# ───────── gift code ─────────
async def redeem(client, uid, code):
    code = re.sub(r"[^A-Z0-9]", "", str(code).upper())[:20]
    c = await db.codes.find_one({"_id": code}) if code else None
    if not c:
        return await client.send_message(uid, "❌ Ye code sahi nahi hai. Dhyaan se dobara likho.")
    r = await db.codes.update_one({"_id": code, "left": {"$gt": 0}, "by": {"$ne": uid}}, {"$inc": {"left": -1}, "$push": {"by": uid}})
    if not r.modified_count:
        return await client.send_message(uid, "Ye code aap pehle le chuke ho." if uid in (c.get("by") or []) else "😕 Ye code khatam ho gaya, kisi aur ne pehle le liya.")
    until = await db.add_premium(uid, c["d"] * 86400)
    await client.send_message(uid, f"🎉 <b>{c['d']} din Premium mil gaya!</b>\n👑 Kul baaki: {T.span(until - time.time())}", reply_markup=ui.kb([ui.b("👑 Kya kya milega", "prem")]))


# ───────── buttons ─────────
@Client.on_callback_query(filters.regex(r"^(home|help|prem|me|refer|code|alerts|asb|asb_new|req|trial|top|new|sp|x)$"))
async def menu_btn(client, q):
    user, what = q.from_user, q.data
    if what == "x":
        return await q.answer()
    if what == "sp":
        return await q.answer("👑 Stream aur Download Premium me hai.\n\nYe file aap Telegram me hi chala aur save kar sakte ho.", show_alert=True)
    _new, u = await me_doc(user)
    if what == "home":
        wait.drop(user.id)
        return await show(q, ui.home_text(user.first_name, u.get("pu") or 0), ui.home_kb(is_owner(user.id)))
    if what == "help":
        return await show(q, ui.HELP, ui.kb(ui.group_btn(), ui.BACK))
    if what == "prem":
        return await show(q, ui.premium_text(u), ui.premium_kb(u))
    if what == "asb":
        return await show(q, ui.asb_text(), ui.asb_kb())
    if what == "asb_new":                                 # file ke niche wala: file ko mat chhedo
        await q.answer()
        return await client.send_message(user.id, ui.asb_text(), reply_markup=ui.asb_kb())
    if what == "me":
        return await show(q, account_text(user, u), account_kb(u))
    if what in ("top", "new"):
        await q.answer()
        text, markup = await listing(what, user.id, True)
        return await rich.send(client, user.id, text, markup)
    if what == "refer":
        if not S["refer"]:
            return await q.answer("Ye abhi band hai.", show_alert=True)
        return await show(q, *refer_page(user, u))
    if what == "code":
        wait.ask(user.id, "code")
        return await show(q, "🎟 <b>Gift code</b>\n\nApna code likh kar bhejo.", ui.kb([ui.b("⬅️ Wapas", "prem")]))
    if what == "alerts":
        return await show(q, *alerts_page(user, u))
    if what == "req":
        if not S["reqon"]:
            return await q.answer("Request abhi band hai.", show_alert=True)
        wait.ask(user.id, "req")
        return await show(q, "📝 <b>Request</b>\n\nFile ka poora naam likh kar bhejo.\nJaise: <code>ASB Film 2026 Hindi</code>\n\nFile aate hi main khud bata dunga.", ui.kb(ui.BACK))
    if what == "trial":
        if not S["trial"] or premium({**u, "_id": user.id}):
            return await q.answer("Abhi ye nahi mil sakta.", show_alert=True)
        r = await db.users.update_one({"_id": user.id, "tr": {"$ne": True}}, {"$set": {"tr": True}})
        if not r.modified_count:
            return await q.answer("Aap free trial pehle le chuke ho.", show_alert=True)
        await db.add_premium(user.id, 86400)
        u = await db.user(user.id)
        return await show(q, "🎉 <b>1 din Premium chalu!</b>\n\n" + ui.premium_text(u), ui.premium_kb(u))


def refer_page(user, u):
    link, n = deep(f"r_{user.id}"), u.get("refs") or 0
    done = n % access.REF_NEED
    return (f"👥 <b>Dost lao, Premium free pao</b>\n\nHar <b>{access.REF_NEED} dost</b> par <b>{access.REF_DAYS} din</b> Premium.\n\n"
            f"{'🟢' * done}{'⚪' * (access.REF_NEED - done)}  {done}/{access.REF_NEED}\n✅ Ab tak kul: <b>{n}</b>\n\n"
            f"<i>Dost tab gina jata hai jab wo channel join karke 1 file le.</i>\n\n🔗 Aapka link:\n<code>{link}</code>",
            ui.kb([rich.blue(ui.u("📤 Dost ko bhejo", "https://t.me/share/url?url=" + ui.quote(link) + "&text=" + ui.quote("Is bot se file turant milti hai, try karo")))], [ui.b("⬅️ Wapas", "prem")]))


def alerts_page(user, u):
    al = u.get("al") or []
    if not premium({**u, "_id": user.id}):
        return "🔔 <b>Alert</b>\n\nFile ka naam save karo, aate hi main bata dunga. Ye Premium me milta hai.", ui.kb([ui.b("👑 Premium dekho", "prem")], ui.BACK)
    wait.ask(user.id, "alert")
    return ("🔔 <b>Aapke alert</b>\n\n" + ("\n".join("• " + T.esc(a["n"]) for a in al) or "Abhi koi nahi.") +
            "\n\n➕ Naya jodne ke liye file ka naam likh kar bhejo (max 20).",
            ui.kb(*[[ui.b("❌ " + a["n"][:40], f"al|{i}")] for i, a in enumerate(al)], [ui.b("⬅️ Wapas", "prem")]))


@Client.on_callback_query(filters.regex(r"^al\|\d+$"))
async def alert_del(client, q):
    u = await db.user(q.from_user.id)
    al = u.get("al") or []
    i = int(q.data.split("|")[1])
    if i < len(al):
        al.pop(i)
        await db.set_user(q.from_user.id, al=al, alw=sorted({w for a in al for w in a["w"]}))
    await show(q, *alerts_page(q.from_user, {**u, "al": al}))


@Client.on_callback_query(filters.regex(r"^buy\|\d+$"))
async def buy_btn(client, q):
    days = int(q.data.split("|")[1])
    plan = next((p for p in S["plans"] if p[0] == days), None)
    if not plan:
        return await q.answer("Ye plan badal gaya hai. Dobara Premium kholo.", show_alert=True)
    user = q.from_user
    await show(q, f"👑 <b>{days} din — {T.esc(plan[1])}</b>\n\n1️⃣ Neeche wala button dabao\n2️⃣ @{config.OWNER_USERNAME} ko message bhejo (pehle se likha hoga)\n3️⃣ Wo payment ka tareeka batayenge aur Premium chalu kar denge\n\n🆔 Aapki ID: <code>{user.id}</code>",
               ui.buy_kb(user.id, days, plan[1]))
    await access.tell_owner(client, f"💰 <b>Premium chahiye</b>\n{T.esc(user.first_name)} {'@' + user.username if user.username else ''}\n<code>{user.id}</code>\nPlan: <b>{days} din — {T.esc(plan[1])}</b>\n\nPaisa mil jaye to neeche dabao:",
                            key=f"buy{user.id}|{days}", every=600,
                            reply_markup=ui.kb([ui.b(f"✅ {d} din do", f"gp|{user.id}|{d}") for d, _p in S["plans"]][:4]))


@Client.on_callback_query(filters.regex(r"^j\|(f_[0-9a-f]{12}|a_[0-9a-f]{8})$"))
async def joined_btn(client, q):
    user, payload = q.from_user, q.data[2:]
    if not await access.is_member(client, user.id, fresh=True):
        return await q.answer("❌ Abhi channel join nahi hua. Pehle join karo, phir ye dabao.", show_alert=True)
    u = await db.user(user.id)
    await db.users.update_one({"_id": user.id}, {"$unset": {"pend": 1}})
    last = (u.get("h") or [{}])[-1]
    if last.get("i") == payload[2:] and time.time() - last.get("at", 0) < 60:
        return await q.answer("✅ File aa chuki hai, neeche dekho.")
    await q.answer("✅ Shukriya!")
    try:
        await q.message.delete()
    except Exception:
        pass
    s = results.LIVE.get(payload[2:]) if payload.startswith("a_") else None
    await access.give(client, user.id, user.first_name, payload, results.shown(s) if s else None)


@Client.on_callback_query(filters.regex(r"^g\|([0-9a-f]{12}|a_[0-9a-f]{8})$"))
async def get_btn(client, q):
    await q.answer("📥 Bhej raha hoon...")
    val = q.data[2:]
    if val.startswith("a_"):
        s = results.LIVE.get(val[2:])
        return await access.give(client, q.from_user.id, q.from_user.first_name, val, results.shown(s) if s else None)
    await access.give(client, q.from_user.id, q.from_user.first_name, "f_" + val)


@Client.on_callback_query(filters.regex(r"^nl\|[0-9a-f]{12}$"))
async def new_link_btn(client, q):
    u = await db.user(q.from_user.id)
    prem = premium({**u, "_id": q.from_user.id})
    d = await db.file(q.data[3:])
    if not prem or not d:
        return await q.answer("Naya link sirf Premium me milta hai." if d else "Ye file ab nahi hai.", show_alert=True)
    try:
        await q.message.edit_reply_markup(access.file_kb(d, q.from_user.id, True))
    except MessageNotModified:
        pass
    await q.answer("✅ Naya link lag gaya, 24 ghante chalega")


# ───────── request (group se bhi) ─────────
async def save_request(client, user, text):
    """User ko dikhane wala jawab wapas karta hai."""
    q = T.parse_query(text)
    if not q["w"] or q["chat"]:
        return "File ka poora naam likho, jaise <code>ASB Film 2026 Hindi</code>"
    u = await db.user(user.id)
    prem = premium({**u, "_id": user.id})
    name = " ".join(str(text).split())[:80]
    _key, n = await db.add_request(user.id, q, name, prem)
    await access.tell_owner(client, f"📝 <b>Request{' 👑' if prem else ''}</b>: {T.esc(name)}\n{T.esc(user.first_name)} <code>{user.id}</code>" + (f"\n👥 Kul {n} log maang rahe hain" if n > 1 else ""),
                            key="req" + _key, every=1800)
    return f"✅ <b>{T.esc(name)}</b> ki request le li" + (" (👑 sabse upar)" if prem else "") + ".\nFile aate hi main yahan message karunga."


@Client.on_callback_query(filters.regex(r"^rq\|\w+$"))
async def request_btn(client, q):
    text = results.ASKED.get(q.data[3:])
    if not text:
        return await q.answer("Ye purana ho gaya. Naam dobara likho.", show_alert=True)
    known = bool(await db.user(q.from_user.id))
    got = await save_request(client, q.from_user, text)
    got = T.re.sub(r"<[^>]+>", "", got)
    await q.answer((got if known else got.split("\n")[0] + "\nKhabar paane ke liye bot ko ek baar Start karo.")[:195], show_alert=True)


# ───────── user ka likha hua message (bot ke andar) ─────────
@Client.on_message(filters.private & filters.text & ~filters.regex(r"^/") & filters.incoming, group=2)
async def pm_text(client, message):
    user = message.from_user
    if not user or user.is_bot:
        return
    what, _data = wait.take(user.id)
    _new, u = await me_doc(user)
    if u.get("ban"):
        return
    if what == "code":
        return await redeem(client, user.id, message.text)
    if what == "req":
        return await message.reply(await save_request(client, user, message.text), reply_markup=ui.kb(ui.BACK))
    if S["lmode"] and what != "alert":                    # 🔗 links mode: kuch bhi likho, hamare link
        return await promo.reply(client, message)
    prem = premium({**u, "_id": user.id})
    if what == "alert" and prem:
        p = T.parse_query(message.text)
        al = u.get("al") or []
        if not p["w"] or len(al) >= 20:
            return await message.reply("20 alert ho chuke hain, pehle koi hatao." if len(al) >= 20 else "File ka naam likho.")
        al.append({"n": " ".join(message.text.split())[:60], "w": p["w"]})
        await db.set_user(user.id, al=al, alw=sorted({w for a in al for w in a["w"]}))
        return await message.reply(f"🔔 Alert lag gaya: <b>{T.esc(al[-1]['n'])}</b>\nFile aate hi khabar dunga.", reply_markup=ui.kb([ui.b("🔔 Saare alert", "alerts")]))
    if not prem and not S["pm_free"]:
        return await message.reply("🔎 File <b>group me</b> naam likh kar dhoondo.\n👑 Bot ke andar search Premium me milti hai.", reply_markup=ui.kb(ui.group_btn(), [ui.b("👑 Premium dekho", "prem")]))
    q, s = await results.find(message.text, user.id, pm=True)
    if not s:
        return await rich.send(client, user.id, *await results.nothing(q, message.text))
    await rich.send(client, user.id, *results.view(s))
