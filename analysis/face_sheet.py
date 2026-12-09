"""Render the OLED emotion sheet for the report + eye textures for Blender."""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from toaster400.face import FaceEngine, status_line  # noqa: E402

OUT_FIG = "report/figures"
OUT_TEX = "report/renders"
os.makedirs(OUT_FIG, exist_ok=True)
os.makedirs(OUT_TEX, exist_ok=True)

TOAST = (205, 140, 66)          # a golden toast colour as the camera would see it
cases = [
    ("sleepy", "READY 21C", None, 0.0, "ready, nothing happening"),
    ("curious", "READY 23C", None, 0.0, "bread detected"),
    ("focused", "L*71.8>62 1:05", (222, 196, 150), 0.35, "toasting: eye = bread colour"),
    ("excited", "L*64.2>62 0:09", TOAST, 0.90, "< 20 s to target"),
    ("happy", "DONE L*62.3", None, 0.0, "popped on target"),
    ("worried", "GLARE ON WINDOW", None, 0.0, "warning, still toasting"),
    ("alarm", "BURNING L*36", None, 0.0, "ABORT, power cut"),
    ("off", "", None, 0.0, "asleep (anti burn-in)"),
]
k = 3            # nearest-neighbour upscale for crisp pixels
pad = 18
cell_w, cell_h = 2 * 128 * k + 3 * pad, 128 * k + 70
cols = 2
rows = (len(cases) + 1) // cols
sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (14, 14, 16))
d = ImageDraw.Draw(sheet)
try:
    f1 = ImageFont.truetype("Inter-SemiBold.otf", 30)
    f2 = ImageFont.truetype("Inter-Regular.otf", 22)
except OSError:
    f1 = ImageFont.truetype("DejaVuSans-Bold.ttf", 28)
    f2 = ImageFont.truetype("DejaVuSans.ttf", 20)
for i, (emo, status, rgb, prog, note) in enumerate(cases):
    eng = FaceEngine(seed=3)
    eng.poke(0.0)
    t = 1.0 if emo != "off" else 500.0
    L, R = eng.frame(emo, t, status, rgb, prog)
    x = (i % cols) * cell_w + pad
    y = (i // cols) * cell_h + 10
    for j, im in enumerate((L, R)):
        big = im.resize((128 * k, 128 * k), Image.NEAREST)
        bx = x + j * (128 * k + pad)
        sheet.paste(big, (bx, y))
        d.rectangle([bx - 2, y - 2, bx + 128 * k + 1, y + 128 * k + 1], outline=(60, 60, 66), width=2)
    d.text((x, y + 128 * k + 12), emo, font=f1, fill=(240, 240, 240))
    d.text((x + 190, y + 128 * k + 18), note, font=f2, fill=(160, 160, 170))
sheet.save(os.path.join(OUT_FIG, "faces.png"))

# textures for the renders
for name, emo, status, rgb, prog in [("toasting", "focused", "L*68.4>62 0:41", TOAST, 0.55),
                                    ("happy", "happy", "DONE L*62.3", None, 0)]:
    eng = FaceEngine(seed=11)
    eng.poke(0.0)
    L, R = eng.frame(emo, 2.3, status, rgb, prog)
    L.resize((512, 512), Image.NEAREST).save(os.path.join(OUT_TEX, f"tex_{name}_L.png"))
    R.resize((512, 512), Image.NEAREST).save(os.path.join(OUT_TEX, f"tex_{name}_R.png"))
print("ok")
