# ASB Filter Bot
# Copyright by - @asbhaibsr

import asyncio
import logging
import os
import signal
import sys
import time

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s: %(message)s", datefmt="%H:%M:%S")
logging.getLogger("pyrogram").setLevel(logging.ERROR)
log = logging.getLogger("main")

import config


async def connect_db():
    from core.state import S, db
    wait = 5
    while True:
        try:
            await db.connect()
            await S.load()
            log.info("database judi: %s", ", ".join(n for n, _c, _d in db.files))
            return
        except Exception as e:
            log.error("Database nahi judi (%s). %s sec me dobara…", type(e).__name__, wait)
            await asyncio.sleep(wait)
            wait = min(wait * 2, 60)


async def login():
    from pyrogram import Client, enums
    from pyrogram.errors import AccessTokenExpired, AccessTokenInvalid, FloodWait
    while True:
        client = Client("asb_filter", api_id=config.API_ID, api_hash=config.API_HASH, bot_token=config.BOT_TOKEN, in_memory=True,
                        workers=24, plugins={"root": "plugins"}, parse_mode=enums.ParseMode.HTML, sleep_threshold=60, max_concurrent_transmissions=4)
        try:
            await client.start()
            return client
        except (AccessTokenInvalid, AccessTokenExpired):
            log.error("BOT_TOKEN galat hai! @BotFather se sahi token lekar Koyeb me daalo.")
            await asyncio.sleep(300)
        except FloodWait as e:
            log.error("Telegram ne %s sec rukne ko kaha", e.value)
            await asyncio.sleep(e.value + 5)
        except Exception as e:
            log.error("Telegram se nahi juda (%s: %s). 15 sec me dobara…", type(e).__name__, e)
            await asyncio.sleep(15)


async def main():
    from web.server import start_web
    await start_web()                                      # sabse pehle website, taaki Koyeb bot ko zinda maane
    if not config.BOT_TOKEN:
        log.error("BOT_TOKEN khaali hai! Koyeb → Environment variables me BOT_TOKEN daalo.")
        await asyncio.Event().wait()
    await connect_db()
    client = await login()

    from pyrogram.types import BotCommand

    from core import jobs
    from core.state import bot
    me = await client.get_me()
    bot.client, bot.id, bot.username, bot.name, bot.started = client, me.id, me.username, me.first_name, time.time()
    log.info("@%s chalu", me.username)
    try:
        await client.set_bot_commands([BotCommand("start", "Bot shuru karo"), BotCommand("premium", "Premium dekho"), BotCommand("me", "Mera account"),
                                       BotCommand("redeem", "Gift code dalo"), BotCommand("asb", "ASB Rewards, Games, Links"), BotCommand("help", "Madad")])
    except Exception as e:
        log.warning("commands: %s", e)
    tasks = jobs.start_all(client)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for s in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(s, stop.set)
        except NotImplementedError:
            pass
    await stop.wait()
    for t in tasks:
        t.cancel()
    try:
        await asyncio.wait_for(client.stop(), 10)
    except Exception:
        pass


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.getcwd())
    asyncio.get_event_loop().run_until_complete(main())
