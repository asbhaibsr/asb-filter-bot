class InlineKeyboardButton:
    def __init__(self, text, callback_data=None, url=None):
        assert text and (callback_data is None) != (url is None), (text, callback_data, url)
        if callback_data is not None:
            assert 1 <= len(callback_data.encode()) <= 64, callback_data
        else:
            assert url.startswith(("https://", "http://", "tg://")), url
        self.text, self.callback_data, self.url = text, callback_data, url


class InlineKeyboardMarkup:
    def __init__(self, rows):
        assert all(rows) and all(1 <= len(r) <= 8 for r in rows)
        self.inline_keyboard = rows


class BotCommand:
    def __init__(self, command, description):
        assert command.islower() and command.isalnum() and 1 <= len(command) <= 32 and 1 <= len(description) <= 256
        self.command = command


class ChatPermissions:
    """pyrofork 2.3.45 jaisa: sirf asli naam chalte hain (galat naam = TypeError, jaise asli me)"""
    FIELDS = ("all_perms", "can_send_messages", "can_send_media_messages", "can_send_polls", "can_add_web_page_previews", "can_change_info",
              "can_invite_users", "can_pin_messages", "can_manage_topics", "can_send_audios", "can_send_docs", "can_send_games", "can_send_gifs",
              "can_send_inline", "can_send_photos", "can_send_plain", "can_send_roundvideos", "can_send_stickers", "can_send_videos", "can_send_voices")

    def __init__(self, **k):
        bad = set(k) - set(self.FIELDS)
        if bad:
            raise TypeError(f"ChatPermissions() got an unexpected keyword argument {sorted(bad)[0]!r}")
        for f in self.FIELDS:
            setattr(self, f, k.get(f))


class ChatPrivileges:
    def __init__(self, **k):
        self.__dict__.update(k)


class BotCommandScopeAllPrivateChats:
    pass


class BotCommandScopeAllGroupChats:
    pass


class BotCommandScopeAllChatAdministrators:
    pass


class BotCommandScopeChat:
    def __init__(self, chat_id):
        self.chat_id = chat_id


class InputTextMessageContent:
    def __init__(self, message_text, disable_web_page_preview=None):
        self.message_text = message_text


class InlineQueryResultArticle:
    def __init__(self, title, input_message_content, id=None, description=None, reply_markup=None):
        self.title, self.content, self.id, self.description, self.reply_markup = title, input_message_content, id, description, reply_markup
