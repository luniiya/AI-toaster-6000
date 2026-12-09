import random

from toaster400.estimator import CarryOver, KalmanLv, StopLaw


def test_kalman_tracks_a_ramp():
    kf, rng = KalmanLv(), random.Random(1)
    vs, errs = [], []
    for i in range(300):
        t = i * 0.5
        kf.update(75.0 - 0.15 * t + rng.gauss(0, 0.7), t)
        if i >= 100:
            vs.append(kf.x[1])
            errs.append(kf.x[0] - (75.0 - 0.15 * t))
    assert abs(sum(vs) / len(vs) - (-0.15)) < 0.01      # unbiased slope
    assert max(abs(v + 0.15) for v in vs) < 0.12         # and not too jumpy
    assert max(abs(e) for e in errs) < 1.5


def test_stop_law_leads_by_carry_over():
    law = StopLaw(target=62.0, carry=CarryOver(tau_c=10.0))
    kf = KalmanLv()
    t, L = 0.0, 75.0
    while True:
        kf.update(L, t)
        stop, why, pred = law.should_stop(kf, L)
        if stop:
            break
        t += 0.5
        L = 75.0 - 0.2 * t if t > 5 else 75.0
    # cut about tau_c * |v| = 2 L* before the target
    assert 63.0 < kf.x[0] < 65.0
    assert why.startswith("predicted")


def test_backstop_fires_on_raw_reading():
    law = StopLaw(target=62.0)
    kf = KalmanLv()
    kf.update(75.0, 0.0)
    stop, why, _ = law.should_stop(kf, 59.0)
    assert stop and why.startswith("backstop")


def test_carry_over_learning_converges():
    c = CarryOver(tau_c=20.0, alpha=0.3)
    for _ in range(30):
        c.learn(L_cut=64.0, v_cut=-0.3, L_final=62.2)     # true tau = 6 s
    assert abs(c.tau_c - 6.0) < 0.2


def test_bias_learner_integrates_final_error():
    c = CarryOver(beta=0.5)
    c.learn(64.0, -0.3, 63.0, target=62.0)
    c.learn(64.0, -0.3, 62.5, target=62.0)
    assert c.bias == 0.75


def test_carry_over_ignores_non_browning_cut():
    c = CarryOver(tau_c=8.0)
    assert c.learn(70.0, 0.0, 69.0) == 8.0
