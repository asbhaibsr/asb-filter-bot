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


def home_text(user_name):
    return (f"👋 <b>Salam {esc(user_name)}!</b>\n\n"
            "🛡 Main <b>ASB Group Guard</b> hoon — aapke group ka security guard:\n"
            "• Gaali (Hindi, Hinglish, English) khud delete + warning\n"
            "• Gandi sticker / GIF / photo band\n"
            "• Spam, flood, fraud link, raid se bachav\n"
            "• Naye member ka captcha, welcome, rules\n\n"
            "Mujhe group me jodo, admin banao (delete + ban rights), phir group me /settings likho.")


def home_kb(owner=False):
    return kb(add_btn(),
              [b("🎁 ASB Rewards", "asb"), b("❓ Madad", "help")],
              [b("🛠 Admin panel", "adm")] if owner else [])


HELP = ("❓ <b>Madad</b>\n\n"
        "<b>Shuru kaise karein</b>\n1. Bot ko group me jodo\n2. Admin banao: delete, ban, pin, invite rights\n3. Group me /settings — har cheez button se on / off\n\n"
        "<b>⚙️ Settings</b>\n/settings — poora panel\n/lang hi | en — bhasha\n\n"
        "<b>👮 Member</b>\n/warn /dwarn /unwarn /warns /warnings /resetwarns\n/mute /tmute 30m /unmute\n/ban /tban 1d /sban /unban /kick\n/promote /demote /adminlist\n/approve /unapprove /approved — bharose wale member (jaanch nahi)\n\n"
        "<b>🧹 Saaf-safai</b>\n/del /purge /clean 50 /pin /unpin\n\n"
        "<b>🔒 Lock</b>\n/lock sticker | gif | link | media | forward | button | chinese | russian | arabic | all …\n/unlock … /locks\n/lockdown /unlockdown — emergency\n/nightmode on | off | 23 7 — raat me group band\n/slowmode 30s | off\n\n"
        "<b>🧠 Gaali ki list</b>\n/addword shabd /delword shabd /words\n/allowword shabd (ise kabhi gaali mat maano)\n\n"
        "<b>🖼 Sticker / GIF / photo</b>\n🔞 Gandi photo / GIF / sticker bot khud pakadta hai (koi key nahi). Had: /settings\nReply karke: /scan (kitni gandi) · /blockmedia /blockpack /unblockmedia\n/blocked — list\n\n"
        "<b>📜 Baaki</b>\n/rules /setrules /clearrules\n/setwelcome /welcome on|off /setgoodbye /goodbye on|off /cleanservice on|off\n"
        "/filter /filters /stop — auto jawab\n/save /get /notes /clear — notes\n/announce 6h text /announcements /stopannounce 1\n"
        "/report — admin ko batao (reply karke)\n/reports — aakhri actions\n/stats — group ki ginti · /top /topall — sabse active member\n"
        "/disable /enable /disabled — aam member ke liye command band\n/setlog -100… /unsetlog — har action ek channel me\n/backup /restore — settings ka backup\n/id /info\n\n"
        "<b>👑 Sirf maalik</b>\n/gban /ungban /gbans — saare groups se ek saath ban")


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
