# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Koyeb me sirf BOT_TOKEN daalna hai (Koyeb wala purana setup waisa hi chalega). Baaki sab yahan pehle se bhara hai.
# Kuch badalna ho to Koyeb me usi naam ka variable daal do, ya bot me /admin se badlo.
# Is file me private cheezein hain, isliye ye repo hamesha PRIVATE rakhna.

import os

env = os.environ.get


def _int(name, default):
    try:
        return int(env(name, "") or default)
    except ValueError:
        return default


# ── Telegram ──
BOT_TOKEN = env("BOT_TOKEN", "").strip()
API_ID = _int("API_ID", 29970536)
API_HASH = env("API_HASH", "f4bfdcdd4a5c1b7328a7e4f25f024a09")

# ── Maalik ──
OWNER_ID = _int("OWNER_ID", 7315805581)
OWNER_USERNAME = env("OWNER_USERNAME", "asbhaibsr").lstrip("@")

# ── Channel / group ──
LOG_CHANNEL = _int("LOG_CHANNEL", -1003099940809)      # naye user, backup, status
GROUP_ID = _int("GROUP_ID", -1004474565575)            # aapka main group (hamesha chalu, bot isi ka link deta hai)
# Aapke apne group: hamesha chalu, bina "Haan" button ke. Koyeb me EXTRA_GROUPS="-100…,-100…" se aur jod sakte ho.
OWN_GROUPS = list(dict.fromkeys([GROUP_ID, -1004474565575, -1005975987317] +
                                [int(x) for x in env("EXTRA_GROUPS", "").replace(",", " ").split() if x.lstrip("-").isdigit()]))
CHANNEL_LINK = env("CHANNEL_LINK", "https://t.me/asbhai_bsr")

# ── MongoDB (purani wali hi, purana data chhua nahi jata) ──
DATABASE_URI = env("DATABASE_URI", "mongodb+srv://arsadbhaibsr1:yp8jnsfPx43jJthu@cluster0.kzp8k.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
DATABASE_NAME = env("DATABASE_NAME", "arsadbhaibsr1")
# Purani movie files wali 3 DB (F_DB_URI, S_DB_URI, O_DB_URI) ab bot nahi kholta. Unka data waisa hi pada hai, kuch delete nahi hua.

# ── ASB Rewards section ke link ──
ASB_REWARDS_BOT = env("ASB_REWARDS_BOT", "https://t.me/ASBFreeCodesBot")
ASB_GAMES = env("ASB_GAMES", "https://asbrewards.online/tn/games")
ASB_LINKS = env("ASB_LINKS", "https://up.asbrewards.online/")
ASB_WEBSITE = env("ASB_WEBSITE", "https://asbrewards.online/")
FREECODES_LINK = env("FREECODES_LINK", "https://t.me/asfreecodes")
PROOF_LINK = env("PROOF_LINK", "https://t.me/+_AFQYKV8UNdjMjFl")      # Payment Proof channel

# ── Server (Koyeb PORT aur domain khud deta hai) ──
PORT = _int("PORT", 8000)
_domain = env("PUBLIC_URL", "") or env("KOYEB_PUBLIC_DOMAIN", "") or env("RENDER_EXTERNAL_URL", "")
PUBLIC_URL = ("https://" + _domain.replace("https://", "").replace("http://", "").strip("/")) if _domain else ""

# ── Group management ──
WARN_LIMIT = _int("WARN_LIMIT", 3)
SPAM_MSG_LIMIT = _int("SPAM_MSG_LIMIT", 5)
SPAM_TIME_WINDOW = _int("SPAM_TIME_WINDOW", 5)
SPAM_BLOCK_TIME = _int("SPAM_BLOCK_TIME", 60)

# ── (optional) AI se gandi photo / GIF pehchanna ──
# Koyeb me OPENAI_API_KEY daalo to /settings me "🤖 AI photo check" chalu kar sakte ho. Bina key ke baaki sab chalta hai.
OPENAI_API_KEY = env("OPENAI_API_KEY", "").strip()
RAID_JOINS = _int("RAID_JOINS", 10)                    # 1 minute me itne log aaye = raid
RAID_LOCK_MIN = _int("RAID_LOCK_MIN", 15)              # raid par itne minute lockdown
