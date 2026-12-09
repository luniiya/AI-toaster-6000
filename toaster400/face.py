"""The face: one wide AMOLED on the front visor (reference: DFRobot DFR1262,
6.67" flexible AMOLED, 2400x1080, 20:9, HDMI). Alternative: Waveshare 5.5"
HDMI AMOLED with touch, used in landscape.

Style: Cozmo / EMO / FluxGarage-RoboEyes, but white. Two solid, blocky,
rounded-rectangle eyes on true black (AMOLED pixels showing black are off).
No pupils, no highlights: every expression comes from *shape*, which is what
makes this style read so well from across a kitchen:
  lids        black cuts from the top / bottom, slanted for angry or sad
  smile       an elliptical cut from below turns an eye into a happy arch
  squash      blinks squash the eye to a line and back
  glance      both eyes slide; the far eye shrinks a little (fake 3D)
  bounce      excited / happy eyes hop
  asymmetry   one eye bigger = curious
Moods tween smoothly (critically damped, ~80 ms) instead of snapping.

Moods from the controller state and the estimator:
  sleepy    READY, nothing happening    narrow slits, droopy, floating z's
  curious   READY, bread in the slot    one eye bigger, glancing
  focused   TOASTING                    flat lowered lids, concentrating
  excited   TOASTING, < 20 s to target  big, bouncing
  happy     DONE                        arched happy eyes
  worried   warning (glare, warm start) inner corners up
  alarm     ABORT                       red, angry slant, shaking
White everywhere except the alarm: red is reserved for "something is wrong".

HUD (bottom strip, only while toasting / done / abort, dim): L*, a doneness
bar from raw bread to dark toast with your target tick and a dot in the
*measured* bread colour, time left, slot temperature.

Burn-in: lit OLED pixels age and static eyes are the worst case.
  scanlines  Cozmo's trick: the eyes are drawn interlaced (2 rows lit, 2 dark)
             and the phase flips every 30 s and on every mood change, so each
             pixel is lit at most half the time (half the wear, half the
             power) and it gives the Cozmo look
  motion     the eyes never sit still (saccades, blinks, breathing)
  drift      the whole frame wanders +-2 px
  HUD        dim and only while toasting
  sleep      the screen goes black after `sleep_after_s` of nothing
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field, fields, replace

from PIL import Image, ImageDraw, ImageFont

W, H = 960, 432                      # logical canvas, 20:9 like the panel
SCAN_PERIOD = 4                      # interlace: 2 rows lit, 2 rows dark
SCAN_FLIP_S = 30.0                   # Cozmo flips its interlace at least every 30 s
EYE_DX, EYE_Y = 196, 196            # eye centres: x = W/2 -/+ EYE_DX
WHITE = (244, 248, 255)
RED = (255, 48, 36)
DIM = (128, 128, 136)
RAW = (232, 214, 176)               # untoasted crumb, as the camera sees it
DARK = (92, 52, 22)                 # very dark toast


def _font(size: int, bold: bool = True):
    for name in (["DejaVuSans-Bold.ttf"] if bold else []) + ["DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


F_BIG, F_MED, F_SMALL = _font(34), _font(24), _font(18, bold=False)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def scale(c, k):
    return tuple(max(0, min(255, int(x * k))) for x in c)


@dataclass
class Look:
    w: float = 176.0           # eye width, px (logical canvas)
    h: float = 196.0           # eye height
    r: float = 46.0            # corner radius
    dx: float = 0.0            # gaze offset
    dy: float = 0.0
    lid_top: float = 0.0       # fraction of the eye hidden from the top
    tilt: float = 0.0          # + inner corners lower (angry / focused), - inner higher (sad)
    lid_bot: float = 0.0       # fraction hidden from the bottom (squint)
    smile: float = 0.0         # 0..1 elliptical cut from below: happy arch
    asym: float = 0.0          # + left eye bigger, - right eye bigger
    color: tuple = WHITE
    bright: float = 1.0
    bounce: float = 0.0        # px amplitude of a hop
    shake: float = 0.0         # px amplitude of a tremble
    zz: float = 0.0            # sleepy z's (0 / 1)


MOODS = {
    "sleepy":  Look(lid_top=0.70, lid_bot=0.04, dy=26, bright=0.75, zz=1.0, w=188),
    "curious": Look(asym=0.20, dx=34, dy=-8, h=204),
    "focused": Look(lid_top=0.32, tilt=0.10, dy=14, w=188, h=176),
    "excited": Look(w=190, h=212, bounce=10.0, dy=-6, r=54),
    "happy":   Look(smile=0.80, dy=-10, bounce=5.0, w=186),
    "worried": Look(lid_top=0.22, tilt=-0.34, w=166, h=180, dy=6),
    "alarm":   Look(color=RED, lid_top=0.16, tilt=0.40, shake=9.0, w=182),
    "off":     Look(bright=0.0, lid_top=1.0),
}
EMOTIONS = MOODS          # old name, kept for callers


@dataclass
class Hud:
    """What the bottom strip shows (only while toasting / done / abort)."""
    state: str = "READY"
    L: float | None = None
    target: float = 62.0
    secs_left: float | None = None
    tc_c: float | None = None
    toast_rgb: tuple | None = None
    reason: str = ""


def _lerp_look(a: Look, b: Look, k: float) -> Look:
    out = {}
    for f in fields(Look):
        va, vb = getattr(a, f.name), getattr(b, f.name)
        out[f.name] = mix(va, vb, k) if f.name == "color" else va + (vb - va) * k
    return Look(**out)


def _eye(d: ImageDraw.ImageDraw, lk: Look, cx: float, cy: float, s: float, inner_right: bool, blink: float):
    if lk.bright <= 0.01:
        return
    col = scale(lk.color, lk.bright)
    w, h = lk.w * s, lk.h * s * (1.0 - 0.9 * blink)          # blink = vertical squash
    x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
    d.rounded_rectangle([x0, y0, x1, y1], radius=max(2.0, min(lk.r * s, h / 2 - 1)), fill=col)
    pad = 6
    # top lid, slanted: inner corner = the side that faces the other eye
    if lk.lid_top > 0.001 or abs(lk.tilt) > 0.001:
        y_lid = y0 + lk.lid_top * h
        sl = lk.tilt * h * 0.55
        y_in, y_out = y_lid + sl, y_lid - sl
        yl, yr = (y_out, y_in) if inner_right else (y_in, y_out)
        d.polygon([(x0 - pad, y0 - 40), (x1 + pad, y0 - 40), (x1 + pad, yr), (x0 - pad, yl)], fill=(0, 0, 0))
    if lk.lid_bot > 0.001:
        d.rectangle([x0 - pad, y1 - lk.lid_bot * h, x1 + pad, y1 + pad], fill=(0, 0, 0))
    if lk.smile > 0.01:
        eh = h * 1.25 * lk.smile
        d.ellipse([x0 - w * 0.22, y1 - eh * 0.62, x1 + w * 0.22, y1 + eh * 0.95], fill=(0, 0, 0))


def _zz(d, t, base_x, base_y, k):
    for i in range(3):
        ph = (t * 0.45 + i / 3.0) % 1.0
        size = int(24 + 26 * ph)
        f = _font(size)
        c = scale(WHITE, k * (0.35 + 0.65 * (1.0 - ph)))
        d.text((base_x + 46 * ph + 20 * i, base_y - 80 * ph - 14 * i), "z", font=f, fill=c)


def _hud(d: ImageDraw.ImageDraw, hud: Hud, k: float, shift):
    y = H - 66 + shift[1]
    if hud.state == "ABORT":
        txt = (hud.reason or "STOPPED").upper()[:40]
        tw = d.textlength(txt, font=F_MED)
        d.text(((W - tw) / 2 + shift[0], y + 18), txt, font=F_MED, fill=scale(RED, 0.8))
        return
    if hud.L is None:
        return
    fg = scale(WHITE, 0.55)
    d.text((34 + shift[0], y + 12), f"L* {hud.L:4.1f}", font=F_BIG, fill=fg)
    bx0, bx1, by = 250 + shift[0], 700 + shift[0], y + 26          # raw bread -> dark toast, L* 78 -> 40
    n = 60
    for i in range(n):
        c = scale(mix(RAW, DARK, i / (n - 1)), 0.55)
        d.rectangle([bx0 + (bx1 - bx0) * i / n, by, bx0 + (bx1 - bx0) * (i + 1) / n, by + 14], fill=c)

    def xof(L):
        return bx0 + (bx1 - bx0) * max(0.0, min(1.0, (78.0 - L) / (78.0 - 40.0)))
    xt = xof(hud.target)
    d.rectangle([xt - 2, by - 10, xt + 2, by + 24], fill=scale(WHITE, 0.85))
    xc = xof(hud.L)
    d.ellipse([xc - 13, by - 6, xc + 13, by + 20], fill=hud.toast_rgb or fg, outline=scale(WHITE, 0.8), width=3)
    right = "DONE" if hud.state == "DONE" else (
        f"{int(hud.secs_left // 60)}:{int(hud.secs_left % 60):02d}" if hud.secs_left is not None else "--:--")
    d.text((730 + shift[0], y + 12), right, font=F_BIG, fill=fg)
    if hud.tc_c is not None:
        d.text((850 + shift[0], y + 20), f"{hud.tc_c:.0f}°C", font=F_SMALL, fill=DIM)


def _scan_mask(phase: int) -> Image.Image:
    m = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(m)
    half = SCAN_PERIOD // 2
    for y in range(-SCAN_PERIOD, H, SCAN_PERIOD):
        y0 = y + phase + half
        d.rectangle([0, y0, W, y0 + half - 1], fill=255)      # 255 = forced black
    return m


_MASKS = {0: _scan_mask(0), 1: _scan_mask(SCAN_PERIOD // 2)}


@dataclass
class FaceEngine:
    sleep_after_s: float = 120.0
    seed: int = 7
    tween_s: float = 0.08
    scanlines: bool = True
    _phase: int = 0
    _last_flip: float = 0.0
    _last_mood: str = ""
    _rng: random.Random = field(init=False)
    _cur: Look = field(default_factory=Look)
    _t: float | None = None
    _next_blink: float = 0.0
    _blink_t0: float = -10.0
    _next_saccade: float = 0.0
    _gaze: tuple = (0.0, 0.0)
    _gaze_now: tuple = (0.0, 0.0)
    _last_event: float = 0.0

    def __post_init__(self):
        self._rng = random.Random(self.seed)

    def poke(self, t: float) -> None:
        self._last_event = t

    def emotion_for(self, state: str, t: float, secs_left: float | None = None,
                    warning: str | None = None, bread_present: bool = False) -> str:
        if state == "ABORT":
            return "alarm"
        if state == "DONE":
            return "happy"
        if warning:
            return "worried"
        if state == "TOASTING":
            return "excited" if (secs_left is not None and secs_left < 20) else "focused"
        if bread_present:
            return "curious"
        return "sleepy" if t - self._last_event < self.sleep_after_s else "off"

    def frame(self, emotion: str, t: float, hud: Hud | None = None, snap: bool = False) -> Image.Image:
        target = replace(MOODS[emotion])
        dt = 1.0 if (snap or self._t is None) else max(0.0, t - self._t)
        self._t = t
        k = 1.0 if snap else 1.0 - math.exp(-dt / self.tween_s)
        self._cur = _lerp_look(self._cur, target, k)
        lk = self._cur
        img = Image.new("RGB", (W, H), (0, 0, 0))
        if lk.bright <= 0.01:
            return img
        # blinks (sleepy blinks slower), saccades with eased glances
        if t >= self._next_blink:
            self._blink_t0 = t
            self._next_blink = t + self._rng.uniform(2.2, 5.5) * (2.0 if emotion == "sleepy" else 1.0)
        bt = (t - self._blink_t0) / 0.09
        blink = max(0.0, 1.0 - abs(bt - 1.0)) if 0 <= bt <= 2 else 0.0
        if t >= self._next_saccade and emotion not in ("alarm", "happy"):
            self._gaze = (self._rng.uniform(-40, 40), self._rng.uniform(-14, 14))
            self._next_saccade = t + self._rng.uniform(0.9, 2.8)
        g = 1.0 if snap else 1.0 - math.exp(-dt / 0.05)
        self._gaze_now = tuple(a + (b - a) * g for a, b in zip(self._gaze_now, self._gaze))
        gx, gy = self._gaze_now
        breathe = 1.0 + 0.02 * math.sin(t * 1.3)
        hop = -abs(math.sin(t * 2 * math.pi * 1.6)) * lk.bounce
        jitter = lk.shake * math.sin(t * 47.0)
        shift = (int(t / 60) % 5 - 2, int(t / 90) % 5 - 2)              # slow drift vs burn-in
        hud_on = hud is not None and hud.state in ("TOASTING", "DONE", "ABORT")
        cy = EYE_Y + lk.dy + gy + hop + shift[1] - (22 if hud_on else 0)
        d = ImageDraw.Draw(img)
        for side in (-1, 1):                                            # -1 = left eye, +1 = right eye
            persp = 1.0 - 0.0016 * abs(gx) * (1 if (side * gx) < 0 else -0.4)   # far eye a bit smaller
            s = breathe * persp * (1.0 + side * -lk.asym / 2)
            cx = W / 2 + side * EYE_DX + lk.dx + gx + jitter + shift[0]
            _eye(d, lk, cx, cy, s, inner_right=(side < 0), blink=blink)
        if lk.zz > 0.5:
            _zz(d, t, W / 2 + EYE_DX + 104 + shift[0], EYE_Y - 20, lk.bright)
        if self.scanlines:
            if emotion != self._last_mood or t - self._last_flip >= SCAN_FLIP_S:
                self._phase ^= 1
                self._last_flip, self._last_mood = t, emotion
            img.paste((0, 0, 0), mask=_MASKS[self._phase])
        if hud_on:
            d.rectangle([0, H - 80, W, H], fill=(0, 0, 0))
            _hud(d, hud, 1.0, shift)
        return img


class HdmiFace:
    """Full-screen output on the HDMI AMOLED through pygame/SDL on KMS (no desktop).

    Only the small 960 x 432 frame is uploaded; the GPU scales it 2.5x to the
    2400 x 1080 panel (pygame.SCALED). Nearest-neighbour on purpose: 2 logical
    rows are exactly 5 panel rows, so the Cozmo interlace stays perfectly even.
    `rotate` (90 / 270) for panels that enumerate in portrait."""

    def __init__(self, rotate: int = 0):
        import os
        os.environ.setdefault("SDL_VIDEODRIVER", "kmsdrm")
        os.environ.setdefault("SDL_RENDER_SCALE_QUALITY", "0")
        import pygame
        self.pg = pygame
        pygame.display.init()
        self.rotate = rotate % 360
        size = (H, W) if self.rotate in (90, 270) else (W, H)
        self.screen = pygame.display.set_mode(size, pygame.FULLSCREEN | pygame.SCALED)
        pygame.mouse.set_visible(False)

    def show(self, img: Image.Image) -> None:
        surf = self.pg.image.frombytes(img.tobytes(), img.size, "RGB")
        if self.rotate:
            surf = self.pg.transform.rotate(surf, self.rotate)
        self.screen.blit(surf, (0, 0))
        self.pg.display.flip()

    def off(self) -> None:
        self.screen.fill((0, 0, 0))
        self.pg.display.flip()
