"""Bread colour through a toaster window, with the quartz glow removed.

Problem: the quartz elements glow orange and change brightness while they
heat, so a plain photo of the bread is tinted and drifts. Fix, in three steps:

1. Active illumination + differencing. Take a frame with our LED bar ON and
   one with it OFF, ~70 ms apart, fixed exposure. Linearise both and subtract:
   the glow and the room light are in both frames and cancel; what is left is
   the bread lit by *our* LED only.
2. Reference chip. A white ceramic chip of known albedo sits in view, lit by
   the same LED. Dividing by its signal turns the difference image into
   reflectance (LED brightness and camera drift cancel too).
3. Convert reflectance -> CIE XYZ -> L*a*b* (D65) and take the median over the
   bread ROI (median: robust to crumbs, holes and the odd specular glint).

The result is L* in 0..100 (lower = darker toast) plus the sRGB colour the
OLED eyes use.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np

# sRGB (D65) linear RGB -> XYZ
_M = np.array([[0.4124564, 0.3575761, 0.1804375],
               [0.2126729, 0.7151522, 0.0721750],
               [0.0193339, 0.1191920, 0.9503041]])
_WHITE = np.array([0.95047, 1.0, 1.08883])


def srgb_to_linear(c: np.ndarray) -> np.ndarray:
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c: np.ndarray) -> np.ndarray:
    c = np.clip(np.asarray(c, dtype=np.float64), 0, 1)
    return np.where(c <= 0.0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - 0.055)


def linear_rgb_to_lab(rgb: np.ndarray) -> np.ndarray:
    xyz = np.asarray(rgb, dtype=np.float64) @ _M.T / _WHITE
    d = 6 / 29
    f = np.where(xyz > d ** 3, np.cbrt(xyz), xyz / (3 * d * d) + 4 / 29)
    L = 116 * f[..., 1] - 16
    a = 500 * (f[..., 0] - f[..., 1])
    b = 200 * (f[..., 1] - f[..., 2])
    return np.stack([L, a, b], axis=-1)


@dataclass
class Measurement:
    L: float | None
    rgb: tuple | None            # sRGB 0..255 for the OLED eyes
    signal: float                # LED-only signal in the bread ROI (linear, 0..1)
    saturated_frac: float
    present: bool | None
    ok: bool
    why: str = ""


@dataclass
class BreadMeter:
    bread_rois: list             # [(x0, y0, x1, y1), ...] in pixels, one per visible slice face
    ref_roi: tuple
    ref_albedo: tuple = (0.85, 0.85, 0.85)
    min_signal: float = 0.015    # below this the LED is too weak vs noise
    max_saturated: float = 0.01
    empty_L: float | None = None  # L* of the empty slot, learned in calibration
    present_band: float = 6.0

    def measure(self, frame_on: np.ndarray, frame_off: np.ndarray) -> Measurement:
        """frames: HxWx3 uint8 sRGB in RGB order."""
        on = frame_on.astype(np.float64) / 255.0
        off = frame_off.astype(np.float64) / 255.0
        sat = float(np.mean(np.max(frame_on, axis=-1) >= 250))
        diff = np.clip(srgb_to_linear(on) - srgb_to_linear(off), 0.0, None)
        x0, y0, x1, y1 = self.ref_roi
        ref = np.median(diff[y0:y1, x0:x1].reshape(-1, 3), axis=0)
        if np.any(ref <= 1e-4):
            return Measurement(None, None, 0.0, sat, None, False, "reference chip not lit")
        gains = np.asarray(self.ref_albedo) / ref
        Ls, rgbs, sigs = [], [], []
        for (bx0, by0, bx1, by1) in self.bread_rois:
            # inner 60 % of the box: skip crust and the guide wires at the edges
            w, h = bx1 - bx0, by1 - by0
            roi = diff[by0 + int(0.2 * h):by1 - int(0.2 * h), bx0 + int(0.2 * w):bx1 - int(0.2 * w)]
            px = roi.reshape(-1, 3)
            sigs.append(float(np.median(px.mean(axis=1))))
            refl = np.clip(np.median(px, axis=0) * gains, 0, 1.2)
            Ls.append(float(linear_rgb_to_lab(refl)[0]))
            rgbs.append(refl)
        signal = min(sigs)
        if signal < self.min_signal:
            return Measurement(None, None, signal, sat, None, False, "LED signal too weak")
        if sat > self.max_saturated:
            return Measurement(None, None, signal, sat, None, False, "glare / saturation")
        L = float(np.mean(Ls))
        rgb = tuple(int(v) for v in np.round(linear_to_srgb(np.mean(rgbs, axis=0)) * 255))
        present = None if self.empty_L is None else abs(L - self.empty_L) > self.present_band
        return Measurement(L, rgb, signal, sat, present, True)


class DualCapture:
    """One Camera Module 3 + the shared LED bar driver (MOSFET on a GPIO)."""

    def __init__(self, index: int, led, exposure_us: int, gain: float, colour_gains: tuple,
                 lens_dioptres: float, size=(1536, 864), settle_frames: int = 2):
        from picamera2 import Picamera2
        self.cam = Picamera2(index)
        cfg = self.cam.create_video_configuration(main={"size": size, "format": "RGB888"}, buffer_count=4)
        self.cam.configure(cfg)
        # everything manual: auto exposure / white balance would "correct away" the browning
        self.cam.set_controls({"AeEnable": False, "AwbEnable": False, "ExposureTime": exposure_us,
                               "AnalogueGain": gain, "ColourGains": colour_gains,
                               "AfMode": 0, "LensPosition": lens_dioptres})
        self.cam.start()
        self.led = led
        self.settle = settle_frames

    def _fresh(self) -> np.ndarray:
        for _ in range(self.settle):          # frames already in flight saw the old lighting
            self.cam.capture_metadata()
        return self.cam.capture_array("main")[..., ::-1]   # RGB888 arrives as BGR

    def pair(self):
        self.led.on()
        on = self._fresh()
        self.led.off()
        off = self._fresh()
        return on, off, time.monotonic()
