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
tw = 960
th = int(tw * H / W)
pad, lab = 26, 52
cols, rows = 2, 4
sheet = Image.new("RGB", (cols * (tw + pad) + pad, rows * (th + lab + pad) + pad), (14, 14, 16))
d = ImageDraw.Draw(sheet)
try:
    f1 = ImageFont.truetype("Inter-SemiBold.otf", 34)
    f2 = ImageFont.truetype("Inter-Regular.otf", 26)
except OSError:
    f1 = ImageFont.truetype("DejaVuSans-Bold.ttf", 28)
    f2 = ImageFont.truetype("DejaVuSans.ttf", 20)
times = []
for i, (emo, hud, note) in enumerate(cases):
    eng = FaceEngine(seed=3, scanlines=False)        # solid shapes read better at sheet size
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
# interlace close-up: the same eye, now and after the 30 s phase flip, 3x nearest
eng = FaceEngine(seed=5)
eng.poke(0.0)
a = eng.frame("curious", 1.0, snap=True)
eng._phase ^= 1                       # what the 30 s timer does; same instant so the eye has not moved
b = eng.frame("curious", 1.0, snap=True)
l, t_, r, btm = a.crop((0, 0, W // 2, H)).getbbox()
box = (l - 14, t_ - 14, r + 14, btm + 14)
z = 3
ca = a.crop(box).resize(((box[2] - box[0]) * z, (box[3] - box[1]) * z), Image.NEAREST)
cb = b.crop(box).resize(ca.size, Image.NEAREST)
pad2, lab2 = 24, 56
il = Image.new("RGB", (2 * ca.width + 3 * pad2, ca.height + lab2 + 2 * pad2), (14, 14, 16))
dl = ImageDraw.Draw(il)
for k, (im, txt) in enumerate(((ca, "now"), (cb, "30 s later: the other rows"))):
    x = pad2 + k * (ca.width + pad2)
    il.paste(im, (x, pad2))
    dl.rectangle([x - 2, pad2 - 2, x + ca.width + 1, pad2 + ca.height + 1], outline=(60, 60, 66), width=2)
    dl.text((x, pad2 + ca.height + 12), txt, font=f1, fill=(240, 240, 240))
il.save(os.path.join(OUT_FIG, "interlace.png"))
print(f"frame render {1000 * sum(times) / len(times):.1f} ms avg (this machine)")
