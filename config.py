# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Koyeb me sirf BOT_TOKEN daalna hai. Baaki sab yahan pehle se bhara hai.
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
FILE_CHANNEL = _int("FILE_CHANNEL", -1002463804038)    # yahan saari files hain
AUTH_CHANNEL = _int("AUTH_CHANNEL", -1002892671107)    # user ko ye join karna hai
LOG_CHANNEL = _int("LOG_CHANNEL", -1003099940809)      # naye user, backup, status
GROUP_ID = _int("GROUP_ID", -1005975987317)            # yahan log search karenge
CHANNEL_LINK = env("CHANNEL_LINK", "https://t.me/asbhai_bsr")   # caption ke niche wala link

# ── MongoDB (purani wali hi, purana data chhua nahi jata) ──
DATABASE_URI = env("DATABASE_URI", "mongodb+srv://arsadbhaibsr1:yp8jnsfPx43jJthu@cluster0.kzp8k.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0")
DATABASE_NAME = env("DATABASE_NAME", "arsadbhaibsr1")
# files in DB me baant kar save hoti hain (ek bhar jaye to agli)
FILE_DB_URIS = [u for u in (
    env("F_DB_URI", "mongodb+srv://forokah246:D8WpfIARQE5hRPZT@cluster0.pv6aojo.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"),
    env("S_DB_URI", "mongodb+srv://teroy33892:fNpMtrKkioyHMGEc@cluster0.ssbscwz.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"),
    env("O_DB_URI", "mongodb+srv://varex23967:Fs1gSm3vzlfVTpIb@cluster0.kvd5504.mongodb.net/?retryWrites=true&w=majority&appName=Cluster0"),
) if u]

# ── ASB Links (shortlink) ──
SHORTLINK_URL = env("SHORTLINK_URL", "up.asbrewards.online")
SHORTLINK_API = env("SHORTLINK_API", "1794e1b1d554e8e4ef51bf68dec1b883d8acd4fd")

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

# ── Stream ki line (free server chhota hai) ──
STREAM_TOTAL = _int("STREAM_TOTAL", 5)     # ek saath kitne log
STREAM_FREE = _int("STREAM_FREE", 3)       # unme se free wale kitne

# ── Group management (admin panel se on hota hai) ──
WARN_LIMIT = _int("WARN_LIMIT", 3)
SPAM_MSG_LIMIT = _int("SPAM_MSG_LIMIT", 5)
SPAM_TIME_WINDOW = _int("SPAM_TIME_WINDOW", 5)
SPAM_BLOCK_TIME = _int("SPAM_BLOCK_TIME", 60)
