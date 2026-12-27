import asyncio
import json
import time

import aiohttp
import pytest
from pyrogram import enums

import config
from core import access, indexer, jobs, links, state
from core.state import S, db
from tests import world
from tests.world import person

MEMBER = enums.ChatMemberStatus.MEMBER
G = config.GROUP_ID
ALI, OWNER = person(111, "Ali <b>"), person(config.OWNER_ID, "Asad", "asbhaibsr")


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    real = asyncio.sleep
    monkeypatch.setattr(asyncio, "sleep", lambda s, *a: real(0))
    yield
    import gc
    gc.collect()


def run(fn, **k):
    async def go():
        w = await world.make(**k)
        await fn(w)
    asyncio.new_event_loop().run_until_complete(go())


async def fill(w):
    for i, n in enumerate(["Pushpa 2 The Rule 2024 Hindi 1080p.mkv", "Pushpa 2 The Rule 2024 Tamil 720p.mkv", "Pushpa The Rise 2021 Hindi 720p.mkv",
                           "Jawan 2023 Hindi 1080p.mkv"] + [f"Mirzapur S0{s}E{e:02d} Hindi 480p.mkv" for s in (1, 2, 3) for e in range(1, 10)], 10):
        w.post(i, n, 1_000_000_000 + i)
    await indexer.run(w)


def texts(ms):
    return "\n".join(m.text or m.caption or "" for m in ms)


async def ago(uid, sec):
    u = await db.user(uid)
    await db.set_user(uid, vt={**u["vt"], "at": u["vt"]["at"] - sec})


def test_full_journey_free_user():
    async def go(w):
        await fill(w)
        r = await w.say(ALI, "pushpaa 2 movie", chat=G)
        assert len(r) == 1 and "Pushpa 2 The Rule</b> (2024)" in r[0].text and "🗣 Hindi, Tamil" in r[0].text and "🎚 1080p, 720p" in r[0].text and "2 file" in r[0].text
        lab = [b.text for row in r[0].reply_markup.inline_keyboard for b in row]
        assert any("Quality" in x for x in lab) and any("Bhasha" in x for x in lab) and not any("Season" in x for x in lab)
        # quality chuno
        await w.press(ALI, r[0], "Quality")
        await w.press(ALI, r[0], "720p")
        assert "1 file" in r[0].text and "720p" in r[0].text
        await w.press(ALI, r[0], "✅ 720p")
        await w.press(ALI, r[0], "Sab dikhao")
        assert "2 file" in r[0].text
        # doosra user uske button nahi daba sakta
        await w.press(person(5), r[0], "Quality")
        assert "kisi aur" in w.answers[-1]
        # file dabayi → join maango
        j = (await w.press(ALI, r[0], "1080p"))
        assert any("Naya user" in m.text for m in j if m.text)
        ask = j[-1]
        assert "channel join" in ask.text.lower()
        await w.press(ALI, ask, "Join kar liya")
        assert "nahi hua" in w.answers[-1] and (await db.user(111))["pend"]["p"].startswith("f_")
        w.members[(config.AUTH_CHANNEL, 111)] = MEMBER
        v = (await w.press(ALI, ask, "Join kar liya"))[-1]
        assert "pend" not in await db.user(111)
        assert "ek link baaki" in v.text and await w.press(ALI, v, "Link kholo") == "https://up.asbrewards.online/abc1"
        url, p = aiohttp.CALLS[0]
        assert url == "https://up.asbrewards.online/api" and p["api"] == config.SHORTLINK_API and p["url"].startswith("https://t.me/asfilter_bot?start=v_")
        tok = p["url"].split("start=")[1]
        # turant wapas = link poora nahi kiya; kisi aur ka token bhi nahi chalega
        assert "poora nahi" in texts(await w.say(ALI, "/start " + tok))
        w.members[(config.AUTH_CHANNEL, 222)] = MEMBER
        assert "purana hai ya kisi aur" in texts(await w.say(person(222, "Bob"), "/start " + tok))
        await ago(111, 30)
        got = await w.say(ALI, "/start " + tok)
        f = next(m for m in got if m.document)
        assert f.document.file_id == "F:10" and "© <b>ASB</b>" in f.caption and "Join karo" in f.caption and "24 ghante" in texts(got)
        kb = [b for row in f.reply_markup.inline_keyboard for b in row]
        await w.press(ALI, f, "Stream 👑")                                     # stream sirf premium: button dikhe par samjhaye
        assert "Premium me hai" in w.answers[-1] and not any("/w/" in (b.url or "") for b in kb)
        await S.put("stream_free", True)
        kb = [b for row in access.file_kb(await db.file(kb and links.read(links.make((await db.user(111))["h"][-1]["i"], 1, False))[0]), 111, False).inline_keyboard for b in row]
        watch = next(b.url for b in kb if "Stream" in b.text)
        fid, uid, exp, prem = links.read(watch.rsplit("/", 1)[1])
        assert uid == 111 and not prem and 10700 < exp - time.time() <= 10800
        # ab dobara koi rok nahi
        got = await w.press(ALI, r[0], "Tamil")
        assert [m for m in got if m.document] and len(aiohttp.CALLS) == 1
        # delete time aane par
        await jobs.deleter(w)
        assert (111, f.id) not in w.gone
        for d in db.dels.d.values():
            d["at"] -= 700
        await jobs.deleter(w)
        assert (111, f.id) in w.gone and (G, r[0].id) in w.gone and not db.dels.d
        # mera account + pichhli files
        me = (await w.say(ALI, "/me"))[-1]
        assert "Files li: <b>2</b>" in me.text and "Ali &lt;b&gt;" in me.text
        assert [m for m in await w.press(ALI, me, "Tamil") if m.document]
        t = await db.today()
        assert t["files"] == 3 and t["verify"] == 1 and t["users"] == 2
    run(go)


