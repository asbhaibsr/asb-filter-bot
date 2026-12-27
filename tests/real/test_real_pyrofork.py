# Asli pyrofork 2.3.45 ke saath poora bot: ASB_STUBS=0 python -m pytest tests/real
import asyncio
import importlib.util
import os

import pytest

if os.environ.get("ASB_STUBS", "1") == "1" or importlib.util.find_spec("pyrogram") is None or "stubs" in (importlib.util.find_spec("pyrogram").origin or ""):
    pytest.skip("asli pyrofork nahi (ASB_STUBS=0 ke saath chalao)", allow_module_level=True)

from pyrogram import enums, types  # noqa: E402

import config  # noqa: E402
from core import gm  # noqa: E402
from tests.real.harness import make  # noqa: E402

G = config.GROUP_ID
ADMIN = types.User(id=201, first_name="Rahul", username="rahul_admin")
USER = types.User(id=301, first_name="Ali")
OWNER = types.User(id=config.OWNER_ID, first_name="Asad", username="asbhaibsr")


def run(c):
    return asyncio.run(c)


async def setup():
    c = await make()
    c.members[(G, ADMIN.id)] = enums.ChatMemberStatus.ADMINISTRATOR
    return c


def test_saare_handler_load():
    async def go():
        c = await setup()
        assert sum(len(v) for v in c.dispatcher.groups.values()) >= 80
    run(go())


def test_gaali_warning_aur_asli_mute():
    async def go():
        c = await setup()
        await gm.set_chat(G, warn_limit=2)
        m, out = await c.say(G, USER, "tu madarchod hai")
        assert (G, m.id) in c.deleted and out and "1/2" in (out[-1].text or "")
        m, out = await c.say(G, USER, "bhosdike")
        rights = c.last_rights()
        assert rights is not None and rights.send_messages is True and rights.send_media is True     # sach me band (pehle nahi hota tha)
        assert rights.until_date > 0
    run(go())


def test_unmute_asli_khulta():
    async def go():
        c = await setup()
        m = c.user_msg(G, USER, "hi")
        await c.say(G, ADMIN, "/mute", reply_to_message=m)
        assert c.last_rights().send_messages is True
        await c.say(G, ADMIN, "/unmute", reply_to_message=m)
        r = c.last_rights()
        assert r.send_messages is False and r.send_media is False and r.send_plain is None
    run(go())


def test_lockdown_asli_band_aur_khule():
    async def go():
        c = await setup()
        await c.say(G, ADMIN, "/lockdown")
        r = c.last_rights()
        assert type(c.raw_calls[-1]).__name__ == "EditChatDefaultBannedRights" and r.send_messages is True and r.invite_users is True
        await c.say(G, ADMIN, "/unlockdown")
        r = c.last_rights()
        assert r.send_plain is False and r.send_photos is False and r.change_info is True and r.pin_messages is True   # wapas: likh sakte, info / pin nahi
    run(go())


def test_settings_panel_asli_button():
    async def go():
        c = await setup()
        _m, out = await c.say(G, ADMIN, "/settings")
        p = out[-1]
        assert isinstance(p.reply_markup, types.InlineKeyboardMarkup)
        await c.press(ADMIN, p, "Suraksha")
        await c.press(ADMIN, p, "Har link band")
        assert (await gm.get_chat(G))["antilink"] is True
        await c.press(ADMIN, p, "Wapas")
        await c.press(USER, p, "Saza")
        assert any("admin" in a.lower() for a in c.answers)
    run(go())


def test_start_help_private():
    async def go():
        c = await setup()
        _m, out = await c.say(USER.id, USER, "/start")
        home = out[-1]
        assert "ASB Group Guard" in home.text
        await c.press(USER, home, "Commands")
        await c.press(USER, home, "Suraksha")
        assert "Raid" in c.edited[-1][2]
    run(go())


