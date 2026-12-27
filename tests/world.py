# Nakli Telegram: users, group, channel. Bot ke asli handlers isi par chalte hain.
import asyncio
import html
import importlib
import itertools
import pathlib

import aiohttp
from pyrogram import enums, errors

import config
from core import state
from core.store import Store
from tests.fakes import Mongo

HANDLERS = []
for f in sorted((pathlib.Path(__file__).parent.parent / "plugins").glob("*.py")):
    mod = importlib.import_module("plugins." + f.stem)
    for name in list(vars(mod)):
        for kind, flt, grp in getattr(getattr(mod, name), "handlers", []):
            HANDLERS.append((grp, kind, flt, getattr(mod, name)))
HANDLERS.sort(key=lambda h: h[0])


class Str(str):
    @property
    def html(self):
        return str(self)


class Obj:
    def __init__(self, **k):
        self.__dict__.update(k)

    def __getattr__(self, n):
        if n.startswith("__"):
            raise AttributeError(n)
        return None


class Stop(Exception):
    pass


def person(uid, name="Ali", username=None, bot=False):
    return Obj(id=uid, first_name=name, last_name="", username=username, is_bot=bot, mention=f"<a href=\"tg://user?id={uid}\">{html.escape(name)}</a>")


def html_ok(t):
    """Telegram ka HTML: khule-band tag sahi hon."""
    import re
    st = []
    for m in re.finditer(r"<(/?)(\w+)[^>]*>", t):
        if m.group(1):
            assert st and st[-1] == m.group(2), t
            st.pop()
        else:
            assert m.group(2) in ("b", "i", "u", "s", "a", "code", "pre"), t
            st.append(m.group(2))
    assert not st, t


class Msg(Obj):
    def stop_propagation(self):
        raise Stop

    async def reply(self, text, reply_markup=None, disable_web_page_preview=None, quote=None, reply_to_message_id=None):
        return await self._w.send_message(self.chat.id, text, reply_markup=reply_markup)

    async def edit_text(self, text, reply_markup=None, disable_web_page_preview=None):
        html_ok(text)
        assert len(text) <= 4096
        if self.text == text and repr_kb(self.reply_markup) == repr_kb(reply_markup):
            raise errors.MessageNotModified()
        self.text, self.reply_markup = Str(text), reply_markup
        return self

    async def edit_reply_markup(self, markup):
        self.reply_markup = markup

    async def delete(self):
        self._w.gone.add((self.chat.id, self.id))


def repr_kb(k):
    return [[(b.text, b.callback_data, b.url) for b in r] for r in k.inline_keyboard] if k else None


