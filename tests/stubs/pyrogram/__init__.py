# Test ke liye nakli pyrogram: handlers, filters aur message — Telegram ke bina bot chalane ke liye
from . import enums, errors, file_id, filters, raw, session, types  # noqa


def _dec(kind):
    def on(flt=None, group=0):
        def wrap(fn):
            fn.handlers = getattr(fn, "handlers", []) + [(kind, flt, group)]
            return fn
        return wrap
    return staticmethod(on)


class Client:
    on_message = _dec("message")
    on_edited_message = _dec("edited")
    on_callback_query = _dec("callback")
    on_chat_join_request = _dec("join")
    on_chat_member_updated = _dec("member")
    on_inline_query = _dec("inline")
