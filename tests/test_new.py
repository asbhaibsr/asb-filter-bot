import asyncio

import aiohttp
from pyrogram import enums

import config
from core import indexer, jobs, logs, results, rush, stream
from core.state import DEFAULTS, S, bot, db
from tests import world
from tests.test_bot import ALI, G, MEMBER, OWNER, fill, quick, run, texts  # noqa: F401
from tests.world import person

ME = person(world.World.me, "Bot", bot=True)
CH = config.FILE_CHANNEL


def labels(m):
    return [b.text for r in m.reply_markup.inline_keyboard for b in r]


async def settle(n=600):
    for _ in range(n):
        await asyncio.sleep(0)


def test_admin_baad_me_banaya():
    """Asli shikayat: bot pehle chala, admin baad me bana → sirf 1 file, galat join link, button gayab."""
    async def go(w):
        for i in range(1, 31):
            w.post(i, f"ASB Film {i} 2026 Hindi 720p.mkv", 10**9 + i)
        w.members.clear()                                                # abhi kahin admin nahi
        w.dead.add(G)
        bot.join_link = bot.group_link = ""
        await jobs.on_start(w)
        assert bot.bad and len(await db.newest(100)) == 0
        await w.new_post(31, "ASB Film 31 2026 Hindi 720p.mkv", 10**9 + 31)
        assert len(await db.newest(100)) == 1                            # bas yahi 1 dikhti thi
        for cid in (config.LOG_CHANNEL, config.AUTH_CHANNEL, G):
            w.members[(cid, w.me)] = enums.ChatMemberStatus.ADMINISTRATOR
        w.dead.clear()
        await w.member(CH, ME, None, "ADMINISTRATOR", by=OWNER)          # admin banate hi
        await settle()
        assert len(await db.newest(100)) == 31 and not bot.bad
        assert bot.join_link.startswith("https://t.me/+inv") and bot.group_link.startswith("https://t.me/+inv")
        t = texts(m for m in w.out if m.chat.id == config.OWNER_ID)
        assert "Sab jud gaya" in t and "poora padh liya" in t and "Files: <b>31</b>" in t
        # update na bhi aaye to har 90 sec khud jaanch hoti hai
        n = len(w.out)
        await jobs.heal(w)
        assert len(w.out) == n                                           # sab theek ho to chup
    run(go)


def test_index_command():
    async def go(w):
        for i in (1, 2, 30000):                                          # beech me 30,000 message delete
            w.post(i, f"ASB Film {i} 2026.mkv", 10**9 + i)
        await w.say(OWNER, "/index")
        await settle()
        assert "Ho gaya" in w.out[0].text and "Files mili: <b>3</b>" in w.out[0].text
        # naya channel: 5 tarah se
        w.chats[-1009] = world.Obj(id=-1009, title="Purana Channel", type=enums.ChatType.CHANNEL, username="purana_ch")
        for i in range(1, 6):
            w.post(i, f"Safar S01E0{i} Hindi 480p.mkv", 2 * 10**8 + i, chat=-1009)
        k = (await w.say(OWNER, "/index @purana_ch"))[0]
        await settle()
        assert "nahi khula" in k.text and "admin" in k.text and -1009 not in S["channels"]
        w.members[(-1009, w.me)] = enums.ChatMemberStatus.ADMINISTRATOR
        k = (await w.say(OWNER, "/index @purana_ch"))[0]
        await settle()
        assert "Files mili: <b>5</b>" in k.text and S["channels"] == [CH, -1009]
        # dono channel ki files ek hi search me, aur file apne hi channel se jati hai
        await S.put("testme", False)
        r = (await w.say(OWNER, "safar season 1"))[0]
        got = await w.press(OWNER, r, "S01E03")
        assert [m for m in got if m.document][0].document.file_id == "F:3"
        assert "samajh" in texts(await w.say(OWNER, "/index kuch bhi")) or "Aise likho" in w.out[-1].text
        # channel hatao
        ch = (await w.say(OWNER, "/channels"))[0]
        assert "Purana Channel" in ch.text and "5 files" in ch.text
        await w.press(OWNER, ch, "Purana Channel hatao")
        await w.press(OWNER, ch, "Haan, hatao")
        assert S["channels"] == [CH] and not (await db.search(__import__("core.text", fromlist=["x"]).parse_query("safar")))[0]
    run(go)


