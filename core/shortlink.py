# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# ASB Links API: https://SITE/api?api=KEY&url=LINK  →  {"status":"success","shortenedUrl":"..."}

import logging
import re

import aiohttp

from core.state import S

log = logging.getLogger("shortlink")


def clean_site(s):
    return re.sub(r"[/?#].*$", "", re.sub(r"^https?://", "", str(s or "").strip()))


async def shorten(url, site=None, key=None):
    """Wapas: (chhota link ya None, galti ka karan)"""
    site, key = clean_site(site or S["sl_url"]), (key or S["sl_api"] or "").strip()
    if not site or not key:
        return None, "site ya API key khaali hai"
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15), headers={"User-Agent": "ASBFilterBot/1.0"}) as http:
            async with http.get(f"https://{site}/api", params={"api": key, "url": url}) as r:
                data = await r.json(content_type=None)
        short = data.get("shortenedUrl") or data.get("shortened_url") or data.get("short")
        if short and re.match(r"https?://\S+$", str(short)):
            return str(short), ""
        return None, str(data.get("message") or "site ne link nahi diya")[:120]
    except Exception as e:
        log.warning("shorten: %s", type(e).__name__)
        return None, f"site khuli nahi ({type(e).__name__})"
