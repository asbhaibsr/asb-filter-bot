# Asli pyrofork 2.3.45 ke saath bot chalana — internet / Telegram / asli database ke bina.
# Asli Client, asli plugins loader, asli filters, asli Message / CallbackQuery types, asli restrict / permission code.
# Sirf network wale hisse nakli: invoke (raw Telegram request record hoti hai) aur kuch high-level method.
import asyncio
import datetime
import io
import itertools

import pyrogram
from pyrogram import Client, enums, raw, types
from pyrogram.types.messages_and_media.message import Str

import config
from core import state
from core.store import Store
from tests.fakes import Mongo


class Stop(Exception):
    pass


class RealBot(Client):
    def __init__(self):
        super().__init__("real", api_id=1, api_hash="x", bot_token="1:x", in_memory=True, plugins={"root": "plugins"},
                         parse_mode=enums.ParseMode.HTML, no_updates=True)
        self.me = types.User(id=999, first_name="ASB Guard", username="asfilter_bot", is_bot=True)
        self.raw_calls, self.sent, self.edited, self.deleted, self.answers, self.banned, self.unbanned = [], [], [], [], [], [], []
        self.members, self.chats, self.files = {}, {}, {}
        self.ids = itertools.count(1000)

    # ── raw Telegram request: record karo, network nahi ──
    async def invoke(self, query, *a, **k):
        self.raw_calls.append(query)
        raise Stop()

    async def resolve_peer(self, peer_id):
        if isinstance(peer_id, int) and peer_id < 0:
            return raw.types.InputPeerChannel(channel_id=int(str(peer_id)[4:]) if str(peer_id).startswith("-100") else -peer_id, access_hash=0)
        return raw.types.InputPeerUser(user_id=int(peer_id), access_hash=0)

    def last_rights(self):
        for q in reversed(self.raw_calls):
            if hasattr(q, "banned_rights"):
                return q.banned_rights
            if hasattr(q, "default_banned_rights"):
                return q.default_banned_rights
        return None

    # asli method chalao, network par pahunchte hi ruk jao
    async def restrict_chat_member(self, *a, **k):
        try:
            return await super().restrict_chat_member(*a, **k)
        except Stop:
            return None

    async def set_chat_permissions(self, *a, **k):
        try:
            return await super().set_chat_permissions(*a, **k)
        except Stop:
            return None

    # ── baaki network method: seedha nakli jawab ──
    def bind(self, *objs):
        for o in objs:
            if o is not None and hasattr(o, "_client"):
                o._client = self
            for sub in (getattr(o, "new_chat_members", None) or []):
                sub._client = self
        return objs[0] if objs else None

    def msg(self, chat_id, text=None, user=None, **k):
        self.bind(user, *[v for v in k.values() if hasattr(v, "_client")])
        for v in k.get("new_chat_members") or []:
            v._client = self
        chat = self.chats.get(chat_id) or types.Chat(id=chat_id, type=enums.ChatType.PRIVATE if chat_id > 0 else enums.ChatType.SUPERGROUP, title="Chat")
        if "caption" in k and isinstance(k["caption"], str):
            k["caption"] = Str(k["caption"]).init(types.List())
        return types.Message(id=next(self.ids), chat=chat, from_user=user, text=Str(text).init(types.List()) if text else None,
                             date=datetime.datetime.now(), client=self, **k)

    async def send_message(self, chat_id, text, parse_mode=None, entities=None, disable_web_page_preview=None, disable_notification=None,
                           reply_to_message_id=None, reply_markup=None, **k):
        m = self.msg(chat_id, text, self.me, reply_markup=reply_markup)
        self.sent.append(m)
        return m

    async def send_photo(self, chat_id, photo, caption="", reply_markup=None, **k):
        m = self.msg(chat_id, None, self.me, caption=caption, reply_markup=reply_markup)
        self.sent.append(m)
        return m

    async def send_document(self, chat_id, document, caption="", file_name=None, **k):
        m = self.msg(chat_id, None, self.me, caption=caption)
        self.sent.append(m)
        return m

    async def edit_message_text(self, chat_id, message_id, text, parse_mode=None, entities=None, disable_web_page_preview=None, reply_markup=None, **k):
        self.edited.append((chat_id, message_id, text, reply_markup))
        return self.msg(chat_id, text, self.me, reply_markup=reply_markup)

    async def edit_message_reply_markup(self, chat_id, message_id, reply_markup=None, **k):
        self.edited.append((chat_id, message_id, None, reply_markup))

    async def delete_messages(self, chat_id, message_ids, revoke=True):
        self.deleted += [(chat_id, i) for i in (message_ids if isinstance(message_ids, list) else [message_ids])]
        return True

    async def answer_callback_query(self, callback_query_id, text=None, show_alert=None, url=None, cache_time=0):
        self.answers.append(text or "")
        return True

    async def get_chat(self, chat_id):
        if chat_id not in self.chats:
            raise pyrogram.errors.PeerIdInvalid()
        return self.chats[chat_id]

    async def get_chat_member(self, chat_id, user_id):
        uid = self.me.id if user_id == "me" else user_id
        st = self.members.get((chat_id, uid), enums.ChatMemberStatus.MEMBER)
        return types.ChatMember(status=st, user=types.User(id=uid, first_name="U", client=self), chat=self.chats.get(chat_id))

    async def get_chat_members(self, chat_id, query="", limit=0, filter=enums.ChatMembersFilter.SEARCH):
        for (c, u), st in list(self.members.items()):
            if c == chat_id and (filter != enums.ChatMembersFilter.ADMINISTRATORS or st in (enums.ChatMemberStatus.ADMINISTRATOR, enums.ChatMemberStatus.OWNER)):
                yield types.ChatMember(status=st, user=types.User(id=u, first_name="Admin", is_bot=u == self.me.id, client=self), chat=self.chats.get(chat_id))

    async def get_chat_members_count(self, chat_id):
        return 50

    async def ban_chat_member(self, chat_id, user_id, until_date=None, **k):
        self.banned.append((chat_id, user_id))

    async def unban_chat_member(self, chat_id, user_id):
        self.unbanned.append((chat_id, user_id))

    async def download_media(self, message, file_name=None, in_memory=False, block=True, progress=None, progress_args=()):
        data = self.files[message if isinstance(message, str) else message.photo.file_id]
        b = io.BytesIO(data)
        b.name = "f"
        return b

    async def set_bot_commands(self, commands, scope=None, language_code=""):
        return True

    async def set_slow_mode(self, chat_id, seconds):
        self.slow = (chat_id, seconds)

    async def pin_chat_message(self, *a, **k):
        return True

    async def create_chat_invite_link(self, chat_id, name=None, **k):
        return types.ChatInviteLink(invite_link="https://t.me/+x", creator=None, date=None, is_primary=False, is_revoked=False)

    # ── dispatcher jaisa: har group me pehla milta handler, StopPropagation par ruk ──
    async def feed(self, update):
        kind = types.CallbackQuery if isinstance(update, types.CallbackQuery) else types.Message
        for grp in sorted(self.dispatcher.groups):
            for h in self.dispatcher.groups[grp]:
                want = pyrogram.handlers.CallbackQueryHandler if kind is types.CallbackQuery else (
                    pyrogram.handlers.EditedMessageHandler if getattr(update, "edit_date", None) else pyrogram.handlers.MessageHandler)
                if type(h) is not want:
                    continue
                if await h.check(self, update):
                    try:
                        await h.callback(self, update)
                    except pyrogram.StopPropagation:
                        return
                    except pyrogram.ContinuePropagation:
                        continue
                    break

    def user_msg(self, chat_id, user, text=None, **k):
        return self.msg(chat_id, text, user, **k)

    async def say(self, chat_id, user, text=None, **k):
        m = self.user_msg(chat_id, user, text, **k)
        n = len(self.sent)
        await self.feed(m)
        return m, self.sent[n:]

    async def press(self, user, message, label):
        btn = next(b for r in message.reply_markup.inline_keyboard for b in r if label in b.text)
        self.bind(user)
        q = types.CallbackQuery(id=str(next(self.ids)), from_user=user, chat_instance="x", message=message, data=btn.callback_data, client=self)
        n = len(self.edited)
        await self.feed(q)
        if len(self.edited) > n and self.edited[-1][3] is not None:      # badla hua message aage dabane ke liye
            _c, _i, text, markup = self.edited[-1]
            message.reply_markup = markup
            if text:
                message.text = Str(text)
        return q


async def make():
    import os
    os.chdir(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    c = RealBot()
    c.load_plugins()
    await asyncio.sleep(0.3)                                      # pyrofork handler async jodta hai
    st = Store(Mongo())
    state.db.__dict__.clear()
    state.db.__dict__.update(st.__dict__)
    await state.db.connect()
    state.S.v = dict(state.DEFAULTS)
    b = state.bot
    b.client, b.id, b.username, b.group_link = c, c.me.id, "asfilter_bot", "https://t.me/asbgroup"
    from plugins import guard as pg
    pg.QUIET.update(chat=10 ** 6, window=30, user=0)
    G = config.GROUP_ID
    c.chats[G] = types.Chat(id=G, type=enums.ChatType.SUPERGROUP, title="ASB Group",
                            permissions=types.ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_polls=True,
                                                              can_add_web_page_previews=True, can_invite_users=True, can_change_info=False, can_pin_messages=False))
    c.members[(G, c.me.id)] = enums.ChatMemberStatus.ADMINISTRATOR
    return c
