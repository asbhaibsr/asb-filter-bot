# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# "Ab ye likh kar bhejo" wale sawaal: kis user se kya jawab aana hai.

import time

_W = {}


def ask(uid, what, **data):
    if len(_W) > 5000:
        _W.clear()
    _W[uid] = (what, data, time.time())


def take(uid):
    """Jawab ka intezaar tha to (kya, data), warna (None, {}). 15 minute baad bhool jata hai."""
    what, data, at = _W.pop(uid, (None, {}, 0))
    return (what, data) if time.time() - at < 900 else (None, {})


def drop(uid):
    return _W.pop(uid, None) is not None