def test_parse_channel():
    p = indexer.parse_channel
    assert p("-1001234567890") == (-1001234567890, 0) and p("@abcd") == ("abcd", 0) and p("https://t.me/c/123456789/55") == (-100123456789, 55)
    assert p("https://t.me/c/123456789/7/55") == (-100123456789, 55) and p("t.me/asbhai_bsr/99") == ("asbhai_bsr", 99) and p("t.me/asbhai_bsr") == ("asbhai_bsr", 0) and p("hello") == (None, 0)


def test_forward_and_upload():
    async def go(w):
        await fill(w)
        src = world.Obj(id=-1010, title="Mera Channel", type=enums.ChatType.CHANNEL)
        w.chats[-1010] = src
        w.members[(-1010, w.me)] = enums.ChatMemberStatus.ADMINISTRATOR
        for i in (5, 6):
            w.post(i, f"Dosti {i} 2026.mkv", 5 * 10**8 + i, chat=-1010)
        k = (await w.say(OWNER, "kuch", forward_from_chat=src, forward_from_message_id=6))[-1]
        assert "Mera Channel" in k.text and "kya karun" in k.text
        await w.press(OWNER, k, "saari files padho")
        await settle()
        assert "Files mili: <b>2</b>" in k.text and -1010 in S["channels"]
        # aam user ka forward kuch nahi karta
        assert not any("kya karun" in (m.text or "") for m in await w.say(ALI, "x", forward_from_chat=src))
        # seedhi file bheji → channel me jaye aur link mile
        doc = world.Obj(file_id="U:1", file_name="Nayi Kahani 2026 Hindi.mkv", file_size=7 * 10**8, mime_type="video/x-matroska")
        k = (await w.say(OWNER, None, document=doc))[-1]
        assert "channel me daal di" in k.text and "?start=f_" in k.text
        link = k.text.split("<code>")[1].split("<")[0].split("start=")[1]
        assert [m for m in await w.say(OWNER, "/start " + link) if m.document]
        # bot ko anjaan channel me admin banaya
        w.chats[-1011] = world.Obj(id=-1011, title="Teesra", type=enums.ChatType.CHANNEL)
        k = (await w.member(-1011, ME, None, "ADMINISTRATOR", by=OWNER))[-1]
        await w.press(OWNER, k, "join karao")
        assert S["join_ch"] == -1011
    run(go)


def test_join_ke_baad_file_khud():
    async def go(w):
        await fill(w)
        await S.put("shortlink", False)
        r = (await w.say(ALI, "jawan", chat=G))[0]
        ask = (await w.press(ALI, r, "1080p"))[-1]
        got = await w.member(config.AUTH_CHANNEL, ALI, None, "MEMBER")
        assert [m for m in got if m.document] and (111, ask.id) in w.gone
        n = len(w.out)
        await w.press(ALI, ask, "Join kar liya")                          # button bhi daba diya: dobara nahi
        assert len(w.out) == n and "aa chuki" in w.answers[-1]
        # channel chhoda → phir join maange
        await w.member(config.AUTH_CHANNEL, ALI, "MEMBER", None)
        assert "channel join" in texts(await w.press(ALI, r, "1080p")).lower()
        # request wala + khud accept
        await S.put("join_req", True), await S.put("approve", True)
        b2 = person(222, "Bob")
        await w.press(b2, r, "1080p")
        n = len(w.out)
        await w._run("join", world.Obj(chat=w.chats[config.AUTH_CHANNEL], from_user=b2))
        assert [m for m in w.out[n:] if m.document] and w.approved == [222]
    run(go)