class World:
    me = 999

    def __init__(self):
        self.ids = itertools.count(100)
        self.out = []                      # bot ne jo bheja: Msg
        self.gone = set()
        self.members = {}                  # (chat, uid) → status
        self.posts = {}                    # file channel: id → Msg
        self.chan = {}                     # doosre channel: chat → {id: Msg}
        self.blocked = set()
        self.answers, self.said = [], {}
        self.chats = {}
        self.dead = set()                  # jahan bot nahi ja sakta
        self.reacts, self.inline, self.cmds, self.approved = [], [], [], []
        A = enums.ChatMemberStatus.ADMINISTRATOR
        for cid, title, typ in ((config.FILE_CHANNEL, "ASB Files", "CHANNEL"), (config.AUTH_CHANNEL, "ASB Updates", "CHANNEL"), (config.LOG_CHANNEL, "ASB Log", "CHANNEL"), (config.GROUP_ID, "ASB Search", "SUPERGROUP")):
            self.chats[cid] = Obj(id=cid, title=title, type=enums.ChatType[typ])
            self.members[(cid, self.me)] = A

    # ── bot ke functions ──
    def _mk(self, chat_id, **k):
        chat = self.chats.get(chat_id) or Obj(id=chat_id, type=enums.ChatType.PRIVATE)
        m = Msg(id=next(self.ids), chat=chat, _w=self, outgoing=True, **k)
        self.out.append(m)
        return m

    def _can(self, chat_id):
        if chat_id in self.blocked:
            raise errors.UserIsBlocked()
        if chat_id in self.dead:
            raise errors.PeerIdInvalid()

    async def send_message(self, chat_id, text, reply_markup=None, disable_web_page_preview=None, reply_to_message_id=None, disable_notification=None):
        self._can(chat_id)
        if self.chats.get(chat_id) and self.chats[chat_id].type == enums.ChatType.CHANNEL:
            if (chat_id, self.me) not in self.members:
                raise errors.PeerIdInvalid()
            if disable_notification:                       # "aakhri number" wala test message
                p = self.chan.get(chat_id, self.posts)
                return Msg(id=max(p, default=0) + 1, chat=self.chats[chat_id], _w=self)
        html_ok(text)
        assert 0 < len(text) <= 4096
        return self._mk(chat_id, text=Str(text), reply_markup=reply_markup)

    async def send_photo(self, chat_id, photo, caption="", reply_markup=None):
        self._can(chat_id)
        html_ok(caption)
        assert len(caption) <= 1024
        return self._mk(chat_id, photo=photo, caption=Str(caption), reply_markup=reply_markup)

    async def send_cached_media(self, chat_id, file_id, caption="", reply_markup=None, protect_content=None, reply_to_message_id=None):
        self._can(chat_id)
        html_ok(caption)
        return self._mk(chat_id, document=Obj(file_id=file_id), caption=Str(caption), reply_markup=reply_markup, protect=protect_content)

    async def send_document(self, chat_id, document, file_name=None, caption=""):
        self._can(chat_id)
        return self._mk(chat_id, document=document, data=document.getvalue(), file_name=file_name, caption=Str(caption))

    async def copy_message(self, chat_id, from_chat, mid):
        self._can(chat_id)
        if self.chats.get(chat_id) and self.chats[chat_id].type == enums.ChatType.CHANNEL:
            src = self.said[mid]
            return self.post(max(self.posts, default=0) + 1, src.document.file_name, src.document.file_size)
        return self._mk(chat_id, text=Str("COPY"), copy=(from_chat, mid))

    async def delete_messages(self, chat_id, ids):
        self.gone |= {(chat_id, i) for i in ids}

    async def get_messages(self, chat_id, ids):
        if (chat_id, self.me) not in self.members:
            raise errors.PeerIdInvalid()
        src = self.chan.get(chat_id, self.posts)
        one = lambda i: src.get(i) or Msg(id=i, empty=True)
        return one(ids) if isinstance(ids, int) else [one(i) for i in ids]

    async def get_chat(self, cid):
        if isinstance(cid, str):
            cid = next((k for k, c in self.chats.items() if c.username == cid), 0)
        if cid not in self.chats:
            raise errors.PeerIdInvalid()
        return self.chats[cid]

    async def send_reaction(self, chat_id, mid, emoji=None):
        self.reacts.append((chat_id, mid, emoji))

    async def set_bot_commands(self, cmds, scope=None):
        self.cmds.append((type(scope).__name__, [c.command for c in cmds]))

    async def approve_chat_join_request(self, chat, uid):
        self.approved.append(uid)

    async def get_chat_member(self, cid, uid):
        if (cid, self.me) not in self.members:
            raise errors.PeerIdInvalid()
        if (cid, uid) not in self.members:
            raise errors.UserNotParticipant()
        return Obj(status=self.members[(cid, uid)], user=person(uid))

    async def get_chat_members_count(self, cid):
        return 5

    async def create_chat_invite_link(self, cid, name=None, creates_join_request=None):
        return Obj(invite_link=f"https://t.me/+inv{abs(cid) % 1000}{'r' if creates_join_request else ''}")

    async def answer(self, *a):
        pass

    # ── test karne wale ki taraf se ──
    async def _run(self, kind, up):
        last = None
        for grp, k, flt, fn in HANDLERS:
            if k != kind or grp == last:
                continue
            if flt is None or await flt(self, up):
                last = grp
                try:
                    await fn(self, up)
                except Stop:
                    return

    def _chat(self, cid):
        return self.chats.get(cid) or Obj(id=cid, type=enums.ChatType.PRIVATE)

    async def say(self, user, text, chat=None, **k):
        n = len(self.out)
        m = Msg(id=next(self.ids), chat=self._chat(chat or user.id), from_user=user, text=Str(text) if text else None, _w=self, **k)
        self.said[m.id] = m
        await self._run("message", m)
        return self.out[n:]

    async def press(self, user, msg, label):
        """label wala button dabao. URL ho to t.me/...start= wala khud start kar deta hai."""
        b = next((b for r in (msg.reply_markup.inline_keyboard if msg.reply_markup else []) for b in r if label in b.text), None)
        assert b, (label, repr_kb(msg.reply_markup))
        n = len(self.out)
        if b.url:
            if "?start=" in b.url and "asfilter_bot" in b.url:
                await self.say(user, "/start " + b.url.split("?start=")[1])
                return self.out[n:]
            return b.url
        q = Obj(data=b.callback_data, from_user=user, message=msg, _client=self)

        async def answer(text=None, show_alert=None):
            if text:
                assert len(text) <= 200
                self.answers.append(text)
        q.answer = answer
        await self._run("callback", q)
        return self.out[n:]

    async def member(self, chat_id, user, old, new, by=None):
        """Kisi ki sadasyata badli (join / admin)."""
        S_ = enums.ChatMemberStatus
        n = len(self.out)
        if new:
            self.members[(chat_id, user.id)] = S_[new]
        else:
            self.members.pop((chat_id, user.id), None)
        await self._run("member", Obj(chat=self.chats[chat_id], from_user=by or user, old_chat_member=Obj(status=S_[old], user=user) if old else None,
                                      new_chat_member=Obj(status=S_[new], user=user) if new else None))
        return self.out[n:]

    async def ask_inline(self, user, text):
        got = {}

        async def answer(rows, **k):
            got.update(rows=rows, **k)
        await self._run("inline", Obj(query=text, from_user=user, answer=answer))
        return got

    def post(self, mid, name, size=1_400_000_000, caption=None, mime="video/x-matroska", chat=None):
        posts = self.chan.setdefault(chat, {}) if chat else self.posts
        posts[mid] = Msg(id=mid, chat=self.chats[chat or config.FILE_CHANNEL], media=True, caption=Str(caption) if caption else None, _w=self,
                              document=Obj(file_id=f"F:{mid}", file_name=name, file_size=size, mime_type=mime))
        return posts[mid]

    async def new_post(self, *a, **k):
        await self._run("message", self.post(*a, **k))


