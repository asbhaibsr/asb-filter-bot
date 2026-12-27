# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Chhoti website: Koyeb isi se dekhta hai ki bot zinda hai.

import html
import logging
import pathlib

from aiohttp import web

import config
from core.state import bot

log = logging.getLogger("web")
HERE = pathlib.Path(__file__).parent
NOTE = (HERE / "note.html").read_text(encoding="utf-8")
HEADERS = {"Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store", "X-Robots-Tag": "noindex",
           "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"}


def note(title, text, status):
    link = f"https://t.me/{bot.username}" if bot.username else config.CHANNEL_LINK
    body = NOTE.replace("{{TITLE}}", html.escape(title)).replace("{{TEXT}}", html.escape(text)).replace("{{LINK}}", html.escape(link))
    return web.Response(text=body, content_type="text/html", status=status, headers=HEADERS)


async def home(request):
    return note("ASB Group Guard chal raha hai", "Group ko surakshit rakhne ke liye Telegram par bot kholo.", 200)


async def health(request):
    return web.json_response({"ok": True, "bot": bool(bot.client)})


def make_app():
    app = web.Application()
    app.router.add_get("/", home)
    app.router.add_get("/health", health)
    return app


async def start_web():
    runner = web.AppRunner(make_app(), access_log=None)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", config.PORT).start()
    log.info("website port %s par chalu", config.PORT)
    return runner
