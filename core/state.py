# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Poore bot me ek hi jagah: database, settings aur chalta hua client.

import time

import config
from core.store import Store

db = Store()

CAPTION = ("🎬 <b>{name}</b>\n"
           "💾 {size}{more}\n\n"
           "© <b>ASB</b> | <a href=\"" + config.CHANNEL_LINK + "\">Join karo: ASB Channel</a>")

DEFAULTS = {
    "shortlink": True, "sl_url": config.SHORTLINK_URL, "sl_api": config.SHORTLINK_API, "vhours": 24,
    "join": True, "join_req": False, "join_ch": config.AUTH_CHANNEL,
    "caption": CAPTION, "delmin": 10, "stream": True, "protect": False,
    "trial": True, "refer": True, "rose": False, "maint": False, "groups": [],
    "plans": [[7, "₹29"], [30, "₹79"], [90, "₹199"]],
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
        await db.set_meta("settings", {x: y for x, y in self.v.items() if y != DEFAULTS[x]})

    def group_ids(self):
        gid = str(config.GROUP_ID)
        # chhota (basic) group ho to asli ID bina "-100" ke hoti hai, isliye dono maan lo
        return list(dict.fromkeys([config.GROUP_ID, int("-" + gid[4:]) if gid.startswith("-100") else config.GROUP_ID, *self.v["groups"]]))

    def group_ok(self, chat_id):
        return chat_id in self.group_ids()


S = Settings()


class Bot:
    client = None
    id = 0
    username = ""
    name = "ASB Filter Bot"
    group_link = ""
    join_link = ""
    started = time.time()
    problems = {}            # setup check: {kaam: samasya}


bot = Bot()


def is_owner(uid):
    return uid == config.OWNER_ID


def premium(u):
    """User document → kya abhi premium hai (maalik hamesha)."""
    return bool(u) and (is_owner(u.get("_id")) or (u.get("pu") or 0) > time.time())


def deep(payload):
    return f"https://t.me/{bot.username}?start={payload}"
