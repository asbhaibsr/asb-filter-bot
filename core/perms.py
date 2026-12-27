# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🔐 Telegram permissions — pyrofork 2.3.45 ke hisaab se (asli source padh kar jaancha).
# Dhyan: pyrofork me khali ChatPermissions() kuch band NAHI karta (wo purani permissions rakh leta hai),
# isliye mute / lockdown ke liye all_perms=False, aur unmute ke liye all_perms=True (group ke aam niyam wapas).

from pyrogram.types import ChatPermissions

FIELDS = ("all_perms", "can_send_messages", "can_send_media_messages", "can_send_polls", "can_add_web_page_previews", "can_change_info",
          "can_invite_users", "can_pin_messages", "can_manage_topics", "can_send_audios", "can_send_docs", "can_send_games", "can_send_gifs",
          "can_send_inline", "can_send_photos", "can_send_plain", "can_send_roundvideos", "can_send_stickers", "can_send_videos", "can_send_voices")


def mute():
    """Member: kuch nahi bhej sakta"""
    return ChatPermissions(all_perms=False)


def free():
    """Member ki rok hatao: group ke aam niyam lagenge"""
    return ChatPermissions(all_perms=True)


def closed():
    """Poora group band (lockdown / night): sirf admin"""
    return ChatPermissions(all_perms=False)


def open_default():
    """Pehle ki yaad na ho to: aam member message, media, poll, link bhej sakein, invite kar sakein (info / pin nahi)"""
    return ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_polls=True, can_add_web_page_previews=True,
                           can_invite_users=True, can_change_info=False, can_pin_messages=False)


def snapshot(p):
    """Group ki abhi ki permissions → dict (DB me rakhne ke liye)"""
    return {k: getattr(p, k, None) for k in FIELDS} if p else {}


def restore(saved):
    """snapshot() se wapas ChatPermissions"""
    saved = {k: v for k, v in (saved or {}).items() if k in FIELDS and v is not None}
    if not saved:
        return open_default()
    if saved.get("all_perms") is not None:
        return ChatPermissions(all_perms=saved["all_perms"])
    saved.pop("all_perms", None)
    if saved.get("can_send_messages") and saved.get("can_send_media_messages") is None:
        saved["can_send_media_messages"] = True
    return ChatPermissions(**saved)
