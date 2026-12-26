import inspect
import re as _re


class F:
    def __init__(self, fn):
        self.fn = fn

    async def __call__(self, c, u):
        r = self.fn(self, c, u)
        return bool(await r if inspect.isawaitable(r) else r)

    def __and__(self, o):
        async def f(_f, c, u):
            return await self(c, u) and await o(c, u)
        return F(f)

    def __or__(self, o):
        async def f(_f, c, u):
            return await self(c, u) or await o(c, u)
        return F(f)

    def __invert__(self):
        async def f(_f, c, u):
            return not await self(c, u)
        return F(f)


def create(fn):
    return F(fn)


def _a(n):
    return F(lambda _f, _c, m: getattr(m, n, None))


text, document, video, audio, via_bot, service = map(_a, ("text", "document", "video", "audio", "via_bot", "service"))
new_chat_members, left_chat_member, migrate_to_chat_id, migrate_from_chat_id = map(_a, ("new_chat_members", "left_chat_member", "migrate_to_chat_id", "migrate_from_chat_id"))
incoming = F(lambda _f, _c, m: not getattr(m, "outgoing", False))
private = F(lambda _f, _c, m: m.chat.type.name == "PRIVATE")
group = F(lambda _f, _c, m: m.chat.type.name in ("GROUP", "SUPERGROUP"))


def chat(x):
    xs = x if isinstance(x, (list, set, tuple)) else [x]
    return F(lambda _f, _c, m: m.chat.id in xs)


def user(x):
    return F(lambda _f, _c, m: m.from_user and m.from_user.id == x)


def regex(p):
    r = _re.compile(p)
    return F(lambda _f, _c, u: r.search((getattr(u, "data", None) or getattr(u, "text", None) or getattr(u, "caption", None)) or ""))


def command(cmds):
    cmds = [cmds] if isinstance(cmds, str) else cmds

    def f(_f, c, m):
        t = m.text or ""
        if not t.startswith("/"):
            return False
        parts = t.split()
        w, _, at = parts[0][1:].partition("@")
        if at and at != "asfilter_bot" or w.lower() not in cmds:
            return False
        m.command = [w] + parts[1:]
        return True
    return F(f)
