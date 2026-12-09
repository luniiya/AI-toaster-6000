"""Animated demo of the face for the README: one toast, from sleepy to happy (and an abort)."""
import os
import sys

from PIL import Image

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from toaster400.face import FaceEngine, Hud, mix  # noqa: E402

FPS, SCALE = 20, 0.5
PALE, GOLDEN = (222, 196, 150), (205, 140, 66)
# (mood, seconds, hud builder taking progress 0..1)
script = [
    ("sleepy", 2.4, lambda p: None),
    ("curious", 2.0, lambda p: Hud("READY")),
    ("focused", 3.2, lambda p: Hud("TOASTING", L=76 - 10 * p, target=62, secs_left=70 - 50 * p, tc_c=95 + 30 * p,
                                   toast_rgb=mix(PALE, GOLDEN, 0.7 * p))),
    ("excited", 1.6, lambda p: Hud("TOASTING", L=66 - 3.8 * p, target=62, secs_left=19 - 18 * p, tc_c=128,
                                   toast_rgb=mix(PALE, GOLDEN, 0.7 + 0.3 * p))),
    ("happy", 2.4, lambda p: Hud("DONE", L=62.2, target=62, tc_c=110 - 10 * p, toast_rgb=GOLDEN)),
    ("worried", 1.4, lambda p: None),
    ("alarm", 1.6, lambda p: Hud("ABORT", reason="burning L* 36: power cut")),
]
eng = FaceEngine(seed=9, scanlines=False)   # interlace off: a GIF this small would only show moire
eng.poke(0.0)
frames, t = [], 0.0
for mood, dur, hud in script:
    n = int(dur * FPS)
    for i in range(n):
        img = eng.frame(mood, t, hud(i / max(1, n - 1)))
        frames.append(img.resize((int(img.width * SCALE), int(img.height * SCALE)), Image.LANCZOS)
                      .convert("P", palette=Image.ADAPTIVE, colors=64))
        t += 1.0 / FPS
os.makedirs("docs", exist_ok=True)
frames[0].save("docs/face_demo.gif", save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0,
               optimize=True, disposal=1)
print(len(frames), "frames", os.path.getsize("docs/face_demo.gif") // 1024, "KiB")
