# ➕ Naya group, night mode, global ban, channel rok, command band/saaf, slow mode, top, log channel, likhai lock, /approve
import datetime

import config
from core import gm, guard, jobs
from core.state import S
from tests.test_guard import ADMIN, G, OWNER, USER, W, deleted, run, said  # noqa: F401
from tests.world import Obj, person

NEW = -1004474565575


def test_naya_group_apna_aur_chalu():
    assert config.GROUP_ID == NEW and NEW in config.OWN_GROUPS and -1005975987317 in config.OWN_GROUPS
    assert S.group_ok(NEW) and S.group_ok(-1005975987317) and S.own_group(NEW)
    assert S.group_ok(-4474565575)                                         # chhota group wali ID bhi
    assert not S.group_ok(-1009999999999)


def test_naye_group_me_bina_haan_ke_kaam(W):
    async def go():
        w = await W()
        from pyrogram import enums
        w.members[(NEW, USER.id)] = enums.ChatMemberStatus.MEMBER
        _o, m = await said(w, USER, "tu madarchod hai", chat=NEW)
        assert deleted(w, m)
    run(go())


def test_night_time():
    ist = jobs.IST
    at = lambda h, mi=0: datetime.datetime(2026, 12, 27, h, mi, tzinfo=ist)  # noqa: E731
    assert jobs.night_left(23, 7, at(23, 30)) == 450
    assert jobs.night_left(23, 7, at(3)) == 240
    assert jobs.night_left(23, 7, at(12)) == 0
    assert jobs.night_left(1, 6, at(2)) == 240 and jobs.night_left(1, 6, at(0, 30)) == 0


def test_night_mode_band_aur_ek_hi_baar(W):
    async def go():
        w = await W()
        _o, m = await said(w, ADMIN, "/nightmode 22 6")
        cfg = await gm.get_chat(G)
        assert cfg["night"] and cfg["night_from"] == 22 and cfg["night_to"] == 6
        night = datetime.datetime(2026, 12, 27, 23, 0, tzinfo=jobs.IST)
        await jobs.night_mode(w, night)
        cfg = await gm.get_chat(G)
        assert cfg["lockdown"] and cfg["lock_until"] > 0 and any("Night mode" in (x.text or "") for x in w.out)
        _o, m = await said(w, USER, "hello")
        assert deleted(w, m)
        # admin ne khol diya → usi raat dobara band nahi
        from plugins.group_cmds import lockdown_off
        await lockdown_off(w, G)
        await jobs.night_mode(w, night + datetime.timedelta(hours=2))
        assert not (await gm.get_chat(G))["lockdown"]
        # din me kuch nahi
        await gm.set_chat(G, night_day="x")
        await jobs.night_mode(w, datetime.datetime(2026, 12, 28, 12, 0, tzinfo=jobs.IST))
        assert not (await gm.get_chat(G))["lockdown"]
        await said(w, ADMIN, "/nightmode off")
        assert not (await gm.get_chat(G))["night"]
    run(go())


def test_global_ban(W):
    async def go():
        w = await W()
        bad = person(777, "Spammer")
        await said(w, ADMIN, "/gban 777 spam")                               # admin nahi kar sakta
        assert not await gm.is_gbanned(777)
        _o, m = await said(w, OWNER, "/gban 777 crypto spam", chat=OWNER.id)
        assert await gm.is_gbanned(777) and (G, 777) in w.banned and "global ban" in w.out[-1].text
        w.banned.clear()
        _o, m = await said(w, bad, "hi sab", chat=G)
        assert deleted(w, m) and (G, 777) in w.banned
        w.banned.clear()
        await w.say(bad, None, chat=G, new_chat_members=[bad])
        assert (G, 777) in w.banned
        await said(w, OWNER, "/gbans", chat=OWNER.id)
        assert "777" in w.out[-1].text
        await said(w, OWNER, "/ungban 777", chat=OWNER.id)
        assert not await gm.is_gbanned(777) and (G, 777) in w.unbanned
    run(go())


