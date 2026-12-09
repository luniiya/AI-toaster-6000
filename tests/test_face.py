from toaster400.face import EMOTIONS, FaceEngine, status_line


def test_every_emotion_renders_two_128px_eyes():
    eng = FaceEngine()
    eng.poke(0.0)
    for emo in EMOTIONS:
        L, R = eng.frame(emo, 1.0, "TEST", (200, 140, 70), 0.5)
        assert L.size == (128, 128) and R.size == (128, 128)


def test_off_is_fully_black():
    L, R = FaceEngine().frame("off", 1.0)
    assert L.getbbox() is None and R.getbbox() is None


def test_emotion_mapping():
    eng = FaceEngine(sleep_after_s=60)
    eng.poke(0.0)
    assert eng.emotion_for("ABORT", 1) == "alarm"
    assert eng.emotion_for("DONE", 1) == "happy"
    assert eng.emotion_for("TOASTING", 1, secs_left=50) == "focused"
    assert eng.emotion_for("TOASTING", 1, secs_left=10) == "excited"
    assert eng.emotion_for("READY", 1, bread_present=True) == "curious"
    assert eng.emotion_for("READY", 30) == "sleepy"
    assert eng.emotion_for("READY", 300) == "off"


def test_status_lines():
    assert status_line("TOASTING", 66.04, 62, 75, 120).startswith("L*66.0>62 1:15")
    assert status_line("DONE", 62.3, 62, None, None) == "DONE L*62.3"
    assert status_line("READY", None, 62, None, 23.4) == "READY 23C"
