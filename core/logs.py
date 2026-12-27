# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Aakhri galtiyan yaad rakho, taaki /logs me bot ke andar hi dikhen (Koyeb kholne ki zaroorat nahi).

import logging
import re
import time
from collections import deque

import config

LINES = deque(maxlen=60)
_HIDE = re.compile(r"\b\d{6,12}:[\w-]{30,}\b|mongodb(\+srv)?://\S+")


class Keep(logging.Handler):
    def emit(self, rec):
        try:
            text = self.format(rec)
        except Exception:
            return
        if config.BOT_TOKEN:
            text = text.replace(config.BOT_TOKEN, "***")
        LINES.append(time.strftime("%d %b %H:%M", time.gmtime(time.time() + 19800)) + " " + _HIDE.sub("***", text)[-900:])
        owner_note(rec, _HIDE.sub("***", text))


# v-links (Asad): "chhoti si galti bhi bot khud bata de" — galti maalik ko Telegram par (1 min me ek saath, wahi galti 30 min me ek baar)
OUT = []
SEEN = {}
_NOISE = re.compile(r"FloodWait|Sleeping for|Retrying|Connection lost|Reconnecting|Waiting for|message is not modified|MESSAGE_NOT_MODIFIED|QUERY_ID_INVALID", re.I)


def owner_note(rec, text):
    try:
        if rec.levelno < logging.WARNING or _NOISE.search(text):
            return
        sig = re.sub(r"\d+", "#", text)[:90]
        now = time.time()
        s = SEEN.get(sig)
        if s and now - s[0] < 1800:
            s[1] += 1
            return
        if len(SEEN) > 3000:
            SEEN.clear()
        SEEN[sig] = [now, 0]
        if len(OUT) < 60:
            OUT.append(("🔴" if rec.levelno >= logging.ERROR else "🟡", text[-400:], sig))
    except Exception:
        pass


async def flush_owner(client):
    """jobs har minute chalata hai."""
    if not OUT or not config.OWNER_ID:
        return
    rows = OUT[:14]
    del OUT[:14]
    lines = []
    for ic, t, sig in rows:
        n = (SEEN.get(sig) or [0, 0])[1]
        t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f"{ic} <code>{t}</code>" + (f" (+{n})" if n else ""))
    try:
        await client.send_message(config.OWNER_ID, "🐞 <b>ASB Guard — galti pakdi gayi</b>\n\n" + "\n\n".join(lines)[:3800])
    except Exception:
        pass


def start():
    h = Keep(level=logging.WARNING)
    h.setFormatter(logging.Formatter("%(name)s: %(message)s"))
    logging.getLogger().addHandler(h)
    logging.getLogger("pyrogram").addHandler(h)
    logging.getLogger("pyrogram").propagate = False
