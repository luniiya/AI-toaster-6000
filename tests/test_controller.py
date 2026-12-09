from toaster400.controller import Controller, State, Tick


def tick(t, L=75.0, frame=True, tc=80.0, fault=None, present=True, power=1450.0):
    return Tick(t=t, tc_c=tc, tc_fault=fault, L=L, frame_t=t if frame else None,
                bread_present=present, plug_power_w=power, plug_on=True)


def start(c):
    c.step(tick(0.0))
    c.step(tick(0.6))
    assert c.state is State.TOASTING
    return c


def test_lever_detected_from_plug_power():
    c = Controller()
    assert c.step(tick(0.0, power=2.0)) is True and c.state is State.READY
    start(c)


def test_normal_toast_cuts_and_learns():
    c = start(Controller(target_L=62.0))
    t, L = 0.6, 75.0
    while c.state is State.TOASTING:
        t += 0.5
        L = 75.0 if t < 60 else 75.0 - 0.25 * (t - 60)
        c.step(tick(t, L=L))
    assert c.state is State.DONE and c.power is False
    # it cuts early by the predicted carry-over: L_cut ~ target + |v| * tau_c
    assert abs(c.L_cut - (62.0 + 0.25 * c.carry.tau_c)) < 1.0
    c.step(tick(t + 10, L=61.8, power=0.0))
    c.step(tick(t + 11, L=None, frame=False, present=False, power=0.0))
    assert c.state is State.READY and c.power is True
    assert any(e["event"] == "learned" for e in c.log)


def test_thermocouple_fault_aborts():
    c = start(Controller())
    c.step(tick(1.0, fault="open", tc=None))
    assert c.state is State.ABORT and c.power is False


def test_camera_stale_aborts_after_grace():
    c = start(Controller())
    c.step(tick(1.0))
    c.step(tick(2.0, frame=False))
    assert c.state is State.TOASTING          # within camera_stale_s
    c.step(tick(4.5, frame=False))
    assert c.state is State.ABORT and "camera" in c.reason


def test_flames_abort_but_not_switch_on_rise():
    c = start(Controller())
    for i in range(10):                        # fast rise in the first seconds is normal
        c.step(tick(1.0 + i, tc=30 + 15 * i))
    assert c.state is State.TOASTING
    t = 40.0
    for i in range(8):                         # +8 K/s sustained later = flames
        c.step(tick(t + i, tc=150 + 8 * i))
    assert c.state is State.ABORT and "fast" in c.reason


def test_burning_aborts():
    c = start(Controller())
    c.step(tick(1.0, L=36.0))
    assert c.state is State.ABORT and "burning" in c.reason


def test_empty_slot_aborts_after_grace():
    c = start(Controller())
    c.step(tick(1.0, present=False))
    assert c.state is State.TOASTING
    c.step(tick(4.0, present=False))
    assert c.state is State.ABORT


def test_relay_weld_detected_when_off():
    c = start(Controller())
    c.external_fault(1.0, "test")
    assert c.power is False
    for t in (2.0, 3.0, 4.0, 5.5):
        c.step(tick(t, power=1400.0))
    assert "WELDED" in c.reason


def test_toaster_stopping_itself_is_not_an_abort():
    c = start(Controller())
    c.step(tick(5.0, power=0.0))
    c.step(tick(7.5, power=0.0))
    assert c.state is State.DONE and c.reason == "toaster stopped itself"


def test_abort_is_latched_until_ack():
    c = start(Controller())
    c.step(tick(1.0, L=30.0))
    assert c.state is State.ABORT
    c.step(tick(2.0, power=0.0))
    assert c.state is State.ABORT and c.power is False
    c.acknowledge(3.0)
    assert c.state is State.READY and c.power is True