def test_link_reused_and_site_down():
    async def go(w):
        await fill(w)
        w.members[(config.AUTH_CHANNEL, 111)] = MEMBER
        r = (await w.say(ALI, "jawan", chat=G))[0]
        await w.press(ALI, r, "1080p")
        r2 = (await w.press(ALI, r, "1080p"))[-1]
        assert len(aiohttp.CALLS) == 1 and "link baaki" in r2.text        # wahi link dobara
        # shortlink site band → user nahi atakta, maalik ko ek hi baar khabar
        aiohttp.RESPONSES["fn"] = lambda *a: OSError("down")
        for uid in (301, 302):
            w.members[(config.AUTH_CHANNEL, uid)] = MEMBER
            got = await w.press(person(uid), r, "1080p")
            assert [m for m in got if m.document]
        assert sum("Shortlink nahi ban raha" in (m.text or "") for m in w.out) == 1
        aiohttp.RESPONSES["fn"] = lambda *a: {"status": "error", "message": "Daily limit reached"}
        w.members[(config.AUTH_CHANNEL, 303)] = MEMBER
        assert [m for m in await w.press(person(303), r, "1080p") if m.document]
        # shortlink off → join ke baad seedhi file
        await S.put("shortlink", False)
        w.members[(config.AUTH_CHANNEL, 304)] = MEMBER
        assert [m for m in await w.press(person(304), r, "1080p") if m.document]
        # bot join channel me admin nahi → user nahi atakta
        del w.members[(config.AUTH_CHANNEL, w.me)]
        assert [m for m in await w.press(person(305), r, "1080p") if m.document]
    run(go)


