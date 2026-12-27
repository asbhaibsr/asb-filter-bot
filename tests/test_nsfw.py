# 🔞 Bot ka apna gandi photo model — asli model (saaf photo par) + poora group flow (model ka jawab nakli)
import asyncio
import io

import pytest

import config
from core import gm, media, nsfw
from tests.test_guard import ADMIN, G, USER, W, deleted, png, run, said  # noqa: F401
from tests.world import Obj, person

needs_model = pytest.mark.skipif(not nsfw.available(), reason="onnxruntime / model nahi")


def scene(seed, size=(320, 240)):
    """Saaf, aam si photo: aasmaan, zameen, ghar, ped"""
    from PIL import Image, ImageDraw
    img = Image.new("RGB", size, (90 + seed * 7 % 60, 150, 230))
    d = ImageDraw.Draw(img)
    d.rectangle([0, size[1] * 2 // 3, size[0], size[1]], fill=(60, 140 + seed % 40, 60))
    d.rectangle([40 + seed, 90, 140 + seed, 170], fill=(180, 60, 40))
    d.polygon([(30 + seed, 90), (90 + seed, 40), (150 + seed, 90)], fill=(120, 40, 30))
    d.ellipse([220, 30, 270, 80], fill=(255, 230, 80))
    d.text((10, 10), f"ASB {seed}", fill=(0, 0, 0))
    return img


def to_bytes(img, fmt="JPEG"):
    out = io.BytesIO()
    img.save(out, fmt)
    return out.getvalue()


def gif_bytes(n=6):
    frames = [scene(i).convert("P") for i in range(n)]
    out = io.BytesIO()
    frames[0].save(out, "GIF", save_all=True, append_images=frames[1:], duration=100, loop=0)
    return out.getvalue()


def mp4_bytes(n=30, fmt="mp4", codec="mpeg4"):
    import av
    import numpy as np
    out = io.BytesIO()
    with av.open(out, "w", format=fmt) as box:
        st = box.add_stream(codec, rate=10)
        cc = st.codec_context
        cc.width, cc.height, cc.pix_fmt = 320, 240, "yuv420p"
        for i in range(n):
            fr = av.VideoFrame.from_ndarray(np.asarray(scene(i)), format="rgb24")
            for p in st.encode(fr):
                box.mux(p)
        for p in st.encode():
            box.mux(p)
    return out.getvalue()


# ───────── asli model ─────────
@needs_model
def test_asli_model_saaf_photo_saaf():
    s = [nsfw.score_bytes(to_bytes(scene(i))) for i in range(8)]
    s.append(nsfw.score_bytes(png((200, 30, 30))))
    rgba = scene(3).convert("RGBA")
    s.append(nsfw.score_bytes(to_bytes(rgba, "PNG")))                         # sticker jaisi (transparent) photo
    s.append(nsfw.score_bytes(to_bytes(scene(4), "WEBP")))
    assert all(0 <= x < 0.4 for x in s), s
    assert nsfw.STATS["frames"] >= 11


@needs_model
def test_gif_aur_video_ke_frame():
    g = nsfw.frames(gif_bytes(6))
    assert len(g) == 3
    v = nsfw.frames(mp4_bytes(30), video=True)
    assert len(v) == 3 and v[0].size == (320, 240)
    w = nsfw.frames(mp4_bytes(12, "webm", "libvpx"), video=True)
    assert len(w) >= 1
    assert nsfw.score_bytes(mp4_bytes(30), video=True) < 0.4
    assert nsfw.frames(b"kachra", video=True) == []                           # tooti file: crash nahi


@needs_model
def test_model_ek_baar_load_aur_memory():
    a = nsfw._session()
    assert a is nsfw._session()
    assert nsfw.memory_mb() < 450


def test_kya_dikhana_hai():
    small = Obj(file_unique_id="V1", file_id="VF", file_size=500_000, is_video=True, is_animated=False, thumbs=[Obj(file_id="VT", width=128)])
    assert media.pick(Obj(sticker=small)) == ("V1", "VF", True)
    tgs = Obj(file_unique_id="A1", file_id="AF", is_video=False, is_animated=True, thumbs=[Obj(file_id="AT", width=128)])
    assert media.pick(Obj(sticker=tgs)) == ("A1", "AT", False)
    big = Obj(file_unique_id="B1", file_id="BF", file_size=50_000_000, thumbs=[Obj(file_id="BT", width=320)])
    assert media.pick(Obj(video=big)) == ("B1", "BT", False)
    assert media.pick(Obj(animation=Obj(file_unique_id="G1", file_id="GF", file_size=900_000))) == ("G1", "GF", True)
    ph = Obj(file_unique_id="P1", file_id="PF", thumbs=[Obj(file_id="t90", width=90), Obj(file_id="t320", width=320), Obj(file_id="t800", width=800)])
    assert media.pick(Obj(photo=ph)) == ("P1", "t320", False)                 # 224 ke paas wali chhoti photo
    assert media.pick(Obj(photo=Obj(file_unique_id="P2", file_id="PF2", thumbs=[]))) == ("P2", "PF2", False)
    assert media.pick(Obj(text="hi")) is None


# ───────── group me poora flow (model ka jawab nakli, taaki gandi photo test me na rakhni pade) ─────────
def fake_model(monkeypatch, table):
    calls = []

    def score_bytes(data, video=False, stop_at=None):
        calls.append(data)
        return table.get(data, 0.01)
    monkeypatch.setattr(nsfw, "score_bytes", score_bytes)
    monkeypatch.setattr(nsfw, "available", lambda: True)
    return calls


def photo(uid, fid, thumb=None):
    return Obj(file_unique_id=uid, file_id=fid, thumbs=[Obj(file_id=thumb or fid, width=320)])


def test_gandi_photo_pakdi_warning_aur_galat_pakda(W, monkeypatch):
    async def go():
        w = await W()
        bad, ok = png((200, 150, 120)), png((10, 200, 10), shade=20)
        w.files.update({"BAD": bad, "OK": ok, "BAD2": png((202, 152, 121), (128, 128), shade=1)})
        calls = fake_model(monkeypatch, {bad: 0.85})
        # saaf photo chalti hai
        await w.say(USER, None, chat=G, photo=photo("U-ok", "OK"))
        assert not deleted(w, w.said[max(w.said)])
        # gandi photo: delete + warning (85% < 95% → mute nahi, sirf warning) + galat pakda button
        await w.say(USER, None, chat=G, photo=photo("U-bad", "BAD"))
        assert deleted(w, w.said[max(w.said)])
        alert = w.out[-1]
        assert "85%" in alert.text and (G, USER.id) not in w.restricted
        assert (await gm.get_warns(G, USER.id))[0] == 1
        doc = await gm._c("nsfw").find_one({"_id": "U-bad"})
        assert doc and doc["bad"] and doc["fp"]
        assert (await gm.stats(G))["nsfw"] == 1
        # wahi photo alag file me (thoda badla) → fingerprint se, model chalaye bina
        n = len(calls)
        await w.say(person(310, "Z"), None, chat=G, photo=photo("U-bad2", "BAD2"))
        assert deleted(w, w.said[max(w.said)]) and len(calls) == n
        # restart ke baad bhi yaad
        nsfw.SCORES.clear(), nsfw.BAD_FP.clear(), nsfw.OK.clear()
        await gm.nsfw_load()
        assert nsfw.BAD_FP and nsfw.SCORES["U-bad"][0] == 0.85
        # aam member "galat pakda" nahi daba sakta, admin daba sakta hai
        await w.press(USER, alert, "Galat pakda")
        assert "U-bad" not in nsfw.OK
        await w.press(ADMIN, alert, "Galat pakda")
        assert "U-bad" in nsfw.OK and not (await gm._c("nsfw").find_one({"_id": "U-bad"}))["bad"]
        await w.say(person(311, "Y"), None, chat=G, photo=photo("U-bad", "BAD"))
        assert not deleted(w, w.said[max(w.said)])
        await w.say(person(312, "X"), None, chat=G, photo=photo("U-bad3", "BAD2"))   # milti julti bhi ab nahi
        assert not deleted(w, w.said[max(w.said)])
        nsfw.SCORES.clear(), nsfw.BAD_FP.clear(), nsfw.OK.clear()
        await gm.nsfw_load()
        assert "U-bad" in nsfw.OK and not nsfw.BAD_FP
    run(go())


def test_pakki_gandi_par_seedha_mute_aur_had(W, monkeypatch):
    async def go():
        w = await W()
        sure, mid = png((180, 120, 100)), png((90, 60, 200), shade=9)
        w.files.update({"SURE": sure, "MID": mid})
        fake_model(monkeypatch, {sure: 0.98, mid: 0.80})
        await w.say(USER, None, chat=G, photo=photo("S1", "SURE"))
        assert deleted(w, w.said[max(w.said)]) and (G, USER.id) in w.restricted
        # had "kam" (90%) par 80% wali chalti hai, "theek" (78%) par nahi
        await gm.set_chat(G, nsfw_level="low")
        u = person(320, "M")
        await w.say(u, None, chat=G, photo=photo("M1", "MID"))
        assert not deleted(w, w.said[max(w.said)])
        await gm.set_chat(G, nsfw_level="medium")
        await w.say(u, None, chat=G, animation=Obj(file_unique_id="M1", file_id="MID", file_size=1000, thumbs=[Obj(file_id="MID", width=320)]))
        assert deleted(w, w.said[max(w.said)])
        # band kiya to kuch nahi
        await gm.set_chat(G, nsfw=False, media=False)
        await w.say(person(321, "N"), None, chat=G, photo=photo("S2", "SURE"))
        assert not deleted(w, w.said[max(w.said)])
        # admin ki photo nahi roki jati
        await gm.set_chat(G, nsfw=True)
        await w.say(ADMIN, None, chat=G, photo=photo("S3", "SURE"))
        assert not deleted(w, w.said[max(w.said)])
    run(go())


def test_settings_me_gandi_photo(W, monkeypatch):
    async def go():
        w = await W()
        monkeypatch.setattr(nsfw, "available", lambda: True)
        out, _m = await said(w, ADMIN, "/settings")
        p = out[-1]
        assert any("Gandi photo" in b.text for r in p.reply_markup.inline_keyboard for b in r) and "koi key nahi" in p.text
        await w.press(ADMIN, p, "Gandi photo / GIF")
        assert (await gm.get_chat(G))["nsfw"] is False
        await w.press(ADMIN, p, "Number wali")
        await w.press(ADMIN, p, "Gandi photo had")
        assert (await gm.get_chat(G))["nsfw_level"] == "high"
    run(go())


def test_scan_command(W, monkeypatch):
    async def go():
        w = await W()
        pic = png((120, 120, 120))
        w.files["SC"] = pic
        fake_model(monkeypatch, {pic: 0.66})
        await w.say(ADMIN, None, chat=G, photo=photo("SCN", "SC"))
        orig = w.said[max(w.said)]
        await w.say(ADMIN, "/scan", chat=G, reply_to_message=orig)
        assert "66%" in w.out[-1].text
        await w.say(USER, "/scan", chat=G, reply_to_message=orig)
        assert "66%" not in w.out[-1].text                                    # sirf admin
    run(go())


def test_bheed_me_chhod_deta_hai(monkeypatch):
    async def go():
        monkeypatch.setattr(nsfw, "available", lambda: True)
        nsfw._waiting[0] = nsfw.MAX_WAIT
        try:
            assert await nsfw.score(None, "Q1", "F") is None
            assert nsfw.STATS["skipped"] >= 1
        finally:
            nsfw._waiting[0] = 0
    asyncio.run(go())


def test_model_ki_file_aur_license():
    import os
    assert os.path.getsize(nsfw.MODEL) > 20_000_000
    lic = open(os.path.join(os.path.dirname(nsfw.MODEL), "LICENSE-open-nsfw.txt")).read()
    assert "Yahoo" in lic and "BSD" in lic.upper() or "Redistribution" in lic
    assert config.OPENAI_API_KEY is None or isinstance(config.OPENAI_API_KEY, str)
