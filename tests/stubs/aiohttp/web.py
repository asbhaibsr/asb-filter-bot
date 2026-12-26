# aiohttp.web ka chhota nakli roop (asli socket par), taaki Chrome se page aur Range test ho sake
import asyncio
import json
import re
from urllib.parse import unquote


class H(dict):
    def __init__(self, d=None):
        super().__init__()
        for k, v in (d or {}).items():
            self[k] = v

    def __setitem__(self, k, v):
        for x in list(self):
            if x.lower() == k.lower():
                super().__delitem__(x)
        super().__setitem__(k, v)

    def get(self, k, d=None):
        return next((v for x, v in self.items() if x.lower() == k.lower()), d)


class StreamResponse:
    def __init__(self, *, status=200, headers=None):
        self.status, self.headers, self.w, self.body = status, H(headers), None, None

    async def prepare(self, req):
        self.w = req.w
        self.w.write((f"HTTP/1.1 {self.status} X\r\n" + "".join(f"{k}: {v}\r\n" for k, v in self.headers.items()) + "\r\n").encode())

    async def write(self, b):
        if self.w.is_closing():
            raise ConnectionResetError
        self.w.write(b)
        await self.w.drain()

    async def write_eof(self):
        await self.w.drain()


class Response(StreamResponse):
    def __init__(self, *, text=None, status=200, headers=None, content_type=None):
        super().__init__(status=status, headers=headers)
        assert not (content_type and self.headers.get("Content-Type"))
        if content_type or text is not None:
            self.headers["Content-Type"] = (content_type or "text/plain") + "; charset=utf-8"
        self.body = (text or "").encode()


def json_response(d, status=200, headers=None):
    return Response(text=json.dumps(d), content_type="application/json", status=status, headers=headers)


class Request:
    pass


class _Router:
    def __init__(self):
        self.r = []

    def add_get(self, path, fn):
        self.r.append((re.compile("^" + re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", path) + "$"), fn))


class Application:
    def __init__(self):
        self.router = _Router()


class AppRunner:
    def __init__(self, app, access_log=None):
        self.app = app

    async def setup(self):
        pass


class TCPSite:
    def __init__(self, runner, host, port):
        self.runner, self.host, self.port = runner, host, port

    async def start(self):
        self.server = await asyncio.start_server(self.serve, self.host, self.port)

    async def serve(self, r, w):
        try:
            while True:
                line = (await r.readline()).decode()
                if not line.strip():
                    break
                m, path, _ = line.split(" ", 2)
                h = H()
                while (x := (await r.readline()).decode().strip()):
                    k, _, v = x.partition(":")
                    h[k] = v.strip()
                q = Request()
                q.method, q.headers, q.w, q.transport, q.path = m, h, w, w.transport, unquote(path.split("?")[0])
                res = None
                for rx, fn in self.runner.app.router.r:
                    g = rx.match(path.split("?")[0])
                    if g:
                        q.match_info = {k: unquote(v) for k, v in g.groupdict().items()}
                        res = await fn(q)
                        break
                res = res or Response(text="404", status=404)
                if res.w is None:
                    if "Content-Length" not in res.headers:
                        res.headers["Content-Length"] = str(len(res.body or b""))
                    await res.prepare(q)
                    if m != "HEAD":
                        w.write(res.body or b"")
                    await w.drain()
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            w.close()