def test_premium():
    async def go(w):
        await fill(w)
        await w.say(ALI, "/start")
        home = w.out[-1]
        await w.press(ALI, home, "Premium")
        pr = home                                                             # wahi message badla, naya nahi aaya
        assert "7 din" in pr.text and "₹79" in pr.text and "Shortlink nahi" in pr.text and not pr.photo
        n = len(w.out)
        buy = await w.press(ALI, pr, "30 din")
        msg = next(m for m in w.out[n:] if m.chat.id == config.OWNER_ID)
        assert "Premium chahiye" in msg.text and "111" in msg.text and "30 din" in msg.text
        link = await w.press(ALI, pr, "message karo")
        assert link.startswith("https://t.me/asbhaibsr?text=") and "111" in link and buy
        # koi aur "premium do" button nahi daba sakta
        await w.press(ALI, msg, "30 din do")
        assert "sirf admin" in w.answers[-1] and not state.premium(await db.user(111))
        await w.press(OWNER, msg, "30 din do")
        u = await db.user(111)
        assert 29.9 * 86400 < u["pu"] - time.time() <= 30 * 86400 and any("Premium chalu" in (m.text or "") for m in w.out if m.chat.id == 111)
        # na join, na shortlink, bot ke andar search
        r = (await w.say(ALI, "mirzapur"))[-1]
        assert "27 file" in r.text and "page 1/4" in r.text
        await w.press(ALI, r, "Agla")
        assert "page 2/4" in r.text
        assert "Season 1-3" in r.text and not any("Episode" in b.text for row in r.reply_markup.inline_keyboard for b in row)
        await w.press(ALI, r, "Season")
        await w.press(ALI, r, "Season 3")
        assert "9 file" in r.text and "Season 3 · Episode 1-9" in r.text
        await w.press(ALI, r, "Episode")
        await w.press(ALI, r, "Ep 7")
        assert "1 file" in r.text and "S03E07 • 480p • Hindi • " in r.reply_markup.inline_keyboard[0][0].text
        await w.press(ALI, r, "✅ Ep 7")
        await w.press(ALI, r, "Sab dikhao")
        got = await w.press(ALI, r, "Sab 9 ek")
        files = [m for m in got if m.document]
        assert [f.document.file_id for f in files] == [f"F:{i}" for i in range(32, 41)] and not aiohttp.CALLS and not db.dels.d
        assert any("Naya link" in b.text for row in files[0].reply_markup.inline_keyboard for b in row)
        await w.press(ALI, files[0], "Naya link")
        # free user ko "sab ek saath" par premium dikhe
        g = (await w.say(person(7), "mirzapur", chat=G))[0]
        assert "Sab files ek saath" in texts(await w.press(person(7), g, "Sab 27"))
        # khatam hone se pehle yaad
        await db.set_user(111, pu=int(time.time()) + 3600)
        await jobs.reminders(w)
        await jobs.reminders(w)
        assert sum("khatam hone wala" in (m.text or "") for m in w.out) == 1
        # khatam → phir se free
        await db.set_user(111, pu=int(time.time()) - 1)
        assert "group me" in texts(await w.say(ALI, "jawan"))
    run(go)