def test_channel_ke_naam_se(W):
    async def go():
        w = await W()
        ch = Obj(id=-1001234, title="Spam channel")
        _o = await w.say(None, "buy now", chat=G, sender_chat=ch) if False else None
        await gm.set_chat(G, antichannel=True)
        u = Obj(id=0, is_bot=False, first_name="")
        m_out = await w.say(u, "buy now cheap", chat=G, sender_chat=ch)
        m = w.said[max(w.said)]
        assert deleted(w, m) and (G, -1001234) in w.banned
        del m_out, _o
        # group ka apna naam (anonymous admin) → chalta hai
        await w.say(u, "admin ki baat", chat=G, sender_chat=Obj(id=G, title="grp"))
        assert not deleted(w, w.said[max(w.said)])
    run(go())


def test_command_band_aur_saaf(W):
    async def go():
        w = await W()
        await said(w, ADMIN, "/disable report")
        assert "report" in (await gm.get_chat(G))["disabled"]
        rep_to = (await said(w, USER, "kuch bhi"))[1]
        n = len(w.out)
        _o, m = await said(w, USER, "/report", reply_to_message=rep_to)
        assert deleted(w, m) and len(w.out) == n                            # aam member: command chali hi nahi
        await said(w, ADMIN, "/disabled")
        assert "/report" in w.out[-1].text
        await said(w, ADMIN, "/enable report")
        assert "report" not in (await gm.get_chat(G))["disabled"]
        await gm.set_chat(G, cleancmd=True)
        _o, m = await said(w, USER, "/rules")
        rows = await w.mongo(config.DATABASE_URI)[config.DATABASE_NAME]["asf_deletes"].find({"m": m.id}).to_list(5) if hasattr(w, "mongo") else []
        from core.state import db
        assert rows or await db.dels.find_one({"m": m.id})
    run(go())


def test_slowmode(W):
    async def go():
        w = await W()
        await said(w, ADMIN, "/slowmode 30s")
        assert w.slow == (G, 30)
        await said(w, ADMIN, "/slowmode off")
        assert w.slow == (G, None)
        await said(w, USER, "/slowmode 10s")
        assert w.slow == (G, None)
    run(go())


def test_top_members(W):
    async def go():
        w = await W()
        a, b = person(401, "Aman"), person(402, "Bilal")
        for _ in range(5):
            await w.say(a, "salaam sab ko", chat=G)
        for _ in range(2):
            await w.say(b, "kya haal", chat=G)
        await said(w, USER, "/top")
        txt = w.out[-1].text
        assert txt.index("Aman") < txt.index("Bilal") and "— 5" in txt
        await said(w, USER, "/topall")
        assert "Hamesha" in w.out[-1].text
    run(go())


def test_log_channel(W):
    async def go():
        w = await W()
        logc = -1009876
        w.chats[logc] = Obj(id=logc, title="logs", type="channel")
        await said(w, ADMIN, f"/setlog {logc}")
        assert (await gm.get_chat(G))["log_chat"] == logc
        await said(w, USER, "madarchod")
        import asyncio
        await asyncio.sleep(0.05)
        assert any(x.chat.id == logc and "warn" in (x.text or "") for x in w.out)
        await said(w, ADMIN, "/unsetlog")
        assert not (await gm.get_chat(G))["log_chat"]
    run(go())


def test_likhai_lock():
    def msg(t):
        return Obj(text=t)
    assert guard.locked(msg("加入我们的电报群 赚钱"), ["chinese"]) == "chinese"
    assert guard.locked(msg("Привет всем заработок"), ["russian"]) == "russian"
    assert guard.locked(msg("السلام عليكم ورحمة الله"), ["arabic"]) == "arabic"
    assert guard.locked(msg("hello bhai 你"), ["chinese"]) == ""              # ek do akshar se nahi
    assert guard.locked(msg("salaam bhai kaise ho"), ["chinese", "russian", "arabic"]) == ""


def test_approve_alias(W):
    async def go():
        w = await W()
        m = (await said(w, USER, "hello"))[1]
        await said(w, ADMIN, "/approve", reply_to_message=m)
        assert USER.id in (await gm.get_chat(G))["trusted"]
        await said(w, ADMIN, "/approved")
        assert str(USER.id) in w.out[-1].text
        _o, m2 = await said(w, USER, "madarchod")
        assert not deleted(w, m2)
        await said(w, ADMIN, "/unapprove", reply_to_message=m)
        assert USER.id not in (await gm.get_chat(G))["trusted"]
    run(go())


