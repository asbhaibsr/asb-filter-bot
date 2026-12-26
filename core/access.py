# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# User ko file dene ka raasta: ban → channel join → shortlink → file.
# Premium wale ke liye seedha file.

import asyncio
import hashlib
import html
import logging
import secrets
import time

from pyrogram import enums
from pyrogram.errors import FloodWait, InputUserDeactivated, PeerIdInvalid, UserIsBlocked, UserNotParticipant

import config
from core import links, rich, ui
from core.shortlink import shorten
from core.state import S, db, deep, is_owner, premium
from core.text import esc, size

log = logging.getLogger("access")
MEMBER = {}                 # uid → kab tak "joined" maana (10 min)
MEDIA = {}                  # fid → (message, kab laya) — Telegram se baar baar na mangna pade
TOLD = {}                   # maalik ko ek hi galti baar baar na jaye
MIN_LINK_SECONDS = 12       # itni jaldi koi asli insaan shortlink poora nahi karta
REF_NEED, REF_DAYS = 5, 3
VIDEO = (".mkv", ".mp4", ".avi", ".mov", ".webm", ".m4v", ".ts", ".flv")


def short_key(s):
    """Lambi ID ka chhota roop (button me 64 akshar hi aate hain)."""
    return hashlib.sha1(str(s).encode()).hexdigest()[:16]


async def tell_owner(client, text, key=None, every=3600, reply_markup=None):
    """Maalik ko bot me message; na ja sake to log channel me."""
    if key:
        if time.time() - TOLD.get(key, 0) < every:
            return
        TOLD[key] = time.time()
    for chat in (config.OWNER_ID, config.LOG_CHANNEL):
        try:
            return await client.send_message(chat, text, reply_markup=reply_markup, disable_web_page_preview=True)
        except Exception as e:
            log.warning("tell_owner %s: %s", chat, type(e).__name__)


async def later_delete(chat_id, ids, minutes):
    """Message baad me delete. DB me likha jata hai, isliye restart ke baad bhi delete hota hai."""
    ids = [i for i in (ids if isinstance(ids, list) else [ids]) if i]
    if ids and minutes:
        try:
            await db.dels.insert_one({"c": chat_id, "m": ids, "at": int(time.time() + minutes * 60)})
        except Exception as e:
            log.warning("later_delete: %s", e)


async def is_member(client, uid, fresh=False):
    if not S["join"] or not S["join_ch"]:
        return True
    if not fresh and MEMBER.get(uid, 0) > time.time():
        return True
    ok = False
    try:
        m = await client.get_chat_member(S["join_ch"], uid)
        ok = m.status in (enums.ChatMemberStatus.OWNER, enums.ChatMemberStatus.ADMINISTRATOR, enums.ChatMemberStatus.MEMBER) \
            or (m.status == enums.ChatMemberStatus.RESTRICTED and bool(getattr(m, "is_member", True)))
    except UserNotParticipant:
        ok = False
    except Exception as e:
        # bot channel me admin nahi / Telegram ki dikkat: user ko na roko, maalik ko batao
        await tell_owner(client, "⚠️ Join channel check nahi ho pa raha "
                         f"(<code>{esc(type(e).__name__)}</code>). Bot ko us channel me <b>admin</b> banao. Tab tak users bina join ke file le rahe hain.", "join")
        return True
    if not ok and S["join_req"]:
        ok = bool((await db.user(uid)).get("jr"))        # join request bhej di = theek
    if ok:
        if len(MEMBER) > 20000:
            MEMBER.clear()
        MEMBER[uid] = time.time() + 600
    return ok


async def verify_link(client, uid, u, payload):
    """Is user ka shortlink. Abhi wala adhoora link ho to wahi dobara (roz ki 5,000 link ki limit bachti hai)."""
    now = int(time.time())
    vt = u.get("vt") or {}
    if vt.get("l") and now - vt.get("at", 0) < 3 * 3600 and vt.get("site") == S["sl_url"]:
        await db.set_user(uid, vt={**vt, "p": payload})
        return vt["l"]
    tok = secrets.token_urlsafe(9)
    link, why = await shorten(deep("v_" + tok))
    if not link:
        await tell_owner(client, f"⚠️ Shortlink nahi ban raha: <b>{esc(why)}</b>\nTab tak users ko file seedhi mil rahi hai. /admin → Shortlink me dekho.", "short")
        return None
    await db.set_user(uid, vt={"k": tok, "l": link, "p": payload, "at": now, "site": S["sl_url"]})
    return link


