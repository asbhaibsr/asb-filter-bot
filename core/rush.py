# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Group me bheed ka system. Telegram ek group me 1 minute me 20 se zyada message nahi bhejne deta,
# isliye bot khud ginta hai aur line lagata hai: premium pehle, baaki apni baari se.

import asyncio
import itertools
import time
from collections import defaultdict, deque

LIMIT, WINDOW = 18, 60


class Line:
    def __init__(self, limit=LIMIT, window=WINDOW):
        self.limit, self.window = limit, window
        self.sent = defaultdict(deque)
        self.wait = defaultdict(list)
        self.seq = itertools.count()

    def _room(self, chat):
        d, now = self.sent[chat], time.monotonic()
        while d and now - d[0] > self.window:
            d.popleft()
        return len(d) < self.limit

    def busy(self, chat):
        return bool(self.wait[chat]) or not self._room(chat)

    async def enter(self, chat, premium=False, timeout=75):
        me = (0 if premium else 1, next(self.seq))
        q = self.wait[chat]
        q.append(me)
        end = time.monotonic() + timeout
        try:
            while True:
                if self._room(chat) and min(q) == me:
                    self.sent[chat].append(time.monotonic())
                    return True
                if time.monotonic() >= end:
                    return False
                await asyncio.sleep(0.4)
        finally:
            q.remove(me)


line = Line()
