# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Rang wale button (hara / neela / laal). Ye Telegram ki nayi suvidha hai jo hamari library abhi nahi deti,
# isliye ye message seedha Telegram Bot API se jate hain. Wahan se na jaye to aam tareeke se chala jata hai.

import logging

import aiohttp
from pyrogram.errors import MessageNotModified

import config
from core.state import S

log = logging.getLogger("rich")
LAST_ERROR = {"why": ""}


def green(btn):
    btn.style = "success"
    return btn


def blue(btn):
    btn.style = "primary"
    return btn


def red(btn):
    btn.style = "danger"
    return btn


def pack(markup):
    rows = []
    for row in markup.inline_keyboard:
        out = []
        for x in row:
            j = {"text": x.text}
            if x.url:
                j["url"] = x.url
            else:
                j["callback_data"] = x.callback_data
            if getattr(x, "style", None):
                j["style"] = x.style
            out.append(j)
        rows.append(out)
    return {"inline_keyboard": rows}


async def api(method, **data):
    """Wapas: nateeja (dict / True) ya None. Token kabhi log me nahi jata."""
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10)) as http:
            async with http.post(f"https://api.telegram.org/bot{config.BOT_TOKEN}/{method}", json=data) as r:
                j = await r.json(content_type=None)
        if j.get("ok"):
            return j.get("result") or True
        LAST_ERROR["why"] = str(j.get("description") or "")[:150]
        if "not modified" in LAST_ERROR["why"]:
            return True
    except Exception as e:
        LAST_ERROR["why"] = type(e).__name__
    log.warning("%s: %s", method, LAST_ERROR["why"])
    return None


class Sent:
    """Bot API se gaya message: baaki code ko sirf id chahiye."""

    def __init__(self, chat_id, mid):
        self.id, self.chat_id = mid, chat_id


async def send(client, chat_id, text, markup=None, reply_to=None, force=False):
    if markup and (S.v.get("color") or force):
        extra = {"reply_parameters": {"message_id": reply_to, "allow_sending_without_reply": True}} if reply_to else {}
        r = await api("sendMessage", chat_id=chat_id, text=text, parse_mode="HTML", link_preview_options={"is_disabled": True}, reply_markup=pack(markup), **extra)
        if isinstance(r, dict) and r.get("message_id"):
            return Sent(chat_id, r["message_id"])
        if force:
            return None
    return await client.send_message(chat_id, text, reply_markup=markup, disable_web_page_preview=True, reply_to_message_id=reply_to)


async def edit(message, text, markup=None):
    if markup and S.v.get("color"):
        if await api("editMessageText", chat_id=message.chat.id, message_id=message.id, text=text, parse_mode="HTML", link_preview_options={"is_disabled": True}, reply_markup=pack(markup)):
            return
    try:
        await message.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
    except MessageNotModified:
        pass


async def paint(chat_id, mid, markup):
    """Pehle se bheje message (file) ke button me rang."""
    if markup and S.v.get("color"):
        await api("editMessageReplyMarkup", chat_id=chat_id, message_id=mid, reply_markup=pack(markup))
