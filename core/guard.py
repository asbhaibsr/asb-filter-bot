# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🛡 Group suraksha ki jaanch: link, fraud link, nakli giveaway, flood, spam, sticker spam, raid, nakli admin.
# Yahan sirf "pehchan" hai; delete / warn / mute plugins/guard.py karta hai.

import difflib
import re
import time
import unicodedata
from urllib.parse import urlparse

from pyrogram import enums

URL = re.compile(r"((?:https?://|www\.)[^\s<>\"']+|(?<![\w@])(?:[a-z0-9-]+\.)+(?:com|in|net|org|xyz|top|tk|ml|ga|cf|gq|ru|cn|info|online|site|live|link|click|icu|buzz|shop|store|app|io|me|co|ly|gd|gl|to|cc|ws|pw|zip|mov)(?:/[^\s]*)?)", re.I)
TG_LINK = re.compile(r"(?:t\.me|telegram\.me|telegram\.dog)/(?:\+|joinchat/)?[\w/+-]+", re.I)
MENTION = re.compile(r"(?<!\w)@[a-z]\w{3,31}", re.I)
OWN = ("asbrewards.online", "t.me/asbhai_bsr", "t.me/asbhaibsr", "t.me/asfilter_bot", "t.me/asfreecodes", "t.me/asbfreecodesbot")
SHORTENERS = {"bit.ly", "tinyurl.com", "cutt.ly", "is.gd", "rb.gy", "t.ly", "shorturl.at", "tiny.cc", "ow.ly", "buff.ly", "rebrand.ly", "bitly.com", "v.gd", "goo.gl", "s.id", "shorte.st", "adf.ly"}
BAD_TLD = (".tk", ".ml", ".ga", ".cf", ".gq", ".zip", ".mov", ".click", ".icu", ".buzz", ".top", ".rest", ".cam", ".xyz", ".loan", ".work", ".kim")
LOOKALIKE = re.compile(r"(te[l1]e[gq]r[a@]m|telegrarn|te1egram|teiegram|tg-?premium|whatsap+-|whats-?app-|paytrn|phonepay-|g00gle|go0gle|faceb00k|instagrarn|lnstagram|amaz0n|flipkarrt|sbi-?kyc|kyc-?update|airdrop|walletconnect)", re.I)
PHISH_WORDS = re.compile(r"(login|log in|verify (your )?account|kyc|otp|seed phrase|private key|wallet|password|claim (now|your)|free premium|telegram premium free|account (band|block|suspend)|unlock)", re.I)
GIVEAWAY = re.compile(
    r"(free\s*(diamond|diamonds|uc|recharge|paytm|money|cash|iphone|mobile|phone|nitro|premium|followers|likes|robux)|"
    r"(earn|kamao|kamaye|income)\s*(₹|rs\.?|inr)?\s*\d{3,}|"
    r"\d{3,}\s*(₹|rs|rupe)\S*\s*(daily|roz|per day|har din)|"
    r"double\s*(your)?\s*(money|paisa)|paisa\s*double|investment\s*plan|guaranteed\s*(profit|return)|"
    r"(congratulations|badhai ho).{0,40}(won|jeete|winner|selected)|"
    r"(click|dabao|tap).{0,25}(claim|win|jeeto|redeem)|"
    r"(registration|joining)\s*fee|task\s*(complete|karke)\s*(earn|kamao)|work\s*from\s*home.{0,30}(₹|rs|daily))", re.I)


def _norm(s):
    s = unicodedata.normalize("NFKC", s or "").lower()
    return re.sub(r"[^a-z0-9\u0900-\u097f]+", "", s)


def message_text(m):
    return (m.text or m.caption or "")


def urls(m):
    """Message ke saare link (likhe hue + chhupe hue text link)"""
    text = message_text(m)
    out = [u for u in URL.findall(text)] + TG_LINK.findall(text)
    for ent in (m.entities or []) + (m.caption_entities or []):
        if ent.type == enums.MessageEntityType.TEXT_LINK and getattr(ent, "url", None):
            out.append(ent.url)
        elif ent.type == enums.MessageEntityType.URL:
            try:
                out.append(text[ent.offset:ent.offset + ent.length])
            except Exception:
                pass
    if m.reply_markup and getattr(m.reply_markup, "inline_keyboard", None):
        out += [b.url for r in m.reply_markup.inline_keyboard for b in r if getattr(b, "url", None)]
    return list(dict.fromkeys(u.strip(".,)") for u in out if u))


def own(url):
    u = url.lower()
    return any(o in u for o in OWN)


def host(url):
    u = url if "://" in url else "http://" + url
    try:
        return (urlparse(u).hostname or "").lower().removeprefix("www.")
    except Exception:
        return ""


def phishing(m, links=None):
    """Fraud / chori wala link? Wapas: wajah ya ''"""
    links = urls(m) if links is None else links
    text = message_text(m)
    for u in links:
        if own(u):
            continue
        h = host(u)
        if not h:
            continue
        if h.startswith("xn--") or ".xn--" in h:
            return "punycode"
        if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", h):
            return "ip"
        if LOOKALIKE.search(h) or LOOKALIKE.search(u):
            return "lookalike"
        if h in SHORTENERS and PHISH_WORDS.search(text):
            return "shortener"
        if h.endswith(BAD_TLD) and (PHISH_WORDS.search(text) or GIVEAWAY.search(text)):
            return "tld"
        if PHISH_WORDS.search(text) and re.search(r"(free|claim|verify|kyc|otp|premium)", text, re.I):
            return "words"
    return ""


