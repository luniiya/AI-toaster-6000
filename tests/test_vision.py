import numpy as np

from toaster400.vision import BreadMeter, linear_rgb_to_lab, linear_to_srgb, srgb_to_linear


def test_lab_white_and_grey():
    assert np.allclose(linear_rgb_to_lab(np.array([1.0, 1.0, 1.0])), [100, 0, 0], atol=0.05)
    grey = srgb_to_linear(np.array([119 / 255] * 3))
    assert abs(linear_rgb_to_lab(grey)[0] - 50.0) < 0.5


def test_srgb_roundtrip():
    x = np.linspace(0, 1, 50)
    assert np.allclose(linear_to_srgb(srgb_to_linear(x)), x, atol=1e-9)


def synth(albedo_bread, glow, led=0.6, ref_albedo=0.85):
    """Linear scene -> two sRGB uint8 frames (LED on / off) with an orange glow."""
    h, w = 120, 200
    alb = np.zeros((h, w, 3)) + 0.05
    alb[20:100, 20:120] = albedo_bread
    alb[30:60, 150:190] = ref_albedo
    glow_rgb = np.array(glow)
    on_lin = np.clip(alb * (led + glow_rgb), 0, 1)
    off_lin = np.clip(alb * glow_rgb, 0, 1)
    to8 = lambda x: np.round(linear_to_srgb(x) * 255).astype(np.uint8)
    return to8(on_lin), to8(off_lin)


def test_glow_cancels_and_reference_normalises():
    meter = BreadMeter(bread_rois=[(20, 20, 120, 100)], ref_roi=(150, 30, 190, 60))
    bread = np.array([0.45, 0.30, 0.15])
    true_L = linear_rgb_to_lab(bread)[0]
    Ls = []
    for glow in ([0.0, 0.0, 0.0], [0.25, 0.10, 0.02], [0.35, 0.15, 0.03]):   # elements cold -> hot
        on, off = synth(bread, glow)
        m = meter.measure(on, off)
        assert m.ok, m.why
        Ls.append(m.L)
    assert max(Ls) - min(Ls) < 1.0          # glow changes, the reading doesn't
    assert abs(np.mean(Ls) - true_L) < 1.5   # and it is the true lightness


def test_led_too_weak_is_reported():
    meter = BreadMeter(bread_rois=[(20, 20, 120, 100)], ref_roi=(150, 30, 190, 60), min_signal=0.05)
    on, off = synth(np.array([0.45, 0.30, 0.15]), [0.3, 0.1, 0.02], led=0.02)
    m = meter.measure(on, off)
    assert not m.ok
