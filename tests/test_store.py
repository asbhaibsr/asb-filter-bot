import asyncio

import config
from core import text as T
from core.store import Store
from tests.fakes import Mongo


def doc(name, size, mid):
    p = T.parse_file(name)
    return {"_id": T.file_key(p["name"], size), "ch": -100, "mid": mid, "z": size, **p}


def run(c):
    return asyncio.new_event_loop().run_until_complete(c)


def test_store():
    async def go():
        m = Mongo()
        old = m(config.DATABASE_URI)["x"]
        for i in range(4000):
            old["users"].d[i] = {"_id": i, "id": 1000 + i, "name": "u%d" % i}
        before = repr(old["users"].d)
        m(config.FILE_DB_URIS[1])["x"].dead = True
        s = Store(m)
        await s.connect()
        assert len(s.files) == 3 and len(s.dead) == 1            # ek DB band ho to bhi bot chalta hai
        docs = [doc("Pushpa 2 The Rule 2024 Hindi 1080p.mkv", 2_000_000_000, 1), doc("Pushpa 2 The Rule 2024 Tamil 720p.mkv", 900_000_000, 2),
                doc("Pushpa The Rise 2021 Hindi 720p.mkv", 900_000_001, 3), doc("Mirzapur S03E07 480p Hindi.mkv", 2e8, 4), doc("Mirzapur S03E08 480p Hindi.mkv", 2e8, 5),
                doc("Kalki 2898 AD 2024 Hindi.mkv", 3e9, 6)]
        assert len(await s.save_files(docs)) == 6 and len(await s.save_files(docs)) == 0
        names = lambda r: [d["mid"] for d in r[0]]
        assert set(names(await s.search(T.parse_query("pushpa")))) == {1, 2, 3}
        assert names(await s.search(T.parse_query("pushpa 2 hindi"))) == [1]
        assert names(await s.search(T.parse_query("pushpa 2 720p"))) == [2]
        assert set(names(await s.search(T.parse_query("pushpa 2 480p")))) == {1, 2}       # maangi quality na ho to baaki dikhao
        r = await s.search(T.parse_query("pushfaa 2 movie"))
        assert set(names(r)) == {1, 2} and r[1] == "pushpa 2"
        assert names(await s.search(T.parse_query("mirjapur s03e08"))) == [5]
        assert names(await s.search(T.parse_query("mirzapur"))) == [4, 5]
        assert names(await s.search(T.parse_query("kal ki"))) == [6]
        assert names(await s.search(T.parse_query("qwertyzzz"))) == []
        # pehli DB bhar gayi → agli me
        m(config.FILE_DB_URIS[0])["x"].full = True
        n = await s.save_files([doc("Jawan 2023 Hindi.mkv", 1e9, 7)])
        assert len(n) == 1 and names(await s.search(T.parse_query("jawan"))) == [7]
        # dobara shuru par spelling ki list wapas ban jati hai
        s2 = Store(m)
        await s2.connect()
        await s2.load_vocab()
        assert s2.vocab.fix("jawaan") == "jawan"
        # users
        assert await s.touch(5, "A", "a", ref=9) and not await s.touch(5, "A", "a")
        t = await s.add_premium(5, 86400)
        assert await s.add_premium(5, 86400) == t + 86400
        for i in range(14):
            await s.add_history(5, "f%d" % (i % 12), "n")
        h = (await s.user(5))["h"]
        assert len(h) == 10 and h[-1]["i"] == "f1"
        k, n = await s.add_request(5, T.parse_query("tiger 3"), "tiger 3", True)
        k2, n2 = await s.add_request(6, T.parse_query("3 tiger"), "tiger 3", False)
        assert k == k2 and n2 == 2 and (await s.reqs.find_one({"_id": k}))["p"] == 1
        # purana data bilkul waisa ka waisa
        assert repr(old["users"].d) == before and old["users"].writes == 0
    run(go())
