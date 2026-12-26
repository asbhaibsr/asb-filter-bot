"""Asli library (pyrofork, aiohttp, motor) ke saath jaanch: plugin load hote hain, website sahi bytes deti hai, main.py khulta hai.
Telegram ya database se judta nahi. GitHub par har push ke baad khud chalta hai."""
import asyncio
import hashlib
import os
import subprocess
import sys
import time
import urllib.request

os.environ.update(BOT_TOKEN="123:test", PUBLIC_URL="http://127.0.0.1:8099", PORT="8099")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(sys.path[0])


async def main():
    import aiohttp
    import motor
    import pyrogram
    from pyrogram import Client, enums, raw
    from pyrogram.session import Auth, Session  # noqa: F401
    print("pyrofork", pyrogram.__version__, "| aiohttp", aiohttp.__version__, "| motor", motor.version)
    assert raw.functions.upload.GetFile and raw.types.InputDocumentFileLocation and raw.types.upload.File

    from core import access, links, stream
    from core import text as T
    from core.state import S, bot, db
    from core.store import Store, _motor
    from tests.fakes import Mongo
    assert _motor("mongodb://localhost:1")["x"]["y"].name == "y"

    c = Client("t", api_id=1, api_hash="x", bot_token="1:x", in_memory=True, plugins={"root": "plugins"}, parse_mode=enums.ParseMode.HTML)
    c.load_plugins()
    await asyncio.sleep(0.5)
    n = sum(len(v) for v in c.dispatcher.groups.values())
    print("handlers:", n)
    assert n >= 55, n

    db.__dict__.update(Store(Mongo()).__dict__)
    await db.connect()
    await S.load()
    data = os.urandom(5 * 2**20 + 777)
    name = "Pushpa 2 2024 Hindi 1080p.mp4"
    fid = T.file_key(name, len(data))
    await db.save_files([{"_id": fid, "ch": -1, "mid": 1, "z": len(data), **T.parse_file(name)}])

    class M:
        document = type("D", (), {"file_size": len(data), "mime_type": "video/mp4", "file_id": ""})
        video = audio = None

    async def media(*a, **k):
        return M

    async def part(client, get_id, off):
        return data[off:off + stream.CHUNK]
    access.media_message, stream.source.part, bot.client = media, part, object()
    from web.server import start_web
    runner = await start_web()
    base, tok = "http://127.0.0.1:8099", links.make(fid, 5, False)
    async with aiohttp.ClientSession() as h:
        async def get(path, method="GET", **head):
            async with h.request(method, base + path, headers={k.replace("_", "-"): v for k, v in head.items()}) as r:
                return r.status, r.headers, await r.read()
        st, hd, body = await get("/d/" + tok)
        assert st == 200 and body == data and "attachment" in hd["Content-Disposition"]
        st, hd, body = await get(f"/v/{tok}/x.mp4", Range="bytes=1000000-4000000")
        assert st == 206 and body == data[1000000:4000001] and hd["Content-Range"] == f"bytes 1000000-4000000/{len(data)}"
        st, hd, body = await get("/d/" + tok, method="HEAD")
        assert st == 200 and body == b"" and int(hd["Content-Length"]) == len(data), (st, hd)
        assert (await get("/d/" + tok, Range="bytes=99999999-"))[0] == 416
        st, hd, body = await get("/w/" + tok)
        assert st == 200 and b"Pushpa 2" in body and b"{{" not in body and "text/html" in hd["Content-Type"]
        assert (await get("/w/" + links.make(fid, 5, False, now=1000)))[0] == 410 and (await get("/w/xyz"))[0] == 404
        assert (await get("/ok/" + tok))[2] == b'{"ok": true, "why": "line"}'
        assert (await get("/health"))[0] == 200 and (await get("/"))[0] == 200
        got = await asyncio.gather(*(get("/d/" + links.make(fid, 100 + i, i % 2 == 0)) for i in range(5)))
        assert all(hashlib.md5(b).digest() == hashlib.md5(data).digest() for _s, _h, b in got)
    await runner.cleanup()
    print("website theek")


asyncio.get_event_loop().run_until_complete(main())
env = {**os.environ, "BOT_TOKEN": "", "PORT": "8098"}
p = subprocess.Popen([sys.executable, "main.py"], env=env)
try:
    for _ in range(40):
        time.sleep(0.5)
        try:
            print("main.py:", urllib.request.urlopen("http://127.0.0.1:8098/health").read())
            break
        except OSError:
            pass
    else:
        raise SystemExit("main.py nahi khula")
finally:
    p.kill()
print("SAB THEEK")
