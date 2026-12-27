from . import web  # noqa

RESPONSES = {}          # test: kaunsa JSON wapas aaye
CALLS = []


class ClientTimeout:
    def __init__(self, total=None, connect=None):
        pass


class _R:
    def __init__(self, v):
        self.v = v

    async def __aenter__(self):
        if isinstance(self.v, Exception):
            raise self.v
        return self

    async def __aexit__(self, *a):
        pass

    async def json(self, content_type=None):
        return self.v

    async def read(self):
        return b""


class ClientSession:
    def __init__(self, timeout=None, headers=None):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        pass

    def get(self, url, params=None):
        CALLS.append((url, params))
        v = RESPONSES["fn"](url, params)
        return _R(v)

    def post(self, url, json=None, headers=None):
        CALLS.append((url, json))
        return _R(RESPONSES["fn"](url, json))
