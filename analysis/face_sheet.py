"""Render the AMOLED emotion sheet for the report + face textures for Blender."""
import os
import sys
import time

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from toaster400.face import FaceEngine, Hud, W, H  # noqa: E402

OUT_FIG = "report/figures"
OUT_TEX = "report/renders"
os.makedirs(OUT_FIG, exist_ok=True)
os.makedirs(OUT_TEX, exist_ok=True)

GOLDEN = (205, 140, 66)
PALE = (222, 196, 150)
cases = [
    ("sleepy", None, "READY, nothing happening"),
    ("curious", None, "READY, bread in the slot"),
    ("focused", Hud("TOASTING", L=71.8, target=62, secs_left=65, tc_c=118, toast_rgb=PALE), "toasting, HUD dot = bread colour"),
    ("excited", Hud("TOASTING", L=64.2, target=62, secs_left=9, tc_c=131, toast_rgb=GOLDEN), "< 20 s to target"),
    ("happy", Hud("DONE", L=62.3, target=62, tc_c=96, toast_rgb=GOLDEN), "popped on target"),
    ("worried", None, "warning (glare), still toasting"),
    ("alarm", Hud("ABORT", reason="burning L* 36: power cut"), "ABORT"),
    ("off", None, "asleep after 2 min (anti burn-in)"),
]
tw = 760
th = int(tw * H / W)
pad, lab = 26, 52
cols, rows = 2, 4
sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (14, 14, 16))
d = ImageDraw.Draw(sheet)
try:
    f1 = ImageFont.truetype("Inter-SemiBold.otf", 30)
    f2 = ImageFont.truetype("Inter-Regular.otf", 22)
except OSError:
    f1 = ImageFont.truetype("DejaVuSans-Bold.ttf", 28)
    f2 = ImageFont.truetype("DejaVuSans.ttf", 20)
times = []
for i, (emo, hud, note) in enumerate(cases):
    eng = FaceEngine(seed=3)
    eng.poke(0.0)
    t0 = time.perf_counter()
    img = eng.frame(emo, 1.0 if emo != "off" else 500.0, hud, snap=True)
    times.append(time.perf_counter() - t0)
    x = pad + (i % cols) * (tw + pad)
    y = pad + (i // cols) * (th + lab + pad)
    sheet.paste(img.resize((tw, th), Image.LANCZOS), (x, y))
    d.rectangle([x - 2, y - 2, x + tw + 1, y + th + 1], outline=(60, 60, 66), width=2)
    d.text((x, y + th + 10), emo, font=f1, fill=(240, 240, 240))
    d.text((x + 170, y + th + 16), note, font=f2, fill=(160, 160, 170))
sheet.save(os.path.join(OUT_FIG, "faces.png"))

eng = FaceEngine(seed=11)
eng.poke(0.0)
eng.frame("focused", 2.3, Hud("TOASTING", L=68.4, target=62, secs_left=41, tc_c=124, toast_rgb=PALE), snap=True).save(
    os.path.join(OUT_TEX, "tex_face_toasting.png"))
eng.frame("happy", 2.3, Hud("DONE", L=62.3, target=62, tc_c=96, toast_rgb=GOLDEN), snap=True).save(
    os.path.join(OUT_TEX, "tex_face_happy.png"))
print(f"frame render {1000 * sum(times) / len(times):.1f} ms avg (this machine)")
