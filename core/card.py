# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🖼 Welcome photo: naye member ke naam wali tasveer (Pillow se, server par hi banti hai).

import io
import logging

log = logging.getLogger("card")


def _font(size):
    from PIL import ImageFont
    for name in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", "Arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def welcome_png(name, group, count=0):
    """Wapas: PNG BytesIO ya None (Pillow na ho to)"""
    try:
        from PIL import Image, ImageDraw
        w, h = 960, 440
        img = Image.new("RGB", (w, h), (22, 12, 51))
        d = ImageDraw.Draw(img)
        for y in range(h):                                   # baingani → gehra
            c = int(51 + 60 * y / h)
            d.line([(0, y), (w, y)], fill=(22 + y // 12, 12, c))
        d.rounded_rectangle([28, 28, w - 28, h - 28], radius=36, outline=(255, 198, 61), width=6)
        d.ellipse([70, 130, 250, 310], fill=(255, 198, 61))
        initial = (name or "?").strip()[:1].upper() or "?"
        f_big, f_mid, f_small = _font(110), _font(54), _font(34)
        d.text((160, 220), initial, font=f_big, fill=(28, 15, 61), anchor="mm")
        d.text((290, 120), "WELCOME", font=f_mid, fill=(255, 198, 61))
        d.text((290, 195), (name or "Dost")[:22], font=f_mid, fill=(255, 255, 255))
        d.text((290, 275), ("to " + (group or ""))[:34], font=f_small, fill=(220, 210, 255))
        if count:
            d.text((290, 325), f"Member #{count}", font=f_small, fill=(255, 198, 61))
        d.text((w - 60, h - 60), "ASB Guard", font=_font(26), fill=(255, 198, 61), anchor="rm")
        out = io.BytesIO()
        img.save(out, "PNG")
        out.seek(0)
        out.name = "welcome.png"
        return out
    except Exception as e:
        log.info("welcome photo: %s", type(e).__name__)
        return None
