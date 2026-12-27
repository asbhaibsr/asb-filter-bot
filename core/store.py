# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Database. Is bot ki har cheez "asf_" naam wali jagah me save hoti hai.
# Purane bot ki "users" / "groups" aur movie wali files sirf padhi jati hain — kabhi badli ya hatayi nahi jati.

import logging
import time

import config

log = logging.getLogger("store")
DAY = 86400


def _motor(uri):
    from motor.motor_asyncio import AsyncIOMotorClient
    return AsyncIOMotorClient(uri, serverSelectionTimeoutMS=12000, connectTimeoutMS=12000, maxPoolSize=20, retryWrites=True)


class Store:
    def __init__(self, factory=_motor):
        self.factory = factory

    async def connect(self):
        main = self.factory(config.DATABASE_URI)[config.DATABASE_NAME]
        await main.command("ping")                       # main DB zaroori hai: na khule to upar wala dobara koshish karega
        self.main = main
        self.users = main["asf_users"]
        self.meta = main["asf_meta"]
        self.dels = main["asf_deletes"]
        self.groups = main["asf_groups"]                 # bot jin groups me hai
        self.old_users = main["users"]                   # sirf padhne ke liye
        self.old_groups = main["groups"]                 # sirf padhne ke liye
        for col, field in ((self.users, "seen"), (self.dels, "at")):
            try:
                await col.create_index(field, background=True)
            except Exception as e:
                log.warning("index %s: %s", field, e)

    def col(self, name):
        return self.main[name]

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

    async def touch(self, uid, name="", username=None):
        """User ko save karo. Naya ho to True."""
        now = int(time.time())
        res = await self.users.update_one(
            {"_id": int(uid)},
            {"$set": {"n": (name or "")[:64], "u": username, "seen": now, "blk": False}, "$setOnInsert": {"at": now}},
            upsert=True)
        new = res.upserted_id is not None
        if new:
            await self.count_day(users=1)
        return new

    async def set_user(self, uid, **v):
        await self.users.update_one({"_id": int(uid)}, {"$set": v}, upsert=True)
