# ASB Group Guard ke test — nakli Telegram + nakli MongoDB par asli handlers
import asyncio
import io

import pytest

import config
from core import abuse, gm, guard, jobs, media, promo
from core.state import S, db
from tests.world import Obj, Str, make, person

OWNER = person(config.OWNER_ID, "Asad", "asbhaibsr")
ADMIN = person(201, "Rahul Admin", "rahul_admin")
USER = person(301, "Ali")
G = config.GROUP_ID


def run(c):
    return asyncio.run(c)




@pytest.fixture
def W():
    async def go():
        w = await make()
        from pyrogram import enums
        w.members[(G, ADMIN.id)] = enums.ChatMemberStatus.ADMINISTRATOR
        w.members[(G, USER.id)] = enums.ChatMemberStatus.MEMBER
        w.people.update({ADMIN.id: ADMIN, USER.id: USER, OWNER.id: OWNER})
        return w
    return go


def texts(out):
    return [str(m.text or m.caption or "") for m in out]


def deleted(w, m):
    return (m.chat.id, m.id) in w.gone


async def said(w, user, text, chat=G, **k):
    out = await w.say(user, text, chat=chat, **k)
    return out, w.said[max(w.said)]


# ───────── gaali engine ─────────
@pytest.mark.parametrize("text", ["tu madarchod hai", "M@d@rch0d", "m a d a r c h o d", "bhosdikeeee", "ch*tiya", "c h u t i y a", "Chootiya",
                                  "bsdk", "teri maa ki chut", "fuuuuck you", "मादरचोद", "भोसड़ी के", "gaandu", "terimadarchod", "𝐦𝐚𝐝𝐚𝐫𝐜𝐡𝐨𝐝", "b.c", "1und"])
def test_gaali_pakdi(text):
    assert abuse.DEFAULT.check(text)[0], text


@pytest.mark.parametrize("text", ["kal chutti hai", "ye gandi baat hai", "class me aao", "chod do yaar", "Mahatma Gandhi", "madarsa ja raha",
                                  "bcz busy tha", "choodi pehni", "teri maa kaisi hai", "gand mat failao", "chut jayegi train", "good morning sab", "a b c d", "pass ho gaya"])
def test_aam_baat_gaali_nahi(text):
    assert not abuse.DEFAULT.check(text)[0], text


def test_halki_gaali_sirf_strict():
    assert not abuse.DEFAULT.check("sala kamina")[0]
    assert abuse.DEFAULT.check("sala kamina", level=1)[0]


def test_apne_shabd():
    e = abuse.engine_for(["nalayak"], ["harami"])
    assert e.check("tu nalaayak hai")[0] and not e.check("harami")[0]


# ───────── ijazat ─────────
def test_anjaan_group_me_kuch_nahi(W):
    async def go():
        w = await W()
        g = w.group(-100777, "Anjaan")
        out, m = await said(w, USER, "madarchod", chat=g.id)
        assert not deleted(w, m)
        ask = [x for x in w.out if x.chat.id == config.OWNER_ID and "chalu karun" in str(x.text)]
        assert ask
        await w.press(OWNER, ask[-1], "Haan")
        assert S.group_ok(g.id)
        out, m = await said(w, USER, "madarchod", chat=g.id)
        assert deleted(w, m)
    run(go())


# ───────── warning ladder ─────────
def test_warning_ladder(W):
    async def go():
        w = await W()
        out, m = await said(w, USER, "chutiya hai tu")
        assert deleted(w, m)
        t = "\n".join(texts(out))
        assert "GROUP SECURITY ALERT" in t and "1/3" in t and "Gaali" in t
        out, m = await said(w, USER, "bhosdike")
        assert "2/3" in "\n".join(texts(out)) and "Aakhri" in "\n".join(texts(out))
        out, m = await said(w, USER, "madarchod")
        assert (G, USER.id) in w.restricted and w.restricted[(G, USER.id)][1] and w.restricted[(G, USER.id)][0].all_perms is False   # time wala asli mute
        assert "mute" in "\n".join(texts(out))
        s = await gm.stats(G)
        assert s["abuse"] == 3 and s["warns"] == 3 and s["mutes"] == 1 and s["deleted"] >= 3
        assert (await gm.logs(G))[0]["a"] == "mute"
        # warn hatao button (admin)
        out, m = await said(w, USER, "chutiya")
        alert = [x for x in out if "1/3" in str(x.text)][0]
        await w.press(USER, alert, "Warn hatao")
        assert "admin" in w.answers[-1].lower()
        await w.press(ADMIN, alert, "Warn hatao")
        assert (await gm.get_warns(G, USER.id))[0] == 0
    run(go())