async def verified(client, uid, name, tok):
    """User shortlink se wapas aaya. Wapas: ab kya bhejna hai (payload) ya None."""
    u = await db.user(uid)
    vt = u.get("vt") or {}
    now = int(time.time())
    if vt.get("k") != tok:
        if (u.get("vu") or 0) > now:
            await client.send_message(uid, "✅ Aap pehle se verify ho. Group me naam likho, file seedhi milegi.", reply_markup=ui.kb(ui.group_btn()))
        else:
            await client.send_message(uid, "❌ Ye link purana hai ya kisi aur ka hai. Group me file dobara dabao, naya link milega.", reply_markup=ui.kb(ui.group_btn()))
        return None
    if now - vt.get("at", 0) < MIN_LINK_SECONDS:
        await client.send_message(uid, "⚠️ Link poora nahi hua. Dobara kholo aur page ke saare step karo.", reply_markup=ui.verify_kb(vt["l"]))
        return None
    await db.users.update_one({"_id": uid}, {"$set": {"vu": now + int(S["vhours"]) * 3600}, "$unset": {"vt": 1}})
    await db.count_day(verify=1)
    await client.send_message(uid, f"✅ <b>Ho gaya {esc(name)}!</b>\nAb {S['vhours']} ghante tak saari files seedhi milengi.")
    return vt.get("p")


async def give(client, uid, name, payload, results=None):
    """Kisi bhi file / list ki maang yahan aati hai."""
    u = await db.user(uid)
    if u.get("ban"):
        return await client.send_message(uid, f"🚫 Aap is bot par band ho. Baat karni ho to @{config.OWNER_USERNAME}")
    if S["maint"] and not is_owner(uid):
        return await client.send_message(uid, "🛠 Bot me thoda kaam chal raha hai. Thodi der baad aana.")
    prem = premium({**u, "_id": uid})
    if payload.startswith("a_") and not prem:
        return await client.send_message(uid, "📦 <b>Sab files ek saath</b> Premium me milti hain.\n\n" + ui.premium_text(u), reply_markup=ui.premium_kb(u))
    if not prem:
        if not await is_member(client, uid):
            k = await rich.send(client, uid, ui.JOIN_TEXT, ui.join_kb(payload))
            await db.set_user(uid, pend={"p": payload, "m": k.id, "at": int(time.time())})
            return k
        if S["shortlink"] and (u.get("vu") or 0) < time.time():
            link = await verify_link(client, uid, u, payload)
            if link:
                return await rich.send(client, uid, ui.verify_text(S["vhours"]), ui.verify_kb(link))
    if payload.startswith("a_"):
        if not results:
            return await client.send_message(uid, "⌛ Ye list purani ho gayi. Dobara search karo.", reply_markup=ui.kb(ui.group_btn()))
        k = await client.send_message(uid, f"📦 {len(results)} files bhej raha hoon...")
        sent = 0
        for d in results:
            sent += bool(await send_file(client, uid, u, d["_id"], prem, quiet=True))
            await asyncio.sleep(0.7)
        return await k.edit_text(f"✅ {sent} files bhej di.")
    return await send_file(client, uid, u, payload[2:], prem)


async def media_message(client, d, fresh=False):
    """File channel ka asli message (file_reference taaza rakhne ke liye 30 min baad dobara)."""
    hit = MEDIA.get(d["_id"])
    if hit and not fresh and time.time() - hit[1] < 1800:
        return hit[0]
    m = await client.get_messages(d["ch"], d["mid"])
    if not m or m.empty or not m.media:
        return None
    if len(MEDIA) > 400:
        for k in sorted(MEDIA, key=lambda k: MEDIA[k][1])[:200]:
            MEDIA.pop(k, None)
    MEDIA[d["_id"]] = (m, time.time())
    return m


async def joined_now(client, uid, name):
    """User ne abhi channel join kiya (ya request bheji): jo file maangi thi wo khud bhej do."""
    MEMBER[uid] = time.time() + 600
    u = await db.user(uid)
    p = u.get("pend") or {}
    if not p or time.time() - p.get("at", 0) > 86400:
        return
    r = await db.users.update_one({"_id": uid, "pend": {"$exists": True}}, {"$unset": {"pend": 1}})
    if not r.modified_count:                               # button se pehle hi mil chuki
        return
    try:
        await client.delete_messages(uid, [p["m"]])
    except Exception:
        pass
    if p["p"].startswith("a_"):
        return
    await give(client, uid, name, p["p"])


def media_of(m):
    return m.document or m.video or m.audio


def caption_for(d):
    more = "".join(f" · {x}" for x in [d.get("q"), ", ".join(d.get("l") or [])] if x)
    try:
        return S["caption"].format(name=esc(d["name"]), size=size(d.get("z")), more=esc(more))[:1000]
    except Exception:                                  # caption me koi galat {..} likha ho
        return f"🎬 <b>{esc(d['name'])}</b>\n💾 {size(d.get('z'))}\n\n© <b>ASB</b> | {html.escape(config.CHANNEL_LINK)}"