def test_looks():
    async def go(w):
        await fill(w)
        await S.put("rstyle", "list")
        r = (await w.say(person(1), "mirzapur", chat=G))[0]
        assert r.text.count("?start=f_") == 10 and "<b>10.</b>" in r.text and "page 1/3" in r.text and len(r.text) < 4096
        assert not any("480p" in x for x in labels(r))
        await S.put("rstyle", "number")
        r = (await w.say(person(2), "mirzapur", chat=G))[0]
        assert labels(r)[:10] == [str(i) for i in range(1, 11)] and "<b>1.</b>" in r.text
        await w.press(person(2), r, "Agla")
        assert labels(r)[0] == "11"
        await S.put("rstyle", "button")
        # ek jaise naam: pehle kaunsi
        r = (await w.say(person(3), "pushpa", chat=G))[0]
        assert "🔎 <b>pushpa</b>" in r.text and "🎬 Kaunsi" in labels(r)
        await w.press(person(3), r, "Kaunsi")
        await w.press(person(3), r, "Pushpa The Rise")
        assert "1 file" in r.text and "(2021)" in r.text
        for k in ("card", "fbtn", "sendall", "timing", "padbtn"):
            await S.put(k, False)
        r = (await w.say(person(4), "mirzapur", chat=G))[0]
        assert "sec" not in r.text and "🗣" not in r.text and not any(x in " ".join(labels(r)) for x in ("Season", "Sab ", "Bina link"))
        # admin me namoona dikhta hai
        await w.say(OWNER, "/look")
        await w.press(OWNER, w.out[-1], "List")
        assert S["rstyle"] == "list" and "start=f_" in w.out[-1].text
    run(go)


def test_mila_nahi():
    async def go(w):
        await fill(w)
        r = (await w.say(person(1), "pushpa ka badla", chat=G))[0]        # ek shabd samajh aaya → wahi dikhao
        assert "pushpa" in r.text and "3 file" in r.text and "ki jagah ye mila" in r.text
        await S.put("spell", True)
        q = __import__("core.text", fromlist=["x"]).parse_query("jawan 7")
        assert "jawan" in await db.similar(q)
        r = (await w.say(person(2), "qwertyy zzz", chat=G))[0]
        assert "nahi mila" in r.text and any("Request" in x for x in labels(r))
        s = await results.nothing(q, "jawan 7")
        k = await w.send_message(G, s[0], reply_markup=s[1])
        await w.press(person(3), k, "Jawan")
        assert "1 file" in k.text
        # 3 shabd me 1 faltu
        r = (await w.say(person(4), "pushpa rule jawan", chat=G))[0]
        assert "Pushpa 2 The Rule" in r.text
        await S.put("reqon", False)
        r = (await w.say(person(5), "qwertyy zzz", chat=G))[0]
        assert not any("equest" in x for x in labels(r))
    run(go)


def test_bheed_ki_line():
    async def flow(w):
        await fill(w)
        rush.line.limit = 1
        rush.line.window = 0
        await w.say(person(1), "jawan", chat=G)
        rush.line.window = 60
        rush.line.sent[G].append(__import__("time").monotonic())
        t = asyncio.ensure_future(w.say(person(2), "pushpa", chat=G))
        await settle(50)
        assert w.reacts and w.reacts[0][2] == "👀" and not t.done()
        rush.line.sent[G].clear()
        await settle(50)
        assert t.done() and any("ushpa" in (m.text or "") for m in w.out[-1:])
    run(flow)


def test_line_order():
    async def go():
        ln = rush.Line(limit=2, window=0.6)
        got = []

        async def one(name, vip):
            if await ln.enter(1, vip, 5):
                got.append(name)
        await one("a", False)
        await one("b", False)
        t = [asyncio.ensure_future(one("c", False))]
        await asyncio.sleep(0.02)
        t.append(asyncio.ensure_future(one("vip", True)))
        await asyncio.gather(*t)
        assert got == ["a", "b", "vip", "c"]
    asyncio.new_event_loop().run_until_complete(go())


