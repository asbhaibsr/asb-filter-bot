"""Asli MongoDB ke saath database ke saare kaam. Chalao: MONGO=mongodb://127.0.0.1:27017 python tests/real_mongo.py"""
import asyncio
import os
import sys
import time

os.environ.update(BOT_TOKEN="1:x")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config

config.DATABASE_URI = os.environ["MONGO"]
config.DATABASE_NAME = "asbtest"
config.FILE_DB_URIS = ["mongodb://127.0.0.1:1/?serverSelectionTimeoutMS=800"]


async def main():
    from core import jobs
    from core import text as T
    from core.state import S, db
    await db.connect()
    await db.main.client.drop_database("asbtest")
    await db.connect()
    assert db.dead == ["File DB 1"] and len(db.files) == 1
    await db.main["users"].insert_many([{"id": i, "name": f"P{i}"} for i in range(4000)])

    def doc(n, z, mid):
        p = T.parse_file(n)
        return {"_id": T.file_key(p["name"], z), "ch": -1, "mid": mid, "z": z, **{k: v for k, v in p.items() if v not in (None, [], "")}}
    docs = [doc("ASB Film 2 2026 Hindi 1080p.mkv", 2_000_000_000, 1), doc("ASB Film 2 2026 Tamil 720p.mkv", 900_000_000, 2), doc("Safar S01E02 480p Hindi.mkv", 200_000_000, 3)]
    assert len(await db.save_files(docs)) == 3 and len(await db.save_files(docs)) == 0
    docs[0]["mid"] = 9
    await db.save_files(docs)
    assert (await db.file(docs[0]["_id"]))["mid"] == 9
    db.vocab = T.Vocab()
    await db.load_vocab()
    got, fixed = await db.search(T.parse_query("asb filmm 2 hindi"))
    assert [d["mid"] for d in got] == [9] and fixed == "asb film 2", (got, fixed)
    assert await db.touch(5, "A", "a", ref=9) and not await db.touch(5, "A", "a")
    u = await db.user(5)
    assert u["ref"] == 9 and u["pu"] == 0
    t = await db.add_premium(5, 86400)
    assert await db.add_premium(5, 100) == t + 100
    for i in range(14):
        await db.add_history(5, "f%d" % (i % 12), "n")
    u = await db.user(5)
    assert len(u["h"]) == 10 and u["got"] == 14
    await db.set_user(5, vt={"k": "x"})
    await db.users.update_one({"_id": 5}, {"$set": {"vu": 1}, "$unset": {"vt": 1}})
    assert "vt" not in await db.user(5)
    k, n = await db.add_request(5, T.parse_query("tiger 3"), "tiger 3", True)
    k2, n2 = await db.add_request(6, T.parse_query("3 tiger"), "x", False)
    assert k == k2 and n2 == 2 and (await db.reqs.find_one({"_id": k}))["p"] == 1
    await db.codes.insert_one({"_id": "C", "d": 1, "left": 1, "by": []})
    use = lambda uid: db.codes.update_one({"_id": "C", "left": {"$gt": 0}, "by": {"$ne": uid}}, {"$inc": {"left": -1}, "$push": {"by": uid}})
    rs = await asyncio.gather(*(use(i) for i in range(10)))
    assert sum(r.modified_count for r in rs) == 1                       # 10 log ek saath, code ek ko hi
    await db.dels.insert_one({"c": 1, "m": [1], "at": int(time.time()) - 5})

    class C:
        gone, files = [], []

        async def delete_messages(self, c, m):
            self.gone.append((c, m))

        async def send_document(self, chat, f, file_name=None, caption=None):
            self.files.append((file_name, f.getvalue(), caption))

        async def send_message(self, *a, **k):
            pass
    c = C()
    await jobs.deleter(c)
    assert c.gone == [(1, [1])] and not await db.dels.count_documents({})
    await jobs.old_users_backup(c)
    await jobs.weekly_backup(c)
    await jobs.reminders(c)
    assert "4000" in c.files[0][2] and len(c.files) == 2
    await S.put("delmin", 30)
    S.v["delmin"] = 1
    await S.load()
    assert S["delmin"] == 30
    await db.count_day(files=1)
    await db.count_day(files=1)
    assert (await db.today())["files"] == 2
    st = await db.stats()
    assert st[0][1] == 3 and st[0][2] > 0 and await db.old_users.count_documents({}) == 4000
    await db.main.client.drop_database("asbtest")
    print("ASLI MONGODB THEEK")


asyncio.get_event_loop().run_until_complete(main())
