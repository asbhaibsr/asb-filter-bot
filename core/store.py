# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Database. Is bot ki har cheez "asf_" naam wali NAYI jagah me save hoti hai.
# Purane bot ki "users" / "groups" sirf padhi jati hain (ginti aur backup ke liye) — kabhi badli ya hatayi nahi jati.

import asyncio
import logging
import time

import config
from core import text as T

log = logging.getLogger("store")
FULL_AT = 480 * 1024 * 1024        # free MongoDB 512 MB hota hai; isse pehle hi agli DB par chale jao
DAY = 86400


def _motor(uri):
    from motor.motor_asyncio import AsyncIOMotorClient
    return AsyncIOMotorClient(uri, serverSelectionTimeoutMS=12000, connectTimeoutMS=12000, maxPoolSize=20, retryWrites=True)


class Store:
    def __init__(self, factory=_motor):
        self.factory = factory
        self.files = []          # [(naam, collection, db)]
        self.dead = []           # jo DB nahi khuli
        self.vocab = T.Vocab()
        self.vocab_ready = False
        self._write = 0
        self._size_at = 0

    # ───────── judna ─────────
    async def connect(self):
        main = self.factory(config.DATABASE_URI)[config.DATABASE_NAME]
        await main.command("ping")                       # main DB zaroori hai: na khule to upar wala dobara koshish karega
        self.main = main
        self.users = main["asf_users"]
        self.meta = main["asf_meta"]
        self.reqs = main["asf_requests"]
        self.codes = main["asf_codes"]
        self.dels = main["asf_deletes"]
        self.tops = main["asf_top"]
        self.old_users = main["users"]                   # sirf padhne ke liye
        self.old_groups = main["groups"]                 # sirf padhne ke liye
        self.groups = main["asf_groups"]                 # bot jin groups me hai (sabko message ke liye)
        self.files, self.dead = [], []
        for i, uri in enumerate(dict.fromkeys(config.FILE_DB_URIS), 1):
            if uri == config.DATABASE_URI:
                continue
            try:
                d = self.factory(uri)[config.DATABASE_NAME]
                await asyncio.wait_for(d.command("ping"), 20)
                self.files.append((f"File DB {i}", d["asf_files"], d))
            except Exception as e:
                log.warning("File DB %s nahi khuli: %s", i, type(e).__name__)
                self.dead.append(f"File DB {i}")
        self.files.append(("Main DB", main["asf_files"], main))
        for _, c, _d in self.files:
            await self._index(c, "t")
            await self._index(c, "at")
        await self._index(self.users, "pu")
        await self._index(self.users, "ref")
        await self._index(self.dels, "at")
        await self._index(self.tops, "n")

    async def _index(self, col, field):
        try:
            await col.create_index(field, background=True)
        except Exception as e:
            log.warning("index %s: %s", field, e)

    # ───────── settings / chhoti baatein ─────────
    async def get_meta(self, key, default=None):
        d = await self.meta.find_one({"_id": key})
        return d.get("v", default) if d else default

    async def set_meta(self, key, value):
        await self.meta.update_one({"_id": key}, {"$set": {"v": value}}, upsert=True)

    async def count_day(self, **inc):
        day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
        try:
            await self.meta.update_one({"_id": "day:" + day}, {"$inc": inc}, upsert=True)
        except Exception as e:
            log.warning("count_day: %s", e)

    async def today(self):
        day = time.strftime("%Y-%m-%d", time.gmtime(time.time() + 19800))
        return await self.meta.find_one({"_id": "day:" + day}) or {}

    # ───────── users ─────────
    async def user(self, uid):
        return await self.users.find_one({"_id": int(uid)}) or {}

    async def touch(self, uid, name="", username=None, ref=None):
        """User ko save karo. Naya ho to True."""
        now = int(time.time())
        res = await self.users.update_one(
            {"_id": int(uid)},
            {"$set": {"n": (name or "")[:64], "u": username, "seen": now, "blk": False},
             "$setOnInsert": {"at": now, "pu": 0, "refs": 0, **({"ref": int(ref)} if ref and int(ref) != int(uid) else {})}},
            upsert=True)
        new = res.upserted_id is not None
        if new:
            await self.count_day(users=1)
        return new

    async def set_user(self, uid, **v):
        await self.users.update_one({"_id": int(uid)}, {"$set": v}, upsert=True)

    async def add_premium(self, uid, seconds):
        now = int(time.time())
        u = await self.user(uid)
        until = max(now, int(u.get("pu") or 0)) + int(seconds)
        await self.set_user(uid, pu=until, rem=False)
        return until

    async def add_history(self, uid, fid, name):
        await self.users.update_one({"_id": int(uid)}, {"$pull": {"h": {"i": fid}}})
        await self.users.update_one({"_id": int(uid)}, {"$push": {"h": {"$each": [{"i": fid, "n": name[:80], "at": int(time.time())}], "$slice": -10}}, "$inc": {"got": 1}})

    # ───────── files ─────────
    async def _target(self):
        """Jis DB me jagah hai, uska number."""
        if time.time() - self._size_at > 600:
            self._size_at = time.time()
            for i, (name, _c, d) in enumerate(self.files):
                try:
                    st = await d.command("dbStats")
                    used = (st.get("storageSize") or st.get("dataSize") or 0) + (st.get("indexSize") or 0)
                    if used < FULL_AT:
                        self._write = i
                        break
                except Exception as e:
                    log.warning("dbStats %s: %s", name, e)
        return self._write

    async def save_files(self, docs):
        """docs: [{_id, ch, mid, ...}]. Pehle se ho to wahi update, warna jis DB me jagah ho wahan. Wapas: naye docs."""
        if not docs:
            return []
        docs = list({d["_id"]: d for d in docs}.values())
        ids = [d["_id"] for d in docs]
        have = {}
        for i, (_n, c, _d) in enumerate(self.files):
            async for x in c.find({"_id": {"$in": ids}}, {"ch": 1, "mid": 1}):
                have.setdefault(x["_id"], (i, x.get("ch"), x.get("mid")))
        start = await self._target()
        new = [d for d in docs if d["_id"] not in have]
        for d in docs:
            i, ch, mid = have.get(d["_id"], (None, None, None))
            if i is not None and (ch, mid) != (d["ch"], d["mid"]):
                c = self.files[i][1]
                await c.update_one({"_id": d["_id"]}, {"$set": {k: v for k, v in d.items() if k != "_id"}})
        if new:
            order = list(range(start, len(self.files))) + list(range(start))
            last = None
            for i in order:
                try:
                    await self.files[i][1].insert_many([dict(d) for d in new], ordered=False)
                    self._write = i
                    last = None
                    break
                except Exception as e:                   # DB bhar gayi / band → agli
                    log.warning("%s me save nahi hua: %s", self.files[i][0], type(e).__name__)
                    last = e
            if last:
                raise last
        for d in new:
            for w in d["t"]:
                self.vocab.add(w)
        return new

    async def file(self, fid):
        async def one(c):
            try:
                return await c.find_one({"_id": fid})
            except Exception as e:
                log.warning("file find: %s", type(e).__name__)
        for d in await asyncio.gather(*(one(c) for _n, c, _d in self.files)):
            if d:
                return d
        return None

    async def drop_file(self, fid):
        """Channel se hati hui file ko sirf is bot ki list se hatao."""
        for _n, c, _d in self.files:
            await c.delete_one({"_id": fid})

    async def drop_channel(self, ch):
        """Channel ki files sirf is bot ki list se hatao (channel me kuch nahi hota)."""
        n = 0
        for _n, c, _d in self.files:
            n += (await c.delete_many({"ch": ch})).deleted_count
        return n

    async def channel_count(self, ch):
        return sum([await c.count_documents({"ch": ch}) for _n, c, _d in self.files])

    async def newest(self, limit=40):
        async def one(c):
            try:
                return await c.find({}).sort("at", -1).limit(limit).to_list(limit)
            except Exception as e:
                log.warning("newest: %s", type(e).__name__)
                return []
        rows = [d for part in await asyncio.gather(*(one(c) for _n, c, _d in self.files)) for d in part]
        rows.sort(key=lambda d: -(d.get("at") or 0))
        return rows[:limit]

    @staticmethod
    def week():
        return int((time.time() + 19800) // (7 * DAY))

    async def hit(self, fid):
        w = self.week()
        await self.tops.update_one({"_id": f"{w}:{fid}"}, {"$inc": {"n": 1}, "$setOnInsert": {"w": w, "f": fid}}, upsert=True)

    async def top(self, limit=20):
        """Is hafte sabse zyada li gayi files (hafta naya ho to pichhle ki)."""
        for w in (self.week(), self.week() - 1):
            rows = await self.tops.find({"w": w}).sort("n", -1).limit(limit).to_list(limit)
            if rows:
                got = await asyncio.gather(*(self.file(r["f"]) for r in rows))
                return [d for d in got if d]
        return []

    async def clean_top(self):
        await self.tops.delete_many({"w": {"$lt": self.week() - 1}})

    async def similar(self, q, limit=5):
        """Kuch na mile to milte julte naam: ["asb film 2", ...]"""
        import difflib
        good, _bad = self.vocab.repair(q["w"])
        keys = sorted({w for w in good if not w.isdigit() and len(w) > 2}, key=lambda w: (self.vocab.count.get(w, 0), -len(w)))[:2]
        want, titles = " ".join(q["w"]), {}
        for w in keys:
            for d in await self._find([w], 80):
                titles.setdefault(d.get("ti") or "", d)
        titles.pop("", None)
        best = sorted(titles, key=lambda t: -difflib.SequenceMatcher(None, want, t).ratio())
        return best[:limit]

    async def _find(self, ws, limit):
        q = {"t": {"$all": ws}} if len(ws) > 1 else {"t": ws[0]}

        async def one(c):
            try:
                return await c.find(q).limit(limit).to_list(limit)
            except Exception as e:
                log.warning("search: %s", type(e).__name__)
                return []
        got = {}
        for part in await asyncio.gather(*(one(c) for _n, c, _d in self.files)):
            for d in part:
                got.setdefault(d["_id"], d)
        return list(got.values())

    async def search(self, q, limit=200, spell=True):
        """parse_query() ka nateeja → (files, sudhari hui search ya None)"""
        ws = q["w"]
        if not ws:
            return [], None
        fixed = None
        got = await self._find(ws, limit)
        if not got and spell:
            good, bad = self.vocab.repair(ws)
            if good and good != ws:
                got = await self._find(good, limit)
                fixed = " ".join(good) if got else None
            if not got and good and bad and any(len(w) > 3 for w in good):
                got = await self._find(good, limit)      # jo shabd samajh aaye unhi se
                fixed = " ".join(good) if got else None
            if not got and len(good) >= 3:               # ek shabd chhod kar dekho (user ne kuch faltu likh diya)
                tries = [[w for w in good if w != x] for x in sorted(good, key=lambda w: self.vocab.count.get(w, 0))[:4]]
                for t, r in zip(tries, await asyncio.gather(*(self._find(t, limit) for t in tries))):
                    if len(r) > len(got):
                        got, good, fixed = r, t, " ".join(t)
            if got:
                q = {**q, "w": good}
        want = {k: q[k] for k in ("q", "s", "e", "y") if q.get(k) is not None}
        if q.get("l"):
            want["l"] = q["l"][0]
        if want:                                         # maangi hui quality / bhasha ho to wahi, warna sab dikhao
            hit = [d for d in got if T.matches(d, want)]
            for drop in ("q", "y", "l", "e"):
                if hit:
                    break
                if want.pop(drop, None) is not None:
                    hit = [d for d in got if T.matches(d, want)]
            got = hit or got
        got.sort(key=lambda d: T.rank(d, q))
        return got, fixed

    async def load_vocab(self):
        """Spelling sudharne ke liye saare shabd DB se ek baar le aao."""
        for name, c, _d in self.files:
            try:
                n = 0
                async for x in c.aggregate([{"$unwind": "$t"}, {"$group": {"_id": "$t", "c": {"$sum": 1}}}]):
                    self.vocab.add(x["_id"], x["c"])
                    n += 1
                    if n % 500 == 0:
                        await asyncio.sleep(0)
            except Exception as e:
                log.warning("vocab %s: %s", name, e)
        self.vocab_ready = True

    async def stats(self):
        out = []
        for name, c, d in self.files:
            try:
                n = await c.estimated_document_count()
                st = await d.command("dbStats")
                out.append((name, n, (st.get("storageSize") or 0) + (st.get("indexSize") or 0)))
            except Exception:
                out.append((name, 0, -1))
        return out

    # ───────── requests ─────────
    async def add_request(self, uid, q, name, premium):
        key = " ".join(sorted(q["w"]))[:80]
        now = int(time.time())
        await self.reqs.update_one(
            {"_id": key},
            {"$addToSet": {"by": int(uid)}, "$setOnInsert": {"name": name[:80], "w": q["w"], "at": now},
             "$max": {"p": 1 if premium else 0}}, upsert=True)
        d = await self.reqs.find_one({"_id": key})
        return key, len(d.get("by") or [])
