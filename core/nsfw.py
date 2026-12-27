# ASB Filter Bot
# Copyright by - @asbhaibsr
#
# 🔞 Bot ka apna gandi photo pakadne wala dimaag — bina kisi API key, bina internet, bina paise.
#
# Model: Yahoo "Open NSFW" (ResNet-50 patla, 224x224), BSD-2-Clause, weights opennsfw2 (MIT) se,
# ONNX me badla hua: models/open_nsfw.onnx (~24 MB). License: models/LICENSE-open-nsfw.txt
#
# Free Koyeb (512 MB, 0.1 CPU) ke liye:
#   - model tabhi load hota hai jab pehli photo aati hai (lazy), phir memory me rehta hai
#   - ek waqt me sirf ek photo, 1 thread, chhoti 224x224 photo
#   - GIF / video / video sticker: 3 frame tak (beech se), pehla gandi frame milte hi ruk jata hai
#   - jawab file_unique_id par yaad (cache), aur gandi nikli photo ka fingerprint bhi yaad →
#     wahi photo dobara (alag file) aaye to model chalaye bina pakdi
#   - line lambi ho jaye (bahut saari photo ek saath) to purani wait nahi karti: chhod deta hai (fail-open)
#
# Score 0 (saaf) se 1 (gandi). Group ki "sensitivity" se had tay hoti hai.

import asyncio
import io
import logging
import os
import threading
import time

log = logging.getLogger("nsfw")

MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models", "open_nsfw.onnx")
LEVELS = {"low": 0.90, "medium": 0.78, "high": 0.62}     # kam / theek / sakht
LEVEL_NAMES = {"low": "🟢 Kam (sirf pakki gandi)", "medium": "🟡 Theek", "high": "🔴 Sakht (thoda shak bhi)"}
SURE = 0.95                            # itna ya upar = seedha group ki "band media par" saza, kam = warning
MAX_FRAMES = 3
MAX_VIDEO = 8 * 1024 * 1024            # isse badi GIF / video ka sirf thumbnail
MAX_WAIT = 6                           # itni photo line me ho to nayi chhod do

_sess = [None]
_failed = [False]
_load_lock = threading.Lock()
_run = asyncio.Lock()
_waiting = [0]
SCORES = {}                            # file_unique_id → (score, kab)
BAD_FP = []                            # gandi nikli photo ke fingerprint
OK = set()                             # admin ne "galat pakda" kaha: in file ko dobara mat roko
STATS = {"checked": 0, "frames": 0, "bad": 0, "skipped": 0, "ms": 0}


def available():
    if _failed[0]:
        return False
    try:
        import numpy  # noqa: F401
        import onnxruntime  # noqa: F401
    except Exception:
        return False
    return os.path.isfile(MODEL)


def _session():
    if _sess[0] is not None or _failed[0]:
        return _sess[0]
    with _load_lock:
        if _sess[0] is None and not _failed[0]:
            try:
                import onnxruntime as ort
                o = ort.SessionOptions()
                o.intra_op_num_threads = 1
                o.inter_op_num_threads = 1
                o.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
                o.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
                o.enable_cpu_mem_arena = False          # kaam ke baad memory wapas
                o.enable_mem_pattern = False
                o.log_severity_level = 3
                _sess[0] = ort.InferenceSession(MODEL, sess_options=o, providers=["CPUExecutionProvider"])
                log.info("NSFW model load ho gaya")
            except Exception as e:
                _failed[0] = True
                log.warning("NSFW model load nahi hua: %s", e)
    return _sess[0]


def _prep(img):
    """Pillow image → model ka input (Yahoo wala tarika: 256 → JPEG → beech ka 224, BGR, mean ghatao)"""
    import numpy as np
    from PIL import Image
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGBA", img.size, (255, 255, 255, 255))      # sticker ka khali hissa safed
        img = Image.alpha_composite(bg, img)
    img = img.convert("RGB").resize((256, 256), Image.BILINEAR)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=95)
    buf.seek(0)
    arr = np.asarray(Image.open(buf).convert("RGB"), dtype=np.float32)
    arr = arr[16:240, 16:240, ::-1] - np.array([104, 117, 123], dtype=np.float32)
    return np.ascontiguousarray(arr[None])


