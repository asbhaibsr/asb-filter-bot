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
    def __init__(self, **k):
        pass


class ChatPrivileges(ChatPermissions):
    pass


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
