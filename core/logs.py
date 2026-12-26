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


def start():
    h = Keep(level=logging.WARNING)
    h.setFormatter(logging.Formatter("%(name)s: %(message)s"))
    logging.getLogger().addHandler(h)
    logging.getLogger("pyrogram").addHandler(h)
    logging.getLogger("pyrogram").propagate = False
