import asyncio
import os
import signal

import pyrogram

import config
import main
from tests import world


def test_main_starts_and_stops(monkeypatch):
    """main.py: website → database → login → kaam, aur band karne par saaf band."""
    async def go():
        w = await world.make()
        w.post(1, "Jawan 2023.mkv")
        seen = {}

        class C(type(w)):
            def __init__(self, name, **k):
                self.__dict__.update(w.__dict__)
                seen["k"] = k

            async def start(self):
                seen["tries"] = seen.get("tries", 0) + 1
                if seen["tries"] == 1:
                    raise ConnectionError("net nahi")

            async def stop(self):
                seen["stop"] = True

            async def get_me(self):
                return world.person(w.me, "ASB", "asfilter_bot", bot=True)

            async def set_bot_commands(self, c, scope=None):
                seen[type(scope).__name__] = len(c)
        monkeypatch.setattr(pyrogram, "Client", C)
        monkeypatch.setattr(config, "PORT", 8097)
        monkeypatch.setattr(config, "BOT_TOKEN", "1:x")
        real, calls = asyncio.sleep, []
        monkeypatch.setattr(asyncio, "sleep", lambda s, *a: (calls.append(s), real(0 if s < 60 else 3600))[1])

        async def noop():
            pass
        monkeypatch.setattr(main, "connect_db", noop)
        t = asyncio.ensure_future(main.main())
        for _ in range(300):
            await real(0.01)
            if any("Bot chalu" in (m.text or "") for m in w.out):
                break
        assert seen["tries"] == 2 and 15 in calls and seen["BotCommandScopeChat"] > seen["BotCommandScopeAllPrivateChats"] >= 10 and seen["k"]["in_memory"] is True
        r, wr = await asyncio.open_connection("127.0.0.1", 8097)
        wr.write(b"GET /health HTTP/1.1\r\n\r\n")
        assert b'"bot": true' in await r.read(400)
        os.kill(os.getpid(), signal.SIGTERM)
        await asyncio.wait_for(t, 5)
        assert seen["stop"]
    asyncio.new_event_loop().run_until_complete(go())
