# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Chhoti website: stream / download page aur file dena. Koyeb isi se dekhta hai ki bot zinda hai.

import html
import json
import logging
import mimetypes
import pathlib
import time
from urllib.parse import quote

from aiohttp import web

import config
from core import access, links, stream
from core.state import S, bot, db
from core.text import size

log = logging.getLogger("web")
HERE = pathlib.Path(__file__).parent
PAGE = (HERE / "watch.html").read_text(encoding="utf-8")
NOTE = (HERE / "note.html").read_text(encoding="utf-8")
HEADERS = {"Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "X-Robots-Tag": "noindex",
           "Content-Security-Policy": "default-src 'none'; media-src 'self'; connect-src 'self'; img-src 'self' data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}
MIME = {".mkv": "video/x-matroska", ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".avi": "video/x-msvideo", ".mov": "video/quicktime", ".ts": "video/mp2t"}


def note(title, text, status):
    link = f"https://t.me/{bot.username}" if bot.username else config.CHANNEL_LINK
    body = NOTE.replace("{{TITLE}}", html.escape(title)).replace("{{TEXT}}", html.escape(text)).replace("{{LINK}}", html.escape(link))
    return web.Response(text=body, content_type="text/html", status=status, headers=HEADERS)


def mime_of(name, given=""):
    ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return MIME.get(ext) or given or mimetypes.guess_type(name)[0] or "application/octet-stream"


async def ticket(request):
    """Link ki jaanch. Wapas: (file, uid, exp, premium) ya Response (galti ka page)."""
    t = links.read(request.match_info["tok"])
    if not t:
        return note("Link sahi nahi hai", "Bot me jaakar file dobara kholo, naya link mil jayega.", 404)
    fid, uid, exp, prem = t
    if exp < time.time():
        return note("Link ka time khatam ho gaya", "Bot me file dobara dabao, naya link turant mil jayega.", 410)
    if not S["stream"] or not bot.client:
        return note("Stream abhi band hai", "Thodi der baad aana. File bot me seedhi mil jayegi.", 503)
    if stream.meter.full(S["bwcap"]):
        return note("Is mahine ka stream poora ho gaya", "File bot me Telegram par seedhi milegi. Stream agle mahine phir chalu hoga.", 503)
    d = await db.file(fid)
    if not d:
        return note("File nahi mili", "Ye file hata di gayi hai. Group me dobara search karo.", 404)
    return d, uid, exp, prem


async def home(request):
    return note("ASB Filter Bot chal raha hai", "File lene ke liye Telegram par bot kholo.", 200)


async def health(request):
    return web.json_response({"ok": True, "bot": bool(bot.client), "stream": stream.slots.busy()})


async def watch(request):
    t = await ticket(request)
    if isinstance(t, web.StreamResponse):
        return t
    d, uid, exp, prem = t
    tok = request.match_info["tok"]
    name = d["name"]
    video = mime_of(name, d.get("mt") or "").startswith("video")
    data = {"tok": tok, "name": name, "left": int(exp - time.time()), "video": video, "prem": prem,
            "file": f"/v/{tok}/{quote(name)}", "down": f"/d/{tok}", "bot": bot.username}
    facts = [("Size", size(d.get("z")))]
    if d.get("s") is not None:
        facts.append(("Season", str(d["s"]) + (f", ep {d['e']}" if d.get("e") is not None else "")))
    if d.get("q"):
        facts.append(("Quality", d["q"]))
    if d.get("l"):
        facts.append(("Bhasha", ", ".join(d["l"][:3])))
    page = (PAGE.replace("{{NAME}}", html.escape(name))
            .replace("{{FACTS}}", "".join(f"<div><dt>{html.escape(k)}</dt><dd>{html.escape(v)}</dd></div>" for k, v in facts))
            .replace("{{DATA}}", json.dumps(data).replace("<", "\\u003c"))
            .replace("{{GAMES}}", html.escape(config.ASB_GAMES)).replace("{{LINKS}}", html.escape(config.ASB_LINKS))
            .replace("{{REWARDS}}", html.escape(config.ASB_REWARDS_BOT)).replace("{{CHANNEL}}", html.escape(config.CHANNEL_LINK)))
    return web.Response(text=page, content_type="text/html", headers=HEADERS)


async def can(request):
    """Page poochta hai: abhi jagah hai ya line lagi hai?"""
    t = links.read(request.match_info["tok"])
    if not t or t[2] < time.time():
        return web.json_response({"ok": False, "why": "old"}, headers=HEADERS)
    return web.json_response({"ok": stream.slots._fits(t[1], t[3]), "why": "line"}, headers=HEADERS)


async def send(request, inline):
    t = await ticket(request)
    if isinstance(t, web.StreamResponse):
        return t
    d, uid, exp, prem = t
    m = await access.media_message(bot.client, d)
    if not m:
        return note("File nahi mili", "Ye file channel se hata di gayi hai.", 404)
    media = access.media_of(m)
    total = int(media.file_size or 0)
    if not total:
        return note("File nahi mili", "Is file ka size pata nahi chala.", 404)
    rng = stream.parse_range(request.headers.get("Range"), total)
    if rng is False:
        return web.Response(status=416, headers={"Content-Range": f"bytes */{total}"})
    start, end = rng or (0, total - 1)
    name = d["name"]
    ascii_name = "".join(c if c.isascii() and c.isprintable() and c not in '"\\' else "_" for c in name)
    head = {
        "Content-Type": mime_of(name, getattr(media, "mime_type", "") or ""),
        "Content-Length": str(end - start + 1),
        "Accept-Ranges": "bytes",
        "Content-Disposition": f"{'inline' if inline else 'attachment'}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "private, max-age=3600",
        "ETag": f'"{d["_id"]}"',
        "X-Content-Type-Options": "nosniff",
    }
    if rng:
        head["Content-Range"] = f"bytes {start}-{end}/{total}"
    status = 206 if rng else 200
    if request.method == "HEAD":
        return web.Response(status=status, headers=head)
    if not await stream.slots.enter(uid, prem):
        r = note("Abhi line lagi hai", "Bahut log ek saath dekh rahe hain. 1 minute baad dobara kholo. Premium walon ko pehle jagah milti hai.", 503)
        r.headers["Retry-After"] = "30"
        return r
    try:
        async def file_id(fresh):
            from pyrogram.file_id import FileId
            mm = await access.media_message(bot.client, d, fresh=fresh)
            if not mm:
                raise OSError("file hat gayi")
            return FileId.decode(access.media_of(mm).file_id)

        async def part(offset):
            return await stream.source.part(bot.client, file_id, offset)

        out = web.StreamResponse(status=status, headers=head)
        started = False
        chunks = stream.body(part, start, end)
        try:
            async for piece in chunks:
                if not started:                          # pehla tukda aane par hi header bhejo, taaki galti ho to saaf page dikhe
                    await out.prepare(request)
                    started = True
                await out.write(piece)
                stream.meter.add(len(piece))
            await out.write_eof()
            return out
        except (ConnectionResetError, ConnectionError) as e:
            log.info("user ne band kiya: %s", type(e).__name__)
            return out
        except Exception as e:
            log.warning("stream ruka: %s", e)
            if not started:
                return note("Stream shuru nahi hua", "Telegram se file nahi aayi. Thodi der baad dobara kholo.", 502)
            if request.transport:
                request.transport.close()                # adhoori file ko poori mat dikhao
            return out
        finally:
            await chunks.aclose()
    finally:
        stream.slots.leave(uid)


async def view(request):
    return await send(request, True)


async def download(request):
    return await send(request, False)


def make_app():
    app = web.Application()
    app.router.add_get("/", home)
    app.router.add_get("/health", health)
    app.router.add_get("/w/{tok}", watch)
    app.router.add_get("/ok/{tok}", can)
    app.router.add_get("/v/{tok}/{name}", view)
    app.router.add_get("/d/{tok}", download)
    return app


async def start_web():
    runner = web.AppRunner(make_app(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()
    log.info("website port %s par chalu", config.PORT)
    return runner
