# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🖼 Sticker / GIF / photo rokna — free Koyeb (512 MB) par chalne layak, bina bhaari AI ke:
#   1. Wahi file (Telegram ki file_unique_id) → turant pakdi
#   2. Poora sticker pack ek baar me band (pack ka naam)
#   3. "Fingerprint" (dHash): chhoti photo ko 9x8 grey bana kar 64 bit ka nishan. Size badla ho, compress hui ho,
#      halka crop / rang badla ho, tab bhi nishan lagbhag wahi rehta hai → milta julta = band
#   4. 🔞 Bot ka apna model (core/nsfw.py): har nayi photo / sticker / GIF / video ko khud dekh kar gandi pakadta hai.
#      Koi key, koi internet, koi paisa nahi. Group /settings me on / off aur "had" (kam / theek / sakht).
#   5. (Optional, extra) OpenAI moderation: Koyeb me OPENAI_API_KEY ho to "AI photo check" bhi on kar sakte ho.

import asyncio
import base64
import io
import logging
import time

import aiohttp

import config

log = logging.getLogger("media")
FP = {}                 # file_unique_id → fingerprint
AI = {}                 # file_unique_id → (gandi?, kab)
_AI_LAST = [0.0]
NEAR = 10               # 64 me se itne bit tak farak = wahi photo maano


def info(m):
    """Message → (kind, unique_id, pack, chhoti photo ka file_id) ya None"""
    if m.sticker:
        s = m.sticker
        th = (s.thumbs or [None])[0]
        return "sticker", s.file_unique_id, s.set_name or "", (th.file_id if th else (s.file_id if not (s.is_animated or s.is_video) else None))
    if m.animation:
        a = m.animation
        th = (a.thumbs or [None])[0]
        return "gif", a.file_unique_id, "", th.file_id if th else None
    if m.photo:
        p = m.photo
        th = (p.thumbs or [None])[0]
        return "photo", p.file_unique_id, "", (th.file_id if th else p.file_id)
    if m.video:
        v = m.video
        th = (v.thumbs or [None])[0]
        return "video", v.file_unique_id, "", th.file_id if th else None
    if m.document and (m.document.mime_type or "").startswith("image/"):
        d = m.document
        th = (d.thumbs or [None])[0]
        return "photo", d.file_unique_id, "", th.file_id if th else (d.file_id if (d.file_size or 0) < 3_000_000 else None)
    return None


def pick(m):
    """Model ko kya dikhana hai → (unique_id, file_id, video?) ya None.
    Chhoti file ho to asli file (GIF / video ke 3 frame), warna Telegram ka thumbnail."""
    def best_thumb(thumbs):
        thumbs = [x for x in (thumbs or []) if x]
        big = [x for x in thumbs if (getattr(x, "width", 0) or 0) >= 200]
        pool = big or thumbs
        return min(pool, key=lambda x: getattr(x, "width", 0) or 0).file_id if big else (max(pool, key=lambda x: getattr(x, "width", 0) or 0).file_id if pool else None)
    if m.sticker:
        s = m.sticker
        if s.is_video:
            return (s.file_unique_id, s.file_id, True) if (s.file_size or 0) <= 1_500_000 else (s.file_unique_id, best_thumb(s.thumbs), False)
        if s.is_animated:                                   # .tgs: sirf thumbnail
            return s.file_unique_id, best_thumb(s.thumbs), False
        return s.file_unique_id, s.file_id, False           # webp photo jaisa
    if m.animation or m.video:
        v = m.animation or m.video
        from core.nsfw import MAX_VIDEO
        if (v.file_size or 0) and v.file_size <= MAX_VIDEO:
            return v.file_unique_id, v.file_id, True
        return v.file_unique_id, best_thumb(v.thumbs), False
    if m.photo:
        p = m.photo
        return p.file_unique_id, (best_thumb(p.thumbs) or p.file_id), False
    if m.document and (m.document.mime_type or "").startswith("image/"):
        d = m.document
        if (d.file_size or 0) < 3_000_000:
            return d.file_unique_id, d.file_id, False
        return d.file_unique_id, best_thumb(d.thumbs), False
    return None


def dhash(data):
    """Photo ke bytes → 64 bit ka nishan (Pillow chahiye)"""
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(data))
        img.seek(0)
        img = img.convert("L").resize((9, 8), Image.LANCZOS)
        px = list(img.tobytes())
        bits = 0
        for row in range(8):
            for col in range(8):
                bits = (bits << 1) | (px[row * 9 + col] > px[row * 9 + col + 1])
        return bits
    except Exception as e:
        log.info("dhash: %s", type(e).__name__)
        return None


