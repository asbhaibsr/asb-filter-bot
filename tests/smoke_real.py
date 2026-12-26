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
    assert n >= 78, n

    # asli filter: har command aur har button sahi function tak pahunchta hai ya nahi
    import config
    from core import jobs
    from pyrogram import types
    from pyrogram.handlers import CallbackQueryHandler, MessageHandler
    from pyrogram.types.messages_and_media.message import Str
    c.me = types.User(id=999, is_bot=True, username="asfilter_bot", first_name="B")
    ali, boss = types.User(id=5, first_name="Ali"), types.User(id=config.OWNER_ID, first_name="A")

    async def who(up, kind):
        got = []
        for g in sorted(c.dispatcher.groups):
            for h in c.dispatcher.groups[g]:
                if isinstance(h, kind) and await h.check(c, up):
                    got.append(getattr(h, "original_callback", h.callback).__name__)
                    break
        return got

    def msg(user, text, chat=None):
        typ = enums.ChatType.SUPERGROUP if chat else enums.ChatType.PRIVATE
        return types.Message(id=1, chat=types.Chat(id=chat or user.id, type=typ, title="G"), from_user=user, text=Str(text), outgoing=False)
    S.v["groups"] = [-1001]
    for cmd, _d in jobs.USER_CMDS:
        assert [x for x in await who(msg(ali, "/" + cmd), MessageHandler)] in (["start_cmd"], ["simple_cmds"]), (cmd, await who(msg(ali, "/" + cmd), MessageHandler))
    for cmd, _d in jobs.OWNER_CMDS:
        assert len(await who(msg(boss, "/" + cmd + " x"), MessageHandler)) == 1, cmd
        assert await who(msg(ali, "/" + cmd + " x"), MessageHandler) == [], cmd
    for cmd, _d in jobs.GROUP_CMDS:
        got = await who(msg(ali, f"/{cmd}@asfilter_bot x", -1001), MessageHandler)
        assert got and got[0] in ("group_cmds", "group_help"), (cmd, got)
    assert await who(msg(ali, "asb film", -1001), MessageHandler) == ["group_search"] and await who(msg(ali, "asb film"), MessageHandler) == ["pm_text"]
    for data, fn in {"home": "menu_btn", "prem": "menu_btn", "me": "menu_btn", "top": "menu_btn", "sp": "menu_btn", "x": "menu_btn", "adm": "admin_btn", "a|stats": "admin_btn",
                     "t|stream|set": "admin_btn", "v|rstyle|list": "admin_btn", "gp|5|30": "admin_btn", "ga|-1001": "admin_btn", "ca|file|-1001": "admin_btn", "cx|-1001|y": "admin_btn",
                     "df|0123456789ab": "admin_btn", "color|on": "admin_btn", "bc|go|5": "admin_btn", "buy|30": "buy_btn", "j|f_0123456789ab": "joined_btn", "g|0123456789ab": "get_btn",
                     "g|a_01234567": "get_btn", "nl|0123456789ab": "new_link_btn", "al|0": "alert_del", "rq|abcd1234": "request_btn", "dy|abcd1234": "did_you_mean",
                     **{f"s|01234567|{k}|0": "search_btn" for k in "mpnlqsey"}}.items():
        q = types.CallbackQuery(id="1", from_user=ali, chat_instance="1", message=msg(ali, "x"), data=data)
        assert await who(q, CallbackQueryHandler) == [fn], (data, await who(q, CallbackQueryHandler))
    print("saare command aur button sahi jagah")
    from core import results, rich, ui
    from core.state import bot as B0
    B0.username = "asfilter_bot"
    for st in ("button", "list", "number"):
        S.v["rstyle"] = st
        assert results.demo()
    k = ui.home_kb(True)
    assert rich.pack(k)["inline_keyboard"] and any(b.get("style") for r in rich.pack(k)["inline_keyboard"] for b in r)
    await k.write(c)                                        # asli Telegram ke roop me badalta hai
    from pyrogram.types import InlineQueryResultArticle, InputTextMessageContent
    InlineQueryResultArticle(title="a", description="b", id="c", input_message_content=InputTextMessageContent("x", disable_web_page_preview=True), reply_markup=k)
    S.v["rstyle"] = "button"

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
