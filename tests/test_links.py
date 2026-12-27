# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🔗 Links mode: result nahi, sirf hamare link · groups ko message · auto message

import asyncio
import time

import config
from core import promo
from core.state import S, db
from tests import world
from tests.test_bot import G, OWNER, ALI, fill, quick  # noqa: F401  (quick = tez sleep)
from tests.world import person

OTHER_G = -1009999999999
BOB = person(222, "Bob")


def run(fn):
    async def go():
        from pyrogram import enums
        from tests.world import Obj
        w = await world.make(links=True)
        w.chats[OTHER_G] = Obj(id=OTHER_G, title="Dusra group", type=enums.ChatType.SUPERGROUP)
        w.members.add((OTHER_G, w.me)) if hasattr(w, "members") and isinstance(w.members, set) else None
        await fn(w)
    asyncio.new_event_loop().run_until_complete(go())


def urls(m):
    return [b.url for r in (m.reply_markup.inline_keyboard if m.reply_markup else []) for b in r]


def test_any_message_gets_links_not_results():
    async def go(w):
        await fill(w)
        r = await w.say(ALI, "pushpa 2", chat=G)
        assert len(r) == 1 and "FREE kamai" in r[0].text and "Pushpa" not in r[0].text
        us = urls(r[0])
        assert config.ASB_LINKS in us and config.ASB_REWARDS_BOT in us and config.PROOF_LINK in us and config.CHANNEL_LINK in us
        assert await db.dels.count_documents({}) >= 1                     # group me jawab baad me hat jata hai
        assert await w.say(ALI, "jawan", chat=G) == []                     # 2 min me dobara nahi (spam nahi)
        promo.LASTU.clear(), promo.LASTC.clear()
        assert "FREE kamai" in (await w.say(BOB, "hello bhai", chat=OTHER_G))[0].text   # koi bhi group, kuch bhi likho
        assert (await db.groups.find_one({"_id": OTHER_G}))["gone"] is False
        assert await w.say(BOB, "https://spam.example", chat=G) == []      # link wale spam par nahi
        pm = await w.say(BOB, "mirzapur")                                 # bot ke andar bhi
        assert "FREE kamai" in pm[-1].text and "Mirzapur" not in pm[-1].text
        st = await w.say(BOB, "/start")
        assert "FREE kamai" in st[-1].text
        own = await w.say(OWNER, "/start")
        assert "FREE kamai" not in own[-1].text                           # maalik ko menu
    run(go)


def test_owner_edits_buttons_and_broadcasts_groups():
    async def go(w):
        await w.say(BOB, "hi", chat=OTHER_G)
        for i in (801, 802):
            await db.touch(i, "x")
        p = (await w.say(OWNER, "/links"))[-1]
        assert "Links mode" in p.text
        await w.press(OWNER, p, "Button badlo")
        ok = (await w.say(OWNER, "📢 Mera channel | https://t.me/mera\n💸 Kamao | https://up.asbrewards.online/"))[-1]
        assert "Badal gaya" in ok.text and promo.buttons()[0][0].url == "https://t.me/mera"
        promo.LASTU.clear(), promo.LASTC.clear()
        assert urls((await w.say(BOB, "kgf", chat=G))[-1])[0] == "https://t.me/mera"
        # reply par /gcast → sirf groups
        m = await w.send_message(OWNER.id, "Naya update")
        ask = (await w.say(OWNER, "/gcast", reply_to_message=m))[-1]
        await w.press(OWNER, ask, "Haan")
        for _ in range(400):
            await asyncio.sleep(0)
        got = {x.chat.id for x in w.out if x.copy}
        assert OTHER_G in got and G in got and 801 not in got
        # Links card abhi users ko
        n = len(w.out)
        p = (await w.say(OWNER, "/links"))[-1]
        await w.press(OWNER, p, "Users")
        for _ in range(400):
            await asyncio.sleep(0)
        assert {801, 802} <= {x.chat.id for x in w.out[n:] if x.text and "kamai" in x.text}
        await w.say(OWNER, "/linksmode off")
        assert S["lmode"] is False
    run(go)


def test_auto_message_every_12h_deletes_old():
    async def go(w):
        await w.say(BOB, "hi", chat=OTHER_G)
        await db.set_meta("acast_last", int(time.time()) - 13 * 3600)
        await promo.auto(w)
        first = [x for x in w.out if x.chat.id == OTHER_G and x.text and "Dosto" in x.text]
        assert len(first) == 1
        await promo.auto(w)                                               # 12 ghante nahi hue — dobara nahi
        assert len([x for x in w.out if x.chat.id == OTHER_G and x.text and "Dosto" in x.text]) == 1
        await db.set_meta("acast_last", int(time.time()) - 13 * 3600)
        await promo.auto(w)
        assert (OTHER_G, first[0].id) in w.gone                           # pichhla auto message hata
        assert (await db.groups.find_one({"_id": OTHER_G}))["am"] != first[0].id
    run(go)