def test_captcha_asli():
    async def go():
        c = await setup()
        await gm.set_chat(G, captcha=True)
        new = types.User(id=555, first_name="Naya")
        svc = c.user_msg(G, new, None, new_chat_members=[new], service=enums.MessageServiceType.NEW_CHAT_MEMBERS)
        await c.feed(svc)
        assert c.last_rights().send_messages is True                              # pehle rok
        cap = next(m for m in c.sent if m.reply_markup and "insaan" in (m.text or ""))
        row = await gm.captcha_get(G, 555)
        await c.press(new, cap, str(row["ans"]))
        assert c.last_rights().send_messages is False                             # pass: rok hati
    run(go())


def test_channel_post_crash_nahi_aur_antichannel():
    async def go():
        c = await setup()
        await gm.set_chat(G, antichannel=True)
        ch = types.Chat(id=-100777, type=enums.ChatType.CHANNEL, title="Spam ch")
        m, _ = await c.say(G, None, "buy now", sender_chat=ch)
        assert (G, m.id) in c.deleted and (G, -100777) in c.banned
        anon = types.Chat(id=G, type=enums.ChatType.SUPERGROUP, title="ASB Group")
        m2, _ = await c.say(G, None, "admin ki baat", sender_chat=anon)
        assert (G, m2.id) not in c.deleted
    run(go())


def test_photo_asli_model_saaf():
    async def go():
        c = await setup()
        from PIL import Image
        img = Image.new("RGB", (320, 240), (90, 150, 230))
        b = io.BytesIO()
        img.save(b, "JPEG")
        c.files["PH1"] = b.getvalue()
        ph = types.Photo(file_id="PH1", file_unique_id="UPH1", width=320, height=240, file_size=len(b.getvalue()), date=None,
                         thumbs=[types.Thumbnail(file_id="PH1", file_unique_id="t", width=320, height=240, file_size=1)])
        m, _ = await c.say(G, USER, None, photo=ph)
        assert (G, m.id) not in c.deleted
        from core import nsfw
        assert nsfw.STATS["frames"] >= 1 or not nsfw.available()
    run(go())


def test_gban_owner_private():
    async def go():
        c = await setup()
        await c.say(OWNER.id, OWNER, "/gban 777 spam")
        assert (G, 777) in c.banned and await gm.is_gbanned(777)
        bad = types.User(id=777, first_name="S")
        m, _ = await c.say(G, bad, "hello")
        assert (G, m.id) in c.deleted
    run(go())


def test_night_mode_asli():
    async def go():
        import datetime
        from core import jobs
        c = await setup()
        await c.say(G, ADMIN, "/nightmode 22 6")
        await jobs.night_mode(c, datetime.datetime(2026, 12, 27, 23, 0, tzinfo=jobs.IST))
        assert c.last_rights().send_messages is True and (await gm.get_chat(G))["lockdown"]
    run(go())


def test_top_aur_report_aur_stats():
    async def go():
        c = await setup()
        for _ in range(3):
            await c.say(G, USER, "salaam")
        _m, out = await c.say(G, USER, "/top")
        assert "Ali" in out[-1].text
        _m, out = await c.say(G, ADMIN, "/stats")
        assert "Gaali" in out[-1].text
        rep = c.user_msg(G, USER, "kuch")
        _m, out = await c.say(G, types.User(id=302, first_name="B"), "/report", reply_to_message=rep)
        assert any("Report" in (x.text or "") for x in c.sent)
    run(go())


import io  # noqa: E402