def _frames_photo(data):
    from PIL import Image, ImageSequence
    img = Image.open(io.BytesIO(data))
    n = getattr(img, "n_frames", 1) or 1
    if n <= 1:
        img.load()
        return [img.copy()]
    want = sorted({int(n * f) for f in (0.15, 0.5, 0.85)})[:MAX_FRAMES]
    out = []
    for i, fr in enumerate(ImageSequence.Iterator(img)):
        if i in want:
            out.append(fr.copy())
        if len(out) >= len(want):
            break
    return out


def _frames_video(data):
    """mp4 / webm se beech ke 3 frame (PyAV). Na ho paye to khali."""
    try:
        import av
    except Exception:
        return []
    out = []
    try:
        with av.open(io.BytesIO(data)) as box:
            st = box.streams.video[0]
            try:
                (getattr(st, "codec_context", None) or st).thread_type = "NONE"   # ek hi thread
            except Exception:
                pass
            total = st.frames or 0
            if not total and st.duration and st.average_rate:
                total = int(float(st.duration * st.time_base) * float(st.average_rate))
            picks = sorted({max(0, int(total * f)) for f in (0.15, 0.5, 0.85)}) if total > 3 else [0, 10, 25]
            i = 0
            for frame in box.decode(st):
                if i in picks:
                    out.append(frame.to_image())
                    if len(out) >= MAX_FRAMES:
                        break
                i += 1
                if i > max(picks) + 1:
                    break
    except Exception as e:
        log.info("video frame: %s", type(e).__name__)
    return out


def frames(data, video=False):
    try:
        if video:
            got = _frames_video(data)
            if got:
                return got
        return _frames_photo(data)
    except Exception as e:
        log.info("frames: %s", type(e).__name__)
        return []


def score_images(images, stop_at=None):
    """Kuch Pillow photo → sabse bada gandapan (0..1). Model na ho to None."""
    sess = _session()
    if sess is None or not images:
        return None
    best = 0.0
    name = sess.get_inputs()[0].name
    for img in images[:MAX_FRAMES]:
        t = time.time()
        p = float(sess.run(None, {name: _prep(img)})[0][0][1])
        STATS["frames"] += 1
        STATS["ms"] += int((time.time() - t) * 1000)
        best = max(best, p)
        if stop_at is not None and best >= stop_at:
            break
    return best


def score_bytes(data, video=False, stop_at=None):
    return score_images(frames(data, video), stop_at)


def mark_ok(uid, fp=None):
    """Admin: ye file gandi nahi. Uske milte julte nishan bhi gandi list se hatao."""
    OK.add(uid)
    SCORES.pop(uid, None)
    if fp is not None:
        BAD_FP[:] = [b for b in BAD_FP if bin(int(b) ^ int(fp)).count("1") > 6]


def remember_bad(fp):
    if fp is not None and fp not in BAD_FP:
        BAD_FP.append(fp)
        del BAD_FP[:-3000]


async def score(client, uid, file_id, video=False, stop_at=0.62):
    """Telegram file → score (cache ke saath). None = check nahi ho paya."""
    hit = SCORES.get(uid)
    if hit:
        return hit[0]
    if not file_id or not available():
        return None
    if _waiting[0] >= MAX_WAIT:
        STATS["skipped"] += 1
        return None
    _waiting[0] += 1
    try:
        async with _run:
            hit = SCORES.get(uid)
            if hit:
                return hit[0]
            from core import media
            data = await media.download(client, file_id)
            if not data:
                return None
            s = await asyncio.to_thread(score_bytes, data, video, stop_at)
    finally:
        _waiting[0] -= 1
    if s is None:
        return None
    STATS["checked"] += 1
    if len(SCORES) > 20000:
        SCORES.clear()
    SCORES[uid] = (s, time.time())
    return s


def memory_mb():
    try:
        import resource
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    except Exception:
        return 0