def file_kb(d, uid, prem):
    rows = []
    if S["stream"] and not prem and not S["stream_free"]:
        if config.PUBLIC_URL:
            rows.append([ui.b("▶️ Stream 👑", "sp"), ui.b("⬇️ Download 👑", "sp")])
    elif S["stream"]:
        watch, down = links.urls(d["_id"], uid, prem)
        if watch:
            is_video = d["name"].lower().endswith(VIDEO) or str(d.get("mt") or "").startswith("video")
            rows.append(([ui.u("▶️ Stream", watch)] if is_video else []) + [ui.u("⬇️ Download", down if not is_video else watch + "#download")])
            if prem:
                rows.append([ui.b("🔄 Naya link (24 ghante)", f"nl|{d['_id']}")])
    if not prem:
        rows.append([rich.green(ui.b("👑 Premium: file kabhi delete nahi", "prem"))])
    rows.append([ui.u("📢 ASB Channel", config.CHANNEL_LINK), ui.b("🎁 ASB Rewards", "asb_new")])
    return ui.kb(*rows)


def file_link(fid):
    return deep("f_" + fid)


async def send_file(client, uid, u, fid, prem, quiet=False):
    d = await db.file(fid)
    if not d:
        if not quiet:
            await client.send_message(uid, "❌ Ye file ab nahi hai. Group me dobara search karo.", reply_markup=ui.kb(ui.group_btn()))
        return None
    sent = None
    for attempt in range(2):
        try:
            m = await media_message(client, d, fresh=attempt > 0)
            if not m:
                await db.drop_file(fid)
                if not quiet:
                    await client.send_message(uid, "❌ Ye file channel se hat chuki hai. Group me dobara search karo.", reply_markup=ui.kb(ui.group_btn()))
                return None
            sent = await client.send_cached_media(uid, media_of(m).file_id, caption=caption_for(d), reply_markup=file_kb(d, uid, prem),
                                                  protect_content=bool(S["protect"] and not prem))
            break
        except FloodWait as e:
            await asyncio.sleep(min(e.value, 60) + 1)
        except (UserIsBlocked, InputUserDeactivated, PeerIdInvalid):
            return None
        except Exception as e:
            log.warning("send_file %s: %s", fid, e)
            MEDIA.pop(fid, None)
    if not sent:
        if not quiet:
            await client.send_message(uid, "⚠️ File bhejne me dikkat aayi. 1 minute baad dobara dabao.")
            await tell_owner(client, "⚠️ File nahi ja rahi. Dekho ki bot <b>file channel me admin</b> hai ya nahi.", "send")
        return None
    await rich.paint(uid, sent.id, file_kb(d, uid, prem) if S["color"] else None)
    if not prem and S["delmin"]:
        note = None
        if not quiet:
            note = await client.send_message(uid, f"⏳ Ye file <b>{ui.minutes(S['delmin'])}</b> me hat jayegi.\nAbhi <b>Saved Messages</b> me bhej lo.", reply_to_message_id=sent.id)
        await later_delete(uid, [sent.id, note.id if note else None], S["delmin"])
    await db.add_history(uid, fid, d["name"])
    await db.count_day(files=1)
    await db.hit(fid)
    await refer_done(client, uid, u)
    return sent


async def refer_done(client, uid, u):
    """Dost ne pehli file le li → layne wale ka 1 dost gina gaya."""
    ref = u.get("ref")
    if not ref or u.get("refok") or not S["refer"]:
        return
    if not await is_member(client, uid):
        return
    r = await db.users.update_one({"_id": uid, "refok": {"$ne": True}}, {"$set": {"refok": True}})
    if not r.modified_count:
        return
    await db.users.update_one({"_id": ref}, {"$inc": {"refs": 1}})
    n = (await db.user(ref)).get("refs") or 0
    try:
        if n and n % REF_NEED == 0:
            await db.add_premium(ref, REF_DAYS * 86400)
            await client.send_message(ref, f"🎉 <b>{n} dost ho gaye!</b>\nAapko {REF_DAYS} din Premium mil gaya 👑")
        else:
            await client.send_message(ref, f"👥 Ek aur dost jud gaya! {REF_NEED - n % REF_NEED} aur lao, {REF_DAYS} din Premium free.")
    except Exception:
        pass


async def new_file_alerts(client, docs):
    """Nayi file aayi → jinhone request ki thi ya naam save kiya tha unhe batao."""
    for d in docs:
        toks = set(d["t"])
        tell = {}
        async for r in db.reqs.find({"w": {"$in": list(toks)}}):
            if set(r.get("w") or ["\0"]) <= toks:
                for uid in r.get("by") or []:
                    tell[uid] = "📝 Aapki request aa gayi!"
                await db.reqs.delete_one({"_id": r["_id"]})
        async for x in db.users.find({"alw": {"$in": list(toks)}, "pu": {"$gt": time.time()}}):
            if any(set(a.get("w") or ["\0"]) <= toks for a in x.get("al") or []):
                tell.setdefault(x["_id"], "🔔 Aapke alert wali file aa gayi!")
        for uid, head in tell.items():
            try:
                await client.send_message(uid, f"{head}\n\n🎬 <b>{esc(d['name'])}</b>\n💾 {size(d.get('z'))}",
                                          reply_markup=ui.kb([ui.u("📥 File lo", deep("f_" + d["_id"]))]))
            except Exception:
                pass
            await asyncio.sleep(0.05)
