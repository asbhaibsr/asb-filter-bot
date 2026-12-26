# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Bot ke message aur button ek jagah — likhawat badalni ho to yahin.

import time
from urllib.parse import quote

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config
from core.state import S, bot
from core.text import esc, size, span


def b(text, data):
    return InlineKeyboardButton(text, callback_data=data)


def u(text, url):
    return InlineKeyboardButton(text, url=url)


def kb(*rows):
    return InlineKeyboardMarkup([r for r in rows if r])


BACK = [b("⬅️ Wapas", "home")]


def group_btn(text="🔎 Group me search karo"):
    return [u(text, bot.group_link)] if bot.group_link else []


def home_text(user_name, prem_until=0):
    p = f"\n👑 Premium: <b>{span(prem_until - time.time())}</b> baaki\n" if prem_until > time.time() else ""
    return (f"👋 <b>Salam {esc(user_name)}!</b>\n{p}\n"
            "Main <b>ASB Filter Bot</b> hoon. File aise milegi:\n\n"
            "1️⃣ Group me file ka naam likho\n"
            "2️⃣ Result me apni file dabao\n"
            "3️⃣ File yahan aa jayegi\n\n"
            "👇 Neeche se shuru karo")


def home_kb(owner=False):
    return kb(group_btn(),
              [b("👑 Premium", "prem"), b("👤 Mera account", "me")],
              [b("📝 Request", "req"), b("❓ Madad", "help")],
              [b("🎁 ASB Rewards", "asb")],
              [b("🛠 Admin panel", "adm")] if owner else [])


HELP = ("❓ <b>Madad</b>\n\n"
        "🔎 <b>File kaise dhoondhu?</b>\nGroup me sirf naam likho, jaise <code>pushpa 2</code>. Saal, quality ya bhasha bhi likh sakte ho: <code>pushpa 2 hindi 720p</code>\n\n"
        "📺 <b>Web series?</b>\n<code>mirzapur s03e07</code> ya <code>mirzapur season 3</code>\n\n"
        "🔗 <b>Shortlink kyu aata hai?</b>\nEk baar pura karo, phir 24 ghante tak saari files seedhi milti hain.\n\n"
        "⏳ <b>File gayab ho gayi?</b>\nFree me file thodi der baad delete hoti hai. Aate hi Saved Messages me bhej lo.\n\n"
        "▶️ <b>Stream nahi chal raha?</b>\nPage par VLC ya MX Player wala button dabao.\n\n"
        "👑 <b>Ye sab nahi karna?</b> Premium me shortlink, channel join aur delete kuch nahi.")

PREMIUM_POINTS = ("🚀 Shortlink nahi, file seedhi\n"
                  "📢 Channel join zaroori nahi\n"
                  "🔎 Bot ke andar bhi search\n"
                  "♾ File delete nahi hoti\n"
                  "📦 Poora season ek click me\n"
                  "▶️ Stream aur download me pehla number\n"
                  "⏰ Stream link 24 ghante (free me 3)\n"
                  "📝 Request sabse upar, aate hi message\n"
                  "🔔 Naam save karo, file aate hi khabar")


def premium_text(doc):
    now = time.time()
    left = (doc.get("pu") or 0) - now
    head = f"👑 <b>Aap Premium ho</b>\n⏳ Baaki: <b>{span(left)}</b>\n\n" if left > 0 else "👑 <b>ASB Premium</b>\n\n"
    plans = "\n".join(f"• <b>{d} din</b> — {esc(p)}" for d, p in S["plans"])
    return (head + PREMIUM_POINTS + "\n\n💳 <b>Plan</b>\n" + plans +
            f"\n\nLene ke liye plan chuno, phir @{config.OWNER_USERNAME} ko message karo. Wo aapka premium chalu kar denge.")


def premium_kb(doc):
    row = [b(f"{d} din", f"buy|{d}") for d, _p in S["plans"]]
    return kb(*[row[i:i + 3] for i in range(0, len(row), 3)],
              [b("🎁 1 din free try karo", "trial")] if S["trial"] and not doc.get("tr") and not (doc.get("pu") or 0) > time.time() else [],
              [b("👥 Dost lao, free pao", "refer")] if S["refer"] else [],
              [b("🎟 Gift code dalo", "code"), b("🔔 Alert", "alerts")],
              BACK)


def buy_kb(uid, days, price):
    text = quote(f"ASB Filter Bot Premium chahiye\nPlan: {days} din ({price})\nMeri ID: {uid}")
    return kb([u(f"✉️ @{config.OWNER_USERNAME} ko message karo", f"https://t.me/{config.OWNER_USERNAME}?text={text}")],
              [b("⬅️ Wapas", "prem")])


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


def join_kb(payload):
    return kb([u("📢 Channel join karo", bot.join_link or config.CHANNEL_LINK)],
              [b("✅ Join kar liya", f"j|{payload}")],
              [b("👑 Join nahi karna? Premium", "prem")])


JOIN_TEXT = ("📢 <b>Pehle channel join karo</b>\n\n"
             "1️⃣ Neeche wala button dabao aur join karo\n"
             "2️⃣ Wapas aakar <b>Join kar liya</b> dabao\n\n"
             "File turant mil jayegi.")


def verify_text(hours):
    return ("🔗 <b>Bas ek link baaki hai</b>\n\n"
            "1️⃣ <b>Link kholo</b> dabao\n"
            "2️⃣ Page par captcha bharo aur aage badho\n"
            "3️⃣ Aap wapas yahan aaoge aur file mil jayegi\n\n"
            f"✅ Ek baar karne par <b>{hours} ghante</b> tak saari files seedhi.")


def verify_kb(link):
    return kb([u("🔗 Link kholo", link)], [b("👑 Link nahi karna? Premium", "prem")])


def file_label(d):
    """Search ke button par likha hua."""
    bits = [size(d.get("z"))]
    if d.get("s") is not None and d.get("e") is not None:
        bits.append(f"S{d['s']:02d}E{d['e']:02d}")
    elif d.get("s") is not None:
        bits.append(f"S{d['s']:02d}")
    if d.get("q"):
        bits.append(d["q"])
    return ("🎬 " + " • ".join(bits) + " • " + d.get("name", ""))[:62]


def result_text(q, fixed, total, page, pages, who, picked, dele):
    t = f"🔎 <b>{esc(fixed or q)}</b>\n"
    if fixed:
        t += f"✏️ <i>{esc(q)}</i> ki jagah ye dikha raha hoon\n"
    t += f"📁 {total} file" + (f" · page {page}/{pages}" if pages > 1 else "")
    on = [str(v) if k != "s" else f"Season {v}" for k, v in picked.items() if v is not None]
    if on:
        t += "\n🎚 " + " · ".join(esc(x) for x in on)
    if who:
        t += f"\n🙋 {who}"
    t += "\n\n👇 Apni file dabao"
    if dele:
        t += f"\n⏳ Ye list {dele} minute me hat jayegi"
    return t

