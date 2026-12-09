from toaster400.face import H, MOODS, W, FaceEngine, Hud


def test_every_mood_renders_one_wide_frame():
    eng = FaceEngine()
    eng.poke(0.0)
    hud = Hud("TOASTING", L=66.0, target=62.0, secs_left=40, tc_c=120, toast_rgb=(205, 140, 66))
    for mood in MOODS:
        img = eng.frame(mood, 1.0, hud, snap=True)
        assert img.size == (W, H) and abs(W / H - 20 / 9) < 0.01


def test_off_is_fully_black():
    assert FaceEngine().frame("off", 1.0, snap=True).getbbox() is None


def test_eyes_are_white_except_alarm():
    eng = FaceEngine()
    img = eng.frame("curious", 1.0, snap=True)
    r, g, b = max(img.getdata(), key=sum)
    assert min(r, g, b) > 230                      # white
    img = FaceEngine().frame("alarm", 1.0, snap=True)
    r, g, b = max(img.getdata(), key=lambda p: p[0] - p[1])
    assert r > 200 and g < 90                      # red


def test_moods_tween_instead_of_snapping():
    eng = FaceEngine(tween_s=0.08)
    eng.frame("curious", 0.0, snap=True)
    eng.frame("happy", 0.02)                       # 20 ms later: still on the way
    assert 0.0 < eng._cur.smile < MOODS["happy"].smile
    for i in range(30):
        eng.frame("happy", 0.02 + 0.02 * (i + 1))
    assert abs(eng._cur.smile - MOODS["happy"].smile) < 0.01


def test_mood_mapping():
    eng = FaceEngine(sleep_after_s=60)
    eng.poke(0.0)
    assert eng.emotion_for("ABORT", 1) == "alarm"
    assert eng.emotion_for("DONE", 1) == "happy"
    assert eng.emotion_for("TOASTING", 1, secs_left=50) == "focused"
    assert eng.emotion_for("TOASTING", 1, secs_left=10) == "excited"
    assert eng.emotion_for("READY", 1, bread_present=True) == "curious"
    assert eng.emotion_for("READY", 30) == "sleepy"
    assert eng.emotion_for("READY", 300) == "off"


def test_hud_only_while_toasting():
    eng = FaceEngine()
    quiet = eng.frame("curious", 1.0, Hud("READY"), snap=True)
    assert quiet.crop((0, H - 70, W, H)).getbbox() is None
    busy = FaceEngine().frame("focused", 1.0, Hud("TOASTING", L=70.0, target=62.0), snap=True)
    assert busy.crop((0, H - 70, W, H)).getbbox() is not None


def _lit_rows(img):
    px = img.convert("L").load()
    return [y for y in range(H) if any(px[x, y] > 40 for x in range(0, W, 3))]


def test_cozmo_interlace_halves_the_lit_rows_and_flips():
    eng = FaceEngine()
    a = set(_lit_rows(eng.frame("curious", 1.0, snap=True)))
    plain = set(_lit_rows(FaceEngine(scanlines=False).frame("curious", 1.0, snap=True)))
    assert 0.4 < len(a) / len(plain) < 0.6            # half the rows dark
    b = set(_lit_rows(eng.frame("curious", 40.0, snap=True)))   # > 30 s later: phase flipped
    assert len(a & b) < 0.1 * len(a)                  # rows lit before are now dark
