"""OLED face: two 1.5" 128x128 RGB OLEDs (SSD1351) acting as the toaster's eyes.

OLED pixels that are black are *off*, so the eyes float on true black. Each eye
is drawn with PIL, so frames can be rendered and tested without hardware;
`OledPair` pushes them to the panels through luma.oled.

Emotions are driven by the controller state and the estimator:
  sleepy    READY, nothing happening    half-closed lids, slow blinks, dim
  curious   READY, bread in the slot    wide open, glancing around
  focused   TOASTING                    lids lowered, looking down at the bread
  excited   TOASTING, < 20 s to target  bigger eyes + sparkle
  happy     DONE                        closed ^ ^ arcs
  worried   warning (glare, warm start) slanted lids, amber
  alarm     ABORT                       red, shaking, reason on the status line

While toasting, the eye colour blends from cyan to the *measured* bread colour,
so you can read the toast level from across the kitchen.

Burn-in: OLEDs age where they are lit. Eyes are the worst case (same spot, all
day), so they never sit still: saccades, blinks, a slow 'breathing' scale and a
pixel shift; the panels sleep after `sleep_after_s` idle and wake on any event.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from PIL import Image, ImageDraw, ImageFont

W = H = 128
STATUS_H = 18
CYAN = (40, 220, 255)
AMBER = (255, 170, 40)
RED = (255, 40, 30)
GREEN = (80, 255, 140)
GOLD = (255, 210, 90)
DIM = (120, 120, 130)


def _font(size: int):
    for name in ("DejaVuSansMono-Bold.ttf", "DejaVuSansMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


FONT = _font(11)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(int(round(x + (y - x) * t)) for x, y in zip(a, b))


def scale(c, k):
    return tuple(max(0, min(255, int(x * k))) for x in c)


@dataclass
class Look:
    """Everything that defines one eye frame."""
    color: tuple = CYAN
    open_top: float = 1.0      # 0 = top lid fully down, 1 = fully open
    open_bot: float = 1.0
    tilt: float = 0.0          # lid slant, + = inner corner lower (focused/angry), - = worried
    dx: float = 0.0            # gaze, pixels
    dy: float = 0.0
    size: float = 1.0
    shape: str = "round"       # round | happy | x
    sparkle: bool = False
    brightness: float = 1.0
    shake: float = 0.0
    ring: tuple | None = None  # glow colour if different from the fill


EMOTIONS = {
    "sleepy":  Look(color=CYAN, open_top=0.38, brightness=0.45, dy=6),
    "curious": Look(color=CYAN, open_top=1.0, size=1.08, dx=10),
    "focused": Look(color=CYAN, open_top=0.72, tilt=0.18, dy=10),
    "excited": Look(color=AMBER, open_top=1.0, size=1.14, sparkle=True, dy=4),
    "happy":   Look(color=GOLD, shape="happy"),
    "worried": Look(color=AMBER, open_top=0.85, tilt=-0.30, dy=-2),
    "alarm":   Look(color=RED, shape="x", shake=3.0),
    "off":     Look(brightness=0.0),
}


def draw_eye(look: Look, mirror: bool, status: str = "", blink: float = 0.0,
             t: float = 0.0, shift: tuple = (0, 0)) -> Image.Image:
    """Render one 128x128 eye. mirror=True for the right eye."""
    img = Image.new("RGB", (W, H), (0, 0, 0))
    if look.brightness <= 0:
        return img
    d = ImageDraw.Draw(img)
    col = scale(look.color, look.brightness)
    glow = scale(look.ring or look.color, look.brightness * (0.55 if look.ring else 0.22))
    jitter = look.shake * math.sin(t * 47.0)
    cx = W / 2 + look.dx + jitter + shift[0]
    cy = (H - STATUS_H) / 2 + look.dy + shift[1]
    breathe = 1.0 + 0.025 * math.sin(t * 1.3)
    ew, eh = 70 * look.size * breathe, 82 * look.size * breathe
    x0, y0, x1, y1 = cx - ew / 2, cy - eh / 2, cx + ew / 2, cy + eh / 2

    if look.shape == "happy":
        for k, c in ((7, glow), (0, col)):
            d.arc([x0 - k, cy - 18 - k, x1 + k, cy + 52 + k], start=200, end=340, fill=c, width=14 + k)
    elif look.shape == "x":
        for k, c in ((6, glow), (0, col)):
            d.line([x0 + 6, y0 + 12, x1 - 6, y1 - 12], fill=c, width=14 + k)
            d.line([x1 - 6, y0 + 12, x0 + 6, y1 - 12], fill=c, width=14 + k)
    else:
        d.rounded_rectangle([x0 - 5, y0 - 5, x1 + 5, y1 + 5], radius=30, fill=glow)
        d.rounded_rectangle([x0, y0, x1, y1], radius=26, fill=col)
        # inner shade + highlight
        d.rounded_rectangle([x0 + 10, y0 + eh * 0.55, x1 - 10, y1 - 8], radius=18,
                            fill=scale(col, 0.82))
        hx = x0 + ew * (0.70 if mirror else 0.22)
        d.ellipse([hx, y0 + 10, hx + 16, y0 + 26], fill=(255, 255, 255))
        if look.sparkle:
            sx, sy = (x0 + ew * 0.28, y1 - 22) if not mirror else (x0 + ew * 0.62, y1 - 22)
            d.polygon([(sx, sy - 9), (sx + 3, sy - 3), (sx + 9, sy), (sx + 3, sy + 3),
                       (sx, sy + 9), (sx - 3, sy + 3), (sx - 9, sy), (sx - 3, sy - 3)],
                      fill=(255, 255, 255))
        # lids (black polygons), inner corner is the side facing the other eye
        top = y0 - 6 + (1.0 - look.open_top * (1.0 - blink)) * (eh + 12)
        inner_dir = -1 if mirror else 1               # inner corner on the right of the left eye
        slant = look.tilt * 40
        lx, rx = x0 - 8, x1 + 8
        y_inner = top + slant
        y_outer = top - slant
        if inner_dir == 1:
            yl, yr = y_outer, y_inner
        else:
            yl, yr = y_inner, y_outer
        d.polygon([(lx, -2), (rx, -2), (rx, yr), (lx, yl)], fill=(0, 0, 0))
        bot = y1 + 6 - (1.0 - look.open_bot) * (eh + 12)
        if blink > 0:
            bot = min(bot, y1 + 6 - blink * eh * 0.45)
        d.rectangle([lx, bot, rx, H], fill=(0, 0, 0))

    # status band (dim, so it ages slower than the eyes)
    d.rectangle([0, H - STATUS_H, W, H], fill=(0, 0, 0))
    if status:
        tc = scale(look.color if look.shape != "x" else RED, 0.75 * max(look.brightness, 0.4))
        tw = d.textlength(status, font=FONT)
        d.text(((W - tw) / 2 + shift[0], H - STATUS_H + 3), status, font=FONT, fill=tc)
    return img


@dataclass
class FaceEngine:
    """Turns controller state into animated frames (call at ~20 fps)."""
    sleep_after_s: float = 120.0
    seed: int = 7
    _rng: random.Random = field(init=False)
    _next_blink: float = 0.0
    _blink_t0: float = -10.0
    _next_saccade: float = 0.0
    _gaze: tuple = (0.0, 0.0)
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

    def frame(self, emotion: str, t: float, status: str = "", toast_rgb=None, progress: float = 0.0):
        look = Look(**vars(EMOTIONS[emotion]))
        if toast_rgb is not None and emotion in ("focused", "excited"):
            # fill = the bread colour the camera measures (lifted a bit so dark
            # toast stays visible), ring = cyan so it still reads as "the AI"
            look.color = tuple(min(255, int(c * 1.15 + 12)) for c in toast_rgb)
            look.ring = CYAN
        # blinks
        if t >= self._next_blink:
            self._blink_t0 = t
            self._next_blink = t + self._rng.uniform(2.5, 6.0) * (2.0 if emotion == "sleepy" else 1.0)
        bt = (t - self._blink_t0) / 0.16
        blink = max(0.0, 1.0 - abs(bt - 1.0)) if 0 <= bt <= 2 else 0.0
        # saccades
        if t >= self._next_saccade:
            self._gaze = (self._rng.uniform(-6, 6), self._rng.uniform(-3, 3))
            self._next_saccade = t + self._rng.uniform(0.8, 2.5)
        look.dx += self._gaze[0]
        look.dy += self._gaze[1]
        shift = (int(t / 60) % 3 - 1, int(t / 90) % 3 - 1)       # slow pixel shift vs burn-in
        left = draw_eye(look, False, status, blink, t, shift)
        right = draw_eye(look, True, "", blink, t, shift)
        return left, right


def status_line(state: str, L: float | None, target: float, secs_left: float | None,
                tc: float | None, reason: str = "") -> str:
    if state == "TOASTING" and L is not None:
        s = f"L*{L:4.1f}>{target:.0f}"
        if secs_left is not None and secs_left < 600:
            s += f" {int(secs_left // 60)}:{int(secs_left % 60):02d}"
        return s
    if state == "DONE" and L is not None:
        return f"DONE L*{L:4.1f}"
    if state == "ABORT":
        return reason[:18].upper()
    return f"READY {tc:.0f}C" if tc is not None else "READY"


class OledPair:
    """Two SSD1351 panels on SPI1 (CE0 = left eye, CE1 = right eye)."""

    def __init__(self, port: int = 1, dc_gpio: int = 24, rst_left: int = 25, rst_right: int = 23,
                 hz: int = 16_000_000):
        from luma.core.interface.serial import spi
        from luma.oled.device import ssd1351
        self.left = ssd1351(spi(port=port, device=0, gpio_DC=dc_gpio, gpio_RST=rst_left,
                                bus_speed_hz=hz), width=128, height=128, bgr=True)
        self.right = ssd1351(spi(port=port, device=1, gpio_DC=dc_gpio, gpio_RST=rst_right,
                                 bus_speed_hz=hz), width=128, height=128, bgr=True)

    def show(self, left: Image.Image, right: Image.Image) -> None:
        self.left.display(left)
        self.right.display(right)

    def contrast(self, level: int) -> None:
        self.left.contrast(level)
        self.right.contrast(level)

    def off(self) -> None:
        self.left.hide()
        self.right.hide()