GROUP_CMDS = ["/settings", "/help", "/rules", "/setrules Gaali mat do", "/rules", "/warns", "/warnings", "/stats", "/top", "/topall", "/reports",
              "/locks", "/lock sticker", "/unlock sticker", "/lock chinese", "/addword kutta", "/words", "/delword kutta", "/allowword chod",
              "/blacklist", "/approved", "/disable report", "/disabled", "/enable report", "/slowmode 30s", "/slowmode off", "/nightmode",
              "/nightmode on", "/nightmode off", "/setlog", "/setwelcome Salam {mention}", "/resetwelcome", "/welcome on", "/goodbye on",
              "/cleanservice on", "/lang en", "/lang hi", "/save rule1 Pehla niyam", "/get rule1", "/notes", "/clear rule1", "/filter hello Wa alaikum",
              "/filters", "/stop hello", "/announce 6h Salam sab ko", "/announcements", "/stopannounce 1", "/backup", "/id", "/adminlist",
              "/setwarnlimit 4", "/warnmode ban", "/warnmode mute", "/lockdown 10m", "/unlockdown", "/blocked", "/admin", "/report", "/kickme"]
REPLY_CMDS = ["/warn spam", "/unwarn", "/dwarn", "/resetwarns", "/mute", "/tmute 10m", "/unmute", "/ban", "/tban 1h", "/unban", "/sban", "/kick",
              "/approve", "/unapprove", "/trust", "/untrust", "/promote", "/demote", "/pin", "/unpin", "/del", "/info", "/id", "/scan",
              "/blockmedia", "/unblockmedia", "/report", "/purge"]
OWNER_CMDS = ["/start", "/help", "/asb", "/admin", "/stats", "/groups", "/check", "/logs", "/gbans", "/linksmode", "/links", "/broadcast"]


def test_har_command_bina_crash():
    """Asli pyrofork: har command chalao. Koi bhi handler crash kare to test fail."""
    async def go():
        c = await setup()
        c.members[(G, USER.id)] = enums.ChatMemberStatus.MEMBER
        bad = []
        for text in GROUP_CMDS:
            try:
                await c.say(G, ADMIN, text)
            except Exception as e:
                bad.append(f"{text}: {type(e).__name__}: {e}")
        for text in REPLY_CMDS:
            target = c.user_msg(G, USER, "kuch bhi")
            try:
                await c.say(G, ADMIN, text, reply_to_message=target)
            except Exception as e:
                bad.append(f"{text} (reply): {type(e).__name__}: {e}")
        for text in OWNER_CMDS:
            try:
                await c.say(OWNER.id, OWNER, text)
            except Exception as e:
                bad.append(f"{text} (owner): {type(e).__name__}: {e}")
        for text in ["/start", "/help", "/asb", "hello bot"]:
            try:
                await c.say(USER.id, USER, text)
            except Exception as e:
                bad.append(f"{text} (user pm): {type(e).__name__}: {e}")
        assert not bad, "\n".join(bad)
    run(go())


def test_har_button_bina_crash():
    """Panel, help aur dashboard ke har button ko dabao (asli CallbackQuery)."""
    async def go():
        c = await setup()
        bad = []
        seen = set()

        async def walk(user, msg, depth=0):
            if depth > 3 or not msg.reply_markup:
                return
            for row in list(msg.reply_markup.inline_keyboard):
                for b in row:
                    if b.url or not b.callback_data or b.callback_data in seen or b.callback_data in ("sx", "x") or b.callback_data.startswith(("sl|", "bc|", "a|restart")):
                        continue
                    seen.add(b.callback_data)
                    snap = (msg.text, msg.reply_markup)
                    try:
                        await c.press(user, msg, b.text)
                    except Exception as e:
                        bad.append(f"{b.text} [{b.callback_data}]: {type(e).__name__}: {e}")
                        continue
                    await walk(user, msg, depth + 1)
                    msg.text, msg.reply_markup = snap
        _m, out = await c.say(G, ADMIN, "/settings")
        await walk(ADMIN, out[-1])
        _m, out = await c.say(USER.id, USER, "/start")
        await walk(USER, out[-1])
        _m, out = await c.say(OWNER.id, OWNER, "/admin")
        if out:
            await walk(OWNER, out[-1])
        assert len(seen) > 40, len(seen)
        assert not bad, "\n".join(bad)
    run(go())