def test_rang():
    async def go(w):
        await fill(w)
        await w.say(OWNER, "/look")
        look = w.out[-1]
        aiohttp.RESPONSES["fn"] = lambda url, p: {"ok": False, "description": "Bad Request: x"}
        await w.press(OWNER, look, "Rang wale")
        assert "nahi ja paye" in w.out[-1].text and not S["color"]
        sent = []

        def tg(url, p):
            assert url.startswith("https://api.telegram.org/bot")
            sent.append((url.rsplit("/", 1)[1], p))
            return {"ok": True, "result": {"message_id": 5000 + len(sent)}}
        aiohttp.RESPONSES["fn"] = tg
        await w.press(OWNER, look, "Rang wale")
        kb = sent[-1][1]["reply_markup"]["inline_keyboard"]
        assert kb[0][0]["style"] == "success" and {b.get("style") for b in kb[1]} == {"primary", "danger"}
        q = world.Msg(id=5001, chat=w._chat(OWNER.id), _w=w, text="x", reply_markup=None)
        from core.ui import b as B
        from core.ui import kb as K
        q.reply_markup = K([B("haan", "color|on")])
        await w.press(OWNER, q, "haan")
        assert S["color"] is True
        await w.say(person(1), "pushpa", chat=G)
        m, p = sent[-1]
        assert m == "sendMessage" and p["chat_id"] == G and p["reply_parameters"]["message_id"] and p["reply_markup"]["inline_keyboard"][0][0]["style"] == "primary"
        assert any(d["c"] == G and d["m"] == [5000 + len(sent)] for d in db.dels.d.values())    # ye bhi baad me delete hoga
        # Bot API band ho jaye → aam tareeke se chala jaye
        aiohttp.RESPONSES["fn"] = lambda url, p: OSError("net")
        assert "3 file" in (await w.say(person(2), "pushpa", chat=G))[0].text
        assert not any("123:test" in x for x in logs.LINES)
    run(go)


def test_top_new_inline():
    async def go(w):
        await fill(w)
        await S.put("shortlink", False)
        w.members[(config.AUTH_CHANNEL, 111)] = MEMBER
        assert "abhi kisi ne" in texts(await w.say(ALI, "/top"))
        r = (await w.say(ALI, "jawan", chat=G))[0]
        await w.press(ALI, r, "1080p")
        t = (await w.say(person(5), "/top", chat=G))[0]
        assert "Is hafte" in t.text and "1 file" in t.text and "Jawan" in labels(t)[0]
        n = (await w.say(ALI, "/new"))[0]
        assert "Nayi files" in n.text and "page 1/4" in n.text
        await w.press(ALI, n, "Agla")
        assert "page 2/4" in n.text
        got = await w.ask_inline(person(9), "pushpa")
        assert len(got["rows"]) == 3 and "start=f_" in got["rows"][0].reply_markup.inline_keyboard[0][0].url
        assert (await w.ask_inline(person(9), "zzzz"))["switch_pm_parameter"] == "home"
        await S.put("inline", False), await S.put("trend", False)
        assert (await w.ask_inline(person(9), "pushpa"))["rows"] == [] and "band hai" in texts(await w.say(ALI, "/new"))
    run(go)


