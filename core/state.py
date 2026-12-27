# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Poore bot me ek hi jagah: database, settings aur chalta hua client.

import time

import config
from core.store import Store

db = Store()

DEFAULTS = {
    "groups": [],          # maalik ne jin groups ko ijazat di (sirf inhi me bot kaam karta hai)
    "blocked": [],         # jin groups ko maalik ne mana kiya
    "maint": False,        # bot band (sirf maalik use kar sake)
    # 🔗 ASB links: bot me koi bhi message likhe to hamare channel + kamai ke button
    "lmode": True, "lgroup": False, "ltext": "", "lbtns": [],
    "delmin": 10,
}


class Settings:
    def __init__(self):
        self.v = dict(DEFAULTS)

    def __getitem__(self, k):
        return self.v[k]

    async def load(self):
        saved = await db.get_meta("settings", {}) or {}
        self.v = {**DEFAULTS, **{k: v for k, v in saved.items() if k in DEFAULTS}}

    async def put(self, k, v):
        assert k in DEFAULTS
        self.v[k] = v
        saved = await db.get_meta("settings", {}) or {}       # purani (movie wali) settings bhi waisi hi rahen
        saved.update({x: y for x, y in self.v.items()})
        await db.set_meta("settings", saved)

    def group_ids(self):
        own = []
        for g in config.OWN_GROUPS:
            gid = str(g)
            # chhota (basic) group ho to asli ID bina "-100" ke hoti hai, isliye dono maan lo
            own += [g, int("-" + gid[4:]) if gid.startswith("-100") else g]
        return list(dict.fromkeys([*own, *self.v["groups"]]))

    def own_group(self, chat_id):
        return chat_id in config.OWN_GROUPS or any(str(g) == "-100" + str(chat_id).lstrip("-") for g in config.OWN_GROUPS)

    def group_ok(self, chat_id):
        return chat_id in self.group_ids()

    async def approve(self, chat_id):
        if not self.group_ok(chat_id):
            await self.put("groups", self.v["groups"] + [chat_id])
        if chat_id in self.v["blocked"]:
            await self.put("blocked", [g for g in self.v["blocked"] if g != chat_id])

    async def disapprove(self, chat_id):
        if chat_id in self.v["groups"]:
            await self.put("groups", [g for g in self.v["groups"] if g != chat_id])
        if chat_id not in self.v["blocked"]:
            await self.put("blocked", self.v["blocked"] + [chat_id])


S = Settings()


class Bot:
    client = None
    id = 0
    username = ""
    name = "ASB Filter Bot"
    group_link = ""
    join_link = ""
    started = time.time()


bot = Bot()


def is_owner(uid):
    return uid == config.OWNER_ID


def deep(payload):
    return f"https://t.me/{bot.username}?start={payload}"