def test_admin_aur_aam_baat_bachi(W):
    async def go():
        w = await W()
        _o, m = await said(w, ADMIN, "madarchod")
        assert not deleted(w, m)
        _o, m = await said(w, USER, "bhai kal chutti hai, mast")
        assert not deleted(w, m)
    run(go())


def test_edit_aur_command_se_gaali(W):
    async def go():
        w = await W()
        _o, m = await said(w, USER, "bhai kya haal")
        m.text = Str("ab madarchod likh diya")
        await w._run("edited", m)
        assert deleted(w, m)
        _o, m = await said(w, USER, "/bhosdike")
        assert deleted(w, m)
        _o, m = await said(w, USER, "/rules")
        assert not deleted(w, m)
    run(go())


def test_apna_shabd_aur_allow(W):
    async def go():
        w = await W()
        await said(w, ADMIN, "/addword nalayak, ullu")
        _o, m = await said(w, USER, "tu nalaayak hai")
        assert deleted(w, m)
        await said(w, ADMIN, "/allowword harami")
        _o, m = await said(w, USER, "harami")
        assert not deleted(w, m)
        out, _m = await said(w, ADMIN, "/words")
        assert "nalayak" in out[-1].text
    run(go())


# ───────── link / fraud ─────────
def test_fraud_link_aur_giveaway(W):
    async def go():
        w = await W()
        _o, m = await said(w, USER, "Free telegram premium yahan claim karo https://telegrarn-premium.xyz/login")
        assert deleted(w, m)
        _o, m = await said(w, USER, "Free diamonds pao abhi, message karo @freeff_diamonds")
        assert deleted(w, m)
        _o, m = await said(w, USER, "hamari site https://asbrewards.online/tn/games dekho")
        assert not deleted(w, m)
        _o, m = await said(w, USER, "ye dekho https://youtube.com/watch?v=1")
        assert not deleted(w, m)
        await said(w, ADMIN, "/antilink on")
        _o, m = await said(w, USER, "ye dekho https://youtube.com/watch?v=2")
        assert deleted(w, m)
    run(go())


# ───────── flood / spam ─────────
def test_flood_aur_spam(W):
    async def go():
        w = await W()
        for i in range(config.SPAM_MSG_LIMIT):
            await said(w, USER, f"hello {i}")
        assert (G, USER.id) in w.restricted
        u2 = person(302, "Babu")
        w.people[u2.id] = u2
        guard.FLOOD.d.clear()
        ms = []
        for _ in range(3):
            await asyncio.sleep(0)
            _o, m = await said(w, u2, "join karo mera channel bhai")
            ms.append(m)
            guard.FLOOD.d.clear()
        assert not deleted(w, ms[0]) and deleted(w, ms[2])
    run(go())