def test_owner_commands():
    async def go(w):
        await fill(w)
        await jobs.set_commands(w)
        by = dict(w.cmds)
        assert "admin" not in by["BotCommandScopeAllPrivateChats"] and {"admin", "index", "logs", "start"} <= set(by["BotCommandScopeChat"]) and "index" not in by["BotCommandScopeAllGroupChats"]
        # har likha hua command asli me jawab deta hai
        for c in by["BotCommandScopeChat"]:
            if c in ("restart", "index"):
                continue
            assert await w.say(OWNER, "/" + c), c
        for c in by["BotCommandScopeAllPrivateChats"]:
            assert await w.say(person(70), "/" + c), c
        for c in by["BotCommandScopeAllGroupChats"]:
            assert await w.say(person(71), "/" + c, chat=G), c
        # aam user maalik ke command nahi chala sakta
        for c in ("index", "stats", "addpremium 5 5", "ban 5", "shortlink off", "logs", "delfile jawan", "broadcast", "restart", "channels"):
            assert await w.say(ALI, "/" + c) == [], c
        assert S["shortlink"] is True
        await w.say(OWNER, "/addpremium 4444 30")
        from core.state import premium
        assert premium(await db.user(4444))
        await w.say(OWNER, "/removepremium 4444"), await w.say(OWNER, "/ban 4444")
        u = await db.user(4444)
        assert not premium(u) and u["ban"]
        await w.say(OWNER, "/unban 4444")
        assert not (await db.user(4444))["ban"]
        await w.say(OWNER, "/shortlink off")
        assert S["shortlink"] is False
        await w.say(OWNER, "/shortlink up.asbrewards.online NEWKEY12345")
        assert S["shortlink"] is True and S["sl_api"] == "NEWKEY12345" and "NEWKEY12345" not in w.out[-1].text
        d = (await w.say(OWNER, "/delfile jawan"))[0]
        await w.press(OWNER, d, "Jawan")
        assert not (await db.search(__import__("core.text", fromlist=["x"]).parse_query("jawan")))[0]
        k = (await w.say(OWNER, "/broadcast", reply_to_message=await w.send_message(OWNER.id, "Eid Mubarak")))[-1]
        assert "sabko bhej dun" in k.text
    run(go)


def test_aam_user_ban_kar_test():
    async def go(w):
        await fill(w)
        r = (await w.say(OWNER, "jawan", chat=G))[0]
        assert [m for m in await w.press(OWNER, r, "1080p") if m.document]       # maalik ko seedhi
        await w.say(OWNER, "/admin")
        a = w.out[-1]
        await w.press(OWNER, a, "On / Off")
        await w.press(OWNER, a, "Aam user test")
        assert "channel join" in texts(await w.press(OWNER, r, "1080p")).lower()
        w.members[(config.AUTH_CHANNEL, OWNER.id)] = MEMBER
        assert "ek link baaki" in texts(await w.press(OWNER, r, "1080p"))
        assert (await w.say(OWNER, "/admin"))[0]                                 # admin panel phir bhi khulta hai
        await S.put("tut", "https://youtu.be/x")
        assert any("Video dekho" in x for x in labels((await w.press(OWNER, r, "1080p"))[-1]))
    run(go)


def test_stream_ginti():
    async def go(w):
        m = stream.meter
        m.add(81 * 1024**3)
        await jobs.bandwidth(w)
        await jobs.bandwidth(w)
        assert sum("80 GB" in (x.text or "") for x in w.out) == 1 and not m.full(True)
        m.add(15 * 1024**3)
        await jobs.bandwidth(w)
        assert m.full(True) and not m.full(False) and any("95 GB" in (x.text or "") for x in w.out)
        m.__init__()                                                              # restart
        await m.sync(db)
        assert m.used == 96 * 1024**3
    run(go)


def test_logs_me_token_nahi():
    import logging
    logs.start()
    logging.getLogger("x").warning("galti %s aur mongodb+srv://u:p@h/x aur 1234567890:AAabcdefghijklmnopqrstuvwxyz0123456789", config.BOT_TOKEN)
    assert logs.LINES and all(x not in logs.LINES[-1] for x in (config.BOT_TOKEN, "u:p@h", "AAabcdef"))


def test_settings_ka_har_button():
    """Admin ka har on/off kaam kare aur save ho."""
    async def go(w):
        await fill(w)
        for page in ("set", "look", "prem", "short", "join"):
            from plugins import admin
            t, k = await admin.PAGES[page]()
            m = await w.send_message(OWNER.id, t, reply_markup=k)
            for b in [b for r in k.inline_keyboard for b in r if (b.callback_data or "").startswith("t|")]:
                key = b.callback_data.split("|")[1]
                was = S[key]
                assert isinstance(DEFAULTS[key], bool)
                await w.press(OWNER, m, b.text)
                assert S[key] is not was
                await S.load()
                assert S[key] is not was, key
                await S.put(key, was)
                m = await w.send_message(OWNER.id, t, reply_markup=k)
    run(go)
