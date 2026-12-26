import asyncio
import os

import config
config.BOT_TOKEN = "1:test"
from core import links, stream


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


def test_links():
    t = links.make("0123456789ab", 7315805581, True, now=1000)
    assert links.read(t) == ("0123456789ab", 7315805581, 1000 + 86400, True)
    assert links.make("0123456789ab", 5, False, now=1000) != t and links.read(links.make("0123456789ab", 5, False, now=1000))[2] == 1000 + 10800
    for i in range(len(t)):                                      # ek bhi akshar badla to link band
        bad = t[:i] + ("A" if t[i] != "A" else "B") + t[i + 1:]
        r = links.read(bad)
        assert r is None or bad == t, i
    for x in ("", "x", "....", "a" * 500, "é"):
        assert links.read(x) is None
    assert len(t) <= 64


def test_range():
    p = stream.parse_range
    assert p("bytes=0-", 100) == (0, 99) and p("bytes=10-19", 100) == (10, 19) and p("bytes=-5", 100) == (95, 99) and p("bytes=90-500", 100) == (90, 99)
    assert p("bytes=100-", 100) is False and p("bytes=5-2", 100) is False and p("bytes=x-", 100) is False and p(None, 100) is None and p("items=1", 100) is None


def test_body_exact_bytes():
    data = os.urandom(stream.CHUNK * 3 + 12345)

    async def part(off):
        await asyncio.sleep(0)
        return data[off:off + stream.CHUNK]

    async def get(a, z):
        return b"".join([x async for x in stream.body(part, a, z)])

    async def go():
        n = len(data)
        for a, z in ((0, n - 1), (0, 0), (5, 9), (stream.CHUNK - 1, stream.CHUNK), (stream.CHUNK, stream.CHUNK * 2 - 1), (n - 10, n - 1), (1234567, 2999999)):
            assert await get(a, z) == data[a:z + 1], (a, z)
        g = stream.body(part, 0, n - 1)                          # user beech me band kar de
        await g.__anext__()
        await g.aclose()
    run(go())


def test_queue():
    async def go():
        s = stream.Slots(total=3, free=2)
        assert await s.enter(1, False, 0) and await s.enter(2, False, 0)
        assert not await s.enter(3, False, 0)                    # free ki 2 jagah bhar gayi
        assert await s.enter(10, True, 0)                        # premium ko mil gayi
        assert not await s.enter(11, True, 0)                    # poora bhar gaya
        assert await s.enter(1, False, 0)                        # wahi user, doosra connection
        got = []

        async def want(uid, prem):
            if await s.enter(uid, prem, 5):
                got.append(uid)
        a = asyncio.ensure_future(want(4, False))
        await asyncio.sleep(0.05)
        b = asyncio.ensure_future(want(12, True))
        await asyncio.sleep(0.05)
        s.live.pop(1)                                            # ek jagah khaali: free pehle aaya tha, par premium ko mile
        await asyncio.sleep(0.6)
        assert got == [12]
        s.live.pop(12), s.live.pop(2)
        await asyncio.gather(a, b)
        assert got == [12, 4]
        for _ in range(3):
            await s.enter(4, False, 0)
        assert not await s.enter(4, False, 0)                    # ek user 4 se zyada nahi
        s.leave(4)
        assert await s.enter(4, False, 0)
    run(go())
