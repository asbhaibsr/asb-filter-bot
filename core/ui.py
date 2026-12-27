# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Bot ke message aur button ek jagah — likhawat badalni ho to yahin.

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config
from core.state import bot
from core.util import esc


def b(text, data):
    return InlineKeyboardButton(text, callback_data=data)


def u(text, url):
    return InlineKeyboardButton(text, url=url)


def kb(*rows):
    return InlineKeyboardMarkup([r for r in rows if r])


BACK = [b("⬅️ Wapas", "home")]


def add_btn():
    return [u("➕ Mujhe apne group me jodo", f"https://t.me/{bot.username}?startgroup=true")] if bot.username else []


LINE = "━━━━━━━━━━━━━━━━"


def home_text(user_name):
    return (f"🛡 <b>ASB Group Guard</b>\n{LINE}\n"
            f"Salam <b>{esc(user_name)}</b>! Main aapke Telegram group ka 24x7 pehredaar hoon.\n\n"
            "🧠 Gaali pakadta hoon — Hindi, Hinglish, English, badli spelling bhi\n"
            "🔞 Gandi photo / GIF / sticker — khud dekh kar hatata hoon\n"
            "🛡 Spam, fraud link, raid, nakli admin — turant rok\n"
            "⚠️ Warning → mute → ban, sab button se\n"
            "🌙 Night mode, captcha, welcome, rules, notes, /top\n\n"
            "⚡ <b>3 step:</b> group me jodo → admin banao → group me /settings")


def home_kb(owner=False):
    return kb(add_btn(),
              [b("📖 Commands", "help"), b("🚀 Kaise lagayein", "h|setup")],
              [b("🎁 ASB Rewards", "asb")],
              [b("🛠 Admin panel", "adm")] if owner else [])


