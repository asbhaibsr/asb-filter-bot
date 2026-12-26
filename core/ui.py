# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Bot ke message aur button ek jagah — likhawat badalni ho to yahin.

import time
from urllib.parse import quote

from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

import config
from core.rich import blue, green
from core.state import S, bot
from core.text import esc, nice, size, span


def b(text, data):
    return InlineKeyboardButton(text, callback_data=data)


def u(text, url):
    return InlineKeyboardButton(text, url=url)


def kb(*rows):
    return InlineKeyboardMarkup([r for r in rows if r])


BACK = [b("⬅️ Wapas", "home")]


def group_btn(text="🔎 Group me search karo"):
    return [blue(u(text, bot.group_link))] if bot.group_link else []


def minutes(n):
    return f"{n} minute" if n < 60 else ("1 ghante" if n == 60 else f"{n // 60} ghante")


def home_text(user_name, prem_until=0):
    p = f"👑 Premium: <b>{span(prem_until - time.time())}</b> baaki\n\n" if prem_until > time.time() else ""
    where = "Group me ya yahin" if p or S["pm_free"] else "Group me"
    return (f"👋 <b>Salam {esc(user_name)}!</b>\n\n{p}"
            f"1️⃣ {where} file ka naam likho\n"
            "2️⃣ Result me apni file dabao\n"
            "3️⃣ File yahan aa jayegi\n\n"
            "Bas itna hi. Shuru karo 👇")


def home_kb(owner=False):
    return kb(group_btn(),
              [b("🔥 Trending", "top"), b("🆕 Nayi files", "new")] if S["trend"] else [],
              [green(b("👑 Premium", "prem")), b("👤 Mera account", "me")],
              [b("📝 Request", "req"), b("❓ Madad", "help")] if S["reqon"] else [b("❓ Madad", "help")],
              [b("🎁 ASB Rewards", "asb")],
              [b("🛠 Admin panel", "adm")] if owner else [])


HELP = ("❓ <b>Madad</b>\n\n"
        "🔎 <b>File kaise dhoondhu?</b>\nGroup me naam likho. Saal, bhasha, quality bhi likh sakte ho:\n<code>asb film 2026 hindi 720p</code>\n\n"
        "📺 <b>Web series?</b>\n<code>naam s01e07</code> ya <code>naam season 1</code>\n\n"
        "🔗 <b>Shortlink kyu?</b>\nEk baar poora karo, phir kai ghante saari files seedhi.\n\n"
        "⏳ <b>File gayab ho gayi?</b>\nFree me file thodi der baad hat jati hai. Aate hi Saved Messages me bhej lo.\n\n"
        "📋 <b>Commands</b>\n"
        "/request naam: file mangao\n/top: is hafte ki pasand\n/new: nayi files\n/premium: plan dekho\n/refer: dost lao, premium pao\n"
        "/alerts: file aate hi khabar\n/redeem code: gift code\n/me: mera account\n/asb: ASB Rewards, Games, Links")

PREMIUM_POINTS = ("🚀 Shortlink nahi, file seedhi\n"
                  "📢 Channel join zaroori nahi\n"
                  "🔎 Bot ke andar bhi search\n"
                  "♾ File delete nahi hoti\n"
                  "📦 Poora season ek click me\n"
                  "▶️ Browser me Stream aur Download\n"
                  "⚡ Bheed me aapki search pehle\n"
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
    row = [green(b(f"{d} din", f"buy|{d}")) for d, _p in S["plans"]]
    return kb(*[row[i:i + 3] for i in range(0, len(row), 3)],
              [b("🎁 1 din free try karo", "trial")] if S["trial"] and not doc.get("tr") and not (doc.get("pu") or 0) > time.time() else [],
              [b("👥 Dost lao, free pao", "refer")] if S["refer"] else [],
              [b("🎟 Gift code dalo", "code"), b("🔔 Alert", "alerts")],
              BACK)


def buy_kb(uid, days, price):
    text = quote(f"ASB Filter Bot Premium chahiye\nPlan: {days} din ({price})\nMeri ID: {uid}")
    return kb([blue(u(f"✉️ @{config.OWNER_USERNAME} ko message karo", f"https://t.me/{config.OWNER_USERNAME}?text={text}"))],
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
    return kb([blue(u("📢 Channel join karo", bot.join_link or config.CHANNEL_LINK))],
              [green(b("✅ Join kar liya", f"j|{payload}"))],
              [b("👑 Join nahi karna? Premium", "prem")])


JOIN_TEXT = ("📢 <b>Bas channel join karo</b>\n\n"
             "Neeche wala button dabao aur join karo. File yahan <b>khud aa jayegi</b>.\n\n"
             "Na aaye to <b>Join kar liya</b> dabao.")


def verify_text(hours):
    return ("🔗 <b>File taiyaar hai, bas ek link baaki</b>\n\n"
            "1️⃣ <b>Link kholo</b> dabao\n"
            "2️⃣ Page par captcha bharo aur aage badho\n"
            "3️⃣ Aakhri button aapko yahan le aayega, file khud aa jayegi\n\n"
            f"✅ Ek baar karo, <b>{hours} ghante</b> tak koi link nahi.")


def verify_kb(link):
    return kb([blue(u("🔗 Link kholo", link))],
              [u("🎥 Kaise karein? Video dekho", S["tut"])] if S["tut"] else [],
              [green(b("👑 Link nahi karna? Premium", "prem"))])


def file_label(d, most=62, title=True):
    """Search ke button par likha hua: 'ASB Film 2026 • 720p • Hindi • 1.2 GB'"""
    bits = [nice(d) + (f" {d['y']}" if d.get("y") else "")] if title else []
    if d.get("s") is not None:
        bits.append(f"S{d['s']:02d}" + (f"E{d['e']:02d}" if d.get("e") is not None else ""))
    elif d.get("e") is not None:
        bits.append(f"E{d['e']:02d}")
    if d.get("q"):
        bits.append(d["q"])
    if d.get("l"):
        bits.append("+".join(x.replace(" Audio", "") for x in d["l"][:2]))
    tail = " • " + size(d.get("z"))
    if not bits:
        bits.append(d.get("name", "File"))
    return " • ".join(bits)[:most - len(tail)] + tail


def file_labels(docs, most=62, title=True):
    """Poore page ke naam. Do file bilkul ek jaisi dikhen to unka poora naam likho."""
    got = [file_label(d, most, title) for d in docs]
    return [g if got.count(g) == 1 else (size(d.get("z")) + " • " + d.get("name", ""))[:most] for g, d in zip(got, docs)]