async def make(old_users=0, links=False):
    """Taaza bot + taaza database. links=True: 🔗 links mode (asli bot me pehle se on)."""
    from core import access, indexer, logs, promo, results, rush, stream, wait
    from plugins import search
    w, mongo = World(), Mongo()
    old = mongo(config.DATABASE_URI)["x"]
    for i in range(old_users):
        old["users"].d[i] = {"_id": i, "id": 5000 + i, "name": f"Purana {i}"}
    st = Store(mongo)
    state.db.__dict__.clear()
    state.db.__dict__.update(st.__dict__)
    await state.db.connect()
    state.S.v = dict(state.DEFAULTS)
    state.S.v["groups"] = []
    state.S.v["lmode"] = links
    state.S.v["acast"] = 12 if links else 0
    for d in (promo.SEEN, promo.LASTU, promo.LASTC):
        d.clear()
    promo.cast.update(on=False, stop=False)
    b = state.bot
    rush.line.__init__()
    stream.meter.__init__()
    logs.LINES.clear()
    b.bad = {"start"}
    b.client, b.id, b.username, b.group_link, b.join_link = w, w.me, "asfilter_bot", "https://t.me/asbsearch", "https://t.me/+join"
    for d in (access.MEMBER, access.MEDIA, access.TOLD, results.LIVE, results.ASKED, wait._W, search.LAST):
        d.clear()
    indexer.state.update(on=False, stop=False, at=0, top=0, saved=0, seen=0, error="", done=0)
    indexer.TOP.clear()
    aiohttp.CALLS.clear()
    aiohttp.RESPONSES["fn"] = lambda url, p: {"status": "success", "shortenedUrl": "https://up.asbrewards.online/abc" + str(len(aiohttp.CALLS))}
    w.mongo, w.old = mongo, old
    real = asyncio.sleep
    w.real_sleep = real
    return w
