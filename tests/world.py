# Nakli Telegram: users, group, channel. Bot ke asli handlers isi par chalte hain.
import html
import importlib
import io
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
    if f.stem == "__init__":
        continue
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


def person(uid, name="Ali", username=None, bot=False, last=""):
    return Obj(id=uid, first_name=name, last_name=last, username=username, is_bot=bot, mention=f"<a href=\"tg://user?id={uid}\">{html.escape(name)}</a>")


def html_ok(t):
    """Telegram ka HTML: khule-band tag sahi hon."""
    import re
    st = []
    for m in re.finditer(r"<(/?)(\w+)[^>]*>", t):
        if m.group(1):
            assert st and st[-1] == m.group(2), t
            st.pop()
        else:
            assert m.group(2) in ("b", "i", "u", "s", "a", "code", "pre", "blockquote"), t
            st.append(m.group(2))
    assert not st, t


class Msg(Obj):
    def stop_propagation(self):
        raise Stop

    async def reply(self, text, quote=None, parse_mode=None, entities=None, disable_web_page_preview=None, *, reply_markup=None, reply_to_message_id=None, **k):
        """pyrofork jaisa: doosra hissa 'quote' hai — button sirf reply_markup= se"""
        assert quote is None or isinstance(quote, bool), "reply() ka doosra hissa quote hai (bool); button reply_markup= se do"
        return await self._w.send_message(self.chat.id, text, reply_markup=reply_markup)

    async def reply_cached_media(self, file_id, caption="", reply_markup=None):
        return self._w._mk(self.chat.id, document=Obj(file_id=file_id), caption=Str(caption), reply_markup=reply_markup)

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

    async def pin(self, disable_notification=None):
        self._w.pinned.append(self.id)


def repr_kb(k):
    return [[(b.text, b.callback_data, b.url) for b in r] for r in k.inline_keyboard] if k else None


