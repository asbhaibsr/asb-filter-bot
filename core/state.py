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
    # shortlink / join
    "shortlink": True, "sl_url": config.SHORTLINK_URL, "sl_api": config.SHORTLINK_API, "vhours": 24, "tut": "",
    "join": True, "join_req": False, "join_ch": config.AUTH_CHANNEL, "approve": False,
    # files
    "channels": [config.FILE_CHANNEL], "caption": CAPTION, "delmin": 10, "protect": False,
    "stream": True, "stream_free": False, "bwcap": True,
    # search ka look
    "rstyle": "button", "card": True, "fbtn": True, "sendall": True, "timing": True, "spell": True, "padbtn": True, "color": False,
    "pm_free": False, "inline": True, "trend": True, "reqon": True,
    # premium
    "trial": True, "refer": True, "plans": [[7, "₹29"], [30, "₹79"], [90, "₹199"]],
    # baaki
    "rose": False, "maint": False, "testme": False, "groups": [],
    # 🔗 links mode (search ka result nahi, sirf hamare link) + apne aap message
    "lmode": True, "ltext": "", "lbtns": [], "acast": 12, "acast_to": "g",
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
    bad = {"start"}          # setup me jo cheez abhi theek nahi (khaali = sab theek)


bot = Bot()


def is_owner(uid):
    return uid == config.OWNER_ID


def premium(u):
    """User document → kya abhi premium hai (maalik hamesha, jab tak "aam user ban kar test" on na ho)."""
    if not u:
        return False
    if is_owner(u.get("_id")):
        return not S["testme"]
    return (u.get("pu") or 0) > time.time()


def deep(payload):
    return f"https://t.me/{bot.username}?start={payload}"
