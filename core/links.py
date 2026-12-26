# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# Stream / download ke surakshit link: har link par muhar (HMAC) aur khatam hone ka time hota hai.
# Koi link me file ya time badle to link band ho jata hai.

import base64
import hashlib
import hmac
import struct
import time

import config

FREE_TTL = 3 * 3600
PREMIUM_TTL = 24 * 3600
_KEY = hashlib.sha256(b"asb-stream|" + config.BOT_TOKEN.encode()).digest()
_FMT = ">6sQIB"


def _sig(b):
    return hmac.new(_KEY, b, hashlib.sha256).digest()[:12]


def make(fid, uid, premium, now=None):
    exp = int((now or time.time()) + (PREMIUM_TTL if premium else FREE_TTL))
    b = struct.pack(_FMT, bytes.fromhex(fid), int(uid), exp, 1 if premium else 0)
    return base64.urlsafe_b64encode(b + _sig(b)).decode().rstrip("=")


def read(token, now=None):
    """Wapas: (file id, user id, khatam hone ka time, premium) ya None (galat). Purana ho to exp beet chuka hoga."""
    try:
        raw = base64.b64decode(token + "=" * (-len(token) % 4), altchars=b"-_", validate=True)
        b, sig = raw[:-12], raw[-12:]
        if len(b) != struct.calcsize(_FMT) or not hmac.compare_digest(sig, _sig(b)):
            return None
        fid, uid, exp, prem = struct.unpack(_FMT, b)
        return fid.hex(), uid, exp, bool(prem)
    except Exception:
        return None


def urls(fid, uid, premium):
    if not config.PUBLIC_URL:
        return None, None
    t = make(fid, uid, premium)
    return f"{config.PUBLIC_URL}/w/{t}", f"{config.PUBLIC_URL}/d/{t}"