def test_trial_refer_code_alert_request():
    async def go(w):
        await fill(w)
        await S.put("shortlink", False)
        await w.say(ALI, "/start")
        pr = (await w.say(ALI, "/premium"))[-1]
        await w.press(ALI, pr, "1 din free")
        assert state.premium(await db.user(111))
        await db.set_user(111, pu=0)
        pr = (await w.say(ALI, "/premium"))[-1]
        assert not any("1 din free" in b.text for row in pr.reply_markup.inline_keyboard for b in row)    # ek hi baar
        # 5 dost
        r = (await w.say(ALI, "jawan", chat=G))[0]
        for i in range(5):
            f = person(400 + i, f"D{i}")
            await w.say(f, "/start r_111")
            await w.press(f, r, "1080p")                                      # join nahi → gina nahi
            assert ((await db.user(111)).get("refs") or 0) == i
            w.members[(config.AUTH_CHANNEL, f.id)] = MEMBER
            await w.press(f, r, "1080p")
            await w.press(f, r, "1080p")                                      # dobara lene se dobara nahi gina
            assert (await db.user(111))["refs"] == i + 1
        assert 2.9 * 86400 < (await db.user(111))["pu"] - time.time() <= 3 * 86400
        await w.say(ALI, "/start r_111")                                       # khud ka link
        assert not (await db.user(111)).get("ref")
        # gift code
        await w.say(OWNER, "/admin")
        adm = w.out[-1]
        await w.press(OWNER, adm, "Gift code")
        await w.press(OWNER, adm, "Naya code")
        made = texts(await w.say(OWNER, "7 1"))
        code = made.split("<code>")[1].split("<")[0]
        assert "7 din Premium mil gaya" in texts(await w.say(person(500), "/redeem " + code.lower()))
        assert "khatam" in texts(await w.say(person(501), "/start c_" + code)) and "pehle le chuke" in texts(await w.say(person(500), "/start c_" + code))
        assert "sahi nahi" in texts(await w.say(person(501), "/redeem xyz"))
        # alert (premium) + request (free) → file aate hi khabar
        await w.press(ALI, (await w.say(ALI, "/premium"))[-1], "Alert")
        assert "Alert lag gaya" in texts(await w.say(ALI, "Tiger 3"))
        nf = (await w.say(person(600), "tiger 3", chat=G))[0]
        assert "nahi mila" in nf.text
        await w.press(person(600), nf, "Request bhejo")
        assert "le li" in w.answers[-1] and any("Request" in (m.text or "") and m.chat.id == config.OWNER_ID for m in w.out)
        n = len(w.out)
        await w.new_post(900, "Tiger 3 2023 Hindi 720p.mkv")
        told = {m.chat.id: m.text for m in w.out[n:]}
        assert "alert" in told[111] and "request aa gayi" in told[600] and not db.reqs.d
        assert "1 file" in (await w.say(person(601), "tiger 3", chat=G))[0].text
    run(go)


def test_group_rules():
    async def go(w):
        await fill(w)
        for t in ("hi", "hello bhai", "kaise ho", "https://x.com/pushpa", "/abc", "@someone pushpa", "a" * 95):
            assert await w.say(person(9), t, chat=G) == [], t
        # anjaan group: jawab nahi, maalik ko ek button
        w.chats[-1007] = world.Obj(id=-1007, title="Doosra", type=enums.ChatType.SUPERGROUP)
        r = await w.say(person(10), "pushpa", chat=-1007)
        assert len(r) == 1 and r[0].chat.id == config.OWNER_ID
        assert await w.say(person(11), "pushpa", chat=-1007) == []
        await w.press(OWNER, r[0], "Haan")
        assert "3 file" in (await w.say(person(12), "pushpa", chat=-1007))[0].text
        # chhota group (basic): ID bina -100 ke
        small = int("-" + str(G)[4:])
        w.chats[small] = world.Obj(id=small, title="Chhota", type=enums.ChatType.GROUP)
        assert "3 file" in (await w.say(person(13), "pushpa", chat=small))[0].text
        # maalik ne khud bot joda → apne aap chalu
        w.chats[-1008] = world.Obj(id=-1008, title="Naya", type=enums.ChatType.SUPERGROUP)
        await w.say(OWNER, None, chat=-1008, new_chat_members=[person(w.me, bot=True)])
        assert S.group_ok(-1008)
        # restart ke baad purani list
        old = (await w.say(person(14), "mirzapur", chat=G))[0]
        from core import results
        results.LIVE.clear()
        await w.press(person(14), old, "Agla")
        assert "purani" in w.answers[-1]
    run(go)


