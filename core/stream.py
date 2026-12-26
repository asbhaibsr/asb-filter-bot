# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Telegram se file ke tukde lekar browser ko dena (stream / download).
# Server chhota hai, isliye ek saath kuch hi log: premium pehle, baaki line me.

import asyncio
import itertools
import logging
import time

import config

log = logging.getLogger("stream")
CHUNK = 1024 * 1024
HOLD = 12                   # video player beech beech me jagah chhodta hai; itne second jagah uski rehti hai
PER_USER = 4                # ek user ke ek saath kitne connection


class Slots:
    """Kaun abhi stream kar sakta hai."""

    def __init__(self, total=None, free=None):
        self.total = total or config.STREAM_TOTAL
        self.free = min(free or config.STREAM_FREE, self.total)
        self.live = {}                 # uid → [kitne connection, premium, aakhri time]
        self.wait = {}                 # line: number → premium
        self.seq = itertools.count()

    def _clean(self):
        now = time.monotonic()
        for k in [k for k, v in self.live.items() if v[0] <= 0 and now - v[2] > HOLD]:
            self.live.pop(k)

    def _fits(self, uid, premium, me=None):
        self._clean()
        if uid in self.live:
            return self.live[uid][0] < PER_USER
        if len(self.live) >= self.total:
            return False
        if premium:
            return not any(n < me for n, p in self.wait.items() if p) if me is not None else True
        if any(self.wait.values()):                     # premium line me hai to free ruke
            return False
        if me is not None and any(n < me for n, p in self.wait.items() if not p):
            return False
        return sum(1 for v in self.live.values() if not v[1]) < self.free

    async def enter(self, uid, premium, timeout=25):
        n = next(self.seq)
        end = time.monotonic() + timeout
        self.wait[n] = premium
        try:
            while True:
                if self._fits_me(uid, premium, n):
                    v = self.live.setdefault(uid, [0, premium, 0])
                    v[0] += 1
                    v[1] = v[1] or premium
                    v[2] = time.monotonic()
                    return True
                if time.monotonic() >= end:
                    return False
                await asyncio.sleep(0.25)
        finally:
            self.wait.pop(n, None)

    def _fits_me(self, uid, premium, n):
        mine = self.wait.pop(n)                         # khud ko line me mat gino
        try:
            return self._fits(uid, premium, n)
        finally:
            self.wait[n] = mine

    def leave(self, uid):
        v = self.live.get(uid)
        if v:
            v[0] = max(0, v[0] - 1)
            v[2] = time.monotonic()

    def busy(self):
        self._clean()
        return len(self.live)


slots = Slots()


class Meter:
    """Mahine me kitna data stream hua. Koyeb free me bahar bhejne ki had 100 GB hai."""
    CAP = 95 * 1024 ** 3

    def __init__(self):
        self.key, self.used, self.new = self.month(), 0, 0

    @staticmethod
    def month():
        return "bw:" + time.strftime("%Y-%m", time.gmtime(time.time() + 19800))

    def add(self, n):
        self.used += n
        self.new += n

    def full(self, cap):
        return cap and self.used >= self.CAP

    async def sync(self, db):
        """Har minute DB me jodo (restart par ginti na jaye). Naya mahina ho to 0 se."""
        if self.new:
            n, self.new = self.new, 0
            await db.meta.update_one({"_id": self.key}, {"$inc": {"v": n}}, upsert=True)
        self.key = self.month()
        self.used = int(await db.get_meta(self.key, 0) or 0) + self.new


meter = Meter()


class Source:
    """Telegram ke data center se 1 MB ke tukde. Har data center ka ek hi connection baar baar kaam aata hai."""

    def __init__(self):
        self.sessions = {}
        self.locks = {}

    async def _session(self, client, dc):
        from pyrogram import raw
        from pyrogram.session import Auth, Session
        lock = self.locks.setdefault(dc, asyncio.Lock())
        async with lock:
            s = self.sessions.get(dc)
            if s:
                return s
            test = await client.storage.test_mode()
            if dc == await client.storage.dc_id():
                s = Session(client, dc, await client.storage.auth_key(), test, is_media=True)
                await s.start()
            else:
                s = Session(client, dc, await Auth(client, dc, test).create(), test, is_media=True)
                await s.start()
                try:
                    ex = await client.invoke(raw.functions.auth.ExportAuthorization(dc_id=dc))
                    await s.invoke(raw.functions.auth.ImportAuthorization(id=ex.id, bytes=ex.bytes))
                except Exception:
                    await s.stop()
                    raise
            self.sessions[dc] = s
            return s

    async def _drop(self, dc):
        s = self.sessions.pop(dc, None)
        if s:
            try:
                await s.stop()
            except Exception:
                pass

    async def part(self, client, get_id, offset):
        """offset (1 MB ka guna) se ek tukda. get_id(fresh) → pyrogram FileId"""
        from pyrogram import raw
        from pyrogram.errors import FileReferenceEmpty, FileReferenceExpired, FloodWait, RPCError
        fresh = False
        for attempt in range(5):
            fid = await get_id(fresh)
            fresh = False
            try:
                s = await self._session(client, fid.dc_id)
                r = await s.invoke(raw.functions.upload.GetFile(
                    location=raw.types.InputDocumentFileLocation(
                        id=fid.media_id, access_hash=fid.access_hash, file_reference=fid.file_reference, thumb_size=""),
                    offset=offset, limit=CHUNK), sleep_threshold=20)
                if isinstance(r, raw.types.upload.File):
                    return r.bytes
                raise OSError("CDN file")
            except (FileReferenceExpired, FileReferenceEmpty):
                fresh = True
            except FloodWait as e:
                await asyncio.sleep(min(e.value, 30) + 1)
            except RPCError as e:
                log.warning("GetFile %s", e)
                if attempt >= 2:
                    raise
                await self._drop(fid.dc_id)
            except (OSError, asyncio.TimeoutError, TimeoutError) as e:
                log.warning("GetFile %s", type(e).__name__)
                await self._drop(fid.dc_id)
                await asyncio.sleep(0.5 * (attempt + 1))
        raise OSError("Telegram se tukda nahi aaya")


source = Source()


async def body(part, start, end):
    """part(offset) → bytes. start..end (dono shamil) ke bytes, ek tukda aage se laate hue."""
    at = start - start % CHUNK
    task = asyncio.ensure_future(part(at))
    try:
        while at <= end:
            data = await task
            task = None
            nxt = at + CHUNK
            if nxt <= end:
                task = asyncio.ensure_future(part(nxt))
            lo = max(0, start - at)
            hi = min(len(data), end - at + 1)
            if hi > lo:
                yield data[lo:hi]
            if len(data) < CHUNK and nxt <= end:
                raise OSError("file beech me khatam ho gayi")
            at = nxt
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def parse_range(header, total):
    """'bytes=0-99' → (0, 99). Header na ho to None, galat ho to False."""
    if not header:
        return None
    if not header.startswith("bytes=") or "," in header:
        return None
    a, _, z = header[6:].strip().partition("-")
    try:
        if a == "":
            n = int(z)
            if n <= 0:
                return False
            return max(0, total - n), total - 1
        a = int(a)
        z = min(int(z), total - 1) if z else total - 1
    except ValueError:
        return False
    return (a, z) if 0 <= a <= z else False