class World:
    me = 999

    def __init__(self):
        self.ids = itertools.count(100)
        self.out, self.gone, self.members, self.said = [], set(), {}, {}
        self.blocked, self.dead, self.answers, self.chats = set(), set(), [], {}
        self.cmds, self.restricted, self.banned, self.unbanned, self.perms, self.pinned, self.files = [], {}, [], [], [], [], {}
        A = enums.ChatMemberStatus.ADMINISTRATOR
        for cid, title, typ in ((config.LOG_CHANNEL, "ASB Log", "CHANNEL"), (config.GROUP_ID, "ASB Group", "SUPERGROUP")):
            self.chats[cid] = Obj(id=cid, title=title, type=enums.ChatType[typ], permissions=Obj(can_send_messages=True, can_send_media_messages=True))
            self.members[(cid, self.me)] = A

    def group(self, cid, title="Doosra Group"):
        self.chats[cid] = Obj(id=cid, title=title, type=enums.ChatType.SUPERGROUP, permissions=Obj(can_send_messages=True))
        self.members[(cid, self.me)] = enums.ChatMemberStatus.ADMINISTRATOR
        return self.chats[cid]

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
        html_ok(text)
        assert 0 < len(text) <= 4096
        return self._mk(chat_id, text=Str(text), reply_markup=reply_markup)

    async def send_photo(self, chat_id, photo, caption="", reply_markup=None):
        self._can(chat_id)
        html_ok(caption)
        assert len(caption) <= 1024
        return self._mk(chat_id, photo=photo, caption=Str(caption), reply_markup=reply_markup)

    async def send_document(self, chat_id, document, file_name=None, caption=""):
        self._can(chat_id)
        return self._mk(chat_id, document=document, data=document.getvalue(), file_name=file_name, caption=Str(caption))

    async def copy_message(self, chat_id, from_chat, mid):
        self._can(chat_id)
        return self._mk(chat_id, text=Str("COPY"), copy=(from_chat, mid))

    async def delete_messages(self, chat_id, ids):
        ids = ids if isinstance(ids, list) else [ids]
        self.gone |= {(chat_id, i) for i in ids}
        return len(ids)

    async def get_chat(self, cid):
        if cid not in self.chats:
            raise errors.PeerIdInvalid()
        return self.chats[cid]

    async def set_bot_commands(self, cmds, scope=None):
        self.cmds.append((type(scope).__name__, [c.command for c in cmds]))

    async def get_chat_member(self, cid, uid):
        uid = self.me if uid == "me" else uid
        if (cid, self.me) not in self.members:
            raise errors.PeerIdInvalid()
        if (cid, uid) not in self.members:
            raise errors.UserNotParticipant()
        return Obj(status=self.members[(cid, uid)], user=person(uid))

    async def get_chat_members(self, cid, filter=None):
        for (c, uid), st in list(self.members.items()):
            if c == cid and st in (enums.ChatMemberStatus.ADMINISTRATOR, enums.ChatMemberStatus.OWNER):
                yield Obj(status=st, user=self.people.get(uid) or person(uid, bot=uid == self.me))

    async def get_chat_members_count(self, cid):
        return 42

    async def get_users(self, x):
        return self.people.get(x) or person(int(x) if str(x).lstrip("-").isdigit() else 555, "Koi")

    async def restrict_chat_member(self, chat, uid, perms, until_date=None):
        self.restricted[(chat, uid)] = (perms, until_date)

    async def ban_chat_member(self, chat, uid, until_date=None):
        self.banned.append((chat, uid))

    async def set_slow_mode(self, chat, seconds):
        self.slow = (chat, seconds)

    async def unban_chat_member(self, chat, uid):
        self.unbanned.append((chat, uid))

    async def set_chat_permissions(self, chat, perms):
        self.perms.append((chat, perms))

    async def promote_chat_member(self, chat, uid, privileges=None):
        self.members[(chat, uid)] = enums.ChatMemberStatus.ADMINISTRATOR

    async def unpin_chat_message(self, chat):
        pass

    async def download_media(self, file_id, in_memory=False):
        return io.BytesIO(self.files[file_id])

    async def create_chat_invite_link(self, cid, name=None, creates_join_request=None):
        return Obj(invite_link=f"https://t.me/+inv{abs(cid) % 1000}")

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
        b = next((b for r in (msg.reply_markup.inline_keyboard if msg.reply_markup else []) for b in r if label in b.text), None)
        assert b, (label, repr_kb(msg.reply_markup))
        n = len(self.out)
        if b.url:
            return b.url
        q = Obj(data=b.callback_data, from_user=user, message=msg, _client=self)

        async def answer(text=None, show_alert=None):
            if text:
                assert len(text) <= 200, text
                self.answers.append(text)
        q.answer = answer
        await self._run("callback", q)
        return self.out[n:]


async def make():
    """Taaza bot + taaza database."""
    from core import gm, guard, logs, media, nsfw, promo, util, wait
    gm._ACT.clear()
    gm._GB.update(at=0, d={})
    from plugins import guard as pg
    w, mongo = World(), Mongo()
    w.people = {}
    st = Store(mongo)
    state.db.__dict__.clear()
    state.db.__dict__.update(st.__dict__)
    await state.db.connect()
    state.S.v = dict(state.DEFAULTS)
    pg._LINKED.clear()
    for d in (promo.SEEN, promo.LASTU, promo.LASTC, gm._ADMIN, gm._ROWS, gm._CHAT, gm._MEDIA, util.TOLD, wait._W, pg.NOTED, pg.ADMINS, guard.JOINED,
              nsfw.SCORES, nsfw.BAD_FP, nsfw.OK, media.FP, media.AI):
        d.clear()
    nsfw.STATS.update(checked=0, frames=0, bad=0, skipped=0, ms=0)
    nsfw._waiting[0] = 0
    for win in (guard.FLOOD, guard.REPEAT, guard.STICKERS, guard.JOINS):
        win.d.clear()
    pg._GW.update(at=0, w=[])
    pg._ALERTS.clear()
    pg.QUIET.update(chat=10 ** 6, window=30, user=0)          # test me har alert dikhe; asli had alag test me
    promo.cast.update(on=False, stop=False)
    b = state.bot
    logs.LINES.clear()
    b.client, b.id, b.username, b.group_link = w, w.me, "asfilter_bot", "https://t.me/asbgroup"
    aiohttp.CALLS.clear()
    w.mongo = mongo
    w.old = mongo(config.DATABASE_URI)["x"]
    return w
