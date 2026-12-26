import importlib.util
import os
import pathlib
import sys

os.environ.setdefault("BOT_TOKEN", "123:test")
os.environ.setdefault("PUBLIC_URL", "https://demo.koyeb.app")
here = pathlib.Path(__file__).parent
sys.path.insert(0, str(here.parent))
if importlib.util.find_spec("pyrogram") is None or importlib.util.find_spec("aiohttp") is None or os.environ.get("ASB_STUBS", "1") == "1":
    sys.path.insert(0, str(here / "stubs"))