# 📖 Madad: har hissa alag page, button se (wahi message badalta hai)
HELP_SECTIONS = {
    "setup": ("🚀 Kaise lagayein", (
        "1️⃣ Niche <b>➕ Group me jodo</b> dabao aur group chuno\n"
        "2️⃣ Mujhe <b>admin</b> banao: delete, ban, pin, invite, info badlo\n"
        "3️⃣ Group me <b>/settings</b> likho — sab kuch button se on / off\n\n"
        "✅ Bas! Ab gaali, gandi photo, spam, fraud link, raid sab khud rukte hain.\n"
        "💡 Kisi member ko bharose wala banana ho to uske message par reply karke /approve")),
    "mod": ("👮 Member", (
        "/warn · /dwarn (delete + warn) · /unwarn · /warns · /warnings · /resetwarns\n"
        "/mute · /tmute 30m · /unmute\n/ban · /tban 1d · /sban (chupke se) · /unban · /kick · /kickme\n"
        "/approve · /unapprove · /approved — bharose wale (bot inhe nahi rokta)\n"
        "/promote · /demote · /adminlist · /reload\n\n"
        "💡 Reply karke likho, ya @username / ID ke saath")),
    "guard": ("🛡 Suraksha", (
        "Ye sab apne aap chalta hai, /settings → 🛡 Suraksha me on / off:\n\n"
        "🎣 Fraud / phishing link · 🎁 nakli giveaway\n🌊 Flood · 📢 Ek hi message baar baar · 🎭 Sticker spam\n"
        "🚨 Raid (1 min me bahut log) → apne aap lockdown\n🤖 Bot rok · 🕵️ Nakli admin ka naam · 📢 Channel ke naam se message\n"
        "🧩 Captcha · 🐣 Naye member ki link / media rok\n\n"
        "/lockdown · /unlockdown — emergency\n/slowmode 30s · /slowmode off")),
    "abuse": ("🧠 Gaali & photo", (
        "🧠 Gaali: /addword shabd · /delword shabd · /words\n/allowword shabd — ise kabhi gaali mat maano\n\n"
        "🔞 Gandi photo / GIF / sticker / video: bot khud dekhta hai (koi key nahi)\n"
        "Reply karke /scan — kitni gandi lagi\n\n"
        "🖼 Reply karke: /blockmedia (ye + milti julti) · /blockpack (poora pack) · /unblockmedia\n/blocked — band list")),
    "lock": ("🔒 Lock & night", (
        "/lock sticker | gif | photo | video | link | forward | media | poll | button | inline | mention | emoji | chinese | russian | arabic | all\n"
        "/unlock … · /locks\n\n"
        "🌙 /nightmode on | off · /nightmode 23 7 (raat 11 se subah 7, India time)\n"
        "🚫 /disable report · /enable report · /disabled — aam member ke liye command band")),
    "welcome": ("👋 Welcome & rules", (
        "/setwelcome text · /resetwelcome · /welcome on | off\n/setgoodbye text · /goodbye on | off · /cleanservice on | off\n"
        "/setrules text · /rules · /clearrules\n\n"
        "Text me: {first} {mention} {chatname} {count}")),
    "notes": ("📝 Notes & auto jawab", (
        "/save naam text · /get naam · #naam · /notes · /clear naam\n"
        "/filter shabd jawab · /filters · /stop shabd\n"
        "/announce 6h text — har 6 ghante · /announcements · /stopannounce 1")),
    "stats": ("📊 Ginti & log", (
        "/stats — group ki poori ginti\n/top — is hafte ke sabse active · /topall — hamesha ke\n"
        "/reports — aakhri actions\n/report — reply karke admin ko bulao\n"
        "/setlog -100… — har action ek channel me · /unsetlog\n"
        "/backup · /restore — settings ka backup\n/id · /info · /lang hi | en")),
    "owner": ("👑 Maalik", (
        "/admin — dashboard (groups, ijazat, ginti, logs)\n/gban · /ungban · /gbans — saare groups se ek saath ban\n"
        "/gblock (reply) — sticker / photo saare groups me band\n"
        "/broadcast · /gcast · /ucast — sabko message (sirf jab aap bhejo)\n/stats · /check · /backup · /logs · /restart")),
}
HELP_ORDER = ["setup", "mod", "guard", "abuse", "lock", "welcome", "notes", "stats", "owner"]
HELP = (f"📖 <b>ASB Group Guard — Commands</b>\n{LINE}\n"
        "Niche hissa chuno 👇 Har button par us kaam ki saari commands.\n\n"
        "⚙️ Sabse aasaan: group me <b>/settings</b> — sab kuch button se.")


def help_kb(home=True):
    btns = [b(HELP_SECTIONS[k][0], f"h|{k}") for k in HELP_ORDER]
    rows = [btns[i:i + 2] for i in range(0, len(btns), 2)]
    if home:
        rows.append(BACK)
    else:
        rows.append([b("❌ Band", "x")])
    return kb(*rows)


def help_page(key, home=True):
    title, body = HELP_SECTIONS.get(key) or HELP_SECTIONS["setup"]
    nav = [b("⬅️ Sab commands", "h|menu" if home else "h|gmenu")] + ([b("🏠 Home", "home")] if home else [])
    rows = [nav]
    if key == "setup":
        rows.insert(0, add_btn())
    return f"<b>{title}</b>\n{LINE}\n{body}", kb(*rows)


def asb_text():
    return ("🎁 <b>ASB Rewards</b>\n\n"
            "🎁 <b>ASB Rewards bot</b>\nRedeem code, giveaway aur points\n\n"
            "🎮 <b>ASB Games</b>\nFree games, seedha phone me khelo\n\n"
            "🔗 <b>ASB Links</b>\nApna link chhota karo aur share karo\n\n"
            "👇 Jo chahiye dabao")


def asb_kb(back=True):
    return kb([u("🎁 ASB Rewards bot", config.ASB_REWARDS_BOT)],
              [u("🎮 ASB Games", config.ASB_GAMES), u("🔗 ASB Links", config.ASB_LINKS)],
              [u("🌐 Website", config.ASB_WEBSITE), u("📢 Channel", config.CHANNEL_LINK)],
              BACK if back else [])