def test_panel_me_naye_button(W):
    async def go():
        w = await W()
        out, _m = await said(w, ADMIN, "/settings")
        p = out[-1]
        for sec, lbl, key in (("Suraksha", "Channel ke naam", "antichannel"), ("Night & saaf", "Command msg", "cleancmd"), ("Night & saaf", "Night mode", "night")):
            if sec not in p.text:
                await w.press(ADMIN, p, "Wapas") if "Wapas" in str([b.text for r in p.reply_markup.inline_keyboard for b in r]) else None
                await w.press(ADMIN, p, sec)
            await w.press(ADMIN, p, lbl)
            assert (await gm.get_chat(G))[key] is True
        await w.press(ADMIN, p, "Night shuru")
        assert (await gm.get_chat(G))["night_from"] == 0
    run(go())


# ───────── asli library ke hisaab se permissions (pehle galat the) ─────────
def test_mute_asli_band_aur_unmute_khulta(W):
    async def go():
        w = await W()
        m = (await said(w, USER, "hello"))[1]
        await said(w, ADMIN, "/mute", reply_to_message=m)
        p, _until = w.restricted[(G, USER.id)]
        assert p.all_perms is False                                            # khali ChatPermissions() pyrofork me kuch band nahi karta
        await said(w, ADMIN, "/unmute", reply_to_message=m)
        assert w.restricted[(G, USER.id)][0].all_perms is True
    run(go())


def test_lockdown_asli_band_aur_purani_wapas(W):
    async def go():
        w = await W()
        from pyrogram.types import ChatPermissions
        w.chats[G].permissions = ChatPermissions(can_send_messages=True, can_send_media_messages=False, can_send_polls=False,
                                                 can_add_web_page_previews=False, can_invite_users=True, can_change_info=False, can_pin_messages=False)
        await said(w, ADMIN, "/lockdown")
        assert w.perms[-1][1].all_perms is False
        await said(w, ADMIN, "/lockdown")                                       # dobara: asli wali yaad na mite
        await said(w, ADMIN, "/unlockdown")
        back = w.perms[-1][1]
        assert back.can_send_messages is True and back.can_send_media_messages is False and back.all_perms is None
    run(go())


def test_juda_channel_ka_post_crash_nahi(W):
    async def go():
        w = await W()
        ch = Obj(id=-100777, title="ASB channel")
        w.chats[G].linked_chat = ch
        await gm.set_chat(G, antichannel=True)
        u = Obj(id=0, is_bot=False, first_name="")
        await w.say(u, "naya post", chat=G, sender_chat=ch)
        assert not deleted(w, w.said[max(w.said)])
    run(go())


def test_spam_lehar_me_alert_kam(W):
    async def go():
        w = await W()
        from plugins import guard as pg
        pg.QUIET.update(chat=5, window=30, user=10)
        n = len(w.out)
        for i in range(12):
            await w.say(person(500 + i, f"S{i}"), "madarchod", chat=G)
        alerts = [x for x in w.out[n:] if x.chat.id == G]
        assert 1 <= len(alerts) <= 5
        assert all(deleted(w, m) for m in list(w.said.values())[-12:])        # delete sab ke hue
    run(go())


def test_naya_help_menu(W):
    async def go():
        w = await W()
        out = await w.say(USER, "/start", chat=USER.id)
        home = out[-1]
        assert "ASB Group Guard" in home.text
        await w.press(USER, home, "Commands")
        assert "hissa chuno" in home.text
        await w.press(USER, home, "Suraksha")
        assert "Raid" in home.text
        await w.press(USER, home, "Sab commands")
        await w.press(USER, home, "Maalik")
        assert "/gban" in home.text
        await w.press(USER, home, "Home")
        assert "ASB Group Guard" in home.text
        out = await w.say(USER, "/help", chat=G)
        gh = out[-1]
        await w.press(USER, gh, "Member")
        assert "/warn" in gh.text and "Home" not in str([b.text for r in gh.reply_markup.inline_keyboard for b in r])
    run(go())