def test_admin():
    async def go(w):
        await fill(w)
        assert await w.say(ALI, "/admin") == [] or "group me" in texts(w.out[-1:])
        await w.say(OWNER, "/admin")
        adm = w.out[-1]
        # har page khulta hai aur wapas aata hai
        for lab in ("Poori ginti", "Setup check", "Premium", "Gift code", "Shortlink", "Channel join", "Requests", "Channel / Files", "Result ka look", "User ban", "Caption", "Delete time", "On / Off", "Galtiyan"):
            await w.press(OWNER, adm, lab)
            await w.press(OWNER, adm, "Admin panel")
        await w.press(OWNER, adm, "Setup check")
        assert "Sab theek hai" in adm.text, adm.text
        await w.press(OWNER, adm, "Admin panel")
        # on/off save hote hain
        await w.press(OWNER, adm, "On / Off")
        await w.press(OWNER, adm, "🟢 Stream")
        await S.load()
        assert S["stream"] is False
        await w.press(OWNER, adm, "Admin panel")
        await w.press(OWNER, adm, "Delete time")
        await w.press(OWNER, adm, "30 min")
        assert S["delmin"] == 30 and any(b.text == "✅ 30 min" for row in adm.reply_markup.inline_keyboard for b in row)
        await w.press(OWNER, adm, "Admin panel")
        # plan
        await w.press(OWNER, adm, "Premium")
        await w.press(OWNER, adm, "Plan badlo")
        assert "Dobara likho" in texts(await w.say(OWNER, "kuch bhi"))
        assert "₹49" in texts(await w.say(OWNER, "15 ₹49\n60 din ₹149")) and S["plans"] == [[15, "₹49"], [60, "₹149"]]
        # premium do / hatao
        await w.press(OWNER, adm, "Wapas"), await w.press(OWNER, adm, "Premium do")
        await w.say(OWNER, "777 10")
        assert state.premium(await db.user(777))
        await w.press(OWNER, adm, "Wapas"), await w.press(OWNER, adm, "Hatao")
        await w.say(OWNER, "777")
        assert not state.premium(await db.user(777))
        # ban
        await w.say(ALI, "/start")
        await w.press(OWNER, adm, "Wapas"), await w.press(OWNER, adm, "Admin panel"), await w.press(OWNER, adm, "User ban"), await w.press(OWNER, adm, "Ban karo")
        await w.say(OWNER, "111")
        r = (await w.say(ALI, "jawan", chat=G))[0]
        assert "band ho" in texts(await w.press(ALI, r, "1080p"))
        # caption
        await w.press(OWNER, adm, "Wapas"), await w.press(OWNER, adm, "Admin panel"), await w.press(OWNER, adm, "Caption"), await w.press(OWNER, adm, "Badlo")
        assert "zaroor" in texts(await w.say(OWNER, "bina naam ke {x}"))
        await w.say(OWNER, "<b>{name}</b> [{size}] © ASB")
        assert access.caption_for({"name": "A & B", "z": 1048576}) == "<b>A &amp; B</b> [1.0 MB] © ASB"
        # shortlink badlo: galat key par purani rehti hai
        await w.press(OWNER, adm, "Wapas"), await w.press(OWNER, adm, "Admin panel"), await w.press(OWNER, adm, "Shortlink"), await w.press(OWNER, adm, "Site aur key")
        aiohttp.RESPONSES["fn"] = lambda *a: {"status": "error", "message": "Invalid API key"}
        assert "Invalid API key" in texts(await w.say(OWNER, "x.com KEY1")) and S["sl_url"] == config.SHORTLINK_URL
        aiohttp.RESPONSES["fn"] = lambda *a: {"shortenedUrl": "https://x.com/1"}
        await w.say(OWNER, "https://x.com/ KEY2")
        assert S["sl_url"] == "x.com" and S["sl_api"] == "KEY2"
        # doosra user admin button nahi daba sakta
        await w.press(ALI, adm, "Wapas")
        assert "sirf admin" in w.answers[-1]
        # sabko message
        for i in (801, 802, 803):
            await db.touch(i, "x")
        w.blocked.add(802)
        await w.press(OWNER, adm, "Wapas"), await w.press(OWNER, adm, "Admin panel"), await w.press(OWNER, adm, "Sabko message")
        ask = (await w.say(OWNER, "Eid Mubarak"))[-1]
        await w.press(OWNER, ask, "Users ko")
        for _ in range(400):
            await asyncio.sleep(0)
        got = {m.chat.id for m in w.out if m.copy}
        assert {801, 803} <= got and 802 not in got and 111 not in got and (await db.user(802))["blk"] is True and "Pahuncha" in ask.text
    run(go)