def giveaway(m, links=None):
    """Nakli giveaway / paisa kamao fraud. Link, @username ya number ho tabhi."""
    text = message_text(m)
    if not GIVEAWAY.search(text):
        return False
    links = urls(m) if links is None else links
    contact = [u for u in links if not own(u)] or MENTION.search(text) or re.search(r"(\+?91[\s-]?)?[6-9]\d{9}", text)
    return bool(contact)


class Window:
    """Har (chat, user) ke aakhri kaam ka time: flood / spam / sticker ke liye."""

    def __init__(self):
        self.d = {}

    def hit(self, key, window, now=None, value=None):
        now = now or time.time()
        rows = [x for x in self.d.get(key, []) if now - x[0] < window]
        rows.append((now, value))
        if len(self.d) > 30000:
            self.d.clear()
        self.d[key] = rows
        return rows

    def reset(self, key):
        self.d.pop(key, None)


FLOOD = Window()
REPEAT = Window()
STICKERS = Window()
JOINS = Window()
JOINED = {}            # (chat, user) → kab aaya (naye member ki rok ke liye)


def flood(chat, uid, limit, window):
    rows = FLOOD.hit((chat, uid), window)
    if len(rows) >= limit:
        FLOOD.reset((chat, uid))
        return True
    return False


def repeated(chat, uid, text, times=3, window=60):
    t = _norm(text)
    if len(t) < 4:
        return False
    rows = REPEAT.hit((chat, uid), window, value=t)
    return sum(1 for _, v in rows if v == t) >= times


def sticker_flood(chat, uid, limit=5, window=10):
    rows = STICKERS.hit((chat, uid), window)
    if len(rows) >= limit:
        STICKERS.reset((chat, uid))
        return True
    return False


def raid(chat, limit, window=60):
    return len(JOINS.hit(chat, window)) >= limit


def newbie(chat, uid, minutes):
    at = JOINED.get((chat, uid))
    return bool(minutes and at and time.time() - at < minutes * 60)


def joined(chat, uid):
    if len(JOINED) > 50000:
        JOINED.clear()
    JOINED[(chat, uid)] = time.time()


def looks_like(name, admins):
    """Naya member ka naam kisi admin jaisa? Wapas: admin ka naam ya ''"""
    n = _norm(name)
    if len(n) < 3:
        return ""
    for a in admins:
        an = _norm(a)
        if len(an) >= 3 and (n == an or difflib.SequenceMatcher(None, n, an).ratio() >= 0.85):
            return a
    if re.search(r"(admin|owner|support|moderator|helpdesk|customercare)", n):
        return "admin"
    return ""


# ── lock ──
LOCKS = {
    "all": "Sab message", "media": "Photo / video / file", "sticker": "Sticker", "gif": "GIF", "photo": "Photo", "video": "Video", "voice": "Voice / audio",
    "document": "File", "link": "Link", "forward": "Forward", "poll": "Poll", "contact": "Contact", "location": "Location", "game": "Game", "inline": "Inline bot",
    "text": "Text", "emoji": "Sirf emoji", "mention": "@mention",
    "chinese": "Chinese likhai", "russian": "Russian (Cyrillic) likhai", "arabic": "Arabic / Urdu likhai", "button": "Button wale message",
}
SCRIPTS = {"chinese": r"[\u4e00-\u9fff\u3400-\u4dbf\u3040-\u30ff\uac00-\ud7af]", "russian": r"[\u0400-\u04ff]", "arabic": r"[\u0600-\u06ff\u0750-\u077f]"}


def locked(m, locks):
    """Message kisi band cheez me aata hai? Wapas: lock ka naam ya ''"""
    if not locks:
        return ""
    has = {
        "all": True,
        "media": bool(m.photo or m.video or m.document or m.audio or m.voice or m.video_note or m.animation),
        "sticker": bool(m.sticker), "gif": bool(m.animation), "photo": bool(m.photo), "video": bool(m.video or m.video_note),
        "voice": bool(m.voice or m.audio), "document": bool(m.document), "link": bool(urls(m)),
        "forward": bool(m.forward_from or m.forward_from_chat or m.forward_sender_name or getattr(m, "forward_date", None)),
        "poll": bool(m.poll), "contact": bool(m.contact), "location": bool(m.location or m.venue), "game": bool(m.game), "inline": bool(m.via_bot),
        "text": bool(m.text), "mention": bool(MENTION.search(message_text(m))),
        "emoji": bool(m.text) and not re.search(r"[\w\u0900-\u097f]", m.text or ""),
        "button": bool(getattr(m, "reply_markup", None)),
    }
    txt = message_text(m)
    for k, rx in SCRIPTS.items():
        if k in locks and txt:
            hits = len(re.findall(rx, txt))
            letters = len(re.findall(r"[^\W\d_]", txt))
            has[k] = hits >= 3 and hits * 3 >= letters                         # thoda sa nahi, zyada hissa us likhai me
    for k in locks:
        if has.get(k):
            return k
    return ""
