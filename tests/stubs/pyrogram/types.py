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
        pass


class ChatPermissions:
    def __init__(self, **k):
        pass


class ChatPrivileges(ChatPermissions):
    pass