def near(a, b, limit=NEAR):
    return a is not None and b is not None and bin(int(a) ^ int(b)).count("1") <= limit


async def download(client, file_id):
    try:
        f = await client.download_media(file_id, in_memory=True)
        return f.getvalue() if hasattr(f, "getvalue") else None
    except Exception as e:
        log.info("download: %s", type(e).__name__)
        return None


async def fingerprint(client, uid, thumb_id):
    if uid in FP:
        return FP[uid]
    if not thumb_id:
        return None
    data = await download(client, thumb_id)
    fp = await asyncio.to_thread(dhash, data) if data else None
    if len(FP) > 8000:
        FP.clear()
    FP[uid] = fp
    return fp


def _jpeg(data):
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(data))
        img.seek(0)
        img = img.convert("RGB")
        img.thumbnail((512, 512))
        out = io.BytesIO()
        img.save(out, "JPEG", quality=80)
        return out.getvalue()
    except Exception:
        return None


async def ai_nsfw(client, uid, thumb_id):
    """OpenAI moderation (sirf jab key ho). Wapas: True / False / None (pata nahi)."""
    key = config.OPENAI_API_KEY
    if not key or not thumb_id:
        return None
    hit = AI.get(uid)
    if hit and time.time() - hit[1] < 86400:
        return hit[0]
    if time.time() - _AI_LAST[0] < 1:                     # free had: 1 second me ek
        return None
    _AI_LAST[0] = time.time()
    data = await download(client, thumb_id)
    jpg = await asyncio.to_thread(_jpeg, data) if data else None
    if not jpg:
        return None
    body = {"model": "omni-moderation-latest", "input": [{"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(jpg).decode()}}]}
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as http:
            async with http.post("https://api.openai.com/v1/moderations", json=body, headers={"Authorization": "Bearer " + key}) as r:
                j = await r.json(content_type=None)
        res = (j.get("results") or [{}])[0]
        cats = res.get("categories") or {}
        bad = bool(cats.get("sexual") or cats.get("sexual/minors") or cats.get("violence/graphic"))
    except Exception as e:
        log.warning("AI photo check: %s", type(e).__name__)
        return None
    if len(AI) > 8000:
        AI.clear()
    AI[uid] = (bad, time.time())
    return bad


async def check(client, m, rules, ai=False, level=None):
    """Wapas: (rokna hai?, wajah 'media' / 'nsfw', mila hua rule ya model ka score 0..1)
    level: group ki "gandi photo had" (low / medium / high) — None = bot ka model band"""
    got = info(m)
    if not got:
        return False, "", None
    kind, uid, pack, thumb = got
    fps = []
    for r in rules or []:
        if r["k"] == "uid" and r["key"] == uid:
            return True, "media", r
        if r["k"] == "pack" and pack and r["key"].lower() == pack.lower():
            return True, "media", r
        if r["k"] == "fp" and r.get("fp") is not None:
            fps.append(r)
    if fps:
        fp = await fingerprint(client, uid, thumb)
        for r in fps:
            if near(fp, int(r["fp"], 16) if isinstance(r["fp"], str) else r["fp"]):
                return True, "media", r
    if level:
        from core import nsfw
        if uid not in nsfw.OK:
            thr = nsfw.LEVELS.get(level, nsfw.LEVELS["medium"])
            hit = nsfw.SCORES.get(uid)
            if hit and hit[0] >= thr:
                return True, "nsfw", hit[0]
            if not hit and nsfw.BAD_FP and thumb:              # pehle pakdi gandi photo dobara (alag file)?
                fp = await fingerprint(client, uid, thumb)
                if fp is not None and any(near(fp, b, 6) for b in nsfw.BAD_FP):
                    return True, "nsfw", 1.0
            got2 = pick(m)
            if got2 and got2[1] and not hit:
                s = await nsfw.score(client, uid, got2[1], got2[2], stop_at=thr)
                if s is not None and s >= thr:
                    fp = await fingerprint(client, uid, thumb) if thumb else None
                    nsfw.remember_bad(fp)
                    nsfw.STATS["bad"] += 1
                    from core import gm
                    await gm.nsfw_save(uid, True, s, fp)
                    return True, "nsfw", s
    if ai and await ai_nsfw(client, uid, thumb):
        return True, "nsfw", None
    return False, "", None