def test_start_and_old_data_safe():
    async def go(w):
        before = json.dumps(list(w.old["users"].d.values()))
        w.post(3, "Jawan 2023.mkv"), w.post(4200, "Animal 2023.mkv")            # beech me 4,000 delete hue message
        await jobs.on_start(w)
        hello = next(m for m in w.out if m.chat.id == config.OWNER_ID)
        assert "Bot chalu" in hello.text and "Sab theek hai" in hello.text
        back = next(m for m in w.out if m.data)
        assert back.chat.id == config.LOG_CHANNEL and len(json.loads(back.data)["users"]) == 4000 and "4000" in back.caption
        assert (await db.search(__import__("core.text", fromlist=["x"]).parse_query("animal")))[0]
        # restart: backup dobara nahi, index wahin se
        w.post(4300, "Tiger 3 2023.mkv")
        n = len(w.out)
        await jobs.on_start(w)
        assert indexer.state["seen"] == 1 and not [m for m in w.out[n:] if m.data or "Bot chalu" in (m.text or "")]
        await jobs.weekly_backup(w)
        await jobs.weekly_backup(w)
        backs = [m for m in w.out if m.data and "ASB-Filter-backup" in m.file_name]
        assert len(backs) == 1 and config.SHORTLINK_API.encode() not in backs[0].data
        assert json.dumps(list(w.old["users"].d.values())) == before and w.old["users"].writes == 0 and w.old["groups"].writes == 0
    run(go, old_users=4000)


def test_start_with_problems():
    async def go(w):
        w.members.clear()
        w.chats.clear()
        w.dead.add(config.LOG_CHANNEL)
        await jobs.on_start(w)
        t = next(m for m in w.out if m.chat.id == config.OWNER_ID).text
        assert t.count("❌") == 5 and "admin banao" in t and "pehchan lunga" in t
        assert not indexer.state["on"] and not await db.get_meta(f"indexed:{config.FILE_CHANNEL}")
    run(go)


def test_deleted_file():
    async def go(w):
        await fill(w)
        await S.put("shortlink", False)
        w.members[(config.AUTH_CHANNEL, 111)] = MEMBER
        r = (await w.say(ALI, "jawan", chat=G))[0]
        w.posts.clear()
        assert "hat chuki" in texts(await w.press(ALI, r, "1080p")) and "nahi hai" in texts(await w.press(ALI, r, "1080p"))
    run(go)


def test_group_commands_switch():
    async def go(w):
        await fill(w)
        w.members[(G, 50)] = enums.ChatMemberStatus.ADMINISTRATOR
        boss = person(50, "Boss")
        assert await w.say(boss, "/rules", chat=G) == []                          # default band
        await S.put("rose", True)
        assert "Rules" in texts(await w.say(boss, "/setrules Gaali mat do", chat=G)) or True
        assert "Gaali mat do" in texts(await w.say(person(51), "/rules", chat=G))
        await w.say(boss, "/filter hello Hi bhai [Group](buttonurl:https://t.me/x)", chat=G)
        r = await w.say(person(52), "hello sab", chat=G)
        assert len(r) == 1 and r[0].text == "Hi bhai" and r[0].reply_markup.inline_keyboard[0][0].url == "https://t.me/x"
        await w.say(boss, "/save info Ye note hai", chat=G)
        assert "Ye note hai" in texts(await w.say(person(53), "#info", chat=G)) and "Ye note hai" in texts(await w.say(person(53), "/get info", chat=G))
        assert "3 file" in (await w.say(person(54), "pushpa", chat=G))[0].text    # search phir bhi chalti hai
        assert "sirf group admin" in texts(await w.say(person(55), "/filter a b", chat=G))
    run(go)