# ───────── sticker / GIF / photo ─────────
def png(color, size=(64, 64), shade=0):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", size, color)
    d = ImageDraw.Draw(img)
    d.rectangle([size[0] // 4, size[1] // 4, size[0] // 2 + shade, size[1] - 5], fill=(255, 255, 255))
    d.ellipse([size[0] // 2, 5, size[0] - 5, size[1] // 2], fill=(0, 0, 0))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=70)
    return out.getvalue()


def sticker(uid, pack="", thumb=None):
    return Obj(file_unique_id=uid, set_name=pack, thumbs=[Obj(file_id=thumb)] if thumb else [], file_id="S" + uid, is_animated=False, is_video=False)


def test_media_block(W):
    async def go():
        w = await W()
        w.files.update({"T1": png((200, 30, 30)), "T2": png((205, 35, 30), (128, 128), shade=1), "T3": png((10, 200, 10), shade=20)})
        src = (await w.say(USER, None, chat=G, sticker=sticker("U1", "gande_pack", "T1")))
        orig = w.said[max(w.said)]
        await w.say(ADMIN, "/blockmedia", chat=G, reply_to_message=orig)
        assert "band" in w.out[-1].text
        # wahi sticker
        await w.say(USER, None, chat=G, sticker=sticker("U1", "", "T1"))
        assert deleted(w, w.said[max(w.said)])
        assert (G, USER.id) in w.restricted                 # band media par seedha mute
        # milti julti (size badli, compress) → fingerprint se pakdi
        await w.say(person(303, "C"), None, chat=G, animation=Obj(file_unique_id="U2", thumbs=[Obj(file_id="T2")]))
        assert deleted(w, w.said[max(w.said)])
        # alag photo → chalti hai
        await w.say(person(304, "D"), None, chat=G, photo=Obj(file_unique_id="U3", thumbs=[Obj(file_id="T3")], file_id="P3"))
        assert not deleted(w, w.said[max(w.said)])
        # poora pack
        p = sticker("U9", "gande_pack", None)
        await w.say(person(305, "E"), None, chat=G, sticker=p)
        prev = w.said[max(w.said)]
        await w.say(ADMIN, "/blockpack", chat=G, reply_to_message=prev)
        await w.say(person(306, "F"), None, chat=G, sticker=sticker("U10", "gande_pack"))
        assert deleted(w, w.said[max(w.said)])
        assert (await gm.stats(G))["media"] >= 3
        del src
    run(go())


def test_dhash_milta_julta():
    a, b, c = media.dhash(png((200, 30, 30))), media.dhash(png((205, 35, 30), (128, 128), shade=1)), media.dhash(png((10, 200, 10), shade=20))
    assert media.near(a, b) and not media.near(a, c)


def test_ai_photo_check(W, monkeypatch):
    async def go():
        import aiohttp
        w = await W()
        monkeypatch.setattr(config, "OPENAI_API_KEY", "sk-test")
        aiohttp.RESPONSES["fn"] = lambda url, body: {"results": [{"categories": {"sexual": True}}]}
        w.files["TX"] = png((90, 90, 90))
        await gm.set_chat(G, nsfw_ai=True)
        await w.say(USER, None, chat=G, photo=Obj(file_unique_id="UX", thumbs=[Obj(file_id="TX")], file_id="PX"))
        assert deleted(w, w.said[max(w.said)])
        assert aiohttp.CALLS[-1][0].endswith("/moderations")
    run(go())


# ───────── naye member ─────────
def test_captcha(W):
    async def go():
        w = await W()
        await gm.set_chat(G, captcha=True)
        new = person(401, "Naya")
        w.people[new.id] = new
        out = await w.say(new, None, chat=G, new_chat_members=[new], service=True)
        cap = [m for m in out if "insaan" in str(m.text)][0]
        assert (G, new.id) in w.restricted
        row = await gm.captcha_get(G, new.id)
        wrong = next(b for r in cap.reply_markup.inline_keyboard for b in r if b.text != str(row["ans"]))
        await w.press(new, cap, wrong.text)
        assert "Galat" in w.answers[-1]
        await w.press(USER, cap, str(row["ans"]))
        assert "nahi" in w.answers[-1]
        out = await w.press(new, cap, str(row["ans"]))
        assert (G, new.id) in w.restricted and w.restricted[(G, new.id)][0].all_perms is True          # captcha pass: rok hati
        assert any("swagat" in str(m.text) for m in out)
        # time khatam
        late = person(402, "Der")
        await w.say(late, None, chat=G, new_chat_members=[late], service=True)
        await db.col("asf_gm_captcha").update_one({"_id": f"{G}:{late.id}"}, {"$set": {"until": 1}})
        await jobs.captcha_timeout(w)
        assert (G, late.id) in w.banned and (G, late.id) in w.unbanned
    run(go())


def test_raid_bot_aur_nakli_admin(W):
    async def go():
        w = await W()
        b = person(450, "SpamBot", bot=True)
        await w.say(USER, None, chat=G, new_chat_members=[b], service=True)
        assert (G, b.id) in w.banned
        fake = person(451, "Rahul Admin")
        out = await w.say(fake, None, chat=G, new_chat_members=[fake], service=True)
        assert any("admin" in str(m.text).lower() and "Shak" in str(m.text) for m in w.out)
        for i in range(config.RAID_JOINS):
            u = person(500 + i, f"R{i}")
            await w.say(u, None, chat=G, new_chat_members=[u], service=True)
        assert w.perms and (await gm.get_chat(G))["lockdown"]
        _o, m = await said(w, USER, "hello")
        assert deleted(w, m)
        await gm.set_chat(G, lock_until=1)
        await jobs.lift_lockdowns(w)
        assert not (await gm.get_chat(G))["lockdown"]
        del out
    run(go())


def test_welcome_photo_aur_english(W):
    async def go():
        w = await W()
        await gm.set_chat(G, welcome_img=True, lang="en")
        new = person(470, "Zoya")
        out = await w.say(new, None, chat=G, new_chat_members=[new], service=True)
        pic = [m for m in out if m.photo]
        assert pic and pic[0].photo.getvalue()[:4] == b"\x89PNG" and "welcome" in pic[0].caption.lower()
        out, _m = await said(w, USER, "madarchod")
        assert "Abusive language" in "\n".join(texts(out))
    run(go())


# ───────── panel ─────────
def test_settings_panel(W):
    async def go():
        w = await W()
        out, _m = await said(w, ADMIN, "/settings")
        p = out[-1]
        assert "Gaali" in p.text and "🟢" in p.text                        # upar saari settings ka saar
        await w.press(USER, p, "Gaali & photo")
        assert "admin" in w.answers[-1].lower()
        await w.press(ADMIN, p, "Gaali & photo")
        await w.press(ADMIN, p, "Gaali pakdo")
        assert (await gm.get_chat(G))["abuse"] is False and "Gaali & photo" in p.text     # usi hisse me reh kar badla
        _o, m = await said(w, USER, "madarchod")
        assert not deleted(w, m)
        await w.press(ADMIN, p, "Wapas")
        await w.press(ADMIN, p, "Saza")
        await w.press(ADMIN, p, "Warning had")
        assert (await gm.get_chat(G))["warn_limit"] == 4
        await w.press(ADMIN, p, "Wapas")
        await w.press(ADMIN, p, "🌐 Bhasha")
        await w.press(ADMIN, p, "Bhasha:")
        assert (await gm.get_chat(G))["lang"] == "en"
        await w.press(ADMIN, p, "Wapas")
        await w.press(ADMIN, p, "Ginti")
        assert "Gaali" in p.text
        await w.press(ADMIN, p, "Settings")
        await w.press(ADMIN, p, "Lockdown")
        assert (await gm.get_chat(G))["lockdown"]
        await w.press(ADMIN, p, "Lockdown khatam")
        assert not (await gm.get_chat(G))["lockdown"]
    run(go())


# ───────── commands ─────────
def test_lock_commands(W):
    async def go():
        w = await W()
        await said(w, ADMIN, "/lock sticker link")
        await w.say(USER, None, chat=G, sticker=sticker("Q1"))
        assert deleted(w, w.said[max(w.said)])
        _o, m = await said(w, USER, "dekho t.me/kuchbhi")
        assert deleted(w, m)
        await said(w, ADMIN, "/unlock sticker")
        await w.say(USER, None, chat=G, sticker=sticker("Q2"))
        assert not deleted(w, w.said[max(w.said)])
        out, _m = await said(w, USER, "/lock all")
        assert "sirf group admin" in out[-1].text
    run(go())


def test_mod_commands(W):
    async def go():
        w = await W()
        _o, bad = await said(w, USER, "spam spam")
        out = await w.say(ADMIN, "/mute", chat=G, reply_to_message=bad)
        assert (G, USER.id) in w.restricted
        await w.say(ADMIN, "/unmute", chat=G, reply_to_message=bad)
        await w.say(ADMIN, "/tban 1h gaali", chat=G, reply_to_message=bad)
        assert (G, USER.id) in w.banned
        await w.say(ADMIN, "/warn spam", chat=G, reply_to_message=bad)
        out = await w.say(ADMIN, "/warnings", chat=G)
        assert "301" in out[-1].text
        out = await w.say(ADMIN, "/stats", chat=G)
        assert "Members" in out[-1].text and "Warnings" in out[-1].text
        out = await w.say(ADMIN, "/reports", chat=G)
        assert "Ban" in out[-1].text and "Warn" in out[-1].text
        out = await w.say(ADMIN, "/clean 5", chat=G)
        assert "saaf" in out[-1].text
        # report
        _o, bad2 = await said(w, person(310, "Galat"), "kuch galat")
        out = await w.say(USER, "/report", chat=G, reply_to_message=bad2)
        rep = [m for m in out if "Report" in str(m.text)][0]
        await w.press(ADMIN, rep, "Ban")
        assert (G, 310) in w.banned
        # mute by ordinary user: mana
        out = await w.say(USER, "/ban", chat=G, reply_to_message=bad)
        assert "sirf group admin" in out[-1].text
        await w.say(ADMIN, "/setrules 1. Gaali nahi", chat=G)
        out = await w.say(USER, "/rules", chat=G)
        assert "Gaali nahi" in out[-1].text
    run(go())


def test_backup_restore(W):
    async def go():
        w = await W()
        await said(w, ADMIN, "/addword nalayak")
        await said(w, ADMIN, "/setrules Rule ek")
        await said(w, ADMIN, "/save offer Aaj offer hai")
        out, _m = await said(w, ADMIN, "/backup")
        f = [m for m in w.out if m.file_name and m.file_name.endswith(".json")][-1]
        g2 = w.group(-100888, "Naya Group")
        await S.approve(g2.id)
        w.members[(g2.id, ADMIN.id)] = w.members[(G, ADMIN.id)]
        w.files["BK"] = f.data
        doc = Obj(file_name=f.file_name, file_id="BK")
        await w.say(ADMIN, "/restore", chat=g2.id, reply_to_message=Obj(document=doc))
        c = await gm.get_chat(g2.id)
        assert "nalayak" in c["abuse_words"] and c["rules"] == "Rule ek" and await gm.get_note(g2.id, "offer")
    run(go())


# ───────── maalik ─────────
def test_dashboard_aur_broadcast_sirf_hath_se(W):
    async def go():
        w = await W()
        w.old["users"].d[1] = {"_id": 1, "id": 5000, "name": "Purana"}
        w.old["groups"].d[1] = {"_id": 1, "id": -100555, "title": "Purana group"}
        before = (dict(w.old["users"].d), dict(w.old["groups"].d))
        out = await w.say(OWNER, "/admin")
        assert "Dashboard" in out[-1].text and "Members surakshit" in out[-1].text
        d = out[-1]
        await w.press(OWNER, d, "Groups")
        assert "Purana group" in d.text
        await w.press(OWNER, d, "Chalu: Purana")
        assert S.group_ok(-100555)
        await w.press(OWNER, d, "Dashboard")
        await w.press(OWNER, d, "Sabko message")
        msg = (await w.say(OWNER, "Namaste sabko"))[-1]
        b = w.out[-1]
        assert "kisko" in b.text
        await w.press(OWNER, b, "Groups ko")
        for _ in range(50):
            await asyncio.sleep(0.05)
            if not promo.cast["on"]:
                break
        assert any(m.copy for m in w.out if m.chat.id == G)
        assert (dict(w.old["users"].d), dict(w.old["groups"].d)) == before           # purana data waisa hi
        del msg
    run(go())


def test_koi_auto_message_nahi():
    assert not hasattr(promo, "auto")
    import inspect
    assert "promo" not in inspect.getsource(jobs.start_all)


def test_pm_me_links(W):
    async def go():
        w = await W()
        out = await w.say(USER, "hello bhai")
        assert out and any(b.url == config.ASB_LINKS for r in out[-1].reply_markup.inline_keyboard for b in r)
        out = await w.say(USER, "/start")
        assert "Group Guard" in out[-1].text
    run(go())


def test_pehla_backup_aur_startup(W):
    async def go():
        w = await W()
        w.old["users"].d[1] = {"_id": 1, "id": 5000, "name": "Purana"}
        await jobs.on_start(w)
        docs = [m for m in w.out if m.file_name and m.file_name.startswith("Pehle-ka-backup")]
        assert docs and b"Purana" in docs[0].data
        await jobs.on_start(w)
        assert len([m for m in w.out if m.file_name and m.file_name.startswith("Pehle-ka-backup")]) == 1
        assert w.cmds and all(c.islower() for _s, cs in w.cmds for c in cs)
        assert w.old["users"].d[1] == {"_id": 1, "id": 5000, "name": "Purana"}
    run(go())


def test_announce(W):
    async def go():
        w = await W()
        await said(w, ADMIN, "/announce 6h Rules padh lo")
        await gm.set_chat(G, ann=[{"t": "Rules padh lo", "h": 6, "next": 0}])
        await jobs.announcements(w)
        assert any(m.text == "Rules padh lo" for m in w.out)
    run(go())


